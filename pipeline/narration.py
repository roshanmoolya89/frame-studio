"""Create one continuous voiceover and align generated cues to its spoken words."""

from __future__ import annotations

import array
import base64
import difflib
import hashlib
import fcntl
import tempfile
import shutil
import json
import math
import os
import re
import subprocess
import wave
from pathlib import Path
from types import SimpleNamespace

from .timeline import Cue, Timeline, Word, parse_json


MAX_READING_MS = 120_000


class ReadingLengthError(ValueError):
    """The source must change to fit the duration constraints."""


def _words(text: str) -> list[str]:
    return [word.casefold() for word in re.findall(r"[^\W_]+(?:'[^\W_]+)?", text)]


def _seconds(offset: str) -> float:
    return float(offset.removesuffix("s"))


def align_cues(bottom, spoken, audio_ms):
    """Align ordered token occurrences; keep uncertain cues at phrase precision."""
    expected = [w for cue in bottom for w in _words(cue.text)]
    recognized = []
    spans = []
    for item in spoken:
        for token in _words(item.text):
            recognized.append(token)
            spans.append((round(_seconds(item.start_offset) * 1000), round(_seconds(item.end_offset) * 1000)))
    matcher = difflib.SequenceMatcher(None, expected, recognized, autojunk=False)
    if not expected or not spans or matcher.ratio() < 0.85:
        raise ValueError("The voice recording differs substantially from the script. Review the reading.")
    tokens = [None] * len(expected)
    uncertain = set()
    for op, a, b, x, y in matcher.get_opcodes():
        if op == "equal":
            tokens[a:b] = spans[x:y]
            continue
        uncertain.update(range(a, b) if a < b else [max(0, min(a, len(tokens) - 1))])
        left = spans[x - 1][1] if x else 0
        right = spans[y][0] if y < len(spans) else audio_ms
        for i in range(a, b):
            tokens[i] = (
                left + (right - left) * (i - a) // (b - a),
                left + (right - left) * (i + 1 - a) // (b - a),
            )
    result = []
    cursor = 0
    for cue in bottom:
        start_index = cursor
        words = []
        prefix = []
        for word in cue.text.split():
            count = len(_words(word))
            if count:
                start, end = tokens[cursor][0], tokens[cursor + count - 1][1]
                words.append(Word(" ".join([*prefix, word]), start, max(start, end)))
                prefix.clear()
                cursor += count
            elif words:
                last = words.pop()
                words.append(Word(f"{last.text} {word}", last.start_ms, last.end_ms))
            else:
                prefix.append(word)
        if not words:
            raise ValueError(f"Cue {cue.id} has no speakable words.")
        phrase_only = any(i in uncertain for i in range(start_index, cursor))
        start = max(result[-1].end_ms if result else 0, words[0].start_ms)
        next_start = tokens[cursor][0] if cursor < len(tokens) else audio_ms
        end = max(start + 1, min(next_start, words[-1].end_ms + 80))
        timed = tuple(
            Word(w.text, min(end, max(start, w.start_ms)), min(end, max(start, w.end_ms))) for w in words
        )
        result.append(Cue(cue.id, "bottom", start, end, cue.text, () if phrase_only else timed, phrase_only))
    return result


def _check_length(duration, limit_ms):
    if duration > limit_ms:
        limit = "two" if limit_ms == MAX_READING_MS else f"{limit_ms / 60_000:g}"
        raise ReadingLengthError(f"The reading exceeds {limit} minutes. Split the source into two videos.")


def retime(timeline, timed_bottom, duration, limit_ms=MAX_READING_MS):
    _check_length(duration, limit_ms)
    bottom = [c for c in timeline.cues if c.track == "bottom"]
    top = [c for c in timeline.cues if c.track == "top"]
    starts = []
    for index, cue in enumerate(top):
        target = next(
            (i for i, c in enumerate(bottom) if cue.start_ms <= c.start_ms < cue.end_ms),
            min(index, len(bottom) - 1),
        )
        starts.append(max(starts[-1] + 1, timed_bottom[target].start_ms - 300) if starts else 0)
    ends = starts[1:] + [duration]
    headings = [Cue(c.id, c.track, a, b, c.text) for c, a, b in zip(top, starts, ends)]
    size = (timeline.width, timeline.height)
    return parse_json(Timeline(duration, *size, 30, tuple(headings + timed_bottom)).canonical_json(), size)


def local_reading(timeline, voice, job_dir, cache, rate, limit_ms=MAX_READING_MS):
    from .tts import synthesize, assemble_audio

    cursor = 200
    bottom, paths = [], {}
    for cue in (c for c in timeline.cues if c.track == "bottom"):
        path, length = synthesize(cue, voice, rate, cache)
        paths[cue.id] = path
        bottom.append(Cue(cue.id, "bottom", cursor, cursor + length, cue.text, phrase_only=True))
        cursor += length + 450
    result = retime(timeline, bottom, cursor + 400, limit_ms)
    job_dir.mkdir(parents=True, exist_ok=True)
    assemble_audio(result.cues, paths, result.duration_ms, job_dir / "narration.wav")
    return result


def _quietest(sound: array.array, channels: int, rate: int, start_ms: int, end_ms: int) -> int:
    """The frame in the middle of the quietest 40 ms, preferring the centre of the range when several are equally quiet."""
    size, middle = rate // 25, (start_ms + end_ms) // 2 * rate // 1000
    last = len(sound) // channels
    options = range(max(0, start_ms * rate // 1000), max(1, min(last, end_ms * rate // 1000) - size), rate // 100)
    # Loudness is rounded so that faint noise does not pull the cut towards a word.
    best = min(options, default=None, key=lambda at: (max(map(abs, sound[at * channels:(at + size) * channels:4]), default=0) // 200, abs(at + size // 2 - middle)))
    return min(last, max(0, middle)) if best is None else best + size // 2


def insert_pauses(timeline: Timeline, audio: Path | None, pauses: dict) -> Timeline:
    """Add silence after the named lines, in seconds, to the recording (if there is one) and the timeline that follows it."""
    lines = [cue for cue in timeline.cues if cue.track == "bottom"]
    gaps = {cue.id: round(float(pauses[cue.id]) * 1000) for cue in lines if pauses.get(cue.id)}
    if not gaps:
        return timeline
    if audio:
        with wave.open(str(audio)) as wav:
            params, sound = wav.getparams(), array.array("h", wav.readframes(wav.getnframes()))
        if params.sampwidth != 2:
            raise ValueError("The recording must be 16-bit audio.")
        channels, fade = params.nchannels, params.framerate // 200
    pieces, moved, shift, cut = [], [], 0, 0
    for index, cue in enumerate(lines):
        moved.append(Cue(cue.id, cue.track, cue.start_ms + shift, cue.end_ms + shift, cue.text,
                         tuple(Word(w.text, w.start_ms + shift, w.end_ms + shift) for w in cue.words), cue.phrase_only))
        gap = gaps.get(cue.id, 0)
        if not gap:
            continue
        shift += gap
        if not audio or index + 1 == len(lines):
            continue  # after the last line the picture simply holds longer
        # Cut at the quietest moment of the breath between two lines, because word times can be slightly off.
        # Both sides fade, so the silence starts without a click.
        spoken = cue.words[-1].end_ms if cue.words else cue.end_ms
        frame = _quietest(sound, channels, params.framerate, spoken - 80, lines[index + 1].start_ms + 80)
        for k in range(min(fade, frame - cut, len(sound) // channels - frame)):
            for channel in range(channels):
                for at in ((frame - 1 - k) * channels + channel, (frame + k) * channels + channel):
                    sound[at] = sound[at] * k // fade
        pieces += [sound[cut * channels:frame * channels], array.array("h", bytes(gap * params.framerate // 1000 * channels * 2))]
        cut = frame
    if audio:
        partial = audio.with_suffix(".partial.wav")
        with wave.open(str(partial), "wb") as wav:
            wav.setparams(params)
            for piece in [*pieces, sound[cut * channels:]]:
                wav.writeframes(piece.tobytes())
        partial.replace(audio)
    return Timeline(timeline.duration_ms + shift, timeline.width, timeline.height, timeline.fps, tuple(moved))


def create_narration(
    timeline: Timeline, voice: str, job_dir: Path, *, source=None, api_key=None, metrics=None,
    limit_ms=MAX_READING_MS, tail_ms=900
) -> Timeline:
    from google import genai

    bottom = [cue for cue in timeline.cues if cue.track == "bottom"]
    transcript = source if source is not None else " ".join(c.text for c in bottom)
    style = (
        "Read the supplied words verbatim. Respect line and stanza breaks. Use a natural, expressive reading."
        if source is not None
        else "Use a conversational documentary voice. Read adjacent caption fragments as one sentence."
    )
    key = api_key or os.environ["GEMINI_API_KEY"]
    model = os.environ.get("GEMINI_TTS_MODEL", "gemini-3.8-flash-tts")
    digest = hashlib.sha256(json.dumps([transcript, style, voice, model]).encode()).hexdigest()
    cache = job_dir.parent / ".voice-cache" / digest
    cache.mkdir(parents=True, exist_ok=True)
    job_dir.mkdir(parents=True, exist_ok=True)
    take = cache / "reading.wav"
    transcriber = os.environ.get("GEMINI_TRANSCRIBE_MODEL", "gemini-3.5-transcribe")
    marks = cache / (hashlib.sha256(transcriber.encode()).hexdigest() + ".json")
    counts = metrics if metrics is not None else {}
    client = genai.Client(api_key=key, http_options={"api_version": "v1beta", "timeout": 180_000})
    try:
        with (cache / "lock").open("a") as lock, tempfile.TemporaryDirectory(dir=cache) as tmp:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if not take.exists():
                counts["tts_calls"] = counts.get("tts_calls", 0) + 1
                response = client.interactions.create(
                    model=model,
                    input=[
                        {
                            "type": "user_input",
                            "content": [
                                {
                                    "type": "text",
                                    "text": transcript,
                                    "annotations": [{"type": "speech_metadata", "style": style}],
                                }
                            ],
                        }
                    ],
                    response_format={"type": "audio"},
                    generation_config={"speech_config": [{"voice": voice}]},
                )
                if not response.output_audio or not response.output_audio.data:
                    raise ValueError("The speech provider returned empty audio.")
                raw = Path(tmp) / "source.wav"
                raw.write_bytes(base64.b64decode(response.output_audio.data))
                normalized = Path(tmp) / "reading.wav"
                subprocess.run(
                    [
                        "ffmpeg",
                        "-y",
                        "-loglevel",
                        "error",
                        "-i",
                        str(raw),
                        "-ar",
                        "48000",
                        "-ac",
                        "2",
                        "-c:a",
                        "pcm_s16le",
                        str(normalized),
                    ],
                    check=True,
                    capture_output=True,
                    timeout=180,
                )
                normalized.replace(take)
            with wave.open(str(take)) as wav:
                audio_ms = round(wav.getnframes() * 1000 / wav.getframerate())
            if source is None and audio_ms < 42_000:
                raise ReadingLengthError("The adapted reading is under 42 seconds. Write a fuller script.")
            duration = (
                audio_ms + tail_ms
                if source is not None
                else max(45000, math.ceil((audio_ms + 900) / 1000) * 1000)
            )
            _check_length(duration, limit_ms)

            if marks.exists():
                annotations = json.loads(marks.read_text())
            else:
                counts["alignment_calls"] = counts.get("alignment_calls", 0) + 1
                upload = client.files.upload(file=str(take))
                aligned = client.interactions.create(
                    model=transcriber,
                    input=[{"type": "audio", "uri": upload.uri, "mime_type": upload.mime_type}],
                    generation_config={
                        "transcription_config": {
                            "mode": {"type": "verbatim", "timestamp_granularities": ["word"]}
                        }
                    },
                )
                annotations = [
                    dict(text=a.text, start_offset=a.start_offset, end_offset=a.end_offset)
                    for step in aligned.steps or []
                    for part in getattr(step, "content", []) or []
                    for a in getattr(part, "annotations", []) or []
                    if a.type == "word_info"
                ]
            cues = align_cues(bottom, [SimpleNamespace(**a) for a in annotations], audio_ms)
            result = retime(timeline, cues, duration, limit_ms)
            if not marks.exists():
                staging = Path(tmp) / "marks.json"
                staging.write_text(json.dumps(annotations))
                staging.replace(marks)
            shutil.copyfile(take, job_dir / "narration.wav")
            return result
    except ReadingLengthError:
        raise
    except Exception as error:
        raise ValueError(str(error).replace(key, "[redacted]")[:600]) from error
    finally:
        client.close()
