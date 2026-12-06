"""Regression test for explicit music amplitude gain, without audio I/O."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from music_renderer import mix_audio


class MusicGainTests(unittest.TestCase):
    def test_explicit_gain_in_every_placement(self):
        for placement in ("intro", "background", "outro"):
            for gain in (0.05, 0.35, 1.0):
                with self.subTest(placement=placement, gain=gain), tempfile.TemporaryDirectory() as directory:
                    root = Path(directory)
                    expected = 5 if placement == "background" else 8
                    output = root / "final.mp3"

                    def ffmpeg(args, **kwargs):
                        Path(args[-1]).write_bytes(b"mixed")

                    with patch("music_renderer.audio_duration", side_effect=[5, 3, expected]), \
                         patch("music_renderer.subprocess.run", side_effect=ffmpeg) as run:
                        result = mix_audio(root / "speech.mp3", root / "music.mp3", output, placement, gain)
                    args = run.call_args.args[0]
                    graph = args[args.index("-filter_complex") + 1]
                    self.assertIn(f"volume={gain:.6f}[m]", graph)
                    self.assertIn("alimiter=limit=0.95:level=0", graph)
                    self.assertEqual(result, expected)
                    self.assertEqual(output.read_bytes(), b"mixed")
