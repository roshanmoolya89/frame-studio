from __future__ import annotations

from datetime import datetime, timezone
import json
import re
from pathlib import Path


_JOB_ID = re.compile(r"^[a-f0-9]{32}$")


def _read_json(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


def _entry(path: Path, *, item_id: str, title: str, kind: str, url: str,
           duration_ms: int | None = None, voice: str = "") -> dict[str, object]:
    stat = path.stat()
    return {
        "id": item_id,
        "title": title,
        "kind": kind,
        "url": url,
        "created_at": datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(),
        "duration_ms": duration_ms,
        "size_bytes": stat.st_size,
        "voice": voice,
    }


def list_videos(output_root: Path, pipeline_jobs: Path) -> list[dict[str, object]]:
    entries = []
    for path in output_root.glob("*.mp4"):
        if path.is_file():
            entries.append(_entry(
                path,
                item_id=f"converted-{path.name}",
                title=path.stem.replace("_", " "),
                kind="Converted video",
                url=f"/outputs/{path.name}",
            ))

    for job_dir in pipeline_jobs.iterdir():
        if not _JOB_ID.fullmatch(job_dir.name) or not job_dir.is_dir():
            continue
        video = job_dir / "video.mp4"
        if not video.is_file():
            continue
        manifest = _read_json(job_dir / "manifest.json")
        generation = _read_json(job_dir / "generation.json")
        brief = generation.get("brief")
        brief = brief if isinstance(brief, dict) else {}
        cues = manifest.get("cues")
        video_config = manifest.get("video")
        voice_config = manifest.get("voice")
        title = brief.get("topic") or "Generated animation"
        duration_ms = video_config.get("duration_ms") if isinstance(video_config, dict) else None
        if isinstance(duration_ms, bool) or not isinstance(duration_ms, int):
            duration_ms = None
        voice = voice_config.get("name", "") if isinstance(voice_config, dict) else ""
        entry = _entry(
            video,
            item_id=f"job-{job_dir.name}",
            title=title if isinstance(title, str) else "Generated animation",
            kind="LLM generated" if generation else "Narrated animation",
            url=f"/pipeline/jobs/{job_dir.name}/video.mp4",
            duration_ms=duration_ms,
            voice=voice if isinstance(voice, str) else "",
        )
        entry["cue_count"] = len(cues) if isinstance(cues, list) else 0
        animation = job_dir / "animation.html"
        manifest_path = job_dir / "manifest.json"
        if (animation.is_file() and not animation.is_symlink()
                and manifest_path.is_file() and not manifest_path.is_symlink()
                and isinstance(video_config, dict) and isinstance(cues, list)):
            entry["source_url"] = f"/pipeline/jobs/{job_dir.name}"
        entries.append(entry)

    entries.sort(key=lambda item: item["created_at"], reverse=True)
    return entries


def delete_video(output_root: Path, pipeline_jobs: Path, item_id: str) -> bool:
    if item_id.startswith("converted-"):
        filename = item_id.removeprefix("converted-")
        if not filename.endswith(".mp4") or Path(filename).name != filename:
            return False
        video = output_root / filename
    elif item_id.startswith("job-"):
        job_id = item_id.removeprefix("job-")
        if not _JOB_ID.fullmatch(job_id):
            return False
        job_dir = pipeline_jobs / job_id
        if job_dir.is_symlink() or not job_dir.is_dir():
            return False
        video = job_dir / "video.mp4"
    else:
        return False

    if not video.is_file():
        return False
    video.unlink()
    return True
