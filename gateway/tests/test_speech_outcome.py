"""Playback outcome tests without network, TTS or physical hardware."""
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi import HTTPException
import gateway


class SpeechOutcomeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.entries = {}
        for name, value in {
            "spool": root,
            "DISABLED": root / "disabled",
            "files": self.entries,
            "audio_transfers": set(),
            "native_audio_mode": "off",
	    "native_verified_audio_mode": "off",
            "native_verified_expression_mode": "off",
            "last_submission": float("-inf"),
        }.items():
            p = patch.object(gateway, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.mock("verified_state").return_value = {"reachable": True, "state": "idle"}
        self.post = self.mock("httpx.post")
        self.post.return_value = httpx.Response(
            200, content=b"audio", request=httpx.Request("POST", "http://localhost"))
        self.put = self.mock("httpx.put")
        self.put.return_value = httpx.Response(
            200, request=httpx.Request("PUT", "http://localhost"))
        self.mock("subprocess.run").side_effect = self.fake_ffmpeg

    def mock(self, name):
        p = patch("gateway." + name)
        result = p.start()
        self.addCleanup(p.stop)
        return result

    @staticmethod
    def fake_ffmpeg(args, **kwargs):
        if args[0] == "ffprobe":
            return __import__("subprocess").CompletedProcess(args, 0, stdout="12.5\n")
        Path(args[-1]).write_bytes(b"normalized")

    def speak(self):
        return gateway.speak(gateway.SpeechRequest(text="Test"))

    def test_submitted(self):
        self.assertEqual(self.speak()["status"], "submitted")
        self.assertEqual(len(self.entries), 1)
        self.assertTrue(next(iter(self.entries.values()))[0].exists())
        self.assertEqual(self.put.call_count, 1)
        self.assertEqual(self.put.call_args.kwargs["timeout"].read, 42.5)
        self.assertGreater(gateway.last_submission, time.monotonic() + 10)

    def test_read_timeout_unknown_retains_audio_and_rate_limit(self):
        self.put.side_effect = httpx.ReadTimeout("timeout")
        result = self.speak()
        self.assertEqual(result["status"], "unknown")
        self.assertEqual(len(self.entries), 1)
        self.assertTrue(next(iter(self.entries.values()))[0].exists())
        self.assertLess(time.monotonic() - gateway.last_submission, 5)
        with self.assertRaises(HTTPException) as exc:
            self.speak()
        self.assertEqual(exc.exception.status_code, 429)
        self.assertEqual(self.put.call_count, 1)

    def test_write_timeout_unknown(self):
        self.put.side_effect = httpx.WriteTimeout("timeout")
        self.assertEqual(self.speak()["status"], "unknown")
        self.assertEqual(len(self.entries), 1)

    def test_device_http_error_unknown(self):
        self.put.return_value = httpx.Response(
            500, request=httpx.Request("PUT", "http://localhost"))
        self.assertEqual(self.speak()["status"], "unknown")
        self.assertEqual(len(self.entries), 1)

    def test_connect_timeout_failed(self):
        self.put.side_effect = httpx.ConnectTimeout("timeout")
        with self.assertRaises(HTTPException) as exc:
            self.speak()
        self.assertEqual(exc.exception.status_code, 502)
        self.assertEqual(exc.exception.detail["status"], "failed")
        self.assertFalse(self.entries)

    def test_synthesis_error_failed(self):
        self.post.side_effect = httpx.ReadTimeout("timeout")
        with self.assertRaises(HTTPException) as exc:
            self.speak()
        self.assertEqual(exc.exception.detail["stage"], "synthesis")
        self.assertEqual(exc.exception.detail["status"], "failed")
        self.put.assert_not_called()
        self.assertFalse(self.entries)


    def test_invalid_audio_duration(self):
        for value in ("nan", "0", "bad"):
            with self.subTest(value=value), patch.object(gateway.subprocess, "run") as run:
                def fake(args, *, value=value, **kwargs):
                    if args[0] == "ffprobe":
                        return __import__("subprocess").CompletedProcess(args, 0, stdout=value)
                    Path(args[-1]).write_bytes(b"normalized")
                run.side_effect = fake
                with self.assertRaises(HTTPException) as exc:
                    self.speak()
                self.assertEqual(exc.exception.status_code, 502)
                self.assertEqual(exc.exception.detail["stage"], "audio duration")
        self.put.assert_not_called()
        self.assertFalse(self.entries)

    def test_audio_too_long(self):
        with patch.object(gateway, "measure_audio_duration", return_value=241):
            with self.assertRaises(HTTPException) as exc:
                self.speak()
        self.assertEqual(exc.exception.status_code, 422)
        self.put.assert_not_called()
        self.assertFalse(self.entries)


    def test_express_single_native_command(self):
        import json
        request = gateway.ExpressRequest(
            text="Bravo !",
            animation=[{"at": 0, "leds": {"all": "#00FF00"}}],
        )
        with patch.object(gateway, "measure_audio_duration", side_effect=[12.5, 12.9]):
            self.assertEqual(gateway.express(request)["status"], "submitted")
        self.assertEqual(self.put.call_count, 1)
        sequence = json.loads(self.put.call_args.kwargs["data"]["sequence"])
        self.assertEqual(len(sequence), 1)
        self.assertEqual(set(sequence[0]), {"audio", "choreography"})
        self.assertTrue(sequence[0]["audio"][0].endswith(".mp3"))
        self.assertTrue(sequence[0]["choreography"].startswith("data:application/x-nabaztag-mtl-choreography;base64,"))

    def test_express_pads_short_audio(self):
        request = gateway.ExpressRequest(
            text="Bravo !",
            animation=[{"at": 0, "ears": {"left": 45, "right": 45}}],
        )
        with patch.object(gateway, "measure_audio_duration", side_effect=[2.0, 12.4]):
            self.assertEqual(gateway.express(request)["status"], "submitted")
        commands = [call.args[0] for call in gateway.subprocess.run.call_args_list]
        self.assertTrue(any("apad=pad_dur=10.300" in command for command in commands))
        self.assertGreater(gateway.last_submission, time.monotonic() + 10)
        self.assertEqual(self.put.call_count, 1)

    def test_express_invalid_timeline_does_not_synthesize(self):
        request = gateway.ExpressRequest(
            text="Test",
            animation=[{"at": 0, "ears": {"left": 45}},
                       {"at": 1, "ears": {"left": 90}}],
        )
        with self.assertRaises(HTTPException) as exc:
            gateway.express(request)
        self.assertEqual(exc.exception.status_code, 422)
        self.post.assert_not_called()
        self.put.assert_not_called()

    def test_express_unknown_does_not_retry(self):
        self.put.side_effect = httpx.ReadTimeout("timeout")
        request = gateway.ExpressRequest(
            text="Test",
            animation=[{"at": 0, "leds": {"all": "#00FF00"}}],
        )
        self.assertEqual(gateway.express(request)["status"], "unknown")
        self.assertEqual(len(self.entries), 1)
        self.assertEqual(self.put.call_count, 1)


if __name__ == "__main__":
    unittest.main()
