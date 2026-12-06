"""Native adapter tests. No physical device or SSH required."""
import socket
import json
import unittest
from unittest.mock import patch, MagicMock

import native_adapter as adapter


class RequestTests(unittest.TestCase):
    def test_allowed_state(self):
        with patch.object(adapter, "read_state", return_value="idle"):
            self.assertEqual(adapter.handle_request(b'{"operation":"state"}'),
                             {"status": "ok", "state": "idle"})

    def test_invalid_requests(self):
        for raw in (b"", b"{", b"\xff", b"x" * (adapter.MAX_REQUEST + 1)):
            with self.subTest(raw=raw):
                with patch.object(adapter, "read_state") as read:
                    self.assertEqual(adapter.handle_request(raw)["status"], "rejected")
                    read.assert_not_called()

    def test_forbidden_operations(self):
        for raw in (b'{"operation":"wakeup"}', b'{"operation":"command"}',
                    b'{"operation":"state","extra":true}', b'[]', b'null'):
            with self.subTest(raw=raw):
                with patch.object(adapter, "read_state") as read:
                    self.assertEqual(adapter.handle_request(raw)["status"], "rejected")
                    read.assert_not_called()

    def test_unavailable(self):
        for error in (OSError(), ValueError(), TimeoutError()):
            with self.subTest(error=type(error)):
                with patch.object(adapter, "read_state", side_effect=error):
                    self.assertEqual(adapter.handle_request(b'{"operation":"state"}'),
                                     {"status": "unavailable", "state": "unknown"})


class NativeTransportTests(unittest.TestCase):
    def read_chunks(self, chunks):
        connection = MagicMock()
        connection.__enter__.return_value = connection
        connection.recv.side_effect = chunks
        with patch.object(adapter.socket, "create_connection", return_value=connection) as connect:
            try:
                return adapter.read_state()
            finally:
                connect.assert_called_once_with(("127.0.0.1", 10543), timeout=adapter.TIMEOUT)
                connection.send.assert_not_called()
                connection.sendall.assert_not_called()

    def test_fragmented_state(self):
        self.assertEqual(self.read_chunks([b'{"type":', b'"state","state":"idle"}\r', b'\n']), "idle")

    def test_all_known_states(self):
        for state in adapter.STATES:
            with self.subTest(state=state):
                self.assertEqual(self.read_chunks([
                    ('{"type":"state","state":"%s"}\r\n' % state).encode()
                ]), state)

    def test_invalid_native_packets(self):
        for packet in (b'{}\n', b'[]\n', b'{"type":"response"}\n',
                       b'{"type":"state","state":"other"}\n',
                       b'{"type":"state","state":[]}\n', b'\xff\n', b'{\n'):
            with self.subTest(packet=packet), self.assertRaises(ValueError):
                self.read_chunks([packet])

    def test_disconnect(self):
        with self.assertRaises(ValueError):
            self.read_chunks([b'{"type":', b''])

    def test_oversized_packet(self):
        with self.assertRaises(ValueError):
            self.read_chunks([b'x' * 1024] * (adapter.MAX_LINE // 1024))

    def test_socket_timeout(self):
        with self.assertRaises(OSError):
            self.read_chunks([socket.timeout()])

    def test_deadline(self):
        with patch.object(adapter.time, "monotonic", side_effect=[0, adapter.TIMEOUT + 1]):
            with self.assertRaises(TimeoutError):
                self.read_chunks([])



class BlueTestTests(unittest.TestCase):
    def run_command(self, initial="idle", status="ok", disconnect=False, write_error=False):
        connection = MagicMock()
        connection.__enter__.return_value = connection
        sent = []
        chunks = [json.dumps({"type": "state", "state": initial}).encode() + b"\r\n"]

        def send(raw):
            sent.append(json.loads(raw))
            if write_error:
                raise OSError("partial write")
            if disconnect:
                chunks.append(b"")
            else:
                packets = [
                    {"type": "state", "state": "playing"},
                    {"type": "response", "request_id": "unrelated", "status": "ok"},
                    {"type": "response", "request_id": sent[0]["request_id"], "status": status},
                ]
                chunks.append(b"".join(json.dumps(p).encode() + b"\r\n" for p in packets))

        connection.recv.side_effect = lambda size: chunks.pop(0)
        connection.sendall.side_effect = send
        with patch.object(adapter.socket, "create_connection", return_value=connection), \
             patch.object(adapter.fcntl, "flock"):
            result = adapter.handle_request(b'{"operation":"blue_test"}')
        return result, sent

    def test_completed_and_correlated(self):
        result, sent = self.run_command()
        self.assertEqual(result["status"], "completed")
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0]["request_id"], result["request_id"])
        self.assertEqual(sent[0]["type"], "command")
        self.assertTrue(sent[0]["cancelable"])
        self.assertEqual(sent[0]["sequence"], [{"choreography": adapter.BLUE_TEST}])
        self.assertTrue(sent[0]["expiration"].endswith("+00:00"))

    def test_native_terminal_statuses(self):
        for native, expected in (("canceled", "canceled"), ("expired", "expired"),
                                 ("failure", "failed"), ("error", "failed"),
                                 ("unexpected", "unknown")):
            with self.subTest(native=native):
                result, sent = self.run_command(status=native)
                self.assertEqual(result["status"], expected)
                self.assertEqual(len(sent), 1)

    def test_non_idle_never_submits(self):
        for state in ("asleep", "playing", "interactive", "recording"):
            with self.subTest(state=state):
                result, sent = self.run_command(initial=state)
                self.assertEqual(result["status"], "rejected")
                self.assertEqual(sent, [])

    def test_disconnect_unknown_without_retry(self):
        result, sent = self.run_command(disconnect=True)
        self.assertEqual(result["status"], "unknown")
        self.assertEqual(len(sent), 1)

    def test_partial_write_unknown_without_retry(self):
        result, sent = self.run_command(write_error=True)
        self.assertEqual(result["status"], "unknown")
        self.assertEqual(len(sent), 1)

    def test_busy_rejects_before_connection(self):
        with patch.object(adapter.fcntl, "flock", side_effect=BlockingIOError), \
             patch.object(adapter.socket, "create_connection") as connect:
            result = adapter.handle_request(b'{"operation":"blue_test"}')
            self.assertEqual(result["status"], "rejected")
            connect.assert_not_called()

    def test_no_caller_supplied_choreography(self):
        with patch.object(adapter, "blue_test") as blue:
            result = adapter.handle_request(b'{"operation":"blue_test","sequence":[]}')
            self.assertEqual(result["status"], "rejected")
            blue.assert_not_called()



class LedCommandTests(unittest.TestCase):
    def setUp(self):
        self.colors = dict.fromkeys(adapter.LED_IDS, "#0000FF")

    def test_known_blue_sequence(self):
        self.assertEqual(adapter.encode_leds(self.colors, 5), adapter.BLUE_TEST)

    def test_individual_colors_and_order(self):
        import base64
        colors = {"bottom": "#010203", "left": "#040506", "center": "#070809",
                  "right": "#0A0B0C", "nose": "#0D0E0F"}
        data = base64.b64decode(adapter.encode_leds(colors, 1).split(",", 1)[1])
        expected = bytearray((0, 1, 10))
        for index in range(5):
            expected.extend((0, 7, index, 1 + index * 3, 2 + index * 3, 3 + index * 3, 0, 0))
        expected.extend((10, 9, 0, 0, 0))
        self.assertEqual(data, bytes(expected))

    def test_maximum_duration(self):
        import base64
        data = base64.b64decode(adapter.encode_leds(self.colors, 60).split(",", 1)[1])
        self.assertEqual(data[-9:], bytes((255, 0, 255, 0, 90, 9, 0, 0, 0)))

    def test_invalid_inputs_never_execute(self):
        invalid = [
            (self.colors, 0), (self.colors, 61), (self.colors, True),
            (self.colors, 1.5), (self.colors, "5"), ({}, 5),
            (dict(self.colors, extra="#000000"), 5),
            (dict(self.colors, nose="#GG0000"), 5),
            (dict(self.colors, nose=[0, 0, 0]), 5),
            (list(self.colors), 5), (None, 5),
        ]
        for colors, duration in invalid:
            with self.subTest(colors=colors, duration=duration), patch.object(adapter, "execute_leds") as execute:
                request = {"operation": "leds", "colors": colors, "duration": duration}
                self.assertEqual(adapter.handle_request(json.dumps(request).encode())["status"], "rejected")
                execute.assert_not_called()

    def test_valid_request_dispatches_generated_uri(self):
        request = {"operation": "leds", "colors": self.colors, "duration": 5}
        with patch.object(adapter, "execute_leds", return_value={"status": "completed"}) as execute:
            self.assertEqual(adapter.handle_request(json.dumps(request).encode()), {"status": "completed"})
            execute.assert_called_once_with(adapter.BLUE_TEST, 5)

    def test_raw_choreography_forbidden(self):
        request = {"operation": "leds", "colors": self.colors, "duration": 5,
                   "sequence": [{"choreography": adapter.BLUE_TEST}]}
        with patch.object(adapter, "execute_leds") as execute:
            self.assertEqual(adapter.handle_request(json.dumps(request).encode())["status"], "rejected")
            execute.assert_not_called()

    def test_shared_execution_path(self):
        connection = MagicMock()
        connection.__enter__.return_value = connection
        chunks = [b'{"type":"state","state":"idle"}\r\n']
        def send(raw):
            packet = json.loads(raw)
            self.assertEqual(packet["sequence"], [{"choreography": adapter.encode_leds(self.colors, 60)}])
            chunks.append(json.dumps({"type": "response", "request_id": packet["request_id"],
                                      "status": "ok"}).encode() + b"\r\n")
        connection.recv.side_effect = lambda size: chunks.pop(0)
        connection.sendall.side_effect = send
        with patch.object(adapter.socket, "create_connection", return_value=connection), \
             patch.object(adapter.fcntl, "flock"):
            request = {"operation": "leds", "colors": self.colors, "duration": 60}
            self.assertEqual(adapter.handle_request(json.dumps(request).encode())["status"], "completed")
        connection.sendall.assert_called_once()



class EarCommandTests(unittest.TestCase):
    def test_anatomical_positions_and_return(self):
        import base64
        data = base64.b64decode(adapter.encode_ears(90, 45, 5).split(",", 1)[1])
        self.assertEqual(data, bytes((0, 1, 10, 0, 8, 0, 4, 0,
                                     0, 8, 1, 8, 0, 50, 0,
                                     0, 8, 0, 0, 0, 0, 8, 1, 0, 0, 30, 0)))

    def test_quantization(self):
        for angle, position in ((0, 0), (5, 0), (6, 1), (45, 4), (90, 8)):
            self.assertEqual(adapter.ear_position(angle), position)

    def test_long_duration(self):
        import base64
        data = base64.b64decode(adapter.encode_ears(0, 45, 60).split(",", 1)[1])
        self.assertEqual(data[13:19], bytes((255, 0, 255, 0, 90, 0)))

    def test_invalid_angles_and_duration(self):
        for left, right, duration in ((-1, 0, 5), (0, 91, 5), (True, 0, 5),
                                      (float("nan"), 0, 5), (0, float("inf"), 5),
                                      ("45", 0, 5), (0, None, 5), (0, 0, 0),
                                      (0, 0, 61), (0, 0, 1.5), (0, 0, True)):
            with self.subTest(left=left, right=right, duration=duration), patch.object(adapter, "execute_leds") as execute:
                request = {"operation": "ears", "left": left, "right": right, "duration": duration}
                self.assertEqual(adapter.handle_request(json.dumps(request).encode())["status"], "rejected")
                execute.assert_not_called()

    def test_dispatch_with_settling(self):
        request = {"operation": "ears", "left": 90, "right": 45, "duration": 5}
        with patch.object(adapter, "execute_leds", return_value={"status": "completed"}) as execute:
            self.assertEqual(adapter.handle_request(json.dumps(request).encode())["status"], "completed")
            execute.assert_called_once_with(adapter.encode_ears(90, 45, 5), 8)

    def test_forbidden_extra_fields(self):
        for extra in ({"sequence": []}, {"audio": "http://example.invalid"}, {"opcode": 8}):
            request = dict({"operation": "ears", "left": 0, "right": 45, "duration": 5}, **extra)
            with patch.object(adapter, "execute_leds") as execute:
                self.assertEqual(adapter.handle_request(json.dumps(request).encode())["status"], "rejected")
                execute.assert_not_called()

if __name__ == "__main__":
    unittest.main()
