"""Native audio request validation; no network or hardware."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

import native_adapter as adapter

TOKEN = "A" * 43


class AudioTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.config = Path(temp.name) / "audio-origin"
        self.config.write_text("http://192.168.10.10:8765\n")
        p = patch.object(adapter, "AUDIO_CONFIG", self.config)
        p.start()
        self.addCleanup(p.stop)

    def test_origin_and_token(self):
        self.assertEqual(adapter.audio_url(TOKEN),
                         "http://192.168.10.10:8765/audio/" + TOKEN + ".mp3")

    def test_invalid_origin(self):
        for origin in ("http://8.8.8.8:8765", "http://127.0.0.1:8765",
                       "http://169.254.1.1:8765", "http://0.0.0.0:8765",
                       "http://192.168.10.10:0", "http://192.168.10.10:65536",
                       "https://192.168.10.10:8765", "http://192.168.10.10:8765/path",
                       "http://example.invalid:8765"):
            with self.subTest(origin=origin):
                self.config.write_text(origin)
                with self.assertRaises(ValueError):
                    adapter.audio_url(TOKEN)

    def test_missing_origin(self):
        self.config.unlink()
        with patch.object(adapter, "execute_sequence") as execute:
            result = adapter.handle_request(json.dumps(
                {"operation": "audio", "token": TOKEN, "duration": 5}).encode())
            self.assertEqual(result, {"status": "rejected", "error": "audio_origin_unavailable"})
            execute.assert_not_called()

    def test_invalid_tokens_and_duration(self):
        for token, duration in (("../" + TOKEN, 5), ("http://example.invalid", 5),
                                (TOKEN + "?", 5), ("A" * 42, 5), (None, 5),
                                (TOKEN, 0), (TOKEN, 241), (TOKEN, True),
                                (TOKEN, float("nan")), (TOKEN, float("inf"))):
            with self.subTest(token=token, duration=duration), patch.object(adapter, "execute_sequence") as execute:
                result = adapter.handle_request(json.dumps(
                    {"operation": "audio", "token": token, "duration": duration}).encode())
                self.assertEqual(result["status"], "rejected")
                execute.assert_not_called()

    def test_extra_fields_refused(self):
        with patch.object(adapter, "execute_sequence") as execute:
            request = {"operation": "audio", "token": TOKEN, "duration": 5,
                       "url": "http://example.invalid"}
            self.assertEqual(adapter.handle_request(json.dumps(request).encode())["status"], "rejected")
            execute.assert_not_called()

    def test_long_audio_dispatch(self):
        with patch.object(adapter, "execute_sequence", return_value={"status": "completed"}) as execute:
            request = {"operation": "audio", "token": TOKEN, "duration": 240}
            self.assertEqual(adapter.handle_request(json.dumps(request).encode())["status"], "completed")
            execute.assert_called_once_with([{"audio": [adapter.audio_url(TOKEN)]}], 250)

    def test_native_packet(self):
        connection = MagicMock()
        connection.__enter__.return_value = connection
        chunks = [b'{"type":"state","state":"idle"}\r\n']
        def send(raw):
            packet = json.loads(raw)
            self.assertEqual(packet["sequence"], [{"audio": [adapter.audio_url(TOKEN)]}])
            chunks.append(json.dumps({"type": "response", "request_id": packet["request_id"],
                                     "status": "ok"}).encode() + b"\r\n")
        connection.recv.side_effect = lambda size: chunks.pop(0)
        connection.sendall.side_effect = send
        with patch.object(adapter.socket, "create_connection", return_value=connection), \
             patch.object(adapter.fcntl, "flock"):
            request = {"operation": "audio", "token": TOKEN, "duration": 5}
            self.assertEqual(adapter.handle_request(json.dumps(request).encode())["status"], "completed")
            connection.sendall.assert_called_once()
