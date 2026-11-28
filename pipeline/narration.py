"""Create one continuous voiceover and align generated cues to its spoken words."""
from __future__ import annotations

import base64
import difflib
import json
import math
import os
import re
import subprocess
import wave
from pathlib import Path

from .timeline import Cue, Timeline, Word, parse_json


def _words(text: str) -> list[str]:
    return [word.casefold() for word in re.findall(r"[^\W_]+(?:'[^\W_]+)?", text)]


def _seconds(offset: str) -> float:
    return float(offset.removesuffix("s"))


def _word_timings(text: str, spoken: list, cursor: int, cue_start: int, cue_end: int,
                  lead_ms: int) -> tuple[Word, ...]:
    """Map each displayed word of a cue to its recognized spoken time, clamped to the cue."""
    words: list[Word] = []
    previous = cue_start
    for token in text.split():
        count = len(_words(token))
        if not count or not spoken:
            if words:  # punctuation-only token: attach it to the previous word
                last = words[-1]
                words[-1] = Word(f"{last.text} {token}", last.start_ms, last.end_ms)
            continue
        first = spoken[min(cursor, len(spoken) - 1)]
        last = spoken[min(cursor + count - 1, len(spoken) - 1)]
        start = min(max(previous, lead_ms + round(_seconds(first.start_offset) * 1000)), cue_end)
        end = min(max(start, lead_ms + round(_seconds(last.end_offset) * 1000)), cue_end)
        words.append(Word(token, start, end))
        previous = start
        cursor += count
    return tuple(words)


def create_narration(timeline: Timeline, voice: str, job_dir: Path) -> Timeline:
    from google import genai

    bottom = [cue for cue in timeline.cues if cue.track == "bottom"]
    if not bottom:
        raise ValueError("Generated narration needs at least one spoken cue.")
    transcript = " ".join(cue.text.strip() for cue in bottom)
    api_key = os.environ["GEMINI_API_KEY"].strip()
    job_dir.mkdir(parents=True, exist_ok=True)
    raw_path = job_dir / "narration-source.wav"
    audio_path = job_dir / "narration.wav"
    client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta", "timeout": 180_000})
    try:
        response = client.interactions.create(
            model=os.environ.get("GEMINI_TTS_MODEL", "gemini-3.8-flash-tts"),
            input=[{"type": "user_input", "content": [{"type": "text", "text": transcript,
                    "annotations": [{"type": "speech_metadata", "style":
                        "Natural, connected documentary narration. Let sentences flow together with brief, meaningful pauses."}]}]}],
            response_format={"type": "audio"},
            generation_config={"speech_config": [{"voice": voice}]},
        )
        if not response.output_audio or not response.output_audio.data:
            raise ValueError("Gemini returned no narration audio.")
        raw_path.write_bytes(base64.b64decode(response.output_audio.data))
        subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(raw_path),
                        "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(audio_path)],
                       check=True, capture_output=True, timeout=180)
        with wave.open(str(audio_path), "rb") as wav:
            audio_ms = round(wav.getnframes() * 1000 / wav.getframerate())
        if audio_ms < 42_000:
            raise ValueError(f"Narration is only {audio_ms / 1000:.1f} seconds. Write a fuller, connected story for the target length.")

        uploaded = client.files.upload(file=str(raw_path))
        aligned = client.interactions.create(
            model=os.environ.get("GEMINI_TRANSCRIBE_MODEL", "gemini-3.5-transcribe"),
            input=[{"type": "audio", "uri": uploaded.uri, "mime_type": uploaded.mime_type}],
            generation_config={"transcription_config": {"mode": {
                "type": "verbatim", "timestamp_granularities": ["word"]}}},
        )
    except Exception as error:
        audio_path.unlink(missing_ok=True)
        raise ValueError(f"Continuous narration failed: {str(error).replace(api_key, '[redacted]')[:500]}") from error
    finally:
        raw_path.unlink(missing_ok=True)
        client.close()

    spoken = []
    for step in aligned.steps or []:
        for content in getattr(step, "content", []) or []:
            spoken.extend(annotation for annotation in getattr(content, "annotations", []) or []
                          if getattr(annotation, "type", None) == "word_info")
    expected = _words(transcript)
    recognized = [word for annotation in spoken for word in _words(annotation.text)]
    if (not spoken or abs(len(spoken) - len(expected)) > 2 or
            difflib.SequenceMatcher(None, expected, recognized).ratio() < 0.85):
        audio_path.unlink(missing_ok=True)
        raise ValueError("Narration could not be aligned reliably with its script.")

    lead_ms = 0
    duration_ms = max(45_000, math.ceil((audio_ms + lead_ms + 900) / 1000) * 1000)
    if duration_ms > 120_000:
        audio_path.unlink(missing_ok=True)
        raise ValueError("Narration is longer than the two-minute video limit.")
    timed_bottom = []
    cursor = 0
    for index, cue in enumerate(bottom):
        count = len(_words(cue.text))
        first, last = spoken[cursor], spoken[min(cursor + count - 1, len(spoken) - 1)]
        start = lead_ms + round(_seconds(first.start_offset) * 1000)
        end = lead_ms + round(_seconds(last.end_offset) * 1000) + 80
        if index + 1 < len(bottom) and cursor + count < len(spoken):
            next_start = lead_ms + round(_seconds(spoken[cursor + count].start_offset) * 1000)
            end = min(end, next_start)
        end = max(start + 1, end)
        timed_bottom.append(Cue(cue.id, cue.track, start, end, cue.text,
                                _word_timings(cue.text, spoken, cursor, start, end, lead_ms)))
        cursor += count

    top = [cue for cue in timeline.cues if cue.track == "top"]
    timed_top = []
    for index, cue in enumerate(top):
        first_bottom = next((i for i, spoken_cue in enumerate(bottom)
                             if cue.start_ms <= spoken_cue.start_ms < cue.end_ms),
                            min(index, len(bottom) - 1))
        start = 0 if index == 0 else max(timed_top[-1].start_ms + 1,
                                         timed_bottom[first_bottom].start_ms - 300)
        timed_top.append(Cue(cue.id, cue.track, start, duration_ms, cue.text))
    for index in range(len(timed_top) - 1):
        cue = timed_top[index]
        timed_top[index] = Cue(cue.id, cue.track, cue.start_ms,
                               max(cue.start_ms + 1, timed_top[index + 1].start_ms), cue.text)

    data = {"schema_version": 1,
            "video": {"duration_ms": duration_ms, "width": 1080, "height": 1920, "fps": 30},
            "cues": [cue.as_dict() for cue in timed_top + timed_bottom]}
    return parse_json(json.dumps(data))
