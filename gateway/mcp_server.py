"""Local stdio and Streamable HTTP MCP adapter. All physical commands go through Enki Gateway."""
import sys
import argparse
import os
from dotenv import load_dotenv
import logging
from pathlib import Path
from typing import Annotated, Literal
import httpx
from pydantic import Field, AnyHttpUrl, BaseModel, ConfigDict
from music_models import MusicRequest, MusicalAccompaniment, MusicalTimeline
from mcp.server.auth.settings import AuthSettings
from mcp.server.fastmcp import FastMCP

BASE = Path(__file__).resolve().parent
GATEWAY = "http://127.0.0.1:8000"
logging.basicConfig(stream=sys.stderr, level=logging.WARNING)


async def enki_speak(
    text: Annotated[str, Field(min_length=1, max_length=2000)],
) -> dict:
    """Send a spoken message to the user's household through Enki, their
    physical Nabaztag rabbit. Use only when the user explicitly requests
    communication or speech through Enki.

    Act as a communication intermediary: when asked to notify, remind,
    inform or greet someone, compose a natural, self-contained message
    addressed to the intended recipients. Pass only the words Enki should
    pronounce, not the user's instruction. Adapt the wording, perspective
    and writing style to the recipients. Use French by default, as the
    speech engine uses a French voice. Identify the sender when relevant
    and known; do not invent facts, identities or commitments.

    For example, "Tell everyone through Enki that I'm coming home soon"
    becomes "[known sender's name] vous prévient qu'il rentre bientôt."
    If the sender's identity is unknown, avoid inventing a name.
    When explicitly asked for verbatim playback, preserve the exact words.
    For an unambiguous direct message, do not unnecessarily rewrite it.

    People nearby may hear the message. Do not include private contextual
    details that the user did not intend to communicate. The tool only
    accepts text and cannot control vocal emotion or intonation.
    A submitted status does not confirm physical playback or receipt.
    An unknown status means playback may have occurred; never retry
    automatically. Never claim that recipients heard or understood it.
    """
    if not text.strip():
        raise ValueError("Text must not be blank")
    return await call_gateway("/v1/speech", {"text": text})


async def call_gateway(endpoint: str, payload: dict) -> dict:
    try:
        key = (BASE / ".api-key").read_text().strip()
        if not key:
            raise OSError("Empty key")
    except OSError:
        raise RuntimeError("Local Gateway credentials unavailable") from None
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(600, connect=5), trust_env=False) as client:
            response = await client.post(
                GATEWAY + endpoint,
                headers={"Authorization": f"Bearer {key}"},
                json=payload,
            )
        if response.status_code != 200:
            raise RuntimeError(f"Gateway refused or failed (HTTP {response.status_code})")
        result = response.json()
        return {"status": result["status"], "message_id": result["message_id"],
                **({"detail": result["detail"]} if "detail" in result else {})}
    except (httpx.HTTPError, ValueError, KeyError):
        return {"status": "unknown", "detail": "Gateway response unavailable or invalid. The physical command may have occurred. Do not retry automatically."}


class StateResult(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    state: Literal["idle", "playing", "asleep", "interactive", "recording", "unknown"]
    available: bool
    commands_enabled: bool


async def enki_get_state() -> dict:
    """Read Enki's current functional state without waking it, speaking,
    moving ears or changing lights. Use when asked about availability or
    before a requested non-urgent physical action when useful.
    Idle means awake, asleep means sleeping, playing means busy.
    Available also includes Gateway reservation and local disable status.
    State may be cached for five seconds and is not a guarantee of future
    availability. If unknown or unavailable, do not claim readiness.
    This tool exposes no household audio, network or hardware diagnostics.
    """
    try:
        key = (BASE / ".api-key").read_text().strip()
        if not key:
            raise OSError("Empty key")
    except OSError:
        raise RuntimeError("Local Gateway credentials unavailable") from None
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(10, connect=2), trust_env=False) as client:
            response = await client.get(GATEWAY + "/v1/state",
                                        headers={"Authorization": f"Bearer {key}"})
        if response.status_code != 200:
            raise RuntimeError(f"Gateway refused or failed (HTTP {response.status_code})")
        result = StateResult.model_validate(response.json())
        return result.model_dump()
    except (httpx.HTTPError, ValueError):
        return {"state": "unknown", "available": False, "commands_enabled": None}


RGB = Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$", min_length=7, max_length=7)]
Angle = Annotated[float, Field(strict=True, ge=0, le=90, allow_inf_nan=False)]
Seconds = Annotated[int, Field(strict=True, ge=1, le=60)]
Text = Annotated[str, Field(min_length=1, max_length=2000)]


class AnimationEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    at: Annotated[float, Field(strict=True, ge=0, le=60, allow_inf_nan=False)]
    leds: Annotated[dict[Literal["all", "nose", "left", "center", "right", "bottom"], RGB], Field(min_length=1, max_length=5)] | None = None
    ears: Annotated[dict[Literal["left", "right"], Angle], Field(min_length=1, max_length=2)] | None = None


Timeline = Annotated[list[AnimationEvent], Field(min_length=1, max_length=120)]


async def enki_set_leds(nose: RGB, left: RGB, center: RGB, right: RGB,
                        bottom: RGB, duration: Seconds) -> dict:
    """Illuminate Enki's five LEDs without speech or ear movement. Use only
    when explicitly asked to control Enki or send a visual signal.
    Colors are #RRGGBB; #000000 is off. Left/right are Enki's own anatomical sides, not the observer's.
    Duration is 1-60 seconds. LEDs return to normal afterward.
    Submitted is not proof of physical execution. Never auto-retry unknown.
    """
    return await call_gateway("/v1/leds", {
        "nose": nose, "left": left, "center": center, "right": right,
        "bottom": bottom, "duration": duration,
    })


async def enki_move_ears(left: Angle, right: Angle, duration: Seconds) -> dict:
    """Move Enki's ears without speech or custom lighting. Use only when
    explicitly asked to control Enki. Left/right are Enki's own anatomical sides, not the observer's.
    For 'his left ear', use left, never right. Angles are outward: 0 vertical, 45 diagonal, 90 horizontal.
    Hold 1-60 seconds, then return to vertical. Submitted is not proof of
    physical execution. Never auto-retry unknown.
    """
    return await call_gateway("/v1/ears", {
        "left": left, "right": right, "duration": duration,
    })


async def enki_animate(
    duration: Annotated[float, Field(strict=True, ge=1, le=60, allow_inf_nan=False)],
    animation: Timeline,
) -> dict:
    """Perform a silent custom LED/ear timeline on Enki. Use only when the
    user explicitly requests control or a visual expression through Enki.
    Times are seconds, strictly increasing, on a 0.1-second grid and before
    duration. Each event changes LEDs and/or ears; omitted actuators retain
    their state. LED keys: all OR individual nose, left, center, right,
    bottom. Colors #RRGGBB. LED and ear left/right are Enki's own anatomical sides, not the observer's. Ear angles are 0-90 degrees
    outward. Leave at least two seconds between changes of each ear,
    including automatic return at duration. Ear animations include a
    ten-second stabilization tail. LEDs used are extinguished at the end.
    Use restrained animations, avoid rapid flashing. Submitted does not
    confirm execution; never auto-retry unknown.
    """
    return await call_gateway("/v1/animate", {
        "duration": duration,
        "animation": [event.model_dump(exclude_none=True) for event in animation],
    })


async def enki_play_music(composition: MusicRequest, musical_animation: MusicalTimeline | None = None) -> dict:
    """Play an original instrumental composition on Enki only when explicitly requested.
    Compose original music; do not reproduce existing copyrighted melodies.
    General MIDI instrument names are enumerated in the schema. Tempo 40-240 BPM,
    up to eight tracks and 1024 notes total, at most 60 seconds of music.
    Notes use scientific pitch names (C4 is middle C), beats from zero, positive
    durations in beats, velocity 1-127. Use simple fractions such as 0.25 or 0.5.
    Chords are simultaneous different pitches; identical pitches cannot overlap.
    Optional musical_animation uses beats relative to music start, strictly ordered
    after rounding to 0.1 seconds. Allow two seconds between movements of each ear,
    angles 0-90 outward, anatomical sides, restrained LEDs, no rapid flashing.
    Submitted is not proof of physical playback; never auto-retry unknown.
    """
    payload = composition.model_dump()
    if musical_animation is not None:
        payload["musical_animation"] = [event.model_dump(exclude_none=True) for event in musical_animation]
    return await call_gateway("/v1/music", payload)


async def enki_express(text: Text, animation: Timeline | None = None,
                       music: MusicalAccompaniment | None = None,
                       musical_animation: MusicalTimeline | None = None) -> dict:
    """Communicate an expressive spoken message through Enki, with a single
    synchronized LED and/or ear choreography. Use only when the user explicitly
    requests communication or an expression through Enki. For plain speech
    prefer enki_speak; choose this tool when animation suits the requested
    communication. Do not send separate physical commands for one expression.
    Optional music is an original composition, never a reproduction of existing copyrighted melodies.
    Placement intro, background (plays once under speech), or outro. Volume 0.05-1 is the explicit music amplitude gain in all placements, without additional background attenuation. Choose a level appropriate to the instruments and speech; 1.0 is unattenuated music gain, not a guarantee of equal perceived loudness.
    Use animation (seconds from whole audio start) OR musical_animation (beats
    from music start; requires music). At least animation or music is required.
    Music limits: 40-240 BPM, eight tracks, 1024 notes, 60 seconds. Musical events
    must occur within the composition and fit the 58-second active event window
    including any preceding speech. Use simple beat fractions.

    Compose a natural self-contained message addressed to the recipients,
    not the user's instruction. French by default; identify the sender when
    relevant and known, preserve verbatim wording if requested, never invent
    facts or disclose private details not intended for the household.
    Animations are visual, not control of vocal emotion or intonation.

    Event times are seconds from start, strictly increasing on a 0.1-second
    grid, at most 58 seconds. Each event changes LEDs and/or ears. Omitted
    actuators retain state. LEDs: all OR individual nose, left, center,
    right, bottom; colors #RRGGBB. LED and ear left/right are Enki's own anatomical sides, not the observer's.
    Ear angles are outward, 0-90 degrees. Allow at least two seconds between changes
    of the same ear. The Gateway calculates duration and resets touched
    actuators, adding silence if necessary for stabilization. Use a small
    number of meaningful events, gentle colors and restrained ear movement;
    avoid rapid flashing, and prefer speech alone for routine notifications.

    Submitted does not prove playback, physical movement or receipt.
    Unknown means the command may have occurred; never auto-retry.
    """
    if not text.strip():
        raise ValueError("Text must not be blank")
    payload = {"text": text}
    if animation is not None:
        payload["animation"] = [event.model_dump(exclude_none=True) for event in animation]
    if music is not None:
        payload["music"] = music.model_dump()
    if musical_animation is not None:
        payload["musical_animation"] = [event.model_dump(exclude_none=True) for event in musical_animation]
    return await call_gateway("/v1/express", payload)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--transport", choices=["stdio", "streamable-http"],
                        default="stdio")
    args = parser.parse_args()
    if args.transport == "streamable-http":
        load_dotenv(BASE / ".env", override=False)
        from auth_config import allowed_subjects
        from mcp_auth import KeycloakVerifier, ISSUER, RESOURCE
        try:
            subjects = allowed_subjects(os.getenv("ENKI_ALLOWED_SUB", ""),
                                        os.getenv("ENKI_ALLOWED_SUBS", ""))
        except ValueError:
            parser.error("Configure exactly one nonempty list of valid Keycloak user UUIDs")
        mcp = FastMCP("Enki", host="127.0.0.1", port=8001,
                      token_verifier=KeycloakVerifier(subjects),
                      auth=AuthSettings(issuer_url=AnyHttpUrl(ISSUER),
                                        resource_server_url=AnyHttpUrl(RESOURCE),
                                        validate_token_resource=False))
    else:
        mcp = FastMCP("Enki", host="127.0.0.1", port=8001)
    for tool in (enki_speak, enki_set_leds, enki_move_ears, enki_animate, enki_express, enki_play_music, enki_get_state):
        mcp.tool()(tool)
    mcp.run(transport=args.transport)
