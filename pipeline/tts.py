from __future__ import annotations

import hashlib
import base64
import json
import os
import re
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path

from .timeline import Cue


class TTSUnavailable(RuntimeError):
    pass


SAMPLE_RATE = 48_000


def tts_engine() -> str:
    configured = os.environ.get("TTS_ENGINE", "auto").lower()
    if configured not in ("auto", "say", "espeak-ng", "gemini"):
        raise TTSUnavailable("TTS_ENGINE must be 'auto', 'say', 'espeak-ng', or 'gemini'.")
    if configured == "gemini" or (configured == "auto" and os.environ.get("GEMINI_API_KEY", "").strip()):
        if not os.environ.get("GEMINI_API_KEY", "").strip():
            raise TTSUnavailable("Gemini narration requires GEMINI_API_KEY.")
        return "gemini"
    if configured != "auto":
        executable = "say" if configured == "say" else "espeak-ng"
        if shutil.which(executable):
            return configured
        raise TTSUnavailable(f"Configured local speech engine {executable!r} is not installed.")
    if shutil.which("say"):
        return "say"
    if shutil.which("espeak-ng"):
        return "espeak-ng"
    raise TTSUnavailable("Install macOS 'say' or the local 'espeak-ng' speech engine.")


def _parse_espeak_voices(output: str) -> list[tuple[str, str]]:
    voices = []
    for line in output.splitlines():
        columns = line.split()
        if len(columns) >= 5 and columns[0].isdigit():
            voices.append((columns[3].replace("_", " "), columns[1]))
    return sorted(set(voices), key=lambda voice: voice[0].casefold())


def _parse_say_voices(output: str) -> list[str]:
    voices = []
    for line in output.splitlines():
        prefix = line.split("#", 1)[0].strip()
        match = re.match(r"^(.*?)\s{2,}\S+$", prefix)
        if match and match.group(1).strip():
            voices.append(match.group(1).strip())
    return sorted(set(voices), key=str.casefold)


def available_voices(engine: str | None = None) -> list[str]:
    return [voice["id"] for voice in voice_options(engine)]


def voice_options(engine: str | None = None) -> list[dict[str, str]]:
    engine = engine or tts_engine()
    if engine == "gemini":
        return [{"id": name, "label": f"{name} · Gemini"} for name in ("Kore", "Puck", "Aoede", "Charon", "Zephyr")]
    executable = shutil.which("say" if engine == "say" else "espeak-ng")
    if not executable:
        raise TTSUnavailable(f"The local {engine} speech engine is not installed.")
    if engine == "say":
        result = subprocess.run([executable, "-v", "?"], check=True, capture_output=True, text=True, timeout=15)
        voices = _parse_say_voices(result.stdout)
        return [{"id": voice, "label": voice} for voice in voices]
    result = subprocess.run(
        [executable, "--voices"], check=True, capture_output=True, text=True, timeout=15
    )
    voices = _parse_espeak_voices(result.stdout)
    if not voices:
        raise TTSUnavailable("eSpeak NG did not report any installed voices.")
    return [{"id": voice_id, "label": f"{label} ({voice_id})"} for label, voice_id in voices]


def _wav_duration_ms(path: Path) -> int:
    with wave.open(str(path), "rb") as audio:
        if audio.getframerate() != SAMPLE_RATE or audio.getsampwidth() != 2 or audio.getnchannels() != 2:
            raise RuntimeError(f"Unexpected PCM format in {path.name}.")
        return round(audio.getnframes() * 1000 / SAMPLE_RATE)


def synthesize(cue: Cue, voice: str, rate: int, cache_dir: Path,
               engine: str | None = None) -> tuple[Path, int]:
    engine = engine or tts_engine()
    executable = None if engine == "gemini" else shutil.which("say" if engine == "say" else "espeak-ng")
    ffmpeg = shutil.which("ffmpeg")
    if engine != "gemini" and not executable:
        raise TTSUnavailable(f"The local {engine} speech engine is not installed.")
    if not ffmpeg:
        raise TTSUnavailable("FFmpeg is required to convert local speech to 48 kHz PCM. Install it and try again.")
    cache_dir.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(json.dumps(
        {"text": cue.text, "voice": voice, "rate": rate, "engine": engine,
         "model": os.environ.get("GEMINI_TTS_MODEL", "gemini-3.8-flash-tts") if engine == "gemini" else ""},
        ensure_ascii=False, sort_keys=True
    ).encode()).hexdigest()
    cached = cache_dir / f"{key}.wav"
    if not cached.exists():
        with tempfile.TemporaryDirectory(dir=cache_dir) as temporary:
            source = Path(temporary) / ("speech.aiff" if engine == "say" else "speech.wav")
            if engine == "gemini":
                api_key = os.environ.get("GEMINI_API_KEY", "").strip()
                try:
                    from google import genai
                    client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta", "timeout": 90_000})
                    try:
                        response = client.interactions.create(
                            model=os.environ.get("GEMINI_TTS_MODEL", "gemini-3.8-flash-tts"),
                            input=[{"type": "user_input", "content": [{"type": "text", "text": cue.text,
                                    "annotations": [{"type": "speech_metadata", "style":
                                        "Warm, clear, natural explainer narration with conversational pacing."}]}]}],
                            response_format={"type": "audio"},
                            generation_config={"speech_config": [{"voice": voice}]},
                        )
                        audio = response.output_audio
                        if not audio or not audio.data:
                            raise TTSUnavailable(f"Gemini returned no narration for cue {cue.id}.")
                        source.write_bytes(base64.b64decode(audio.data))
                    finally:
                        client.close()
                except Exception as error:
                    raise TTSUnavailable(f"Gemini narration failed for cue {cue.id}: {str(error).replace(api_key, '[redacted]')[:500]}") from error
            elif engine == "say":
                subprocess.run(
                    [executable, "-v", voice, "-r", str(rate), "-o", str(source), "--", cue.text],
                    check=True, capture_output=True, timeout=180,
                )
            else:
                subprocess.run(
                    [executable, "-v", voice, "-s", str(rate), "-w", str(source), "--stdin"],
                    input=cue.text, check=True, capture_output=True, text=True, timeout=180,
                )
            normalized = Path(temporary) / "normalized.wav"
            subprocess.run(
                [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(source),
                 "-ar", str(SAMPLE_RATE), "-ac", "2", "-c:a", "pcm_s16le", str(normalized)],
                check=True, capture_output=True, timeout=180,
            )
            _wav_duration_ms(normalized)
            shutil.copyfile(normalized, cached)
    return cached, _wav_duration_ms(cached)


def measure_cues(cues: tuple[Cue, ...], voice: str, rate: int, tail_margin_ms: int,
                 cache_dir: Path, engine: str | None = None) -> tuple[list[dict[str, object]], dict[str, Path]]:
    measurements = []
    audio_paths: dict[str, Path] = {}
    for cue in cues:
        if cue.track != "bottom":
            continue
        path, duration_ms = synthesize(cue, voice, rate, cache_dir, engine)
        available_ms = cue.end_ms - cue.start_ms - tail_margin_ms
        measurements.append({
            "cue_id": cue.id,
            "text": cue.text,
            "start_ms": cue.start_ms,
            "end_ms": cue.end_ms,
            "available_ms": available_ms,
            "measured_ms": duration_ms,
            "overflow_ms": max(0, duration_ms - available_ms),
        })
        audio_paths[cue.id] = path
    return measurements, audio_paths


def assemble_audio(cues: tuple[Cue, ...], audio_paths: dict[str, Path], duration_ms: int,
                   destination: Path) -> None:
    total_frames = duration_ms * SAMPLE_RATE // 1000
    written = 0
    silence = bytes(48_000 * 4)
    with wave.open(str(destination), "wb") as output:
        output.setnchannels(2)
        output.setsampwidth(2)
        output.setframerate(SAMPLE_RATE)
        for cue in (item for item in cues if item.track == "bottom"):
            start_frame = cue.start_ms * SAMPLE_RATE // 1000
            if start_frame < written:
                raise ValueError(f"Audio overlap before cue {cue.id}.")
            gap = start_frame - written
            while gap:
                count = min(gap, SAMPLE_RATE)
                output.writeframesraw(silence[:count * 4])
                gap -= count
                written += count
            with wave.open(str(audio_paths[cue.id]), "rb") as source:
                frames = source.getnframes()
                if written + frames > total_frames:
                    raise ValueError(f"Audio for cue {cue.id} exceeds the video duration.")
                remaining = frames
                while remaining:
                    count = min(remaining, SAMPLE_RATE)
                    output.writeframesraw(source.readframes(count))
                    remaining -= count
                    written += count
        gap = total_frames - written
        while gap:
            count = min(gap, SAMPLE_RATE)
            output.writeframesraw(silence[:count * 4])
            gap -= count
