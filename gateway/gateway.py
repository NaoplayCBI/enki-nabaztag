
from fastapi import FastAPI, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field, ConfigDict
from typing import Annotated, Literal
from choreography import encode_leds, encode_ears, encode_animation, MAX_EVENTS
from music import encode_music
from music_models import MusicRequest, MusicalAccompaniment, MusicalTimeline, beat_events
from music_renderer import render_music, mix_audio, DEFAULT_SOUNDFONT
from nabweb import NabWeb, STATES
from native_transport import NativeState
from pathlib import Path
from dotenv import load_dotenv
import httpx
import logging
import subprocess
import uuid
import json
import hashlib
import secrets
import os
import time
import math
import threading
from contextlib import asynccontextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from ipaddress import ip_address
from private_spool import create_spool, close_spool, purge_orphans, SCAN_INTERVAL
import tempfile
import shutil

# Configuration

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")

KOKORO_URL = os.environ["KOKORO_URL"].rstrip("/")
ENKI_URL = os.environ["ENKI_URL"].rstrip("/")
AUDIO_URL = os.environ["AUDIO_URL"].rstrip("/")
VOICE = os.getenv("VOICE", "ff_siwis")

# The private spool is separate from the legacy public audio directory.
AUDIO_HOST = urlsplit(AUDIO_URL).hostname
AUDIO_PORT = urlsplit(AUDIO_URL).port
ENKI_HOST = urlsplit(ENKI_URL).hostname
if not AUDIO_HOST or not AUDIO_PORT or not ENKI_HOST:
    raise RuntimeError("Invalid audio or Enki URL")
if not ip_address(AUDIO_HOST).is_private or ip_address(AUDIO_HOST).is_unspecified or ip_address(AUDIO_HOST).is_loopback:
    raise RuntimeError("Audio URL must use the Mac's private LAN IP")
if not ip_address(ENKI_HOST).is_private or ip_address(ENKI_HOST).is_unspecified:
    raise RuntimeError("Enki URL must use its private LAN IP")
if urlsplit(AUDIO_URL).scheme != "http" or urlsplit(AUDIO_URL).path:
    raise RuntimeError("Audio URL must be an HTTP origin")

LOG = logging.getLogger(__name__)
TTL = 600
MAX_AUDIO_SECONDS = 240
MAX_SPEECH_CHARS = 2000
MIN_INTERVAL = 5
DISABLED = BASE_DIR / ".speech-disabled"
generation_lock = threading.Lock()
files_lock = threading.Lock()
files = {}
audio_transfers = set()
last_submission = float("-inf")
spool = None
nabweb = NabWeb(ENKI_URL)
native_mode = os.getenv("ENKI_NATIVE_STATE", "off")
if native_mode not in ("on", "off"):
    raise RuntimeError("ENKI_NATIVE_STATE must be on or off")
native_led_mode = os.getenv("ENKI_NATIVE_LEDS", "off")
if native_led_mode not in ("on", "off"):
    raise RuntimeError("ENKI_NATIVE_LEDS must be on or off")
if native_led_mode == "on" and native_mode != "on":
    raise RuntimeError("Native LEDs require native state")
native_ear_mode = os.getenv("ENKI_NATIVE_EARS", "off")
if native_ear_mode not in ("on", "off"):
    raise RuntimeError("ENKI_NATIVE_EARS must be on or off")
if native_ear_mode == "on" and native_mode != "on":
    raise RuntimeError("Native ears require native state")
native_animation_mode = os.getenv("ENKI_NATIVE_ANIMATION", "off")
if native_animation_mode not in ("on", "off"):
    raise RuntimeError("ENKI_NATIVE_ANIMATION must be on or off")
if native_animation_mode == "on" and native_mode != "on":
    raise RuntimeError("Native animation requires native state")
native_audio_mode = os.getenv("ENKI_NATIVE_AUDIO", "off")
if native_audio_mode not in ("on", "off"):
    raise RuntimeError("ENKI_NATIVE_AUDIO must be on or off")
if native_audio_mode == "on" and native_mode != "on":
    raise RuntimeError("Native audio requires native state")
native_verified_audio_mode = os.getenv("ENKI_NATIVE_VERIFIED_AUDIO", "off")
if native_verified_audio_mode not in ("on", "off"):
    raise RuntimeError("ENKI_NATIVE_VERIFIED_AUDIO must be on or off")
if native_verified_audio_mode == "on" and native_audio_mode != "on":
    raise RuntimeError("Verified audio requires native audio")
native_verified_expression_mode = os.getenv("ENKI_NATIVE_VERIFIED_EXPRESSION", "off")
if native_verified_expression_mode not in ("on", "off"):
    raise RuntimeError("ENKI_NATIVE_VERIFIED_EXPRESSION must be on or off")
if native_verified_expression_mode == "on" and (native_verified_audio_mode != "on" or native_animation_mode != "on"):
    raise RuntimeError("Verified expression requires verified audio and native animation")
native_state = NativeState(ENKI_HOST, os.getenv("ENKI_NATIVE_SSH_KEY", "~/.ssh/enki_adapter_ed25519"),
                           os.getenv("ENKI_NATIVE_KNOWN_HOSTS", "~/.ssh/known_hosts")) if native_mode == "on" else None


def purge():
    now = time.monotonic()
    with files_lock:
        for token, (path, expires) in list(files.items()):
            if now >= expires:
                path.unlink(missing_ok=True)
                del files[token]
                audio_transfers.discard(token)


class AudioHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.client_address[0] != ENKI_HOST or DISABLED.exists():
            self.send_error(403)
            return
        token = self.path.removeprefix("/audio/").removesuffix(".mp3")
        if not self.path.startswith("/audio/") or not self.path.endswith(".mp3"):
            self.send_error(404)
            return
        with files_lock:
            entry = files.get(token)
            if not entry or time.monotonic() >= entry[1]:
                self.send_error(404)
                return
            try:
                payload = entry[0].read_bytes()
            except OSError:
                self.send_error(404)
                return
        self.send_response(200)
        self.send_header("Content-Type", "audio/mpeg")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)
        self.wfile.flush()
        # Record successful server-side send, not client-side receipt or playback.
        with files_lock:
            if files.get(token) == entry:
                audio_transfers.add(token)

    def setup(self):
        super().setup()
        self.connection.settimeout(10)


@asynccontextmanager
async def lifespan(app):
    global spool
    spool, spool_fd = create_spool()
    server = None
    stop = threading.Event()
    def cleanup():
        next_scan = time.monotonic()
        while not stop.wait(1):
            purge()
            if time.monotonic() >= next_scan:
                purge_orphans(spool.parent, spool)
                next_scan = time.monotonic() + SCAN_INTERVAL
    try:
        server = ThreadingHTTPServer((AUDIO_HOST, AUDIO_PORT), AudioHandler)
        server.daemon_threads = True
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        cleaner = threading.Thread(target=cleanup, daemon=True)
        cleaner.start()
        try:
            yield
        finally:
            stop.set()
            server.shutdown()
            thread.join()
            cleaner.join()
    finally:
        if server:
            server.server_close()
        with files_lock:
            files.clear()
            audio_transfers.clear()
        close_spool(spool, spool_fd)


app = FastAPI(title="Enki Gateway",
              description="API for Enki's physical capabilities. Left and right refer to Enki's own anatomical sides, not the observer.",
              version="0.9.0", lifespan=lifespan)

# Security

API_KEY = (BASE_DIR / ".api-key").read_text().strip()

if not API_KEY:
    raise RuntimeError("API key is empty")

security = HTTPBearer(auto_error=False)


def authenticate(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    if credentials is None or not secrets.compare_digest(
        credentials.credentials, API_KEY
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid or missing API key",
            headers={"WWW-Authenticate": "Bearer"}
        )


# Data models

class SpeechRequest(BaseModel):
    text: str = Field(min_length=1, max_length=MAX_SPEECH_CHARS)
    speed: float = Field(default=1.0, ge=0.5, le=2.0)
    volume_db: float = Field(default=12, ge=0, le=12)


RGB = Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$", min_length=7, max_length=7)]


class LedRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nose: RGB
    left: RGB
    center: RGB
    right: RGB
    bottom: RGB
    duration: Annotated[int, Field(strict=True, ge=1, le=60)]


class EarRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    left: Annotated[float, Field(strict=True, ge=0, le=90, allow_inf_nan=False)]
    right: Annotated[float, Field(strict=True, ge=0, le=90, allow_inf_nan=False)]
    duration: Annotated[int, Field(strict=True, ge=1, le=60)]


LedName = Literal["all", "nose", "left", "center", "right", "bottom"]
EarName = Literal["left", "right"]
EarAngle = Annotated[float, Field(strict=True, ge=0, le=90, allow_inf_nan=False)]


class AnimationEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    at: Annotated[float, Field(strict=True, ge=0, le=60, allow_inf_nan=False)]
    leds: Annotated[dict[LedName, RGB], Field(min_length=1, max_length=5)] | None = None
    ears: Annotated[dict[EarName, EarAngle], Field(min_length=1, max_length=2)] | None = None


class AnimationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    duration: Annotated[float, Field(strict=True, ge=1, le=60, allow_inf_nan=False)]
    animation: Annotated[list[AnimationEvent], Field(min_length=1, max_length=MAX_EVENTS)]


class MusicPlaybackRequest(MusicRequest):
    musical_animation: MusicalTimeline | None = None


class ExpressRequest(SpeechRequest):
    model_config = ConfigDict(extra="forbid")
    animation: Annotated[list[AnimationEvent], Field(min_length=1, max_length=MAX_EVENTS)] | None = None
    music: MusicalAccompaniment | None = None
    musical_animation: MusicalTimeline | None = None


# Read-only supervision and state

def dependency_status():
    # A lightweight readiness check, not a synthesis or playback test.
    try:
        response = httpx.get(f"{KOKORO_URL}/v1/models", timeout=2, trust_env=False,
                             follow_redirects=False)
        kokoro = "ok" if response.status_code == 200 else "unavailable"
    except httpx.HTTPError:
        kokoro = "unavailable"
    result = {"kokoro": kokoro}
    for executable in ("fluidsynth", "ffmpeg", "ffprobe"):
        result[executable] = "ok" if shutil.which(executable) else "unavailable"
    result["soundfont"] = "ok" if DEFAULT_SOUNDFONT.is_file() and os.access(DEFAULT_SOUNDFONT, os.R_OK) else "unavailable"
    return result


def blockly_state():
    """Read the bounded JSON state response; never follow redirects."""
    try:
        with httpx.stream("GET", f"{ENKI_URL}/api/state",
                          timeout=httpx.Timeout(2, connect=1),
                          trust_env=False, follow_redirects=False) as response:
            if response.status_code != 200:
                return {"reachable": False, "state": "unknown"}
            body = bytearray()
            deadline = time.monotonic() + 2
            for chunk in response.iter_bytes(chunk_size=256):
                body.extend(chunk)
                if len(body) > 1024 or time.monotonic() > deadline:
                    raise ValueError("Invalid state response size")
            data = json.loads(body)
            state = data.get("result") if isinstance(data, dict) else None
            return {"reachable": True, "state": state if isinstance(state, str) and state in STATES else "unknown"}
    except (httpx.HTTPError, ValueError):
        return {"reachable": False, "state": "unknown"}


def verified_state():
    # Optional native state is authoritative for the primary observation.
    # No automatic fallback on SSH failure; preserve independent corroboration.
    primary = native_state.read() if native_state is not None else blockly_state()
    secondary = nabweb.read(fresh=True)
    reachable = primary["reachable"] and secondary["reachable"]
    state = primary["state"] if reachable and primary["state"] == secondary["state"] else "unknown"
    return {"reachable": reachable, "state": state}


def enki_health(info):
    if not info["reachable"]:
        return "unavailable"
    return "unknown" if info["state"] == "unknown" else "ok"


def require_idle():
    """Fail closed before physical actions; never wake or queue intentionally."""
    if DISABLED.exists():
        raise HTTPException(status_code=503, detail="Enki commands disabled")
    info = verified_state()
    if not info["reachable"] or info["state"] == "unknown":
        raise HTTPException(status_code=503, detail="Enki state unavailable")
    if info["state"] != "idle":
        raise HTTPException(status_code=409, detail=f"Enki is {info['state']}; command refused")
    if DISABLED.exists():
        raise HTTPException(status_code=503, detail="Enki commands disabled")


def state_view(info):
    enabled = not DISABLED.exists()
    ready = not generation_lock.locked() and time.monotonic() - last_submission >= MIN_INTERVAL
    return {"state": info["state"],
            "available": bool(info["reachable"] and info["state"] == "idle" and enabled and ready),
            "commands_enabled": enabled}


@app.get("/v1/live")
async def live():
    """Local process readiness; no external I/O."""
    return {"status": "ok"}


@app.get("/v1/health")
def health():
    info = verified_state()
    deps = dependency_status()
    def capability(names):
        return "ok" if all(deps[name] == "ok" for name in names) else "unavailable"
    components = {"gateway": "ok", "enki": enki_health(info),
                  "speech": capability(("kokoro", "ffmpeg", "ffprobe")),
                  "music": capability(("fluidsynth", "soundfont", "ffmpeg", "ffprobe"))}
    return {"status": "ok" if all(v == "ok" for v in components.values()) else "degraded",
            "components": components}


@app.get("/v1/state", dependencies=[Depends(authenticate)])
def state():
    return state_view(verified_state())


@app.get("/v1/diagnostics", dependencies=[Depends(authenticate)])
def diagnostics():
    info = nabweb.read()
    return {"version": app.version,
            "enki": {"reachable": info["reachable"],
                     "nabd": {"state": info["state"], "clients": info["clients"]},
                     "ears": info["ears"], "hardware": info["hardware"]},
            "dependencies": dependency_status()}


def measure_audio_duration(audio: Path) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(audio)],
        capture_output=True, text=True, check=True, timeout=15,
    )
    duration = float(result.stdout.strip())
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("Invalid audio duration")
    return duration


# Speech endpoint

@app.post("/v1/speech", dependencies=[Depends(authenticate)])
def speak(request: SpeechRequest):
    return submit_speech(request)


@app.post("/v1/express", dependencies=[Depends(authenticate)])
def express(request: ExpressRequest):
    if request.animation is None and request.music is None:
        raise HTTPException(status_code=422, detail="Expression requires animation or music")
    if request.musical_animation is not None and (request.music is None or request.animation is not None):
        raise HTTPException(status_code=422, detail="Musical animation requires music and excludes a seconds timeline")
    events = None
    minimum = 1.0
    accompaniment = None
    try:
        if request.animation is not None:
            events = [event.model_dump(exclude_none=True) for event in request.animation]
            minimum = max(1.0, round(max(event["at"] for event in events) + 2, 1))
            encode_animation(events, minimum)
        if request.music is not None:
            midi, nominal = encode_music(request.music.model_dump(exclude={"placement", "volume"}))
            accompaniment = (midi, nominal, request.music.placement, request.music.volume)
            if request.musical_animation is not None:
                if any(event.beat * 60 / request.music.tempo >= nominal + 0.001 for event in request.musical_animation):
                    raise ValueError("Musical events must occur within the composition")
                events = beat_events(request.musical_animation, request.music.tempo)
                minimum = max(1.0, round(events[-1]["at"] + 2, 1))
                encode_animation(events, minimum)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return submit_speech(request, events, minimum, accompaniment=accompaniment,
                         music_relative=request.musical_animation is not None)


@app.post("/v1/music", dependencies=[Depends(authenticate)])
def play_music(request: MusicPlaybackRequest):
    try:
        midi, nominal = encode_music(request.model_dump(exclude={"musical_animation"}))
        events = None
        minimum = 1.0
        if request.musical_animation is not None:
            if any(event.beat * 60 / request.tempo >= nominal + 0.001 for event in request.musical_animation):
                raise ValueError("Musical events must occur within the composition")
            events = beat_events(request.musical_animation, request.tempo)
            minimum = max(1.0, round(events[-1]["at"] + 2, 1))
            encode_animation(events, minimum)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return submit_speech(None, events, minimum, music=(midi, nominal))


def submit_speech(request: SpeechRequest | None, events=None, minimum=1.0, music=None, accompaniment=None, music_relative=False):
    global last_submission
    if request is not None and not request.text.strip():
        raise HTTPException(status_code=422, detail="Text must not be blank")
    if DISABLED.exists():
        raise HTTPException(status_code=503, detail="Speech disabled")
    if not generation_lock.acquire(blocking=False):
        raise HTTPException(status_code=429, detail="Enki busy")
    if time.monotonic() - last_submission < MIN_INTERVAL:
        generation_lock.release()
        raise HTTPException(status_code=429, detail="Enki rate limit", headers={"Retry-After": "5"})

    name = f"enki-{uuid.uuid4()}"
    token = secrets.token_urlsafe(32)
    raw = spool / f"{name}-raw.mp3"
    audio = spool / f"{name}.mp3"
    retain_audio = False
    playback_duration = 0.0
    started = 0.0
    stage = "synthesis"

    try:
        require_idle()
        if music is not None:
            stage = "music rendering"
            playback_duration = render_music(*music, audio)
        else:
            # Generate speech with Kokoro

            response = httpx.post(
                f"{KOKORO_URL}/v1/audio/speech",
                json={
                    "model": "kokoro",
                    "input": request.text,
                    "voice": VOICE,
                    "response_format": "mp3",
                    "speed": request.speed
                },
                timeout=240,
                trust_env=False,
            )

            response.raise_for_status()
            raw.write_bytes(response.content)

            stage = "audio processing"
            # Adjust audio volume

            subprocess.run(
                [
                    "ffmpeg", "-loglevel", "error", "-y",
                    "-i", str(raw),
                    "-af",
                    f"volume={request.volume_db}dB,alimiter=limit=0.95:level=0",
                    "-ac", "1",
                    "-ar", "44100",
                    "-b:a", "64k",
                    str(audio)
                ],
                check=True,
                timeout=30
            )

            stage = "audio duration"
            playback_duration = measure_audio_duration(audio)
        if playback_duration > MAX_AUDIO_SECONDS:
            raise HTTPException(status_code=422, detail="Audio exceeds 240 seconds")
        if accompaniment is not None:
            if DISABLED.exists():
                raise HTTPException(status_code=503, detail="Enki commands disabled")
            stage = "music rendering"
            midi, nominal, placement, volume = accompaniment
            if music_relative and placement == "outro":
                # Shift the music-relative timeline by the measured speech length.
                offset = playback_duration
                events = [{**event, "at": round(event["at"] + offset, 1)} for event in events]
                minimum = max(1.0, round(events[-1]["at"] + 2, 1))
                try:
                    encode_animation(events, minimum)
                except ValueError as exc:
                    raise HTTPException(status_code=422, detail=str(exc)) from None
            with tempfile.TemporaryDirectory(prefix="expression-", dir=spool) as temp:
                musical_audio = Path(temp) / "music.mp3"
                mixed_audio = Path(temp) / "mixed.mp3"
                render_music(midi, nominal, musical_audio)
                stage = "audio mixing"
                playback_duration = mix_audio(audio, musical_audio, mixed_audio, placement, volume,
                                              max_seconds=MAX_AUDIO_SECONDS)
                mixed_audio.replace(audio)
        command = {"audio": [f"{AUDIO_URL}/audio/{token}.mp3"]}
        if events is not None:
            stage = "animation preparation"
            has_ears = any("ears" in event for event in events)
            # Fit the stabilization tail inside the speech where possible.
            target = math.ceil(playback_duration * 10) / 10 - (10 if has_ears else 0)
            active_duration = max(minimum, min(60.0, round(target, 1)))
            uri, animation_duration = encode_animation(events, active_duration)
            command["choreography"] = uri
            # PyNab may stop choreography when audio ends. Pad with silence
            # to cover the nominal timeline plus a small encoding margin.
            padding = animation_duration + 0.3 - playback_duration
            if padding > 0:
                stage = "audio padding"
                if playback_duration + padding > MAX_AUDIO_SECONDS:
                    raise HTTPException(status_code=422, detail="Padded audio exceeds 240 seconds")
                subprocess.run(
                    ["ffmpeg", "-loglevel", "error", "-y", "-i", str(audio),
                     "-af", f"apad=pad_dur={padding:.3f}", "-ac", "1",
                     "-ar", "44100", "-b:a", "64k", str(raw)],
                    check=True, timeout=30,
                )
                raw.replace(audio)
                playback_duration = measure_audio_duration(audio)
                if playback_duration < animation_duration:
                    raise ValueError("Padded audio is shorter than choreography")
                if playback_duration > MAX_AUDIO_SECONDS:
                    raise HTTPException(status_code=422, detail="Padded audio exceeds 240 seconds")
        verified_expression = native_verified_expression_mode == "on" and events is not None
        verified_audio = native_verified_audio_mode == "on" and events is None
        if verified_audio or verified_expression:
            payload = audio.read_bytes()
            if not 1 <= len(payload) <= 2 * 1024 * 1024:
                raise HTTPException(status_code=422, detail="Invalid verified audio size")
            audio_size = len(payload)
            audio_digest = hashlib.sha256(payload).hexdigest()
        require_idle()
        with files_lock:
            files[token] = (audio, time.monotonic() + TTL)
            audio_transfers.discard(token)

        stage = "playback request"
        # Send playback command to Enki
        started = time.monotonic()

        if verified_audio or verified_expression:
            if verified_expression:
                result = native_state.verified_expression(token, playback_duration, audio_size, audio_digest,
                                                          events, active_duration)
            else:
                result = native_state.verified_audio(token, playback_duration, audio_size, audio_digest)
            retain_audio = result["status"] == "unknown"
            last_submission = (max(time.monotonic(), started + playback_duration + 65)
                               if retain_audio else time.monotonic())
            return result

        if native_audio_mode == "on" and events is None:
            result = native_state.audio(token, playback_duration)
            with files_lock:
                transferred = token in audio_transfers
            status = result["status"]
            if status == "completed" and not transferred:
                result = {**result, "status": "unknown",
                          "detail": "Native processing completed but audio transfer was not observed. Do not retry automatically."}
                status = "unknown"
            elif status == "completed":
                result = {**result, "detail": "Audio sent by server and native processing completed; not independent physical confirmation."}
            retain_audio = status == "unknown"
            last_submission = (max(time.monotonic(), started + playback_duration + 25)
                               if retain_audio else time.monotonic())
            return result

        response = httpx.put(
            f"{ENKI_URL}/api/command",
            data={
                "sequence": json.dumps([command])
            },
            timeout=httpx.Timeout(playback_duration + 30, connect=5, write=5, pool=5),
            trust_env=False,
        )

        response.raise_for_status()

        last_submission = max(time.monotonic(), started + playback_duration)
        retain_audio = True
        return {
            "status": "submitted",
            "message_id": name
        }

    except (httpx.HTTPError, subprocess.SubprocessError, OSError, ValueError) as exc:
        LOG.warning("Audio request %s: %s (%s)", name, stage, type(exc).__name__)
        # Once the command may have reached Enki, do not claim failure or retry.
        # Only a connection/pool failure establishes that this request was not sent.
        if stage == "playback request" and not isinstance(
            exc, (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout)
        ):
            retain_audio = True
            last_submission = max(time.monotonic(), started + playback_duration)
            return {"status": "unknown", "message_id": name,
                    "detail": "Playback may have occurred. Do not retry automatically."}
        raise HTTPException(status_code=502, detail={
            "status": "failed", "message_id": name,
            "stage": stage
        }) from None

    finally:
        try:
            raw.unlink(missing_ok=True)
            if not retain_audio:
                with files_lock:
                    files.pop(token, None)
                    audio_transfers.discard(token)
                    audio.unlink(missing_ok=True)
        finally:
            generation_lock.release()


@app.post("/v1/leds", dependencies=[Depends(authenticate)])
def set_leds(request: LedRequest):
    if native_led_mode == "on":
        return submit_native_leds(request)
    return submit_animation(
        encode_leds(request.model_dump(exclude={"duration"}), request.duration),
        request.duration,
    )


@app.post("/v1/ears", dependencies=[Depends(authenticate)])
def move_ears(request: EarRequest):
    if native_ear_mode == "on":
        return submit_native_ears(request)
    return submit_animation(
        encode_ears(request.left, request.right, request.duration),
        request.duration + 3,
    )


@app.post("/v1/animate", dependencies=[Depends(authenticate)])
def animate(request: AnimationRequest):
    events = [event.model_dump(exclude_none=True) for event in request.animation]
    try:
        uri, duration = encode_animation(events, request.duration)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    if native_animation_mode == "on":
        return submit_native_command(lambda: native_state.animate(
            events, request.duration, duration), duration)
    return submit_animation(uri, duration)


def submit_native_leds(request: LedRequest):
    return submit_native_command(lambda: native_state.leds(
        request.model_dump(exclude={"duration"}), request.duration), request.duration)


def submit_native_ears(request: EarRequest):
    return submit_native_command(lambda: native_state.ears(
        request.left, request.right, request.duration), request.duration + 3)


def submit_native_command(execute, duration):
    global last_submission
    if DISABLED.exists():
        raise HTTPException(status_code=503, detail="Enki commands disabled")
    if not generation_lock.acquire(blocking=False):
        raise HTTPException(status_code=429, detail="Enki busy")
    try:
        if time.monotonic() - last_submission < MIN_INTERVAL:
            raise HTTPException(status_code=429, detail="Enki rate limit",
                                headers={"Retry-After": "5"})
        require_idle()
        started = time.monotonic()
        result = execute()
        if result["status"] == "unknown":
            # A queued command may start up to five seconds after submission.
            last_submission = max(time.monotonic(), started + duration + 15)
        else:
            last_submission = time.monotonic()
        return result
    finally:
        generation_lock.release()


def submit_animation(uri: str, duration: float):
    global last_submission
    if DISABLED.exists():
        raise HTTPException(status_code=503, detail="Enki commands disabled")
    if not generation_lock.acquire(blocking=False):
        raise HTTPException(status_code=429, detail="Enki busy")
    try:
        if DISABLED.exists():
            raise HTTPException(status_code=503, detail="Enki commands disabled")
        if time.monotonic() - last_submission < MIN_INTERVAL:
            raise HTTPException(status_code=429, detail="Enki rate limit",
                                headers={"Retry-After": "5"})
        require_idle()
        name = f"enki-{uuid.uuid4()}"
        started = time.monotonic()
        try:
            response = httpx.put(
                f"{ENKI_URL}/api/command",
                data={"sequence": json.dumps([{"choreography": uri}])},
                timeout=httpx.Timeout(duration + 30, connect=5, write=5, pool=5),
                trust_env=False,
            )
            response.raise_for_status()
        except (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout):
            LOG.warning("Animation request %s: connection failed", name)
            raise HTTPException(status_code=502, detail={
                "status": "failed", "message_id": name, "stage": "Animation request"
            }) from None
        except httpx.HTTPError as exc:
            LOG.warning("Animation request %s: uncertain (%s)", name, type(exc).__name__)
            last_submission = max(time.monotonic(), started + duration)
            return {"status": "unknown", "message_id": name,
                    "detail": "Animation may have occurred. Do not retry automatically."}
        # Reserve at least the requested display interval even if the native
        # API acknowledges before the physical animation finishes.
        last_submission = max(time.monotonic(), started + duration)
        return {"status": "submitted", "message_id": name}
    finally:
        generation_lock.release()
