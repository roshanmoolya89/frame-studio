from __future__ import annotations

from dataclasses import asdict, dataclass
from decimal import Decimal, InvalidOperation
import json
import re
from typing import Any


class TimelineError(ValueError):
    pass


@dataclass(frozen=True)
class Word:
    text: str
    start_ms: int
    end_ms: int


@dataclass(frozen=True)
class Cue:
    id: str
    track: str
    start_ms: int
    end_ms: int
    text: str
    words: tuple[Word, ...] = ()
    phrase_only: bool = False

    def as_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "id": self.id, "track": self.track, "start_ms": self.start_ms,
            "end_ms": self.end_ms, "text": self.text,
        }
        if self.phrase_only:
            data["phrase_only"] = True
        if self.words:
            data["words"] = [asdict(word) for word in self.words]
        return data


@dataclass(frozen=True)
class Timeline:
    duration_ms: int
    width: int
    height: int
    fps: int
    cues: tuple[Cue, ...]

    def as_dict(self) -> dict[str, Any]:
        return {
            "schema_version": 1,
            "video": {
                "duration_ms": self.duration_ms,
                "width": self.width,
                "height": self.height,
                "fps": self.fps,
            },
            "cues": [cue.as_dict() for cue in self.cues],
        }

    def canonical_json(self) -> str:
        return json.dumps(self.as_dict(), ensure_ascii=False, sort_keys=True, separators=(",", ":"))

    def active_cue(self, track: str, time_ms: float) -> Cue | None:
        return next(
            (cue for cue in self.cues if cue.track == track and cue.start_ms <= time_ms < cue.end_ms),
            None,
        )


VERTICAL, WIDE = (1080, 1920), (1920, 1080)


def parse_json(source: str, size: tuple[int, int] = VERTICAL) -> Timeline:
    try:
        raw = json.loads(source)
    except json.JSONDecodeError as error:
        raise TimelineError(f"JSON line {error.lineno}, column {error.colno}: {error.msg}") from error
    if not isinstance(raw, dict):
        raise TimelineError("JSON root must be an object.")
    if raw.get("schema_version") != 1:
        raise TimelineError("schema_version must be 1.")
    video = raw.get("video")
    if not isinstance(video, dict):
        raise TimelineError("video must be an object.")
    cues = raw.get("cues")
    if not isinstance(cues, list):
        raise TimelineError("cues must be an array.")
    parsed: list[Cue] = []
    for index, item in enumerate(cues, start=1):
        if not isinstance(item, dict):
            raise TimelineError(f"cue {index} must be an object.")
        parsed.append(Cue(
            id=item.get("id"),
            track=item.get("track"),
            start_ms=item.get("start_ms"),
            end_ms=item.get("end_ms"),
            text=item.get("text"),
            phrase_only=item.get("phrase_only") is True,
            words=_parse_words(item.get("words"), index),
        ))
    return _validate(video, parsed, size)


def parse_sized(source: str) -> Timeline:
    """Parse a timeline in either supported size: vertical, or wide when it declares 1920x1080."""
    try:
        video = json.loads(source)["video"]
        wide = (video["width"], video["height"]) == WIDE
    except (ValueError, KeyError, TypeError):
        wide = False
    return parse_json(source, WIDE if wide else VERTICAL)


MAX_WORDS_PER_CUE = 80


def _parse_words(raw: Any, index: int) -> tuple[Word, ...]:
    if raw is None:
        return ()
    if not isinstance(raw, list) or len(raw) > MAX_WORDS_PER_CUE:
        raise TimelineError(f"cue {index}: words must be an array of at most {MAX_WORDS_PER_CUE} items.")
    words = []
    for item in raw:
        if not isinstance(item, dict):
            raise TimelineError(f"cue {index}: each word must be an object.")
        text, start, end = item.get("text"), item.get("start_ms"), item.get("end_ms")
        if not isinstance(text, str) or not text.strip() or len(text) > 64:
            raise TimelineError(f"cue {index}: word text must be 1-64 characters.")
        if any(isinstance(v, bool) or not isinstance(v, int) for v in (start, end)):
            raise TimelineError(f"cue {index}: word times must be integers.")
        words.append(Word(text, start, end))
    return tuple(words)


_INLINE_ATTR = re.compile(r"([a-z_]+)=([^\s]+)")
_CUE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
MAX_CUES = 200
MAX_SPOKEN_CUES = 120


def _parse_time(value: str, line_number: int) -> int:
    try:
        number = Decimal(value)
    except InvalidOperation as error:
        raise TimelineError(f"line {line_number}: invalid time {value!r}.") from error
    if not number.is_finite() or number < 0 or number * 1000 != (number * 1000).to_integral_value():
        raise TimelineError(f"line {line_number}: time must be a non-negative number with at most 3 decimals.")
    return int(number * 1000)


def parse_inline(source: str) -> Timeline:
    video: dict[str, Any] | None = None
    cues: list[Cue] = []
    for line_number, raw_line in enumerate(source.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("@video "):
            if video is not None:
                raise TimelineError(f"line {line_number}: duplicate @video declaration.")
            attrs = dict(_INLINE_ATTR.findall(line[len("@video "):]))
            if len(attrs) != 4 or set(attrs) != {"duration", "width", "height", "fps"}:
                raise TimelineError(f"line {line_number}: @video requires duration, width, height, and fps.")
            try:
                video = {
                    "duration_ms": _parse_time(attrs["duration"], line_number),
                    "width": int(attrs["width"]),
                    "height": int(attrs["height"]),
                    "fps": int(attrs["fps"]),
                }
            except ValueError as error:
                if isinstance(error, TimelineError):
                    raise
                raise TimelineError(f"line {line_number}: width, height, and fps must be integers.") from error
            continue
        if line.startswith("@cue "):
            source_line = raw_line.lstrip()
            header, separator, text = source_line[len("@cue "):].partition("|")
            if not separator:
                raise TimelineError(f"line {line_number}: @cue is missing '| text'.")
            attrs = dict(_INLINE_ATTR.findall(header))
            if len(attrs) != 4 or set(attrs) != {"id", "track", "start", "end"}:
                raise TimelineError(f"line {line_number}: @cue requires id, track, start, and end.")
            cues.append(Cue(
                id=attrs["id"],
                track=attrs["track"],
                start_ms=_parse_time(attrs["start"], line_number),
                end_ms=_parse_time(attrs["end"], line_number),
                text=text[1:] if text.startswith(" ") else text,
            ))
            continue
        raise TimelineError(f"line {line_number}: expected @video or @cue.")
    if video is None:
        raise TimelineError("missing @video declaration.")
    return _validate(video, cues)


def _validate(video: dict[str, Any], cues: list[Cue], size: tuple[int, int] = VERTICAL) -> Timeline:
    required = ("duration_ms", "width", "height", "fps")
    for name in required:
        value = video.get(name)
        if isinstance(value, bool) or not isinstance(value, int):
            raise TimelineError(f"video.{name} must be an integer.")
    duration_ms = video["duration_ms"]
    if duration_ms <= 0:
        raise TimelineError("video.duration_ms must be positive.")
    if (video["width"], video["height"], video["fps"]) != (*size, 30):
        raise TimelineError(f"This pipeline supports only {size[0]}x{size[1]} at 30 fps.")
    if not cues:
        raise TimelineError("At least one cue is required.")
    if len(cues) > MAX_CUES:
        raise TimelineError(f"A timeline may contain at most {MAX_CUES} cues.")
    if sum(cue.track == "bottom" for cue in cues) > MAX_SPOKEN_CUES:
        raise TimelineError(f"A timeline may contain at most {MAX_SPOKEN_CUES} spoken cues.")

    ids: set[str] = set()
    for index, cue in enumerate(cues, start=1):
        if not isinstance(cue.id, str) or not _CUE_ID.fullmatch(cue.id):
            raise TimelineError(f"cue {index}: id must be 1-64 letters, digits, '_' or '-'.")
        if cue.id in ids:
            raise TimelineError(f"cue {cue.id}: duplicate id.")
        ids.add(cue.id)
        if cue.track not in ("top", "bottom"):
            raise TimelineError(f"cue {cue.id}: track must be 'top' or 'bottom'.")
        if isinstance(cue.start_ms, bool) or not isinstance(cue.start_ms, int):
            raise TimelineError(f"cue {cue.id}: start_ms must be an integer.")
        if isinstance(cue.end_ms, bool) or not isinstance(cue.end_ms, int):
            raise TimelineError(f"cue {cue.id}: end_ms must be an integer.")
        if not isinstance(cue.text, str) or not cue.text.strip():
            raise TimelineError(f"cue {cue.id}: text must not be empty.")
        if not 0 <= cue.start_ms < cue.end_ms <= duration_ms:
            raise TimelineError(f"cue {cue.id}: require 0 <= start_ms < end_ms <= video duration.")
        if cue.words:
            if cue.track != "bottom":
                raise TimelineError(f"cue {cue.id}: only spoken (bottom) cues may have word timings.")
            previous_start = cue.start_ms
            for word in cue.words:
                if not previous_start <= word.start_ms <= word.end_ms <= cue.end_ms:
                    raise TimelineError(f"cue {cue.id}: word timings must be ordered and inside the cue.")
                previous_start = word.start_ms

    ordered = tuple(sorted(cues, key=lambda cue: (cue.start_ms, cue.track, cue.id)))
    for track in ("top", "bottom"):
        previous: Cue | None = None
        for cue in (item for item in ordered if item.track == track):
            if previous is not None and cue.start_ms < previous.end_ms:
                raise TimelineError(f"cue {cue.id}: overlaps {track}-track cue {previous.id}.")
            previous = cue
    return Timeline(duration_ms, video["width"], video["height"], video["fps"], ordered)
