#!/usr/bin/env python3
"""Opt-in local integration test of all 128 GM programs; no physical playback."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gateway"))
from music import encode_music, INSTRUMENTS
from music_renderer import render_music, MAX_RENDER_SECONDS


def main():
    errors = []
    with tempfile.TemporaryDirectory(prefix="enki-music-test-") as tmp:
        for i, instrument in enumerate(INSTRUMENTS, 1):
            output = Path(tmp) / f"{instrument}.mp3"
            try:
                midi, nominal = encode_music({
                    "tempo": 120,
                    "tracks": [{"instrument": instrument, "notes": [
                        {"beat": 0, "note": "C4", "duration": 1},
                        {"beat": 1, "note": "E4", "duration": 1},
                        {"beat": 2, "note": "G4", "duration": 2},
                    ]}],
                })
                actual = render_music(midi, nominal, output)
                if not output.is_file() or output.stat().st_size == 0:
                    raise ValueError("Missing or empty output")
                if not nominal <= actual <= min(MAX_RENDER_SECONDS, nominal + 10 + 0.1):
                    raise ValueError(f"Unexpected duration: {actual:.3f}s")
                print(f"{i:3}/{len(INSTRUMENTS)} {instrument:30} {actual:6.2f}s OK", flush=True)
            except Exception as exc:
                errors.append((instrument, str(exc)))
                print(f"ERROR: {instrument}: {exc}", flush=True)
            finally:
                output.unlink(missing_ok=True)
    print(f"Successful: {len(INSTRUMENTS)-len(errors)}/{len(INSTRUMENTS)}; errors: {len(errors)}")
    return int(bool(errors))


if __name__ == "__main__":
    sys.exit(main())
