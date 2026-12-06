"""Encode bounded, LED and ear PyNab MTL choreographies; no hardware I/O."""
import base64
import re

PREFIX = "data:application/x-nabaztag-mtl-choreography;base64,"
# Anatomical left/right from Enki's own perspective.
LED_IDS = {"bottom": 0, "left": 1, "center": 2, "right": 3, "nose": 4}
MAX_DURATION = 60


def rgb(color):
    if not isinstance(color, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
        raise ValueError("Color must be #RRGGBB")
    return bytes.fromhex(color[1:])


def encode_leds(colors, duration):
    """Return a data URI for five explicit colors and 1-60 integer seconds."""
    if type(duration) is not int or not 1 <= duration <= MAX_DURATION:
        raise ValueError("Duration must be an integer from 1 to 60 seconds")
    if set(colors) != set(LED_IDS):
        raise ValueError("Exactly five named LED colors are required")
    values = {name: rgb(colors[name]) for name in LED_IDS}
    # MTL frame_duration 10 -> 100 ms per tick.
    data = bytearray((0, 1, 10))
    if len(set(values.values())) == 1:
        data.extend((0, 9))
        data.extend(next(iter(values.values())))
    else:
        for name, index in LED_IDS.items():
            # Opcode 7 consumes LED index, RGB, two unused bytes.
            data.extend((0, 7, index))
            data.extend(values[name])
            data.extend((0, 0))
    ticks = duration * 10
    # Delays are unsigned bytes; opcode 0 is a no-op.
    while ticks > 255:
        data.extend((255, 0))
        ticks -= 255
    data.extend((ticks, 9, 0, 0, 0))
    return PREFIX + base64.b64encode(data).decode("ascii")


# Anatomical left/right, verified on the physical rabbit.
EAR_IDS = {"right": 0, "left": 1}


def ear_position(angle):
    """Quantize an outward angle to the nearest calibrated motor step."""
    if type(angle) not in (int, float) or not 0 <= angle <= 90:
        raise ValueError("Ear angle must be between 0 and 90 degrees")
    return int(angle / 11.25 + 0.5)


def encode_ears(left, right, duration):
    """Hold both ears outward, then command their return to vertical."""
    if type(duration) is not int or not 1 <= duration <= MAX_DURATION:
        raise ValueError("Duration must be an integer from 1 to 60 seconds")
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
    # Allow time for the return movement, as in the physical test.
    data.extend((30, 0))
    return PREFIX + base64.b64encode(data).decode("ascii")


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
    return PREFIX + base64.b64encode(data).decode("ascii"), total / 10
