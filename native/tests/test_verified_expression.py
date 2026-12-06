"""Verified expression tests without physical I/O."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import native_adapter as adapter

TOKEN = "A" * 43
PAYLOAD = b"example mp3 data"
DIGEST = hashlib.sha256(PAYLOAD).hexdigest()
URL = "http://192.168.10.10:8765/audio/" + TOKEN + ".mp3"


class ExpressionTests(unittest.TestCase):
    def request(self, **changes):
        request = {"operation": "verified_expression", "token": TOKEN,
                   "duration": 15.3, "size": len(PAYLOAD), "sha256": DIGEST,
                   "animation": [{"at": 0, "ears": {"left": 45},
                                  "leds": {"nose": "#FF0000"}}],
                   "animation_duration": 5}
        request.update(changes)
        return request

    def dispatch(self, request):
        return adapter.handle_request(json.dumps(request).encode())

    def test_valid_dispatch(self):
        request = self.request()
        uri, total = adapter.encode_animation(request["animation"], 5)
        self.assertEqual(total, 15)
        with patch.object(adapter, "audio_url", return_value=URL), \
             patch.object(adapter, "execute_verified_audio", return_value={"status": "completed"}) as play:
            self.assertEqual(self.dispatch(request)["status"], "completed")
            play.assert_called_once_with(URL, 15.3, len(PAYLOAD), DIGEST, choreography=uri)

    def test_invalid_before_origin_or_download(self):
        for changes in ({"duration": 14.9}, {"duration": True}, {"duration": float("nan")},
                        {"animation_duration": 61}, {"animation": []},
                        {"animation": [{"at": 0, "raw": [8, 0]}]},
                        {"animation": [{"at": 0, "ears": {"left": 120}}]},
                        {"choreography": "file:///etc/passwd"}, {"path": "/etc/passwd"},
                        {"sha256": "bad"}, {"size": 0}):
            with self.subTest(changes=changes), \
                 patch.object(adapter, "audio_url") as origin, \
                 patch.object(adapter, "execute_verified_audio") as execute:
                self.assertEqual(self.dispatch(self.request(**changes))["status"], "rejected")
                origin.assert_not_called()
                execute.assert_not_called()

    def run_expression(self, status="completed", state="idle", bad_download=False):
        with tempfile.TemporaryDirectory() as directory:
            spool = Path(directory)
            uri, total = adapter.encode_animation(self.request()["animation"], 5)

            def fetch(url, path, size, digest):
                if bad_download:
                    raise ValueError("Invalid digest")
                path.write_bytes(PAYLOAD)

            def play(sequence, duration, held_lock=None):
                self.assertEqual(len(sequence), 1)
                item = sequence[0]
                self.assertEqual(set(item), {"audio", "choreography"})
                self.assertEqual(item["choreography"], uri)
                path = Path(item["audio"][0])
                self.assertEqual(path.parent, spool)
                self.assertEqual(path.read_bytes(), PAYLOAD)
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
                self.assertAlmostEqual(duration, 25.3)
                self.assertIsNotNone(held_lock)
                return {"status": status, "request_id": "test"}

            with patch.object(adapter, "AUDIO_SPOOL", spool), \
                 patch.object(adapter.fcntl, "flock"), \
                 patch.object(adapter, "read_state", return_value=state), \
                 patch.object(adapter, "download_audio", side_effect=fetch) as download, \
                 patch.object(adapter, "execute_sequence", side_effect=play) as execute:
                result = adapter.execute_verified_audio(URL, 15.3, len(PAYLOAD), DIGEST, choreography=uri)
                if state != "idle":
                    download.assert_not_called()
                if state != "idle" or bad_download:
                    execute.assert_not_called()
                else:
                    execute.assert_called_once()
                self.assertEqual(len(list(spool.iterdir())), int(status == "unknown" and state == "idle" and not bad_download))
            return result

    def test_combined_completion_and_cleanup(self):
        self.assertTrue(self.run_expression()["audio_verified"])

    def test_unknown_retains_file(self):
        self.assertEqual(self.run_expression(status="unknown")["status"], "unknown")

    def test_asleep_rejected(self):
        self.assertEqual(self.run_expression(state="asleep")["error"], "not_idle")

    def test_bad_download_never_plays(self):
        self.assertEqual(self.run_expression(bad_download=True)["status"], "rejected")

    def test_led_only_expression(self):
        request = self.request(animation=[{"at": 0, "leds": {"all": "#FFFFFF"}}], animation_duration=5, duration=5)
        uri, total = adapter.encode_animation(request["animation"], 5)
        self.assertEqual(total, 5)
        with patch.object(adapter, "audio_url", return_value=URL), \
             patch.object(adapter, "execute_verified_audio", return_value={"status": "completed"}) as execute:
            self.assertEqual(self.dispatch(request)["status"], "completed")
            execute.assert_called_once_with(URL, 5, len(PAYLOAD), DIGEST, choreography=uri)
