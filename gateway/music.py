"""Bounded original-composition encoder for General MIDI; no hardware I/O."""
import re
import struct

PPQ = 480
MAX_TRACKS = 8
MAX_NOTES = 1024
MAX_SECONDS = 60
# General MIDI Level 1, zero-based program numbers.
INSTRUMENTS = tuple("""
acoustic_grand_piano|bright_acoustic_piano|electric_grand_piano|honky_tonk_piano|electric_piano_1|electric_piano_2|harpsichord|clavinet
celesta|glockenspiel|music_box|vibraphone|marimba|xylophone|tubular_bells|dulcimer
drawbar_organ|percussive_organ|rock_organ|church_organ|reed_organ|accordion|harmonica|tango_accordion
acoustic_guitar_nylon|acoustic_guitar_steel|electric_guitar_jazz|electric_guitar_clean|electric_guitar_muted|overdriven_guitar|distortion_guitar|guitar_harmonics
acoustic_bass|electric_bass_finger|electric_bass_pick|fretless_bass|slap_bass_1|slap_bass_2|synth_bass_1|synth_bass_2
violin|viola|cello|contrabass|tremolo_strings|pizzicato_strings|orchestral_harp|timpani
string_ensemble_1|string_ensemble_2|synth_strings_1|synth_strings_2|choir_aahs|voice_oohs|synth_voice|orchestra_hit
trumpet|trombone|tuba|muted_trumpet|french_horn|brass_section|synth_brass_1|synth_brass_2
soprano_sax|alto_sax|tenor_sax|baritone_sax|oboe|english_horn|bassoon|clarinet
piccolo|flute|recorder|pan_flute|blown_bottle|shakuhachi|whistle|ocarina
lead_1_square|lead_2_sawtooth|lead_3_calliope|lead_4_chiff|lead_5_charang|lead_6_voice|lead_7_fifths|lead_8_bass_and_lead
pad_1_new_age|pad_2_warm|pad_3_polysynth|pad_4_choir|pad_5_bowed|pad_6_metallic|pad_7_halo|pad_8_sweep
fx_1_rain|fx_2_soundtrack|fx_3_crystal|fx_4_atmosphere|fx_5_brightness|fx_6_goblins|fx_7_echoes|fx_8_sci_fi
sitar|banjo|shamisen|koto|kalimba|bag_pipe|fiddle|shanai
tinkle_bell|agogo|steel_drums|woodblock|taiko_drum|melodic_tom|synth_drum|reverse_cymbal
guitar_fret_noise|breath_noise|seashore|bird_tweet|telephone_ring|helicopter|applause|gunshot
""".strip().replace("\n", "|").split("|"))
PROGRAMS = {name: index for index, name in enumerate(INSTRUMENTS)}


def note_number(note):
    if not isinstance(note, str):
        raise ValueError("Note must be a pitch name")
    match = re.fullmatch(r"([A-G])([#b]?)(-1|[0-9])", note)
    if not match:
        raise ValueError("Invalid pitch name")
    letter, accidental, octave = match.groups()
    pitch = 12 * (int(octave) + 1) + {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}[letter]
    pitch += {"": 0, "#": 1, "b": -1}[accidental]
    if not 0 <= pitch <= 127:
        raise ValueError("Pitch outside MIDI range")
    return pitch


def _beat_ticks(value, positive=False):
    if type(value) not in (int, float) or not 0 <= value <= 240:
        raise ValueError("Invalid beat or duration")
    ticks = round(value * PPQ)
    if abs(value * PPQ - ticks) > 1e-7 or (positive and ticks == 0):
        raise ValueError("Use positive note durations on the 1/480 beat grid")
    return ticks


def _vlq(value):
    result = [value & 127]
    while value >> 7:
        value >>= 7
        result.insert(0, (value & 127) | 128)
    return bytes(result)


def _track(events):
    data = bytearray()
    previous = 0
    for tick, _priority, event in sorted(events, key=lambda e: (e[0], e[1])):
        data.extend(_vlq(tick - previous))
        data.extend(event)
        previous = tick
    data.extend(b"\x00\xff\x2f\x00")
    return b"MTrk" + struct.pack(">I", len(data)) + data


def encode_music(composition):
    """Return (SMF format 1 bytes, nominal seconds). Accept only structured notes."""
    if not isinstance(composition, dict) or set(composition) != {"tempo", "tracks"}:
        raise ValueError("Expected tempo and tracks")
    tempo, tracks = composition["tempo"], composition["tracks"]
    if type(tempo) is not int or not 40 <= tempo <= 240:
        raise ValueError("Tempo must be an integer from 40 to 240")
    if not isinstance(tracks, list) or not 1 <= len(tracks) <= MAX_TRACKS:
        raise ValueError("Expected 1 to 8 tracks")
    micros = round(60_000_000 / tempo)
    chunks = [_track([(0, 0, b"\xff\x51\x03" + micros.to_bytes(3, "big"))])]
    count = 0
    final_tick = 0
    for channel, track in enumerate(tracks):
        if not isinstance(track, dict) or set(track) != {"instrument", "notes"}:
            raise ValueError("Expected instrument and notes")
        name, notes = track["instrument"], track["notes"]
        if not isinstance(name, str) or name not in PROGRAMS:
            raise ValueError("Unknown General MIDI instrument")
        if not isinstance(notes, list) or not notes:
            raise ValueError("Each track must contain notes")
        count += len(notes)
        if count > MAX_NOTES:
            raise ValueError("Too many notes")
        events = [(0, 0, bytes([0xc0 | channel, PROGRAMS[name]]))]
        intervals = {}
        for note in notes:
            if not isinstance(note, dict) or not {"beat", "note", "duration"} <= set(note) or set(note) - {"beat", "note", "duration", "velocity"}:
                raise ValueError("Invalid note")
            start = _beat_ticks(note["beat"])
            end = start + _beat_ticks(note["duration"], positive=True)
            pitch = note_number(note["note"])
            velocity = note.get("velocity", 80)
            if type(velocity) is not int or not 1 <= velocity <= 127:
                raise ValueError("Velocity must be an integer from 1 to 127")
            if end * micros > MAX_SECONDS * PPQ * 1_000_000:
                raise ValueError("Composition exceeds 60 seconds")
            final_tick = max(final_tick, end)
            intervals.setdefault(pitch, []).append((start, end))
            events.append((start, 2, bytes([0x90 | channel, pitch, velocity])))
            events.append((end, 1, bytes([0x80 | channel, pitch, 0])))
        for spans in intervals.values():
            spans.sort()
            # Compare adjacent intervals; the shifted list is one element shorter.
            if any(a[1] > b[0] for a, b in zip(spans, spans[1:], strict=False)):
                raise ValueError("Overlapping identical pitches on one track")
        chunks.append(_track(events))
    header = b"MThd" + struct.pack(">IHHH", 6, 1, len(chunks), PPQ)
    return header + b"".join(chunks), final_tick * micros / (PPQ * 1_000_000)
