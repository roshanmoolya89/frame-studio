from __future__ import annotations

import hashlib
import json
import math
import shutil
import subprocess
import time
from pathlib import Path

from .render import RenderError, render_video, validate_animation
from .timeline import Timeline, TimelineError, parse_inline, parse_sized
from .sound import MOODS, SoundError, mix_soundtrack
from .tts import TTSUnavailable, _wav_duration_ms, assemble_audio, available_voices, measure_cues, tts_engine


class PipelineError(RuntimeError):
    def __init__(self, message: str, report: dict | None = None):
        super().__init__(message)
        self.report = report or {"valid": False, "errors": [message]}


def _read_sources(html: str, script: str, script_format: str, job_dir: Path) -> tuple[Timeline, Path, dict]:
    if not isinstance(html, str) or not html.strip():
        raise PipelineError("Upload an HTML animation.")
    if not isinstance(script, str) or not script.strip():
        raise PipelineError("Enter cue data in JSON or Inline format.")
    try:
        timeline = parse_sized(script) if script_format == "json" else parse_inline(script)
    except TimelineError as error:
        raise PipelineError(str(error)) from error
    job_dir.mkdir(parents=True, exist_ok=True)
    html_path = job_dir / "animation.html"
    html_path.write_text(html, encoding="utf-8")
    (job_dir / "script.txt").write_text(script, encoding="utf-8")
    manifest = timeline.as_dict()
    manifest["source_sha256"] = {
        "html": hashlib.sha256(html.encode("utf-8")).hexdigest(),
        "script": hashlib.sha256(script.encode("utf-8")).hexdigest(),
    }
    manifest["pipeline"] = {"voice_engine": "TTS", "created_unix": int(time.time())}
    (job_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return timeline, html_path, manifest


def validate_job(html: str, script: str, script_format: str, voice: str, rate: int,
                 tail_margin_ms: int, job_dir: Path, cache_dir: Path) -> tuple[Timeline, Path, dict]:
    if not isinstance(rate, int) or isinstance(rate, bool) or not 80 <= rate <= 400:
        raise PipelineError("Speech rate must be an integer from 80 to 400 words per minute.")
    if not isinstance(tail_margin_ms, int) or isinstance(tail_margin_ms, bool) or not 0 <= tail_margin_ms <= 2000:
        raise PipelineError("Tail margin must be an integer from 0 to 2000 milliseconds.")
    if not isinstance(voice, str) or not voice:
        raise PipelineError("Select an available local voice.")
    try:
        engine = tts_engine()
        voices = available_voices(engine)
    except (TTSUnavailable, subprocess.SubprocessError) as error:
        raise PipelineError(str(error)) from error
    if voice not in voices:
        raise PipelineError(f"Voice {voice!r} is not available from the configured local speech engine.")
    timeline, html_path, manifest = _read_sources(html, script, script_format, job_dir)
    continuous_audio = job_dir / 'narration.wav'
    try:
        validate_animation(html_path, timeline)
        if continuous_audio.is_file():
            spoken_ms = _wav_duration_ms(continuous_audio)
            if spoken_ms > timeline.duration_ms:
                raise PipelineError('Continuous narration exceeds the video duration.')
            measurements = []
        else:
            measurements, _ = measure_cues(
                timeline.cues, voice, rate, tail_margin_ms, cache_dir, engine
            )
    except (RenderError, TTSUnavailable, subprocess.SubprocessError, OSError) as error:
        raise PipelineError(str(error)) from error
    for measurement in measurements:
        speech_ms = measurement["measured_ms"]
        measurement["words_per_minute"] = round(
            len(str(measurement["text"]).split()) * 60_000 / max(int(speech_ms), 1)
        )
    overflow = [item for item in measurements if item["overflow_ms"]]
    errors = [
        f"Cue {item['cue_id']} is {item['overflow_ms']} ms too long: "
        f"{item['measured_ms']} ms spoken, {item['available_ms']} ms available. "
        "Shorten or retime the cue; speech is never cut or sped up."
        for item in overflow
    ]
    report = {
        "valid": not errors,
        "errors": errors,
        "warnings": [],
        "timeline": manifest["cues"],
        "cue_measurements": measurements,
        "video": manifest["video"],
    }
    manifest["voice"] = {"engine": engine, "name": voice, "rate": rate}
    manifest["narration_mode"] = "continuous" if continuous_audio.is_file() else "cue_clips"
    manifest["tail_margin_ms"] = tail_margin_ms
    manifest["cue_measurements"] = measurements
    (job_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (job_dir / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    if errors:
        raise PipelineError("One or more spoken cues do not fit their allotted time.", report)
    return timeline, html_path, manifest


def _verify_output(path: Path, timeline: Timeline, ffprobe: str) -> None:
    result = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries",
         "stream=codec_name,codec_type,width,height,r_frame_rate,duration:format=duration",
         "-of", "json", str(path)],
        check=True, capture_output=True, text=True, timeout=30,
    )
    data = json.loads(result.stdout)
    video = next((stream for stream in data["streams"] if stream["codec_type"] == "video"), None)
    audio = next((stream for stream in data["streams"] if stream["codec_type"] == "audio"), None)
    if not video or (video["codec_name"], video["width"], video["height"], video["r_frame_rate"]) != (
        "h264", timeline.width, timeline.height, "30/1"
    ):
        raise PipelineError(f"Encoded video failed the required H.264, {timeline.width}x{timeline.height}, 30 fps check.")
    if not audio or audio["codec_name"] != "aac":
        raise PipelineError("Encoded audio failed the AAC verification.")
    if abs(float(video['duration']) - float(audio['duration'])) > 1 / timeline.fps + 0.000001:
        raise PipelineError("Encoded audio and video durations differ by more than one frame.")
    actual_ms = float(data["format"]["duration"]) * 1000
    if abs(actual_ms - timeline.duration_ms) > 1000 / timeline.fps + 25:
        raise PipelineError(
            f"Encoded duration {actual_ms:.0f} ms does not match manifest duration "
            f"{timeline.duration_ms} ms."
        )


def render_job(html: str, script: str, script_format: str, voice: str, rate: int,
               tail_margin_ms: int, job_dir: Path, cache_dir: Path, progress=None,
               music: str = "auto", sfx: bool = True, shot_cache: Path | None = None) -> dict:
    if music not in ("auto", "off", *MOODS):
        raise PipelineError(f"Music must be auto, off, or one of: {', '.join(MOODS)}.")
    timeline, html_path, manifest = validate_job(
        html, script, script_format, voice, rate, tail_margin_ms, job_dir, cache_dir
    )
    audio = job_dir / "narration.wav"
    if not audio.is_file():
        _, audio_paths = measure_cues(
            timeline.cues, voice, rate, tail_margin_ms, cache_dir,
            manifest["voice"]["engine"],
        )
    silent_video = job_dir / "silent.mp4"
    output = job_dir / "encoding.mp4"
    if shutil.disk_usage(job_dir).free < 2_000_000_000:
        raise PipelineError("At least 2 GB of free disk space is required for rendering.")
    try:
        if not audio.is_file():
            assemble_audio(timeline.cues, audio_paths, timeline.duration_ms, audio)
        cache_stats = None
        if shot_cache is not None:
            from .shot_cache import render_painted_cuts
            cache_stats = render_painted_cuts(html, html_path, timeline, manifest, silent_video, progress, shot_cache)
        events = [] if cache_stats is not None else render_video(html_path, timeline, manifest, silent_video, progress) or []
        soundtrack = job_dir / "soundtrack.wav"
        sound = mix_soundtrack(audio, timeline.duration_ms, soundtrack, events, music, bool(sfx), job_dir)
        ffmpeg = shutil.which("ffmpeg")
        ffprobe = shutil.which("ffprobe")
        if not ffmpeg or not ffprobe:
            raise PipelineError("FFmpeg and ffprobe are required to mux and verify the MP4.")
        duration = f"{timeline.duration_ms / 1000:.3f}"
        result = subprocess.run(
            [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(silent_video),
             "-i", str(soundtrack), "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
             "-c:a", "aac", "-b:a", "192k", "-t", duration, "-fs", "1073741824",
             "-movflags", "+faststart", str(output)],
            check=True, capture_output=True, text=True, timeout=1800,
        )
        _verify_output(output, timeline, ffprobe)
    except PipelineError:
        output.unlink(missing_ok=True)
        raise
    except (subprocess.SubprocessError, OSError, RenderError, SoundError, ValueError) as error:
        output.unlink(missing_ok=True)
        detail = getattr(error, "stderr", None)
        if isinstance(detail, bytes):
            detail = detail.decode(errors="replace")
        raise PipelineError(f"Render failed: {detail or error}") from error
    finally:
        audio.unlink(missing_ok=True)
        silent_video.unlink(missing_ok=True)
        (job_dir / "soundtrack.wav").unlink(missing_ok=True)
    report = json.loads((job_dir / "report.json").read_text(encoding="utf-8"))
    report.update({"valid": True, "status": "complete", "video": "video.mp4", "sound": sound})
    if cache_stats is not None:
        report["shot_cache"] = cache_stats
    manifest_path = job_dir / "manifest.json"
    stored = json.loads(manifest_path.read_text(encoding="utf-8"))
    stored["sound"] = sound
    manifest_path.write_text(json.dumps(stored, ensure_ascii=False, indent=2), encoding="utf-8")
    (job_dir / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    try:
        if progress:
            total = math.ceil(timeline.duration_ms * timeline.fps / 1000)
            progress(total, total)
        output.replace(job_dir / "video.mp4")
    finally:
        output.unlink(missing_ok=True)
    return report
