"""Native animation transport and Gateway routing; no physical I/O."""
import json
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
from fastapi import HTTPException
import gateway
from native_transport import NativeState

ID = "enki-12345678-1234-4234-8234-123456789abc"
EVENTS = [{"at": 0.0, "leds": {"all": "#00FF00"}, "ears": {"left": 45.0}},
          {"at": 2.0, "leds": {"all": "#0000FF"}, "ears": {"left": 90.0}},
          {"at": 4.0, "ears": {"left": 0.0}}]


class NativeAnimationTransportTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        key = Path(temp.name) / "key"
        key.touch()
        self.reader = NativeState("192.168.10.10", key, key)

    def test_structured_payload_and_settling_timeout(self):
        with patch.object(self.reader, "_invoke", return_value=Mock(stdout=json.dumps(
                {"status": "completed", "request_id": ID}).encode())) as invoke:
            result = self.reader.animate(EVENTS, 8, 18)
            self.assertEqual(result["status"], "completed")
            self.assertEqual(result["message_id"], ID)
            payload, timeout = invoke.call_args.args
            self.assertEqual(json.loads(payload), {"operation": "animate", "animation": EVENTS, "duration": 8})
            self.assertEqual(timeout, 43)

    def test_maximum_duration_budget(self):
        with patch.object(self.reader, "_invoke", return_value=Mock(stdout=json.dumps(
                {"status": "completed", "request_id": ID}).encode())) as invoke:
            self.reader.animate(EVENTS, 60, 70)
            self.assertEqual(invoke.call_args.args[1], 95)

    def test_timeout_no_retry(self):
        with patch.object(self.reader, "_invoke", side_effect=subprocess.TimeoutExpired("ssh", 43)) as invoke:
            self.assertEqual(self.reader.animate(EVENTS, 8, 18)["status"], "unknown")
            invoke.assert_called_once()
            self.assertFalse(self.reader.lock.locked())

    def test_terminal_statuses(self):
        for status in ("canceled", "expired", "failed", "unknown", "rejected"):
            with self.subTest(status=status), patch.object(self.reader, "_invoke",
                    return_value=Mock(stdout=json.dumps({"status": status, "request_id": ID}).encode())):
                self.assertEqual(self.reader.animate(EVENTS, 8, 18)["status"], status)


class NativeAnimationGatewayTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.native = Mock()
        self.native.animate.return_value = {"status": "completed", "message_id": ID}
        for name, value in {"DISABLED": Path(temp.name) / "disabled",
                            "generation_lock": threading.Lock(), "last_submission": float("-inf"),
                            "native_animation_mode": "on", "native_state": self.native}.items():
            p = patch.object(gateway, name, value)
            p.start()
            self.addCleanup(p.stop)
        for name in ("require_idle", "submit_animation"):
            p = patch.object(gateway, name)
            setattr(self, name, p.start())
            self.addCleanup(p.stop)
        self.request = gateway.AnimationRequest(duration=8, animation=EVENTS)

    def test_native_routing(self):
        self.assertEqual(gateway.animate(self.request)["status"], "completed")
        self.native.animate.assert_called_once_with(EVENTS, 8.0, 18.0)
        self.require_idle.assert_called_once()
        self.submit_animation.assert_not_called()
        self.assertFalse(gateway.generation_lock.locked())

    def test_legacy_routing(self):
        with patch.object(gateway, "native_animation_mode", "off"):
            gateway.animate(self.request)
        uri, duration = gateway.encode_animation(EVENTS, 8)
        self.submit_animation.assert_called_once_with(uri, duration)
        self.native.animate.assert_not_called()

    def test_led_only_has_no_ear_tail(self):
        events = [{"at": 0.0, "leds": {"all": "#0000FF"}}]
        gateway.animate(gateway.AnimationRequest(duration=5, animation=events))
        self.native.animate.assert_called_once_with(events, 5.0, 5.0)

    def test_invalid_timeline_rejected_before_io(self):
        request = gateway.AnimationRequest(duration=5, animation=[
            {"at": 0, "ears": {"left": 45}}, {"at": 1, "ears": {"left": 90}}])
        with self.assertRaises(HTTPException) as exc:
            gateway.animate(request)
        self.assertEqual(exc.exception.status_code, 422)
        self.native.animate.assert_not_called()
        self.submit_animation.assert_not_called()
        self.require_idle.assert_not_called()

    def test_disabled(self):
        gateway.DISABLED.touch()
        with self.assertRaises(HTTPException) as exc:
            gateway.animate(self.request)
        self.assertEqual(exc.exception.status_code, 503)
        self.native.animate.assert_not_called()

    def test_busy(self):
        with gateway.generation_lock:
            with self.assertRaises(HTTPException) as exc:
                gateway.animate(self.request)
            self.assertEqual(exc.exception.status_code, 429)
        self.native.animate.assert_not_called()

    def test_sleep_refusal(self):
        self.require_idle.side_effect = HTTPException(status_code=409)
        with self.assertRaises(HTTPException):
            gateway.animate(self.request)
        self.native.animate.assert_not_called()
        self.assertFalse(gateway.generation_lock.locked())

    def test_rate_limit(self):
        gateway.last_submission = time.monotonic()
        with self.assertRaises(HTTPException) as exc:
            gateway.animate(self.request)
        self.assertEqual(exc.exception.status_code, 429)
        self.native.animate.assert_not_called()

    def test_unknown_reservation_includes_settling(self):
        self.native.animate.return_value = {"status": "unknown", "message_id": ID}
        before = time.monotonic()
        self.assertEqual(gateway.animate(self.request)["status"], "unknown")
        self.assertGreaterEqual(gateway.last_submission, before + 33)
        self.submit_animation.assert_not_called()
        self.native.animate.assert_called_once()
        self.assertFalse(gateway.generation_lock.locked())
