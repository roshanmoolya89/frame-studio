"""Vision review: render a keyframe per scene, let Gemini critique the contact sheet,
and apply its scene-level fixes when they validate. Never makes a plan worse:
any failure keeps the original plan."""
from __future__ import annotations

import base64
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Callable

from .plan import PlanError, plan_to_html, validate_plan
from .render import capture_frames
from .timeline import Timeline

MAX_FIXES = 4
SHEET_COLUMNS = 6


def keyframe_times(timeline: Timeline) -> list[int]:
    """One moment per section, late enough that its beats have appeared."""
    top = [cue for cue in timeline.cues if cue.track == "top"]
    times = []
    for index, cue in enumerate(top):
        end = top[index + 1].start_ms if index + 1 < len(top) else timeline.duration_ms
        times.append(min(timeline.duration_ms - 1, round(cue.start_ms + (end - cue.start_ms) * 0.8)))
    return times


def contact_sheet(frames: list[bytes], work: Path) -> bytes:
    """Tile keyframes left-to-right, top-to-bottom into one JPEG."""
    for index, frame in enumerate(frames):
        (work / f"k{index:03d}.png").write_bytes(frame)
    columns = min(SHEET_COLUMNS, len(frames))
    rows = -(-len(frames) // columns)
    sheet = work / "sheet.jpg"
    subprocess.run([shutil.which("ffmpeg") or "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-framerate", "1", "-i", str(work / "k%03d.png"),
                    "-vf", f"scale=360:640,tile={columns}x{rows}:padding=12:margin=12:color=0x808080",
                    "-frames:v", "1", "-q:v", "3", str(sheet)],
                   check=True, capture_output=True, timeout=120)
    return sheet.read_bytes()


STORY_CRITERIA = """- characters are missing, cut off, too small to read, or hidden behind scenery
- poses, facing, or expressions don't act out what the narration says in that section (e.g. someone should be kneeling, pointing, walking away)
- the framing is wrong for the moment (an emotional beat in a wide shot, an establishing moment in a close-up)
- consecutive shots look the same, or the setting doesn't match the story"""
EXPLAINER_CRITERIA = """- the frame looks empty, sparse, or unbalanced, or the main subject is too small to read on a phone
- on-screen text overlaps, is clipped, runs off the frame, or collides with the captions
- the template or icons don't match what the narration says in that section, or text repeats the narration
- two consecutive scenes look the same, or the visual story doesn't progress"""


def review_prompt(plan: dict, sections: str, count: int, criteria: str = "explainer") -> str:
    noun = "shot" if criteria == "story" else "scene"
    return f"""You are reviewing keyframes from a 9:16 {"animated story" if criteria == "story" else "explainer video"} before it is rendered.
The image is a contact sheet of {count} frames, one per {noun}, ordered left-to-right then top-to-bottom ({noun} 1 is top-left).
Each frame shows the {noun} late in its section. The headline at the top and the caption at the bottom are added by the pipeline; judge them only for collisions with the artwork.

Find real problems only, for at most {MAX_FIXES} {noun}s:
{STORY_CRITERIA if criteria == "story" else EXPLAINER_CRITERIA}
For each problem {noun} return its number as "scene" and a complete revised {noun} object (same cue, same JSON shape as the plan) that fixes it.
Return an empty "fixes" list if every scene works.

Plan:
{json.dumps(plan, ensure_ascii=False)}

Sections (cue id, time range, headline, narration):
{sections}
"""


def review_plan(plan: dict, timeline: Timeline, duration_ms: int, sections: str,
                ask: Callable[[list, dict], str], scene_schema: dict, items_key: str = "scenes",
                to_html: Callable = plan_to_html, validate: Callable = validate_plan,
                criteria: str = "explainer") -> tuple[dict, dict]:
    """Return (plan, report). `ask(input_parts, schema)` calls the vision model and returns JSON text."""
    report: dict = {"reviewed": False, "applied": [], "rejected": []}
    with tempfile.TemporaryDirectory() as temporary:
        work = Path(temporary)
        html_path = work / "animation.html"
        html_path.write_text(to_html(plan, duration_ms), encoding="utf-8")
        frames = capture_frames(html_path, timeline, keyframe_times(timeline))
        sheet = contact_sheet(frames, work)
    schema = {"type": "object", "properties": {
        "fixes": {"type": "array", "items": {"type": "object", "properties": {
            "scene": {"type": "integer"}, "problem": {"type": "string"}, "revised": scene_schema},
            "required": ["scene", "problem", "revised"]}}},
        "required": ["fixes"]}
    raw = ask([{"type": "text", "text": review_prompt(plan, sections, len(frames), criteria)},
               {"type": "image", "data": base64.b64encode(sheet).decode("ascii"), "mime_type": "image/jpeg"}],
              schema)
    fixes = json.loads(raw).get("fixes") or []
    report["reviewed"] = True
    revised = json.loads(json.dumps(plan))
    for fix in fixes[:MAX_FIXES]:
        index = fix.get("scene")
        items = revised[items_key]
        if not isinstance(index, int) or not 1 <= index <= len(items):
            continue
        candidate = dict(fix.get("revised") or {}, cue=items[index - 1]["cue"])
        trial = dict(revised, **{items_key: [*items[:index - 1], candidate, *items[index:]]})
        try:
            revised = validate(trial, timeline)
            report["applied"].append({"scene": index, "problem": str(fix.get("problem", ""))[:300]})
        except PlanError as error:
            report["rejected"].append({"scene": index, "problem": str(fix.get("problem", ""))[:300],
                                       "reason": str(error)[:300]})
    return revised, report
