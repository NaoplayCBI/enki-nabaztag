"""Local rendering of validated original MIDI compositions."""
import math
import subprocess
import tempfile
from pathlib import Path

DEFAULT_SOUNDFONT = Path(__file__).resolve().parent.parent / "music/soundfonts/FluidR3_GM.sf2"
MAX_RENDER_SECONDS = 70


def audio_duration(path):
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, check=True, timeout=15,
    )
    duration = float(result.stdout.strip())
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("Invalid rendered audio duration")
    return duration


def render_music(midi, nominal_seconds, output, soundfont=DEFAULT_SOUNDFONT):
    """Render validated MIDI bytes into a normalized MP3 in a private directory."""
    if not 0 < nominal_seconds <= 60:
        raise ValueError("Invalid nominal music duration")
    soundfont = Path(soundfont).expanduser()
    if not soundfont.is_file():
        raise FileNotFoundError("Local SoundFont unavailable")
    output = Path(output)
    if output.exists():
        raise FileExistsError("Output already exists")
    with tempfile.TemporaryDirectory(prefix="music-", dir=output.parent) as temp:
        root = Path(temp)
        source = root / "score.mid"
        wav = root / "render.wav"
        mp3 = root / "render.mp3"
        source.write_bytes(midi)
        subprocess.run(
            ["fluidsynth", "-ni", "-g", "0.8", "-r", "44100",
             "-F", str(wav), str(soundfont), str(source)],
            check=True, capture_output=True, timeout=60,
        )
        duration = audio_duration(wav)
        # Long SoundFont release tails are valid: bound the delivered audio,
        # not the natural duration of the intermediate WAV.
        budget = min(MAX_RENDER_SECONDS, nominal_seconds + 10)
        filters = "alimiter=limit=0.85:level=0"
        # Leave room for MP3 frame padding at the absolute duration boundary.
        cap = min(budget, MAX_RENDER_SECONDS - 0.1)
        if duration > cap:
            filters += f",atrim=duration={cap:.6f},afade=t=out:st={cap - 1:.6f}:d=1"
        subprocess.run(
            ["ffmpeg", "-loglevel", "error", "-y", "-i", str(wav),
             "-af", filters,
             "-ac", "1", "-ar", "44100", "-b:a", "64k", str(mp3)],
            check=True, capture_output=True, timeout=30,
        )
        duration = audio_duration(mp3)
        if duration > MAX_RENDER_SECONDS:
            raise ValueError("Rendered MP3 exceeds duration budget")
        mp3.replace(output)
    return duration


def mix_audio(speech, music, output, placement, music_volume=1.0, max_seconds=240):
    """Combine local audio using the explicitly requested music gain."""
    if placement not in ("intro", "background", "outro"):
        raise ValueError("Invalid musical placement")
    if type(music_volume) not in (int, float) or not 0.05 <= music_volume <= 1:
        raise ValueError("Invalid music volume")
    speech, music, output = map(Path, (speech, music, output))
    if output.exists():
        raise FileExistsError("Output already exists")
    speech_seconds = audio_duration(speech)
    music_seconds = audio_duration(music)
    expected = max(speech_seconds, music_seconds) if placement == "background" else speech_seconds + music_seconds
    if expected > max_seconds:
        raise ValueError("Mixed audio exceeds duration budget")
    gain = music_volume
    graph = (
        "[0:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=mono,asetpts=PTS-STARTPTS[s];"
        f"[1:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=mono,asetpts=PTS-STARTPTS,volume={gain:.6f}[m];"
    )
    if placement == "background":
        graph += "[s][m]amix=inputs=2:duration=longest:normalize=0"
    elif placement == "intro":
        graph += "[m][s]concat=n=2:v=0:a=1"
    else:
        graph += "[s][m]concat=n=2:v=0:a=1"
    graph += ",alimiter=limit=0.95:level=0[out]"
    with tempfile.TemporaryDirectory(prefix="mix-", dir=output.parent) as temp:
        mixed = Path(temp) / "mixed.mp3"
        subprocess.run(
            ["ffmpeg", "-loglevel", "error", "-y", "-i", str(speech), "-i", str(music),
             "-filter_complex", graph, "-map", "[out]", "-ac", "1",
             "-ar", "44100", "-b:a", "64k", str(mixed)],
            check=True, capture_output=True, timeout=30,
        )
        actual = audio_duration(mixed)
        if actual > max_seconds or abs(actual - expected) > 0.5:
            raise ValueError("Unexpected mixed audio duration")
        mixed.replace(output)
    return actual
