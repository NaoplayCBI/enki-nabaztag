"""Native LED transport and Gateway routing; no physical I/O."""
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
COLORS = dict.fromkeys(("nose", "left", "center", "right", "bottom"), "#0000FF")


class NativeLedTransportTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        key = Path(temp.name) / "key"
        key.touch()
        self.reader = NativeState("192.168.10.10", key, key)

    def test_completed_and_payload(self):
        with patch.object(self.reader, "_invoke", return_value=Mock(stdout=json.dumps(
                {"status": "completed", "request_id": ID}).encode())) as invoke:
            result = self.reader.leds(COLORS, 60)
            self.assertEqual(result["status"], "completed")
            self.assertEqual(result["message_id"], ID)
            payload, timeout = invoke.call_args.args
            self.assertEqual(json.loads(payload), {"operation": "leds", "colors": COLORS, "duration": 60})
            self.assertEqual(timeout, 85)

    def test_terminal_outcomes(self):
        for status in ("canceled", "expired", "failed", "unknown", "rejected"):
            with self.subTest(status=status), patch.object(self.reader, "_invoke",
                    return_value=Mock(stdout=json.dumps({"status": status, "request_id": ID}).encode())):
                self.assertEqual(self.reader.leds(COLORS, 5)["status"], status)

    def test_invalid_response(self):
        for raw in (b"{}", b"invalid", b'{"status":"completed","request_id":"bad"}'):
            with self.subTest(raw=raw), patch.object(self.reader, "_invoke", return_value=Mock(stdout=raw)):
                self.assertEqual(self.reader.leds(COLORS, 5)["status"], "unknown")

    def test_timeout_no_retry(self):
        with patch.object(self.reader, "_invoke", side_effect=subprocess.TimeoutExpired("ssh", 30)) as invoke:
            self.assertEqual(self.reader.leds(COLORS, 5)["status"], "unknown")
            invoke.assert_called_once()
            self.assertFalse(self.reader.lock.locked())


class NativeLedGatewayTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.native = Mock()
        self.native.leds.return_value = {"status": "completed", "message_id": ID}
        for name, value in {"DISABLED": Path(temp.name) / "disabled",
                            "generation_lock": threading.Lock(), "last_submission": float("-inf"),
                            "native_led_mode": "on", "native_state": self.native}.items():
            p = patch.object(gateway, name, value)
            p.start()
            self.addCleanup(p.stop)
        for name in ("require_idle", "submit_animation"):
            p = patch.object(gateway, name)
            setattr(self, name, p.start())
            self.addCleanup(p.stop)
        self.request = gateway.LedRequest(**COLORS, duration=5)

    def test_native_routing(self):
        self.assertEqual(gateway.set_leds(self.request)["status"], "completed")
        self.native.leds.assert_called_once_with(COLORS, 5)
        self.require_idle.assert_called_once()
        self.submit_animation.assert_not_called()
        self.assertFalse(gateway.generation_lock.locked())

    def test_legacy_routing(self):
        with patch.object(gateway, "native_led_mode", "off"):
            gateway.set_leds(self.request)
        self.submit_animation.assert_called_once()
        self.native.leds.assert_not_called()

    def test_disabled(self):
        gateway.DISABLED.touch()
        with self.assertRaises(HTTPException) as exc:
            gateway.set_leds(self.request)
        self.assertEqual(exc.exception.status_code, 503)
        self.native.leds.assert_not_called()

    def test_busy(self):
        with gateway.generation_lock:
            with self.assertRaises(HTTPException) as exc:
                gateway.set_leds(self.request)
        self.assertEqual(exc.exception.status_code, 429)
        self.native.leds.assert_not_called()

    def test_sleep_refusal(self):
        self.require_idle.side_effect = HTTPException(status_code=409)
        with self.assertRaises(HTTPException):
            gateway.set_leds(self.request)
        self.native.leds.assert_not_called()
        self.assertFalse(gateway.generation_lock.locked())

    def test_rate_limit(self):
        gateway.last_submission = time.monotonic()
        with self.assertRaises(HTTPException) as exc:
            gateway.set_leds(self.request)
        self.assertEqual(exc.exception.status_code, 429)
        self.native.leds.assert_not_called()

    def test_unknown_reservation_no_fallback(self):
        self.native.leds.return_value = {"status": "unknown", "message_id": ID}
        before = time.monotonic()
        self.assertEqual(gateway.set_leds(self.request)["status"], "unknown")
        self.assertGreaterEqual(gateway.last_submission, before + 20)
        self.submit_animation.assert_not_called()
        self.native.leds.assert_called_once()
        self.assertFalse(gateway.generation_lock.locked())
