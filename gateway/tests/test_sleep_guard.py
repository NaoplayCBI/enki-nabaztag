"""Sleep protection tests: no network or physical execution."""
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
import httpx
from fastapi import HTTPException
import gateway


class SleepGuardTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        for name, value in {"spool": root, "DISABLED": root / "disabled",
                            "generation_lock": threading.Lock(),
                            "last_submission": float("-inf"), "files": {},
                            "audio_transfers": set(), "native_audio_mode": "off", "native_verified_audio_mode": "off", "native_verified_expression_mode": "off"}.items():
            p = patch.object(gateway, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.read = self.mock("verified_state")
        self.read.return_value = {"reachable": True, "state": "idle"}
        self.post = self.mock("httpx.post")
        self.put = self.mock("httpx.put")
        self.render = self.mock("render_music")

    def mock(self, name):
        p = patch("gateway." + name)
        result = p.start()
        self.addCleanup(p.stop)
        return result

    def test_refuse_all_audio_modes_while_asleep(self):
        self.read.return_value = {"reachable": True, "state": "asleep"}
        for request, kwargs in ((gateway.SpeechRequest(text="Test"), {}),
                                (None, {"music": (b"midi", 1)}),
                                (gateway.SpeechRequest(text="Test"), {"accompaniment": (b"midi", 1, "intro", 1)})):
            with self.assertRaises(HTTPException) as exc:
                gateway.submit_speech(request, **kwargs)
            self.assertEqual(exc.exception.status_code, 409)
            self.assertFalse(gateway.generation_lock.locked())
        self.post.assert_not_called()
        self.render.assert_not_called()
        self.put.assert_not_called()

    def test_refuse_silent_animation(self):
        for state in ("asleep", "playing", "interactive", "recording"):
            self.read.return_value = {"reachable": True, "state": state}
            with self.assertRaises(HTTPException) as exc:
                gateway.submit_animation("test", 2)
            self.assertEqual(exc.exception.status_code, 409)
        self.put.assert_not_called()

    def test_unknown_and_unreachable(self):
        for info in ({"reachable": True, "state": "unknown"}, {"reachable": False, "state": "idle"}):
            self.read.return_value = info
            with self.assertRaises(HTTPException) as exc:
                gateway.submit_animation("test", 2)
            self.assertEqual(exc.exception.status_code, 503)
        self.put.assert_not_called()

    def test_sleep_during_render_prevents_submission_and_cleans_up(self):
        self.read.side_effect = [{"reachable": True, "state": "idle"},
                                 {"reachable": True, "state": "asleep"}]
        def render(midi, nominal, path):
            path.write_bytes(b"audio")
            return 2.0
        self.render.side_effect = render
        with self.assertRaises(HTTPException) as exc:
            gateway.submit_speech(None, music=(b"midi", 1))
        self.assertEqual(exc.exception.status_code, 409)
        self.assertEqual(self.read.call_count, 2)
        self.assertFalse(gateway.files)
        self.assertFalse(list(gateway.spool.iterdir()))
        self.assertFalse(gateway.generation_lock.locked())
        self.put.assert_not_called()
