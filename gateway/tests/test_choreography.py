import base64
import unittest

from choreography import LED_IDS, PREFIX, encode_leds, encode_ears, ear_position, encode_animation


def decode(uri):
    if not uri.startswith(PREFIX):
        raise AssertionError("Unexpected data URI")
    return base64.b64decode(uri[len(PREFIX):], validate=True)


class TestLedChoreography(unittest.TestCase):
    def test_known_working_blue(self):
        colors = dict.fromkeys(LED_IDS, "#0000FF")
        self.assertEqual(encode_leds(colors, 5), PREFIX + "AAEKAAkAAP8yCQAAAA==")

    def test_individual_leds(self):
        colors = {"bottom": "#010203", "right": "#040506",
                  "center": "#070809", "left": "#0A0B0C", "nose": "#0D0E0F"}
        expected = bytes.fromhex(
            "00010a 0007000102030000 0007010a0b0c0000 "
            "0007020708090000 0007030405060000 0007040d0e0f0000 "
            "0a09000000"
        )
        self.assertEqual(decode(encode_leds(colors, 1)), expected)

    def test_long_delay(self):
        data = decode(encode_leds(dict.fromkeys(LED_IDS, "#ffffff"), 60))
        self.assertEqual(data, bytes.fromhex("00010a 0009ffffff ff00 ff00 5a09000000"))

    def test_bad_duration(self):
        for duration in (0, 61, True, 1.5, "5"):
            with self.subTest(duration=duration), self.assertRaises(ValueError):
                encode_leds(dict.fromkeys(LED_IDS, "#000000"), duration)

    def test_bad_color(self):
        for color in ("red", "#123", "#GG0000", "#123456\n", None):
            with self.subTest(color=color), self.assertRaises(ValueError):
                encode_leds(dict.fromkeys(LED_IDS, color), 5)

    def test_missing_or_extra_led(self):
        for colors in ({}, {**dict.fromkeys(LED_IDS, "#000000"), "ear": "#ffffff"}):
            with self.assertRaises(ValueError):
                encode_leds(colors, 5)


class TestEarChoreography(unittest.TestCase):
    def test_calibrated_positions(self):
        self.assertEqual([ear_position(a) for a in (0, 45, 90)], [0, 4, 8])

    def test_quantization(self):
        self.assertEqual(ear_position(5), 0)
        self.assertEqual(ear_position(6), 1)

    def test_known_physical_sequence(self):
        expected = bytes.fromhex("00010a 0008000400 0008010800 3200 0008000000 0008010000 1e00")
        self.assertEqual(decode(encode_ears(90, 45, 5)), expected)

    def test_long_delay(self):
        self.assertIn(bytes.fromhex("ff00ff005a00"), decode(encode_ears(0, 90, 60)))

    def test_invalid_angles(self):
        for value in (-1, 91, True, "45", float("nan"), float("inf")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                encode_ears(value, 0, 5)

    def test_invalid_duration(self):
        for value in (0, 61, True, 1.5):
            with self.subTest(value=value), self.assertRaises(ValueError):
                encode_ears(0, 0, value)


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
