"""Check both independent MTL encoders against the same input without hardware."""
import base64
from copy import deepcopy
import importlib.util
from pathlib import Path
import unittest

import choreography as gateway


# The isolated test runner copies both source trees before running this suite.
# Import just the native adapter module: no deployment or SSH is involved.
native_path = Path(__file__).resolve().parents[2] / "native" / "native_adapter.py"
spec = importlib.util.spec_from_file_location("enki_native_parity", native_path)
if spec is None or spec.loader is None:
    raise ImportError("Cannot load the standalone native adapter")
native = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)


class TestEncoderParity(unittest.TestCase):
    def assert_uri_parity(self, first, second):
        self.assertTrue(first.startswith(gateway.PREFIX))
        self.assertTrue(second.startswith(native.MTL_PREFIX))
        self.assertEqual(gateway.PREFIX, native.MTL_PREFIX)
        self.assertEqual(
            base64.b64decode(first[len(gateway.PREFIX):], validate=True),
            base64.b64decode(second[len(native.MTL_PREFIX):], validate=True),
        )

    def assert_encoding_parity(self, name, *args):
        first = getattr(gateway, name)(*deepcopy(args))
        second = getattr(native, name)(*deepcopy(args))
        if name == "encode_animation":
            first_uri, first_duration = first
            second_uri, second_duration = second
            self.assertEqual(first_duration, second_duration)
        else:
            first_uri, second_uri = first, second
        self.assert_uri_parity(first_uri, second_uri)

    def test_uniform_leds(self):
        for color in ("#00FF00", "#000000", "#aB12fF"):
            for duration in (1, 25, 26, 60):
                with self.subTest(color=color, duration=duration):
                    self.assert_encoding_parity(
                        "encode_leds", dict.fromkeys(gateway.LED_IDS, color), duration
                    )

    def test_individual_leds(self):
        colors = {
            "bottom": "#010203", "left": "#102030", "center": "#A0B0C0",
            "right": "#ABCDEF", "nose": "#FF0000",
        }
        for duration in (1, 26, 60):
            with self.subTest(duration=duration):
                self.assert_encoding_parity("encode_leds", colors, duration)

    def test_ears_and_quantization(self):
        for left, right in ((0, 90), (5.625, 5.624), (45, 67.5), (90, 0)):
            for duration in (1, 26, 60):
                with self.subTest(left=left, right=right, duration=duration):
                    self.assert_encoding_parity("encode_ears", left, right, duration)

    def test_mixed_animation(self):
        events = [
            {"at": 0, "leds": {"all": "#102030"}, "ears": {"left": 45, "right": 90}},
            {"at": 0.1, "leds": {"nose": "#123456"}, "ears": {"left": 45}},
            {"at": 2, "ears": {"left": 90, "right": 0}},
            {"at": 4, "leds": {"left": "#FF0000", "right": "#00FF00"}},
            {"at": 5, "ears": {"left": 0}},
        ]
        self.assert_encoding_parity("encode_animation", events, 8)

    def test_partial_reset_and_long_delay(self):
        for events, duration in (
            ([{"at": 0, "leds": {"nose": "#FF0000"}}], 60),
            ([{"at": 0, "ears": {"right": 45}}], 60),
            ([{"at": 0, "leds": {"all": "#FF0000"}},
              {"at": 25.6, "leds": {"all": "#00FF00"}}], 60),
        ):
            with self.subTest(events=events, duration=duration):
                self.assert_encoding_parity("encode_animation", events, duration)

    def test_maximum_event_count(self):
        events = [
            {"at": i / 10, "leds": {"all": "#000040" if i % 2 else "#004000"}}
            for i in range(120)
        ]
        self.assert_encoding_parity("encode_animation", events, 12)

    def test_invalid_direct_commands(self):
        colors = dict.fromkeys(gateway.LED_IDS, "#FFFFFF")
        for encoder in (gateway, native):
            for name, args in (
                ("encode_leds", (colors, 0)),
                ("encode_leds", (colors, True)),
                ("encode_leds", ({"nose": "#FFFFFF"}, 1)),
                ("encode_leds", (dict(colors, nose="red"), 1)),
                ("encode_ears", (-1, 0, 1)),
                ("encode_ears", (0, 91, 1)),
                ("encode_ears", (0, 0, 61)),
            ):
                with self.subTest(module=encoder.__name__, name=name, args=args):
                    with self.assertRaises(ValueError):
                        getattr(encoder, name)(*deepcopy(args))

    def test_invalid_animation_commands(self):
        cases = [
            ([{"at": 0.05, "leds": {"all": "#FFFFFF"}}], 2),
            ([{"at": 2, "leds": {"all": "#FFFFFF"}}], 2),
            ([{"at": 0, "leds": {"all": "#FFFFFF", "nose": "#000000"}}], 2),
            ([{"at": 0, "leds": {"all": "red"}}], 2),
            ([{"at": 0, "ears": {"left": 91}}], 3),
            ([{"at": 0, "raw": [8, 0]}], 2),
            ([{"at": 0, "ears": {"left": 45}},
              {"at": 1, "ears": {"left": 90}}], 5),
            ([{"at": 0, "ears": {"left": 45}}], 1),
            ([{"at": i / 10, "leds": {"all": "#FFFFFF"}} for i in range(121)], 20),
        ]
        for encoder in (gateway, native):
            for events, duration in cases:
                with self.subTest(module=encoder.__name__, events=events, duration=duration):
                    with self.assertRaises(ValueError):
                        encoder.encode_animation(deepcopy(events), duration)


if __name__ == "__main__":
    unittest.main()
