"""Tests for the pure MIDI encoder; no synthesizer or hardware required."""
import struct
import unittest

from music import INSTRUMENTS, PROGRAMS, encode_music, note_number, _vlq


def score(notes=None, tempo=120, instrument="trumpet"):
    return {"tempo": tempo, "tracks": [{"instrument": instrument, "notes":
        notes if notes is not None else [{"beat": 0, "note": "C4", "duration": 1}]}]}


class MusicTests(unittest.TestCase):
    def test_program_table(self):
        self.assertEqual(len(INSTRUMENTS), 128)
        self.assertEqual(len(PROGRAMS), 128)
        self.assertEqual(PROGRAMS["acoustic_grand_piano"], 0)
        self.assertEqual(PROGRAMS["timpani"], 47)
        self.assertEqual(PROGRAMS["trumpet"], 56)
        self.assertEqual(PROGRAMS["ocarina"], 79)
        self.assertEqual(PROGRAMS["gunshot"], 127)

    def test_pitch_names(self):
        for name, value in (("C-1", 0), ("C4", 60), ("C#4", 61),
                            ("Db4", 61), ("A4", 69), ("G9", 127)):
            self.assertEqual(note_number(name), value)

    def test_invalid_pitch(self):
        for name in ("H4", "C10", "Ab9", "Cb-1", 60, "c4", "C4\n"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                note_number(name)

    def test_vlq(self):
        for value, expected in ((0, "00"), (127, "7f"), (128, "8100"),
                                (480, "8360"), (16384, "818000")):
            self.assertEqual(_vlq(value), bytes.fromhex(expected))

    def test_exact_single_note_midi(self):
        data, seconds = encode_music(score())
        expected = (
            b"MThd" + struct.pack(">IHHH", 6, 1, 2, 480)
            + b"MTrk" + struct.pack(">I", 11)
            + bytes.fromhex("00ff510307a120 00ff2f00")
            + b"MTrk" + struct.pack(">I", 16)
            + bytes.fromhex("00c038 00903c50 8360803c00 00ff2f00")
        )
        self.assertEqual(data, expected)
        self.assertEqual(seconds, 0.5)

    def test_polyphony_and_repeated_pitch(self):
        notes = [
            {"beat": 0, "note": "C4", "duration": 1},
            {"beat": 0, "note": "E4", "duration": 1},
            {"beat": 1, "note": "C4", "duration": 1},
        ]
        data, seconds = encode_music(score(notes))
        self.assertEqual(seconds, 1)
        self.assertIn(bytes.fromhex("8360803c00 00804000 00903c50"), data)

    def test_multiple_tracks(self):
        composition = score()
        composition["tracks"].append({"instrument": "timpani", "notes":
            [{"beat": 2, "note": "C2", "duration": 2, "velocity": 100}]})
        data, seconds = encode_music(composition)
        self.assertEqual(data[:14], b"MThd" + struct.pack(">IHHH", 6, 1, 3, 480))
        self.assertIn(bytes.fromhex("00c12f"), data)
        self.assertEqual(seconds, 2)

    def test_overlapping_enharmonic_pitch(self):
        with self.assertRaises(ValueError):
            encode_music(score([
                {"beat": 0, "note": "C#4", "duration": 2},
                {"beat": 1, "note": "Db4", "duration": 1},
            ]))

    def test_invalid_values(self):
        for field, value in (("beat", -1), ("beat", True), ("beat", 0.001),
                             ("duration", 0), ("duration", float("nan")),
                             ("velocity", 128), ("velocity", True)):
            note = {"beat": 0, "note": "C4", "duration": 1, field: value}
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                encode_music(score([note]))
        for tempo in (39, 241, 120.5, True):
            with self.assertRaises(ValueError):
                encode_music(score(tempo=tempo))
        with self.assertRaises(ValueError):
            encode_music(score(instrument="invalid"))

    def test_duration_bound(self):
        _, seconds = encode_music(score([{"beat": 0, "note": "C4", "duration": 120}]))
        self.assertEqual(seconds, 60)
        with self.assertRaises(ValueError):
            encode_music(score([{"beat": 0, "note": "C4", "duration": 121}]))

    def test_resource_bounds(self):
        composition = score()
        composition["tracks"] *= 9
        with self.assertRaises(ValueError):
            encode_music(composition)
        with self.assertRaises(ValueError):
            encode_music(score([{"beat": 0, "note": "C4", "duration": 1}] * 1025))
