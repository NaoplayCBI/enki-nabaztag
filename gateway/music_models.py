"""Shared musical request contracts for REST and MCP."""
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field
from music import MAX_TRACKS, MAX_NOTES, INSTRUMENTS

class MusicNote(BaseModel):
    model_config = ConfigDict(extra="forbid")
    beat: Annotated[float, Field(strict=True, ge=0, le=240, allow_inf_nan=False)]
    note: Annotated[str, Field(pattern=r"^[A-G][#b]?(-1|[0-9])$", max_length=4)]
    duration: Annotated[float, Field(strict=True, gt=0, le=240, allow_inf_nan=False)]
    velocity: Annotated[int, Field(strict=True, ge=1, le=127)] = 80


class MusicTrack(BaseModel):
    model_config = ConfigDict(extra="forbid")
    instrument: Literal[INSTRUMENTS]
    notes: Annotated[list[MusicNote], Field(min_length=1, max_length=MAX_NOTES)]


class MusicRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tempo: Annotated[int, Field(strict=True, ge=40, le=240)]
    tracks: Annotated[list[MusicTrack], Field(min_length=1, max_length=MAX_TRACKS)]


class MusicalAccompaniment(MusicRequest):
    placement: Literal["intro", "background", "outro"] = "background"
    volume: Annotated[float, Field(strict=True, ge=0.05, le=1, allow_inf_nan=False)] = 1.0


class MusicalEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    beat: Annotated[float, Field(strict=True, ge=0, le=240, allow_inf_nan=False)]
    leds: Annotated[dict[Literal["all", "nose", "left", "center", "right", "bottom"], Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$")]], Field(min_length=1, max_length=5)] | None = None
    ears: Annotated[dict[Literal["left", "right"], Annotated[float, Field(strict=True, ge=0, le=90, allow_inf_nan=False)]], Field(min_length=1, max_length=2)] | None = None


MusicalTimeline = Annotated[list[MusicalEvent], Field(min_length=1, max_length=120)]


def beat_events(events, tempo, offset=0.0):
    """Convert music-relative beats to the hardware's tenth-second grid."""
    result = []
    previous = -1
    for event in events:
        data = event.model_dump(exclude_none=True)
        seconds = round(offset + data.pop("beat") * 60 / tempo, 1)
        if seconds <= previous or seconds > 58:
            raise ValueError("Musical events must remain strictly ordered and within 58 seconds after quantization")
        previous = seconds
        result.append({"at": seconds, **data})
    return result
