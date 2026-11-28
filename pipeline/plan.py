"""Scene plans: structured, template-based descriptions of an animation.

Gemini writes a plan (template + data per section); this module validates it
and turns it into an HTML page that calls FR.fromPlan() from the runtime.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache

from .runtime_assets import RUNTIME_DIR, RUNTIME_TAGS
from .timeline import Timeline

THEMES = ("midnight", "paper", "ember", "ocean", "forest", "mono")
MUSIC_MOODS = ("calm", "curious", "uplifting", "tense")
PLACEMENTS = ("right", "below", "left", "above", "inside")
TRANSITIONS = ("glide", "zoom", "dive", "whip", "cut")
TONES = ("accent", "accent-2", "accent-3")
MAX_SCENES = 30
MAX_CODE_CHARS = 12_000


@dataclass(frozen=True)
class TemplateSpec:
    use: str
    data: str
    items: tuple[int, int] = (0, 0)  # allowed item count (min, max); (0, 0) = items unused
    needs_value: bool = False


TEMPLATES: dict[str, TemplateSpec] = {
    "hero": TemplateSpec(
        "Opening or one big idea: a large orbiting icon badge.",
        "icon, heading (<=24 chars, optional), items (0-3 short chips, optional), at"),
    "process": TemplateSpec(
        "Ordered steps or a how-it-works sequence.",
        "items: [{label (<=22), detail (<=48, optional), icon, at}]", (2, 5)),
    "compare": TemplateSpec(
        "Two options, before/after, myth vs fact.",
        "left/right: {label (<=16), icon, points (0-3 strings <=34), tone, at}, divider ('VS' default, or e.g. '→')"),
    "stat": TemplateSpec(
        "One striking number (percent, count, money, distance).",
        "value, from (default 0), max (optional, fills the ring as value/max), prefix, suffix, decimals, heading (<=30, caption under the number), items (0-3 chips), tone, at",
        (0, 3), needs_value=True),
    "bars": TemplateSpec(
        "Comparing quantities across 2-6 categories.",
        "items: [{label (<=14), value, at}], prefix, suffix, decimals, highlight (index), heading (<=50)", (2, 6)),
    "timeline": TemplateSpec(
        "History, dates, milestones, phases over time.",
        "items: [{label (year/date <=10), detail (<=44), icon (optional), at}]", (2, 5)),
    "cycle": TemplateSpec(
        "A loop that repeats (water cycle, feedback loop, life cycle).",
        "items: [{label (<=16), icon, at}], heading (<=14, shown in the centre)", (3, 6)),
    "hub": TemplateSpec(
        "One central concept with related parts, causes, or examples.",
        "icon (centre), heading (<=28, below), items: [{label (<=16), icon, at}]", (2, 6)),
    "list": TemplateSpec(
        "Key points, tips, reasons, features.",
        "items: [{label (<=24), detail (<=50, optional), icon, at}]", (2, 4)),
    "chain": TemplateSpec(
        "Cause and effect, a chain reaction, a pipeline.",
        "items: [{label (<=22), detail (<=40, optional), icon, at}]", (2, 4)),
    "quote": TemplateSpec(
        "A memorable line, definition, or principle.",
        "quote (<=120 chars), author (optional), at"),
    "sizes": TemplateSpec(
        "Scale comparisons (planet sizes, populations, magnitudes).",
        "items: [{label (<=14), value, icon (optional), at}], prefix, suffix, decimals", (2, 5)),
    "custom": TemplateSpec(
        "Only when no template fits: a bespoke illustration you code with the scene API.",
        "code: JavaScript function body run as (s, data, FR) => { ... } using the runtime scene API"),
}

TEXT_LIMITS = {"label": 40, "detail": 80, "heading": 60, "quote": 160, "author": 60, "divider": 6}


class PlanError(ValueError):
    pass


@lru_cache(maxsize=1)
def icon_names() -> tuple[str, ...]:
    source = (RUNTIME_DIR / "icons.js").read_text(encoding="utf-8")
    return tuple(sorted(json.loads(source[source.index("FR_ICONS = ") + 11:source.rindex("; })")])))


def catalog() -> str:
    """Template reference for the planning prompt."""
    lines = []
    for name, spec in TEMPLATES.items():
        count = f" Items: {spec.items[0]}-{spec.items[1]}." if spec.items != (0, 0) else ""
        lines.append(f"- {name}: {spec.use} Data: {spec.data}.{count}")
    return "\n".join(lines)


def _number(value, path: str, errors: list[str]) -> None:
    if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float))):
        errors.append(f"{path} must be a number.")


def _texts(obj: dict, path: str, errors: list[str]) -> None:
    for key, limit in TEXT_LIMITS.items():
        value = obj.get(key)
        if value is None:
            continue
        if not isinstance(value, str):
            errors.append(f"{path}.{key} must be text.")
        elif len(value) > limit:
            errors.append(f"{path}.{key} is {len(value)} characters; keep it under {limit + 1}.")


def _icon(obj: dict, key: str = "icon") -> None:
    """Unknown icons fall back to a close match or a neutral one instead of failing."""
    name = obj.get(key)
    if name is None:
        return
    names = icon_names()
    if not isinstance(name, str) or name not in names:
        guess = str(name).lower().strip().replace(" ", "-") if name else ""
        match = next((n for n in names if guess and (n.startswith(guess) or guess.startswith(n))), None)
        obj[key] = match or "sparkles"


def validate_plan(plan: object, timeline: Timeline) -> dict:
    """Return a normalized plan or raise PlanError listing every problem."""
    if not isinstance(plan, dict):
        raise PlanError("Scene plan must be a JSON object.")
    errors: list[str] = []
    theme = plan.get("theme", "midnight")
    if theme not in THEMES:
        errors.append(f"theme must be one of {', '.join(THEMES)}.")
    accent = plan.get("accent") or (plan.get("palette") or {}).get("accent")
    if accent is not None and not (isinstance(accent, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", accent)):
        errors.append("accent must be a #rrggbb color.")
    scenes = plan.get("scenes")
    if not isinstance(scenes, list) or not 1 <= len(scenes) <= MAX_SCENES:
        raise PlanError(f"scenes must be a list of 1-{MAX_SCENES} scenes.")
    cue_ids = {cue.id for cue in timeline.cues}
    top_ids = [cue.id for cue in timeline.cues if cue.track == "top"]
    seen: set[str] = set()
    normalized = []
    for index, scene in enumerate(scenes, start=1):
        path = f"scene {index}"
        if not isinstance(scene, dict):
            errors.append(f"{path} must be an object.")
            continue
        scene = json.loads(json.dumps(scene))  # deep copy
        cue = scene.get("cue")
        if cue not in cue_ids:
            errors.append(f"{path}: cue {cue!r} is not in the timeline.")
        elif cue in seen:
            errors.append(f"{path}: cue {cue!r} is used by more than one scene.")
        seen.add(cue)
        template = scene.get("template")
        spec = TEMPLATES.get(template)
        if spec is None:
            errors.append(f"{path}: template must be one of {', '.join(TEMPLATES)}.")
            continue
        if scene.get("placement", "right") not in PLACEMENTS:
            errors.append(f"{path}: placement must be one of {', '.join(PLACEMENTS)}.")
        if index == 1 and scene.get("placement") == "inside":
            scene["placement"] = "right"
        if scene.get("transition") is not None and scene["transition"] not in TRANSITIONS:
            errors.append(f"{path}: transition must be one of {', '.join(TRANSITIONS)}.")
        data = scene.get("data") or {}
        if not isinstance(data, dict):
            errors.append(f"{path}.data must be an object.")
            continue
        _texts(data, f"{path}.data", errors)
        _icon(data)
        for key in ("value", "from", "max", "decimals", "highlight"):
            _number(data.get(key), f"{path}.data.{key}", errors)
        if data.get("tone") is not None and data["tone"] not in TONES:
            data["tone"] = "accent"
        if spec.needs_value and not isinstance(data.get("value"), (int, float)):
            errors.append(f"{path}: the {template} template needs a numeric data.value.")
        items = data.get("items")
        if items is not None and not isinstance(items, list):
            errors.append(f"{path}.data.items must be a list.")
            items = []
        items = items or []
        if spec.items != (0, 0) and not spec.items[0] <= len(items) <= spec.items[1]:
            errors.append(f"{path}: the {template} template needs {spec.items[0]}-{spec.items[1]} items, got {len(items)}.")
        for k, item in enumerate(items, start=1):
            if not isinstance(item, dict):
                errors.append(f"{path}.data.items[{k}] must be an object.")
                continue
            _texts(item, f"{path}.data.items[{k}]", errors)
            _icon(item)
            _number(item.get("value"), f"{path}.data.items[{k}].value", errors)
            if template in ("bars", "sizes") and not isinstance(item.get("value"), (int, float)):
                errors.append(f"{path}.data.items[{k}] needs a numeric value.")
            if item.get("tone") is not None and item["tone"] not in TONES:
                item["tone"] = None
        if template == "compare":
            for side in ("left", "right"):
                value = data.get(side)
                if not isinstance(value, dict) or not value.get("label"):
                    errors.append(f"{path}: compare needs data.{side} with a label.")
                    continue
                _texts(value, f"{path}.data.{side}", errors)
                _icon(value)
                points = value.get("points") or []
                if not isinstance(points, list) or len(points) > 3 or any(not isinstance(p, str) or len(p) > 50 for p in points):
                    errors.append(f"{path}.data.{side}.points must be up to 3 strings of at most 50 characters.")
        if template == "custom":
            code = scene.get("code")
            if not isinstance(code, str) or not code.strip() or len(code) > MAX_CODE_CHARS:
                errors.append(f"{path}: custom scenes need code under {MAX_CODE_CHARS} characters.")
        elif "code" in scene:
            scene.pop("code")
        scene["data"] = data
        normalized.append(scene)
    # Dives nest boards at ~1/5 scale; more than two levels deep turns parents into clutter.
    depth = 0
    for scene in normalized:
        depth = depth + 1 if scene.get("placement") == "inside" else 0
        if depth > 2:
            scene["placement"], depth = "right", 0
            if scene.get("transition") == "dive":
                scene["transition"] = "zoom"
    missing = [cue for cue in top_ids if cue not in seen]
    if missing:
        errors.append(f"Every top cue needs a scene; missing {', '.join(missing)}.")
    if errors:
        raise PlanError(" ".join(errors[:12]))
    music = plan.get("music") if plan.get("music") in MUSIC_MOODS else "curious"
    result = {"theme": theme, "music": music, "scenes": normalized, "thread": bool(plan.get("thread", True))}
    if accent:
        result["palette"] = {"accent": accent}
    return result


def plan_to_html(plan: dict, duration_ms: int, title: str = "Frame Studio animation") -> str:
    """Render a validated plan as an editable HTML page on the runtime."""
    data = json.dumps(plan, ensure_ascii=False, indent=2).replace("</", "<\\/")
    safe_title = re.sub(r"[<>&]", "", title)[:120]
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=1080, initial-scale=1">
<title>{safe_title}</title>
{RUNTIME_TAGS}
</head>
<body>
<script>
// Scene plan: edit templates, text, icons, placement, and transitions here.
const PLAN = {data};
window.animation = FR.fromPlan(PLAN, {int(duration_ms)}).animation;
</script>
</body>
</html>
"""
