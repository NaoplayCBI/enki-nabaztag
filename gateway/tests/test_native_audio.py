"""Native audio transport and playback outcome tests without physical I/O."""
import json
import hashlib
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

import gateway
from native_transport import NativeState

ID = "enki-12345678-1234-4234-8234-123456789abc"
TOKEN = "A" * 43


class NativeAudioTransportTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        key = Path(temp.name) / "key"
        key.touch()
        self.reader = NativeState("192.168.10.10", key, key)

    def test_long_audio_payload(self):
        with patch.object(self.reader, "_invoke", return_value=Mock(stdout=json.dumps(
                {"status": "completed", "request_id": ID}).encode())) as invoke:
            result = self.reader.audio(TOKEN, 240)
            self.assertEqual(result["status"], "completed")
            payload, timeout = invoke.call_args.args
            self.assertEqual(json.loads(payload), {"operation": "audio", "token": TOKEN, "duration": 240})
            self.assertEqual(timeout, 275)

    def test_origin_unavailable_is_rejected(self):
        with patch.object(self.reader, "_invoke", return_value=Mock(
                stdout=b'{"status":"rejected","error":"audio_origin_unavailable"}')):
            self.assertEqual(self.reader.audio(TOKEN, 5)["status"], "rejected")

    def test_timeout_no_retry(self):
        with patch.object(self.reader, "_invoke", side_effect=subprocess.TimeoutExpired("ssh", 40)) as invoke:
            self.assertEqual(self.reader.audio(TOKEN, 5)["status"], "unknown")
            invoke.assert_called_once()
            self.assertFalse(self.reader.lock.locked())


class NativeAudioGatewayTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.native = Mock()
        self.native.audio.side_effect = self.complete
        self.entries = {}
        for name, value in {"spool": root, "DISABLED": root / "disabled",
                            "generation_lock": threading.Lock(), "last_submission": float("-inf"),
                            "files": self.entries, "audio_transfers": set(),
                            "native_audio_mode": "on", "native_verified_audio_mode": "off", "native_verified_expression_mode": "off", "native_state": self.native}.items():
            p = patch.object(gateway, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.mock("require_idle")
        self.put = self.mock("httpx.put")
        self.mock("render_music").side_effect = self.render

    def mock(self, name):
        p = patch("gateway." + name)
        result = p.start()
        self.addCleanup(p.stop)
        return result

    @staticmethod
    def render(midi, nominal, audio):
        audio.write_bytes(b"mp3")
        return nominal

    def complete(self, token, duration):
        self.assertIn(token, self.entries)
        self.assertTrue(self.entries[token][0].exists())
        gateway.audio_transfers.add(token)
        return {"status": "completed", "message_id": ID}

    def play(self, duration=5):
        return gateway.submit_speech(None, music=(b"midi", duration))

    def test_completed_and_transferred(self):
        self.assertEqual(self.play()["status"], "completed")
        self.assertFalse(self.entries)
        self.assertFalse(gateway.audio_transfers)
        self.assertFalse(list(gateway.spool.iterdir()))
        self.put.assert_not_called()

    def test_completed_without_transfer_unknown(self):
        self.native.audio.side_effect = None
        self.native.audio.return_value = {"status": "completed", "message_id": ID}
        before = time.monotonic()
        result = self.play()
        self.assertEqual(result["status"], "unknown")
        self.assertIn("not observed", result["detail"])
        self.assertEqual(len(self.entries), 1)
        self.assertGreaterEqual(gateway.last_submission, before + 30)
        self.put.assert_not_called()

    def test_unknown_retains_audio(self):
        self.native.audio.side_effect = None
        self.native.audio.return_value = {"status": "unknown", "message_id": ID}
        self.assertEqual(self.play()["status"], "unknown")
        self.assertEqual(len(self.entries), 1)
        self.assertFalse(gateway.generation_lock.locked())
        self.native.audio.assert_called_once()
        self.put.assert_not_called()

    def test_rejected_removes_audio(self):
        self.native.audio.side_effect = None
        self.native.audio.return_value = {"status": "rejected", "message_id": ID}
        self.assertEqual(self.play()["status"], "rejected")
        self.assertFalse(self.entries)
        self.put.assert_not_called()

    def test_long_audio(self):
        self.assertEqual(self.play(90)["status"], "completed")
        self.assertEqual(self.native.audio.call_args.args[1], 90)
        self.put.assert_not_called()

    def test_combined_choreography_stays_legacy(self):
        self.put.return_value.raise_for_status.return_value = None
        with patch.object(gateway.subprocess, "run") as run, patch.object(gateway, "measure_audio_duration", return_value=10.4):
            run.side_effect = lambda args, **kwargs: Path(args[-1]).write_bytes(b"padded")
            result = gateway.submit_speech(None, music=(b"midi", 10.1),
                                          events=[{"at": 0, "leds": {"all": "#0000FF"}}])
        self.assertEqual(result["status"], "submitted")
        self.put.assert_called_once()
        self.native.audio.assert_not_called()


class VerifiedAudioTransportTests(unittest.TestCase):
    setUp = NativeAudioTransportTests.setUp
    def test_verified_payload(self):
        with patch.object(self.reader, "_invoke", return_value=Mock(stdout=json.dumps(
                {"status": "completed", "request_id": ID, "audio_verified": True}).encode())) as invoke:
            result = self.reader.verified_audio(TOKEN, 240, 100, "a" * 64)
            self.assertEqual(result["status"], "completed")
            self.assertIn("integrity verified", result["detail"])
            payload, timeout = invoke.call_args.args
            self.assertEqual(json.loads(payload), {"operation": "verified_audio", "token": TOKEN,
                             "duration": 240, "size": 100, "sha256": "a" * 64})
            self.assertEqual(timeout, 310)

    def test_missing_verification_unknown(self):
        with patch.object(self.reader, "_invoke", return_value=Mock(stdout=json.dumps(
                {"status": "completed", "request_id": ID}).encode())):
            self.assertEqual(self.reader.verified_audio(TOKEN, 5, 100, "a" * 64)["status"], "unknown")

    def test_preparation_rejected(self):
        with patch.object(self.reader, "_invoke", return_value=Mock(
                stdout=b'{"status":"rejected","error":"audio_preparation_failed"}')):
            self.assertEqual(self.reader.verified_audio(TOKEN, 5, 100, "a" * 64)["status"], "rejected")


class VerifiedAudioGatewayTests(unittest.TestCase):
    setUp = NativeAudioGatewayTests.setUp
    mock = NativeAudioGatewayTests.mock
    render = staticmethod(NativeAudioGatewayTests.render)
    complete = NativeAudioGatewayTests.complete
    play = NativeAudioGatewayTests.play

    def test_verified_digest_and_no_streaming_fallback(self):
        self.native.verified_audio.return_value = {"status": "completed", "message_id": ID}
        with patch.object(gateway, "native_verified_audio_mode", "on"):
            result = self.play()
        self.assertEqual(result["status"], "completed")
        token, duration, size, digest = self.native.verified_audio.call_args.args
        self.assertEqual((duration, size, digest), (5, 3, hashlib.sha256(b"mp3").hexdigest()))
        self.assertFalse(self.entries)
        self.native.audio.assert_not_called()
        self.put.assert_not_called()

    def test_unknown_retains_without_fallback(self):
        self.native.verified_audio.return_value = {"status": "unknown", "message_id": ID}
        before = time.monotonic()
        with patch.object(gateway, "native_verified_audio_mode", "on"):
            self.assertEqual(self.play()["status"], "unknown")
        self.assertEqual(len(self.entries), 1)
        self.assertGreaterEqual(gateway.last_submission, before + 70)
        self.native.verified_audio.assert_called_once()
        self.native.audio.assert_not_called()
        self.put.assert_not_called()

    def test_rejection_does_not_fallback(self):
        self.native.verified_audio.return_value = {"status": "rejected", "message_id": ID}
        with patch.object(gateway, "native_verified_audio_mode", "on"):
            self.assertEqual(self.play()["status"], "rejected")
        self.assertFalse(self.entries)
        self.native.audio.assert_not_called()
        self.put.assert_not_called()


class VerifiedExpressionTransportTests(unittest.TestCase):
    setUp = NativeAudioTransportTests.setUp

    def test_expression_payload(self):
        events = [{"at": 0, "ears": {"left": 45}}]
        with patch.object(self.reader, "_invoke", return_value=Mock(stdout=json.dumps(
                {"status": "completed", "request_id": ID, "audio_verified": True}).encode())) as invoke:
            result = self.reader.verified_expression(TOKEN, 15.3, 100, "a" * 64, events, 5)
            self.assertEqual(result["status"], "completed")
            self.assertIn("integrity verified", result["detail"])
            payload, timeout = invoke.call_args.args
            self.assertEqual(json.loads(payload), {"operation": "verified_expression", "token": TOKEN,
                             "duration": 15.3, "size": 100, "sha256": "a" * 64,
                             "animation": events, "animation_duration": 5})
            self.assertAlmostEqual(timeout, 85.3)

    def test_missing_verification_unknown(self):
        with patch.object(self.reader, "_invoke", return_value=Mock(stdout=json.dumps(
                {"status": "completed", "request_id": ID}).encode())):
            self.assertEqual(self.reader.verified_expression(TOKEN, 5, 100, "a" * 64,
                             [{"at": 0, "leds": {"all": "#FFFFFF"}}], 4)["status"], "unknown")

    def test_timeout_no_retry(self):
        with patch.object(self.reader, "_invoke", side_effect=subprocess.TimeoutExpired("ssh", 75)) as invoke:
            self.assertEqual(self.reader.verified_expression(TOKEN, 5, 100, "a" * 64,
                             [{"at": 0, "leds": {"all": "#FFFFFF"}}], 4)["status"], "unknown")
            invoke.assert_called_once()
            self.assertFalse(self.reader.lock.locked())


class VerifiedExpressionGatewayTests(unittest.TestCase):
    setUp = NativeAudioGatewayTests.setUp
    mock = NativeAudioGatewayTests.mock
    render = staticmethod(NativeAudioGatewayTests.render)
    complete = NativeAudioGatewayTests.complete

    def expression(self, status):
        events = [{"at": 0, "ears": {"left": 45}}]
        self.native.verified_expression.return_value = {"status": status, "message_id": ID}
        with patch.object(gateway, "native_verified_expression_mode", "on"), \
             patch.object(gateway, "native_verified_audio_mode", "on"), \
             patch.object(gateway.subprocess, "run") as run, \
             patch.object(gateway, "measure_audio_duration", return_value=12.4):
            run.side_effect = lambda args, **kwargs: Path(args[-1]).write_bytes(b"padded")
            result = gateway.submit_speech(None, music=(b"midi", 2),
                                           events=events, minimum=2)
        token, duration, size, digest, sent, active = self.native.verified_expression.call_args.args
        self.assertEqual((duration, size, digest), (12.4, 6, hashlib.sha256(b"padded").hexdigest()))
        self.assertEqual(sent, events)
        self.assertEqual(active, 2)
        self.native.verified_expression.assert_called_once()
        self.native.verified_audio.assert_not_called()
        self.native.audio.assert_not_called()
        self.put.assert_not_called()
        return result

    def test_final_padded_digest_and_cleanup(self):
        self.assertEqual(self.expression("completed")["status"], "completed")
        self.assertFalse(self.entries)

    def test_unknown_retains_without_fallback(self):
        self.assertEqual(self.expression("unknown")["status"], "unknown")
        self.assertEqual(len(self.entries), 1)
        self.assertGreater(gateway.last_submission, time.monotonic())

    def test_rejected_removes_audio(self):
        self.assertEqual(self.expression("rejected")["status"], "rejected")
        self.assertFalse(self.entries)
