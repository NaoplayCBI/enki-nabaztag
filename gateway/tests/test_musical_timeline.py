import unittest
from music_models import MusicRequest, MusicalEvent, beat_events
from choreography import encode_animation
from pydantic import ValidationError


class MusicalTimelineTests(unittest.TestCase):
    def test_instrument_enum(self):
        schema = MusicRequest.model_json_schema()
        self.assertEqual(len(schema["$defs"]["MusicTrack"]["properties"]["instrument"]["enum"]), 128)

    def test_beat_conversion(self):
        events = [MusicalEvent(beat=b, leds={"all": "#123456"}) for b in (0, 1, 4)]
        self.assertEqual([e["at"] for e in beat_events(events, 120)], [0, 0.5, 2])

    def test_offset(self):
        event = MusicalEvent(beat=1, leds={"all": "#123456"})
        self.assertEqual(beat_events([event], 120, 3.2)[0]["at"], 3.7)

    def test_collision(self):
        events = [MusicalEvent(beat=b, leds={"all": "#123456"}) for b in (0, 0.1)]
        with self.assertRaises(ValueError):
            beat_events(events, 240)

    def test_mechanical_limits_preserved(self):
        events = [MusicalEvent(beat=b, ears={"left": a}) for b, a in ((0, 45), (1, 90))]
        with self.assertRaises(ValueError):
            encode_animation(beat_events(events, 120), 3)

    def test_invalid_instrument(self):
        with self.assertRaises(ValidationError):
            MusicRequest(tempo=120, tracks=[{"instrument":"invalid","notes":[{"beat":0,"note":"C4","duration":1}]}])
