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


def story_keyframe_times(timeline: Timeline, shots: list[dict]) -> list[int]:
    """Show the approach, transition and settled pose around a narrated action."""
    top = [cue for cue in timeline.cues if cue.track == "top"]
    times = []
    for index, cue in enumerate(top):
        start = cue.start_ms
        end = top[index + 1].start_ms if index + 1 < len(top) else timeline.duration_ms
        shot = shots[index]
        moving = [o for o in shot.get("objects", []) if o.get("at")]
        beats = moving + [b for b in shot.get("beats", []) if b.get("action") in ("pose", "walk", "run")]
        phrase = beats[0]["at"].lower().split() if beats and beats[0].get("at") else []
        words = [w for c in timeline.cues if c.track == "bottom" and start <= c.start_ms < end for w in c.words]
        tokens = [w.text.strip(".,!?;:'\"").lower() for w in words]
        anchor = next((w.start_ms for k, w in enumerate(words) if phrase and tokens[k:k+len(phrase)] == phrase),
                      start + (end - start) // 3)
        times.extend(max(start, min(end - 1, t)) for t in (anchor - 150, anchor + 320, max(anchor + 950, start + (end-start)*4//5)))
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


STORY_CRITERIA = """- Verify each essential narrated object is identifiable in the artwork, in frame, and touching the hand or terrain when required. Check the change of position across frames.
- Watch for merged legs, floating feet, an unmotivated change of posture across a cut, or a gesture aimed at empty space.
- characters are missing, cut off, too small to read, or hidden behind scenery
- poses, facing, or expressions don't act out what the narration says in that section (e.g. someone should be kneeling, pointing, walking away)
- the framing is wrong for the moment (an emotional beat in a wide shot, an establishing moment in a close-up)
- consecutive shots look the same, or the setting doesn't match the story"""
EXPLAINER_CRITERIA = """- the frame looks empty, sparse, or unbalanced, or the main subject is too small to read on a phone
- on-screen text overlaps, is clipped, runs off the frame, or collides with the captions
- the template or icons don't match what the narration says in that section, or text repeats the narration
- two consecutive scenes look the same, or the visual story doesn't progress"""


def review_prompt(plan: dict, sections: str, count: int, criteria: str = "explainer") -> str:
    noun = "shot" if criteria == "story" else "scene"
    layout = ("three consecutive frames per shot around an action" if criteria == "story" else "one late frame per scene")
    return f"""You are reviewing keyframes from a 9:16 {"animated story" if criteria == "story" else "explainer video"} before it is rendered.
The image is a contact sheet of {count} frames, {layout}, ordered left-to-right then top-to-bottom ({noun} 1 is top-left).
The headline at the top and the caption at the bottom are added by the pipeline; judge them only for collisions with the artwork.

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
        times = story_keyframe_times(timeline, plan["shots"]) if criteria == "story" else keyframe_times(timeline)
        frames = capture_frames(html_path, timeline, times)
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
    if criteria == "story" and fixes:
        # Recheck only the shots the reviewer flagged, using the final accepted artwork.
        numbers = sorted({f["scene"] for f in fixes[:MAX_FIXES] if isinstance(f.get("scene"), int)
                          and 1 <= f["scene"] <= len(revised["shots"])})
        if numbers:
            times = story_keyframe_times(timeline, revised["shots"])
            selected = [t for n in numbers for t in times[(n-1)*3:n*3]]
            with tempfile.TemporaryDirectory() as temporary:
                work = Path(temporary)
                path = work / "animation.html"
                path.write_text(to_html(revised, duration_ms), encoding="utf-8")
                sheet = contact_sheet(capture_frames(path, timeline, selected), work)
            prompt = (f"Verify the final story artwork. Each group of three frames belongs to the next shot "
                      f"in this list: {numbers}. Compare the visible artwork with its narration. "
                      "List any essential object still missing or unreadable, an action without visible contact, "
                      "or a visibly broken pose. Give the original shot number and a short description. "
                      f"Return an empty issues array if these shots read clearly.\n{sections}")
            schema = {"type": "object", "properties": {"issues": {"type": "array", "items": {"type": "string"}}},
                      "required": ["issues"]}
            parts = [{"type": "text", "text": prompt}, {"type": "image", "mime_type": "image/jpeg",
                     "data": base64.b64encode(sheet).decode("ascii")}]
            try:
                report["issues"] = json.loads(ask(parts, schema))["issues"]
            except (ValueError, KeyError, RuntimeError):
                report["issues"] = [f"Check shots {', '.join(map(str, numbers))}. The final visual check was unavailable."]
    return revised, report
