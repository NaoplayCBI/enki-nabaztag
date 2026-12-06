import unittest
from unittest.mock import patch, Mock

import gateway


class DependencyStatusTests(unittest.TestCase):
    def test_dependency_status(self):
        with patch("gateway.httpx.get",
                   return_value=Mock(status_code=200)):
            result = gateway.dependency_status()

        self.assertEqual(result["kokoro"], "ok")

        for name in ("fluidsynth", "ffmpeg", "ffprobe", "soundfont"):
            self.assertIn(result[name], ("ok", "unavailable"))
