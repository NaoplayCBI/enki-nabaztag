"""Verified audio tests; no physical I/O."""
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

import native_adapter as adapter

TOKEN = "A" * 43
PAYLOAD = b"example mp3 data"
DIGEST = hashlib.sha256(PAYLOAD).hexdigest()
URL = "http://192.168.10.10:8765/audio/" + TOKEN + ".mp3"


class VerifiedAudioTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.spool = self.root / "audio"
        self.spool.mkdir(mode=0o700)
        p = patch.object(adapter, "AUDIO_SPOOL", self.spool)
        p.start()
        self.addCleanup(p.stop)

    def download(self, payload=PAYLOAD, status=200, length=None, digest=DIGEST):
        conn = MagicMock()
        response = conn.getresponse.return_value
        response.status = status
        headers = {"Content-Length": str(len(PAYLOAD) if length is None else length)}
        response.getheader.side_effect = headers.get
        response.read.side_effect = [payload, b""]
        target = self.root / "test.mp3"
        with patch.object(adapter.http.client, "HTTPConnection", return_value=conn) as connect:
            adapter.download_audio(URL, target, len(PAYLOAD), digest)
            connect.assert_called_once_with("192.168.10.10", 8765, timeout=5)
            conn.close.assert_called_once()
        return target.read_bytes()

    def test_complete_download(self):
        self.assertEqual(self.download(), PAYLOAD)

    def test_redirect_refused(self):
        with self.assertRaises(ValueError):
            self.download(status=302)

    def test_wrong_length_refused(self):
        with self.assertRaises(ValueError):
            self.download(length=1)

    def test_short_body_refused(self):
        with self.assertRaises(ValueError):
            self.download(payload=b"x")

    def test_wrong_hash_refused(self):
        with self.assertRaises(ValueError):
            self.download(digest="0" * 64)

    def run_audio(self, status="completed", download_error=None):
        def fetch(url, path, size, digest):
            if download_error:
                raise download_error
            path.write_bytes(PAYLOAD)

        def play(sequence, duration, held_lock=None):
            path = Path(sequence[0]["audio"][0])
            self.assertEqual(path.parent, self.spool)
            self.assertEqual(path.read_bytes(), PAYLOAD)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(duration, 15)
            self.assertIsNotNone(held_lock)
            return {"status": status, "request_id": "test"}

        with patch.object(adapter.fcntl, "flock"), \
             patch.object(adapter, "read_state", return_value="idle"), \
             patch.object(adapter, "download_audio", side_effect=fetch), \
             patch.object(adapter, "execute_sequence", side_effect=play) as execute:
            result = adapter.execute_verified_audio(URL, 5, len(PAYLOAD), DIGEST)
            if download_error:
                execute.assert_not_called()
            else:
                execute.assert_called_once()
        return result

    def test_local_playback_and_cleanup(self):
        self.assertEqual(self.run_audio()["audio_verified"], True)
        self.assertFalse(list(self.spool.iterdir()))

    def test_failed_download_never_plays(self):
        self.assertEqual(self.run_audio(download_error=ValueError())["status"], "rejected")
        self.assertFalse(list(self.spool.iterdir()))

    def test_unknown_retains_file(self):
        self.assertEqual(self.run_audio(status="unknown")["status"], "unknown")
        self.assertEqual(len(list(self.spool.iterdir())), 1)
        with patch.object(adapter.fcntl, "flock"), patch.object(adapter, "read_state", return_value="idle"), \
             patch.object(adapter, "download_audio") as fetch:
            self.assertEqual(adapter.execute_verified_audio(URL, 5, len(PAYLOAD), DIGEST)["error"], "audio_spool_busy")
            fetch.assert_not_called()

    def test_purge_stale_file(self):
        path = self.spool / "enki-test.mp3"
        path.write_bytes(PAYLOAD)
        os.utime(str(path), (1, 1))
        adapter.prepare_spool()
        self.assertFalse(path.exists())

    def test_bad_spool_permissions(self):
        self.spool.chmod(0o755)
        with self.assertRaises(ValueError):
            adapter.prepare_spool()

    def test_reject_invalid_request(self):
        base = {"operation": "verified_audio", "token": TOKEN, "duration": 5,
                "size": len(PAYLOAD), "sha256": DIGEST}
        for change in ({"size": 0}, {"size": adapter.MAX_AUDIO_BYTES + 1}, {"size": True},
                       {"sha256": "bad"}, {"duration": 241}, {"path": "/etc/passwd"}):
            with patch.object(adapter, "execute_verified_audio") as execute:
                self.assertEqual(adapter.handle_request(json.dumps(dict(base, **change)).encode())["status"], "rejected")
                execute.assert_not_called()
