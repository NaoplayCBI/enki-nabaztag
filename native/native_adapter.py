"""Restricted native adapter for Enki (Python 3.7+, standard library only).

Accepts state, bounded choreography and private audio tokens. No raw native packets.
"""
import json
import hashlib
import http.client
import os
import stat
import tempfile
from contextlib import nullcontext
from urllib.parse import urlsplit
import ipaddress
from pathlib import Path
import base64
import re
import datetime
import uuid
import fcntl
import socket
import sys
import time

NABD_ADDRESS = ("127.0.0.1", 10543)
MAX_REQUEST = 32768
MAX_DURATION = 60
MAX_AUDIO_SECONDS = 240
MAX_AUDIO_BYTES = 2 * 1024 * 1024
AUDIO_SPOOL = Path('/dev/shm/enki-audio')
DOWNLOAD_TIMEOUT = 30
AUDIO_RETENTION = 600
AUDIO_CONFIG = Path('/opt/enki-adapter/audio-origin')
MAX_LINE = 4096
TIMEOUT = 3.0
LED_IDS = {"bottom": 0, "left": 1, "center": 2, "right": 3, "nose": 4}
EAR_IDS = {"right": 0, "left": 1}
MTL_PREFIX = "data:application/x-nabaztag-mtl-choreography;base64,"
BLUE_TEST = "data:application/x-nabaztag-mtl-choreography;base64,AAEKAAkAAP8yCQAAAA=="
STATES = frozenset(("idle", "playing", "asleep", "interactive", "recording"))


def read_state():
    deadline = time.monotonic() + TIMEOUT
    data = bytearray()
    with socket.create_connection(NABD_ADDRESS, timeout=TIMEOUT) as connection:
        while len(data) < MAX_LINE:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("Native state timeout")
            connection.settimeout(remaining)
            chunk = connection.recv(min(1024, MAX_LINE - len(data)))
            if not chunk:
                raise ValueError("Native connection closed")
            data.extend(chunk)
            if b"\n" in data:
                line = bytes(data).split(b"\n", 1)[0]
                packet = json.loads(line.decode("utf-8"))
                if not isinstance(packet, dict) or packet.get("type") != "state":
                    raise ValueError("Expected initial state packet")
                state = packet.get("state")
                if not isinstance(state, str) or state not in STATES:
                    raise ValueError("Unrecognized native state")
                return state
        raise ValueError("Native packet too large")


class PacketReader:
    """Bounded, buffered CRLF JSON reader preserving coalesced packets."""
    def __init__(self, connection):
        self.connection = connection
        self.buffer = bytearray()

    def read(self, deadline):
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("Native response timeout")
            index = self.buffer.find(b"\n")
            if index >= 0:
                line = bytes(self.buffer[:index])
                del self.buffer[:index + 1]
                packet = json.loads(line.decode("utf-8"))
                if not isinstance(packet, dict):
                    raise ValueError("Invalid native packet")
                return packet
            if len(self.buffer) >= MAX_LINE:
                raise ValueError("Native packet too large")
            self.connection.settimeout(remaining)
            chunk = self.connection.recv(min(1024, MAX_LINE - len(self.buffer)))
            if not chunk:
                raise ValueError("Native connection closed")
            self.buffer.extend(chunk)


def encode_leds(colors, duration):
    """Build MTL locally from five explicit colors and a bounded duration."""
    if type(duration) is not int or not 1 <= duration <= 60:
        raise ValueError("Invalid LED duration")
    if not isinstance(colors, dict) or set(colors) != set(LED_IDS):
        raise ValueError("Exactly five named LED colors required")
    values = {}
    for name in LED_IDS:
        color = colors[name]
        if not isinstance(color, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
            raise ValueError("Invalid LED color")
        values[name] = bytes.fromhex(color[1:])
    data = bytearray((0, 1, 10))
    if len(set(values.values())) == 1:
        data.extend((0, 9))
        data.extend(next(iter(values.values())))
    else:
        for name, index in LED_IDS.items():
            data.extend((0, 7, index))
            data.extend(values[name])
            data.extend((0, 0))
    ticks = duration * 10
    while ticks > 255:
        data.extend((255, 0))
        ticks -= 255
    data.extend((ticks, 9, 0, 0, 0))
    return MTL_PREFIX + base64.b64encode(data).decode("ascii")


def ear_position(angle):
    if type(angle) not in (int, float) or not 0 <= angle <= 90:
        raise ValueError("Invalid ear angle")
    return int(angle / 11.25 + 0.5)


def encode_ears(left, right, duration):
    """Bounded outward movement, return to vertical, three-second settling."""
    if type(duration) is not int or not 1 <= duration <= 60:
        raise ValueError("Invalid ear duration")
    positions = {"left": ear_position(left), "right": ear_position(right)}
    data = bytearray((0, 1, 10))
    for name, index in EAR_IDS.items():
        data.extend((0, 8, index, positions[name], 0))
    ticks = duration * 10
    while ticks > 255:
        data.extend((255, 0))
        ticks -= 255
    data.extend((ticks, 0))
    for index in EAR_IDS.values():
        data.extend((0, 8, index, 0, 0))
    data.extend((30, 0))
    return MTL_PREFIX + base64.b64encode(data).decode("ascii")


def rgb(color):
    if not isinstance(color, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
        raise ValueError("Color must be #RRGGBB")
    return bytes.fromhex(color[1:])


# Conservative initial limits for user-defined animations.
MAX_EVENTS = 120
EAR_MIN_INTERVAL_TICKS = 20
EAR_SETTLE_TICKS = 100


def _ticks(seconds):
    if type(seconds) not in (int, float) or not 0 <= seconds <= MAX_DURATION:
        raise ValueError("Time must be between 0 and 60 seconds")
    ticks = round(seconds * 10)
    if abs(seconds * 10 - ticks) > 1e-7:
        raise ValueError("Time must be a multiple of 0.1 seconds")
    return ticks


def encode_animation(events, duration):
    """Encode an ordered timeline. Return (data URI, nominal duration in seconds).

    Duration is the active timeline, excluding the ear stabilization tail.
    Only touched actuators are reset. Left/right use Enki's own anatomical perspective.
    No raw opcodes or external resources can be supplied by callers.
    """
    end = _ticks(duration)
    if end < 10:
        raise ValueError("Duration must be at least one second")
    if not isinstance(events, list) or not 1 <= len(events) <= MAX_EVENTS:
        raise ValueError("Expected 1 to 120 animation events")

    data = bytearray((0, 1, 10))
    previous = -1
    cursor = 0
    led_state = {}
    ear_state = {}
    last_move = {}

    def emit(at, opcode, *args):
        nonlocal cursor
        delay = at - cursor
        while delay > 255:
            data.extend((255, 0))
            delay -= 255
        data.extend((delay, opcode, *args))
        cursor = at

    def move(at, name, position):
        if ear_state.get(name) == position:
            return
        if at - last_move.get(name, -EAR_MIN_INTERVAL_TICKS) < EAR_MIN_INTERVAL_TICKS:
            raise ValueError("Allow at least two seconds between movements of each ear")
        emit(at, 8, EAR_IDS[name], position, 0)
        ear_state[name] = position
        last_move[name] = at

    for event in events:
        if not isinstance(event, dict) or "at" not in event or set(event) - {"at", "leds", "ears"}:
            raise ValueError("Invalid animation event")
        at = _ticks(event["at"])
        if at <= previous or at >= end:
            raise ValueError("Events must be strictly ordered and before the end")
        previous = at
        if not ("leds" in event or "ears" in event):
            raise ValueError("Each event must change LEDs or ears")
        if "leds" in event:
            leds = event["leds"]
            if not isinstance(leds, dict) or not leds or set(leds) - (set(LED_IDS) | {"all"}):
                raise ValueError("Invalid LED selection")
            if "all" in leds:
                if len(leds) != 1:
                    raise ValueError("Use all or individual LED names, not both")
                value = rgb(leds["all"])
                emit(at, 9, *value)
                led_state.update(dict.fromkeys(LED_IDS, value))
            else:
                for name, color in leds.items():
                    value = rgb(color)
                    if led_state.get(name) != value:
                        emit(at, 7, LED_IDS[name], *value, 0, 0)
                        led_state[name] = value
        if "ears" in event:
            ears = event["ears"]
            if not isinstance(ears, dict) or not ears or set(ears) - set(EAR_IDS):
                raise ValueError("Invalid ear selection")
            for name, angle in ears.items():
                move(at, name, ear_position(angle))

    # Extinguish only LEDs used by the timeline.
    if len(led_state) == len(LED_IDS):
        emit(end, 9, 0, 0, 0)
    else:
        for name in led_state:
            emit(end, 7, LED_IDS[name], 0, 0, 0, 0, 0)
    for name in list(ear_state):
        move(end, name, 0)
    # Keep the choreography alive while the physical motors settle.
    total = end + (EAR_SETTLE_TICKS if ear_state else 0)
    if cursor < total:
        emit(total, 0)
    return MTL_PREFIX + base64.b64encode(data).decode("ascii"), total / 10


def blue_test():
    """Compatibility commissioning operation using the same execution path."""
    return execute_leds(BLUE_TEST, 5)


def execute_leds(uri, duration):
    return execute_sequence([{"choreography": uri}], duration)


def audio_url(token):
    """Build the only allowed audio URL from administrator-owned configuration."""
    if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9_-]{43}", token):
        raise ValueError("Invalid audio token")
    origin = AUDIO_CONFIG.read_text(encoding="ascii").strip()
    match = re.fullmatch(r"http://([0-9.]+):([0-9]{1,5})", origin)
    if not match:
        raise ValueError("Invalid audio origin")
    address = ipaddress.IPv4Address(match.group(1))
    port = int(match.group(2))
    if (not address.is_private or address.is_loopback or address.is_unspecified
            or address.is_link_local or address.is_multicast or not 1 <= port <= 65535):
        raise ValueError("Invalid audio origin")
    return "http://{}:{}/audio/{}.mp3".format(address, port, token)


def download_audio(url, path, size, digest):
    """Fetch directly from the pinned origin, without proxies or redirects."""
    parts = urlsplit(url)
    deadline = time.monotonic() + DOWNLOAD_TIMEOUT
    connection = http.client.HTTPConnection(parts.hostname, parts.port, timeout=5)
    received = 0
    sha = hashlib.sha256()
    try:
        connection.request("GET", parts.path, headers={"Accept-Encoding": "identity"})
        response = connection.getresponse()
        if (response.status != 200 or response.getheader("Content-Length") != str(size)
                or response.getheader("Transfer-Encoding") is not None
                or response.getheader("Content-Encoding") not in (None, "identity")):
            raise ValueError("Unexpected audio response")
        with path.open("wb") as target:
            while received < size:
                if time.monotonic() >= deadline:
                    raise TimeoutError("Audio download deadline")
                chunk = response.read(min(16384, size - received))
                if not chunk:
                    raise ValueError("Incomplete audio")
                received += len(chunk)
                sha.update(chunk)
                target.write(chunk)
            if time.monotonic() >= deadline or sha.hexdigest() != digest:
                raise ValueError("Audio verification failed")
    finally:
        connection.close()


def prepare_spool():
    """Require a private, administrator-provisioned spool; purge stale own files."""
    info = AUDIO_SPOOL.lstat()
    if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid()
            or stat.S_IMODE(info.st_mode) != 0o700):
        raise ValueError("Invalid audio spool")
    now = time.time()
    for path in AUDIO_SPOOL.iterdir():
        if not re.fullmatch(r"enki-[A-Za-z0-9_]+[.]mp3", path.name):
            continue
        entry = path.lstat()
        if (stat.S_ISREG(entry.st_mode) and entry.st_uid == os.getuid()
                and now - entry.st_mtime >= AUDIO_RETENTION):
            path.unlink()


def execute_verified_audio(url, duration, size, digest, choreography=None):
    """Hold the same native lock for preparation and playback."""
    retain = False
    try:
        with open(__file__, "rb") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return {"status": "rejected", "error": "busy"}
            if read_state() != "idle":
                return {"status": "rejected", "error": "not_idle"}
            prepare_spool()
            # Do not accumulate files after uncertain outcomes.
            if any(AUDIO_SPOOL.iterdir()):
                return {"status": "rejected", "error": "audio_spool_busy"}
            fd, filename = tempfile.mkstemp(prefix="enki-", suffix=".mp3", dir=str(AUDIO_SPOOL))
            os.close(fd)
            path = Path(filename)
            retain = False
            try:
                download_audio(url, path, size, digest)
                # Recheck idle inside execute_sequence after the download.
                retain = True
                item = {"audio": [str(path)]}
                if choreography is not None:
                    item["choreography"] = choreography
                result = execute_sequence([item], duration + 10, held_lock=lock)
                retain = result["status"] == "unknown"
                return dict(result, audio_verified=True)
            finally:
                # Cleanup failure must not overwrite a native playback outcome.
                try:
                    if retain:
                        os.utime(str(path), None)
                    else:
                        path.unlink()
                except OSError:
                    pass
    except (OSError, ValueError, http.client.HTTPException):
        if retain:
            return {"status": "unknown", "error": "audio_outcome_unavailable"}
        return {"status": "rejected", "error": "audio_preparation_failed"}


def execute_sequence(sequence, duration, held_lock=None):
    """Execute only locally constructed, validated sequences under a shared lock."""
    request_id = "enki-" + str(uuid.uuid4())
    result = {"request_id": request_id}
    attempted = False
    try:
        # Serialize commissioning operations across SSH processes.
        # The installed script is root-owned; the account cannot replace it.
        with (open(__file__, "rb") if held_lock is None else nullcontext(held_lock)) as lock:
            if held_lock is None:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    return dict(result, status="rejected", error="busy")
            with socket.create_connection(NABD_ADDRESS, timeout=TIMEOUT) as connection:
                reader = PacketReader(connection)
                first = reader.read(time.monotonic() + TIMEOUT)
                if first.get("type") != "state" or not isinstance(first.get("state"), str) or first.get("state") not in STATES:
                    return dict(result, status="failed", error="invalid_initial_state")
                if first["state"] != "idle":
                    return dict(result, status="rejected", error="not_idle")
                expiration = (datetime.datetime.now(datetime.timezone.utc)
                              + datetime.timedelta(seconds=5)).isoformat()
                packet = {"type": "command", "request_id": request_id,
                          "expiration": expiration, "cancelable": True,
                          "sequence": sequence}
                connection.settimeout(TIMEOUT)
                attempted = True  # A partial write may already have reached nabd.
                connection.sendall((json.dumps(packet) + "\r\n").encode("utf-8"))
                deadline = time.monotonic() + duration + 10
                while True:
                    response = reader.read(deadline)
                    if response.get("type") != "response" or response.get("request_id") != request_id:
                        continue
                    status = response.get("status")
                    mapping = {"ok": "completed", "canceled": "canceled",
                               "expired": "expired", "failure": "failed",
                               "error": "failed"}
                    return dict(result, status=mapping.get(status, "unknown")
                                if isinstance(status, str) else "unknown")
    except (OSError, ValueError, TypeError):
        return dict(result, status="unknown" if attempted else "failed")



def handle_request(raw):
    if not raw or len(raw) > MAX_REQUEST:
        return {"status": "rejected", "error": "invalid_request"}
    try:
        request = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeError):
        return {"status": "rejected", "error": "invalid_request"}
    if request == {"operation": "blue_test"}:
        return blue_test()
    if isinstance(request, dict) and request.get("operation") == "leds":
        if set(request) != {"operation", "colors", "duration"}:
            return {"status": "rejected", "error": "invalid_request"}
        try:
            uri = encode_leds(request["colors"], request["duration"])
        except ValueError:
            return {"status": "rejected", "error": "invalid_request"}
        return execute_leds(uri, request["duration"])
    if isinstance(request, dict) and request.get("operation") == "ears":
        if set(request) != {"operation", "left", "right", "duration"}:
            return {"status": "rejected", "error": "invalid_request"}
        try:
            uri = encode_ears(request["left"], request["right"], request["duration"])
        except ValueError:
            return {"status": "rejected", "error": "invalid_request"}
        return execute_leds(uri, request["duration"] + 3)
    if isinstance(request, dict) and request.get("operation") == "animate":
        if set(request) != {"operation", "animation", "duration"}:
            return {"status": "rejected", "error": "invalid_request"}
        try:
            uri, duration = encode_animation(request["animation"], request["duration"])
        except ValueError:
            return {"status": "rejected", "error": "invalid_request"}
        return execute_leds(uri, duration)
    if isinstance(request, dict) and request.get("operation") == "audio":
        if set(request) != {"operation", "token", "duration"}:
            return {"status": "rejected", "error": "invalid_request"}
        duration = request["duration"]
        if type(duration) not in (int, float) or not 0 < duration <= MAX_AUDIO_SECONDS:
            return {"status": "rejected", "error": "invalid_request"}
        token = request["token"]
        if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9_-]{43}", token):
            return {"status": "rejected", "error": "invalid_request"}
        try:
            url = audio_url(token)
        except (OSError, ValueError):
            return {"status": "rejected", "error": "audio_origin_unavailable"}
        return execute_sequence([{"audio": [url]}], duration + 10)
    if isinstance(request, dict) and request.get("operation") in ("verified_audio", "verified_expression"):
        expression = request["operation"] == "verified_expression"
        fields = {"operation", "token", "duration", "size", "sha256"}
        if expression:
            fields.update(("animation", "animation_duration"))
        if set(request) != fields:
            return {"status": "rejected", "error": "invalid_request"}
        duration, size, digest = request["duration"], request["size"], request["sha256"]
        if (type(duration) not in (int, float) or not 0 < duration <= MAX_AUDIO_SECONDS
                or type(size) is not int or not 1 <= size <= MAX_AUDIO_BYTES
                or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)):
            return {"status": "rejected", "error": "invalid_request"}
        if expression:
            try:
                choreography, total = encode_animation(request["animation"], request["animation_duration"])
            except (ValueError, TypeError, OverflowError):
                return {"status": "rejected", "error": "invalid_request"}
            if duration < total:
                return {"status": "rejected", "error": "invalid_request"}
        try:
            url = audio_url(request["token"])
        except (OSError, ValueError):
            return {"status": "rejected", "error": "audio_origin_unavailable"}
        if expression:
            return execute_verified_audio(url, duration, size, digest, choreography=choreography)
        return execute_verified_audio(url, duration, size, digest)
    if request != {"operation": "state"}:
        return {"status": "rejected", "error": "operation_not_allowed"}
    try:
        return {"status": "ok", "state": read_state()}
    except (OSError, ValueError):
        return {"status": "unavailable", "state": "unknown"}


def main():
    # SSH client sends one newline-terminated request, then closes stdin.
    raw = sys.stdin.buffer.readline(MAX_REQUEST + 1)
    result = handle_request(raw)
    print(json.dumps(result, separators=(",", ":")), flush=True)


if __name__ == "__main__":
    main()
