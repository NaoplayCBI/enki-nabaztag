"""Isolated HTTP tests: no production listener or Enki required."""
import http.client
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from http.server import ThreadingHTTPServer

import gateway


class AudioSecurityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.audio = root / "sample.mp3"
        self.audio.write_bytes(b"test audio payload")
        self.disabled = root / "disabled"
        self.entries = {"valid": (self.audio, time.monotonic() + 300)}
        for name, value in {
            "ENKI_HOST": "127.0.0.1",
            "DISABLED": self.disabled,
            "files": self.entries,
            "audio_transfers": set(),
        }.items():
            p = patch.object(gateway, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.server = ThreadingHTTPServer(
            ("127.0.0.1", 0), gateway.AudioHandler
        )
        self.thread = threading.Thread(target=self.server.serve_forever)
        self.thread.start()
        self.addCleanup(self.stop_server)

    def stop_server(self):
        self.server.shutdown()
        self.thread.join()
        self.server.server_close()

    def request(self, path):
        conn = http.client.HTTPConnection(
            "127.0.0.1", self.server.server_port, timeout=5
        )
        try:
            conn.request("GET", path)
            response = conn.getresponse()
            return response.status, response.read()
        finally:
            conn.close()

    def test_valid_token(self):
        self.assertEqual(self.request("/audio/valid.mp3"),
                         (200, b"test audio payload"))

    def test_transfer_tracking(self):
        self.assertEqual(self.request("/audio/valid.mp3")[0], 200)
        # HTTP client may finish reading immediately before handler records send.
        deadline = time.monotonic() + 1
        while "valid" not in gateway.audio_transfers and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertIn("valid", gateway.audio_transfers)
        self.entries["valid"] = (self.audio, time.monotonic() - 1)
        gateway.purge()
        self.assertNotIn("valid", gateway.audio_transfers)

    def test_rejected_request_not_tracked(self):
        self.disabled.touch()
        self.assertEqual(self.request("/audio/valid.mp3")[0], 403)
        self.assertFalse(gateway.audio_transfers)

    def test_unknown_token(self):
        self.assertEqual(self.request("/audio/unknown.mp3")[0], 404)

    def test_expired_token(self):
        self.entries["valid"] = (self.audio, time.monotonic() - 1)
        self.assertTrue(self.audio.exists())
        self.assertEqual(self.request("/audio/valid.mp3")[0], 404)

    def test_wrong_source(self):
        with patch.object(gateway, "ENKI_HOST", "192.0.2.1"):
            self.assertEqual(self.request("/audio/valid.mp3")[0], 403)

    def test_disabled(self):
        self.disabled.touch()
        self.assertEqual(self.request("/audio/valid.mp3")[0], 403)

    def test_wrong_path(self):
        self.assertEqual(self.request("/valid.mp3")[0], 404)
        self.assertEqual(self.request("/audio/valid")[0], 404)

    def test_purge(self):
        self.entries["valid"] = (self.audio, time.monotonic() - 1)
        gateway.purge()
        self.assertFalse(self.audio.exists())
        self.assertNotIn("valid", self.entries)
        self.assertEqual(self.request("/audio/valid.mp3")[0], 404)


if __name__ == "__main__":
    unittest.main()
