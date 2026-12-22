"""Build provisional cues from supplied words. The recording sets the final clock."""

from __future__ import annotations

import json
import math
import re
import textwrap

from .timeline import Cue, TimelineError, MAX_SPOKEN_CUES


def exact_manifest(source: str, duration_ms: int, video_format: str) -> str:
    phrases = []
    for line, text in enumerate(source.splitlines(), 1):
        parts = textwrap.wrap(text.strip(), width=60, break_long_words=False, break_on_hyphens=False)
        for part, phrase in enumerate(parts, 1):
            if len(phrase) > 60:
                raise TimelineError(f"Line {line} contains a word too long for the caption band.")
            phrases.append((f"line_{line}_{part}", phrase))
    if not phrases or len(phrases) > MAX_SPOKEN_CUES:
        raise TimelineError(f"Use between 1 and {MAX_SPOKEN_CUES} caption phrases per video.")
    cues = []
    group_size = max(3, math.ceil(len(phrases) / 6))
    for index, (ident, phrase) in enumerate(phrases):
        start = index * duration_ms // len(phrases)
        end = (index + 1) * duration_ms // len(phrases)
        if index % group_size == 0:
            heading = re.split(r"[,;.!?]", phrase, maxsplit=1)[0].strip() or phrase
            heading = textwrap.shorten(heading, width=34, placeholder="…")
            stop = min(index + group_size, len(phrases)) * duration_ms // len(phrases)
            cues.append(
                dict(Cue(f"shot_{index + 1}", "top", start, stop, heading).as_dict(), required_objects=[])
            )
        cues.append(Cue(ident, "bottom", start, end, phrase).as_dict())
    return json.dumps(
        {
            "schema_version": 1,
            "format": video_format,
            "cues": cues,
            "video": {"duration_ms": duration_ms, "width": 1080, "height": 1920, "fps": 30},
        }
    )
