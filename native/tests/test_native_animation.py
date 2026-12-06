import base64
import unittest

from native_adapter import MTL_PREFIX as PREFIX, encode_animation


def decode(uri):
    if not uri.startswith(PREFIX):
        raise AssertionError("Unexpected data URI")
    return base64.b64decode(uri[len(PREFIX):], validate=True)


class TestAnimationTimeline(unittest.TestCase):
    def test_combined_timeline(self):
        uri, duration = encode_animation([
            {"at": 0, "leds": {"all": "#00FF00"}, "ears": {"left": 45, "right": 45}},
            {"at": 2, "leds": {"all": "#0000FF"}, "ears": {"left": 90, "right": 90}},
            {"at": 4, "leds": {"all": "#FF0000"}, "ears": {"left": 0, "right": 0}},
            {"at": 5, "leds": {"all": "#000000"}},
        ], 8)
        self.assertEqual(duration, 18)
        self.assertEqual(decode(uri), bytes.fromhex(
            "00010a 000900ff00 0008010400 0008000400 "
            "14090000ff 0008010800 0008000800 "
            "1409ff0000 0008010000 0008000000 "
            "0a09000000 1e09000000 6400"
        ))

    def test_partial_led_reset(self):
        uri, duration = encode_animation([{"at": 0, "leds": {"nose": "#FF0000"}}], 1)
        self.assertEqual(duration, 1)
        self.assertEqual(decode(uri), bytes.fromhex("00010a 000704ff00000000 0a07040000000000"))

    def test_single_ear_reset(self):
        uri, duration = encode_animation([{"at": 0, "ears": {"left": 45}}], 5)
        self.assertEqual(duration, 15)
        self.assertEqual(decode(uri), bytes.fromhex("00010a 0008010400 3208010000 6400"))

    def test_long_delay(self):
        uri, duration = encode_animation([{"at": 0, "leds": {"all": "#FFFFFF"}}], 60)
        self.assertEqual(duration, 60)
        self.assertEqual(decode(uri), bytes.fromhex("00010a 0009ffffff ff00 ff00 5a09000000"))

    def test_reject_invalid_times(self):
        for at in (-1, 0.05, 2, True, float("nan")):
            with self.subTest(at=at), self.assertRaises(ValueError):
                encode_animation([{"at": at, "leds": {"all": "#FFFFFF"}}], 2)

    def test_reject_out_of_order_or_duplicate(self):
        for times in ((1, 0), (0, 0)):
            with self.subTest(times=times), self.assertRaises(ValueError):
                encode_animation([{"at": t, "leds": {"all": "#FFFFFF"}} for t in times], 3)

    def test_reject_invalid_selection(self):
        for event in (
            {"at": 0, "leds": {"all": "#FFFFFF", "nose": "#000000"}},
            {"at": 0, "leds": {"ear": "#FFFFFF"}},
            {"at": 0, "ears": {"nose": 45}},
            {"at": 0, "ears": {"left": 91}},
            {"at": 0, "leds": {"all": "red"}},
            {"at": 0, "raw": [8, 0]},
            {"at": 0},
        ):
            with self.subTest(event=event), self.assertRaises(ValueError):
                encode_animation([event], 5)

    def test_reject_rapid_ear_movements(self):
        with self.assertRaises(ValueError):
            encode_animation([{"at": 0, "ears": {"left": 45}},
                              {"at": 1, "ears": {"left": 90}}], 5)

    def test_reject_rapid_automatic_return(self):
        with self.assertRaises(ValueError):
            encode_animation([{"at": 0, "ears": {"left": 45}}], 1)

    def test_bound_event_count(self):
        with self.assertRaises(ValueError):
            encode_animation([{"at": i / 10, "leds": {"all": "#FFFFFF"}} for i in range(121)], 20)


    def test_anatomical_right_ear(self):
        uri, _ = encode_animation([{"at": 0, "ears": {"right": 45}}], 5)
        self.assertEqual(decode(uri), bytes.fromhex("00010a 0008000400 3208000000 6400"))

    def test_anatomical_side_leds(self):
        for side, index in (("left", 1), ("right", 3)):
            with self.subTest(side=side):
                uri, _ = encode_animation([{"at": 0, "leds": {side: "#FF0000"}}], 1)
                self.assertEqual(decode(uri), bytes([0,1,10,0,7,index,255,0,0,0,0,10,7,index,0,0,0,0,0]))


class NativeAnimationDispatchTests(unittest.TestCase):
    def test_dispatch_includes_settling(self):
        import json
        from unittest.mock import patch
        import native_adapter as adapter
        events = [{"at": 0, "leds": {"nose": "#FF0000"}, "ears": {"left": 45}}]
        request = {"operation": "animate", "animation": events, "duration": 5}
        with patch.object(adapter, "execute_leds", return_value={"status": "completed"}) as execute:
            self.assertEqual(adapter.handle_request(json.dumps(request).encode())["status"], "completed")
            uri, duration = encode_animation(events, 5)
            self.assertEqual(duration, 15)
            execute.assert_called_once_with(uri, duration)

    def test_reject_unsafe_request_before_execution(self):
        import json
        from unittest.mock import patch
        import native_adapter as adapter
        base = {"operation": "animate", "animation": [{"at": 0, "ears": {"left": 45}}], "duration": 5}
        for request in (dict(base, duration=1), dict(base, sequence=[]),
                        dict(base, animation=[{"at": 0, "leds": {"all": "red"}}]),
                        dict(base, animation=[{"at": 0, "ears": {"left": 120}}]),
                        dict(base, animation=None), dict(base, duration=True)):
            with self.subTest(request=request), patch.object(adapter, "execute_leds") as execute:
                self.assertEqual(adapter.handle_request(json.dumps(request).encode())["status"], "rejected")
                execute.assert_not_called()

    def test_large_valid_request_within_bound(self):
        import json
        from unittest.mock import patch
        import native_adapter as adapter
        events = [{"at": i / 10, "leds": dict.fromkeys(adapter.LED_IDS, "#000040")} for i in range(120)]
        raw = json.dumps({"operation": "animate", "animation": events, "duration": 12}).encode()
        self.assertGreater(len(raw), 1024)
        self.assertLessEqual(len(raw), adapter.MAX_REQUEST)
        with patch.object(adapter, "execute_leds", return_value={"status": "completed"}) as execute:
            self.assertEqual(adapter.handle_request(raw)["status"], "completed")
            execute.assert_called_once()
