"""Story plans: a cast, a set of locations, and one shot per section, acted out by
the story runtime (pipeline/runtime/story.js, FR.story). Used for narratives —
parables, koans, myths, fables — instead of the explainer templates."""
from __future__ import annotations

import json
import re

from .plan import PlanError
from .runtime_assets import RUNTIME_TAGS
from .timeline import Timeline

LOOKS = ("storybook", "ink", "silhouette")
BUILDS = ("adult", "child", "elder", "tall", "strong")
SKINS = ("light", "medium", "tan", "dark", "deep")
OUTFITS = ("saffron", "crimson", "indigo", "jade", "white", "brown", "black", "gold", "sky", "grey", "purple", "green")
GARMENTS = ("robe", "tunic", "dress", "armor")
HAIRS = ("bald", "short", "long", "bun", "topknot", "hood", "hat", "crown", "helmet", "veil")
HAIR_COLORS = ("black", "brown", "grey", "white", "red", "blonde")
PROPS = ("none", "staff", "spear", "sword", "lantern", "bowl", "book", "basket", "flower")
KINDS = ("weeds", "field", "forest", "village", "temple", "mountain", "river", "sea", "desert", "cave", "palace", "road", "garden")
TIMES = ("dawn", "day", "dusk", "night")
WEATHER = ("clear", "rain", "snow", "fog", "wind")
FRAMINGS = ("wide", "medium", "close")
POSES = ("stand", "point", "wave", "think", "arms_up", "reach", "bow", "pray", "kneel", "sit", "meditate", "crouch",
         "look_up", "sad", "carry", "laugh", "strike", "defend", "lie", "listen", "beckon")
FACINGS = ("left", "right")
EXPRESSIONS = ("calm", "happy", "laughing", "sad", "angry", "surprised", "worried", "peaceful", "eyes_closed")
ACTIONS = ("walk", "run", "pose", "turn", "expression")
TRANSITIONS = ("glide", "fade", "cut", "zoom", "whip")
MUSIC = ("calm", "curious", "uplifting", "tense")
MAX_CAST, MAX_LOCATIONS, MAX_SHOTS, MAX_BEATS = 6, 8, 30, 6
_ID = re.compile(r"^[a-z][a-z0-9_]{0,23}$")


def catalog() -> str:
    return f"""Looks: storybook (warm colour picture book), ink (sumi-e brush on paper: koans, zen, poetry), silhouette (dark figures against glowing skies: myths, legends, epics).
Cast fields: id (lowercase), name, build {BUILDS}, skin {SKINS}, outfit colour {OUTFITS}, garment {GARMENTS}, hair/headwear {HAIRS}, hair_color {HAIR_COLORS}, beard (bool), prop {PROPS}.
Location fields: id, kind {KINDS}, time {TIMES}, weather {WEATHER}. Each location is a stretch of one continuous landscape; reuse a location id to return to it.
Shot fields: cue, location, framing {FRAMINGS}, focus (cast id), transition {TRANSITIONS} (fade = time skip / dream / new day), actors [{{id, x (0 = left edge .. 1 = right edge of the location), pose, facing {FACINGS}, expression, lane (0 front, 1 back)}}], beats [{{at (spoken word or short phrase from this section), actor, action {ACTIONS}, to_x, pose, facing, expression}}].
Poses: {", ".join(POSES)}. Expressions: {", ".join(EXPRESSIONS)}."""


def schema() -> dict:
    s, n, b, i = {"type": "string"}, {"type": "number"}, {"type": "boolean"}, {"type": "integer"}
    enum = lambda values: {"type": "string", "enum": list(values)}  # noqa: E731
    actor = {"type": "object", "properties": {"id": s, "x": n, "pose": enum(POSES), "facing": enum(FACINGS),
                                              "expression": enum(EXPRESSIONS), "lane": i}, "required": ["id", "x"]}
    beat = {"type": "object", "properties": {"at": s, "actor": s, "action": enum(ACTIONS), "to_x": n, "pose": enum(POSES),
                                             "facing": enum(FACINGS), "expression": enum(EXPRESSIONS)},
            "required": ["at", "actor", "action"]}
    shot = {"type": "object", "properties": {
        "cue": s, "location": s, "framing": enum(FRAMINGS), "focus": s, "transition": enum(TRANSITIONS),
        "actors": {"type": "array", "items": actor}, "beats": {"type": "array", "items": beat}},
        "required": ["cue", "location", "framing", "actors"]}
    return {"type": "object", "properties": {
        "look": enum(LOOKS), "music": enum(MUSIC),
        "cast": {"type": "array", "items": {"type": "object", "properties": {
            "id": s, "name": s, "build": enum(BUILDS), "skin": enum(SKINS), "outfit": enum(OUTFITS),
            "garment": enum(GARMENTS), "hair": enum(HAIRS), "hair_color": enum(HAIR_COLORS), "beard": b,
            "prop": enum(PROPS)}, "required": ["id", "build", "outfit", "garment", "hair"]}},
        "locations": {"type": "array", "items": {"type": "object", "properties": {
            "id": s, "kind": enum(KINDS), "time": enum(TIMES), "weather": enum(WEATHER)},
            "required": ["id", "kind", "time"]}},
        "shots": {"type": "array", "items": shot},
    }, "required": ["look", "cast", "locations", "shots"]}


def _choice(value, allowed, default):
    return value if value in allowed else default


def _x(value) -> float:
    return min(1.0, max(0.0, float(value))) if isinstance(value, (int, float)) and not isinstance(value, bool) else 0.5


def validate_story(plan: object, timeline: Timeline) -> dict:
    """Return a normalized story plan or raise PlanError listing every problem.
    Unknown appearance values fall back to defaults; structural problems are errors."""
    if not isinstance(plan, dict):
        raise PlanError("Story plan must be a JSON object.")
    errors: list[str] = []
    cast_in = plan.get("cast")
    if not isinstance(cast_in, list) or not 1 <= len(cast_in) <= MAX_CAST:
        raise PlanError(f"cast must list 1-{MAX_CAST} characters.")
    cast = []
    for index, member in enumerate(cast_in, start=1):
        if not isinstance(member, dict) or not isinstance(member.get("id"), str) or not _ID.fullmatch(member["id"]):
            errors.append(f"cast {index}: id must be lowercase letters, digits or _ (max 24).")
            continue
        cast.append({
            "id": member["id"], "name": str(member.get("name", member["id"]))[:40],
            "build": _choice(member.get("build"), BUILDS, "adult"), "skin": _choice(member.get("skin"), SKINS, "medium"),
            "outfit": _choice(member.get("outfit"), OUTFITS, "brown"), "garment": _choice(member.get("garment"), GARMENTS, "robe"),
            "hair": _choice(member.get("hair"), HAIRS, "short"), "hair_color": _choice(member.get("hair_color"), HAIR_COLORS, "black"),
            "beard": member.get("beard") is True, "prop": _choice(member.get("prop"), PROPS, "none"),
        })
    cast_ids = [member["id"] for member in cast]
    if len(set(cast_ids)) != len(cast_ids):
        errors.append("cast ids must be unique.")
    locations_in = plan.get("locations")
    if not isinstance(locations_in, list) or not 1 <= len(locations_in) <= MAX_LOCATIONS:
        raise PlanError(f"locations must list 1-{MAX_LOCATIONS} places.")
    locations = []
    for index, loc in enumerate(locations_in, start=1):
        if not isinstance(loc, dict) or not isinstance(loc.get("id"), str) or not _ID.fullmatch(loc["id"]):
            errors.append(f"location {index}: id must be lowercase letters, digits or _ (max 24).")
            continue
        locations.append({"id": loc["id"], "kind": _choice(loc.get("kind"), KINDS, "field"),
                          "time": _choice(loc.get("time"), TIMES, "day"), "weather": _choice(loc.get("weather"), WEATHER, "clear")})
    location_ids = {loc["id"] for loc in locations}
    if len(location_ids) != len(locations):
        errors.append("location ids must be unique.")
    shots_in = plan.get("shots")
    if not isinstance(shots_in, list) or not 1 <= len(shots_in) <= MAX_SHOTS:
        raise PlanError(f"shots must be a list of 1-{MAX_SHOTS} shots.")
    cue_ids = {cue.id for cue in timeline.cues}
    top_ids = [cue.id for cue in timeline.cues if cue.track == "top"]
    seen: set[str] = set()
    shots = []
    for index, shot in enumerate(shots_in, start=1):
        path = f"shot {index}"
        if not isinstance(shot, dict):
            errors.append(f"{path} must be an object.")
            continue
        cue = shot.get("cue")
        if cue not in cue_ids:
            errors.append(f"{path}: cue {cue!r} is not in the timeline.")
        elif cue in seen:
            errors.append(f"{path}: cue {cue!r} is used by more than one shot.")
        seen.add(cue)
        if shot.get("location") not in location_ids:
            errors.append(f"{path}: location {shot.get('location')!r} is not defined in locations.")
        actors = []
        for actor in shot.get("actors") or []:
            if not isinstance(actor, dict) or actor.get("id") not in cast_ids:
                errors.append(f"{path}: actor {actor.get('id') if isinstance(actor, dict) else actor!r} is not in the cast.")
                continue
            actors.append({"id": actor["id"], "x": _x(actor.get("x")), "pose": _choice(actor.get("pose"), POSES, "stand"),
                           "facing": _choice(actor.get("facing"), FACINGS, "right"),
                           "expression": _choice(actor.get("expression"), EXPRESSIONS, "calm"),
                           "lane": 1 if actor.get("lane") == 1 else 0})
        beats = []
        for k, beat in enumerate((shot.get("beats") or [])[:MAX_BEATS], start=1):
            if not isinstance(beat, dict) or beat.get("actor") not in cast_ids:
                errors.append(f"{path}.beats[{k}]: actor must be a cast id.")
                continue
            action = beat.get("action")
            if action not in ACTIONS:
                errors.append(f"{path}.beats[{k}]: action must be one of {', '.join(ACTIONS)}.")
                continue
            if action in ("walk", "run") and not isinstance(beat.get("to_x"), (int, float)):
                errors.append(f"{path}.beats[{k}]: {action} needs to_x.")
                continue
            at = beat.get("at")
            clean = {"at": str(at)[:60] if isinstance(at, str) else "", "actor": beat["actor"], "action": action}
            if action in ("walk", "run"):
                clean["to_x"] = _x(beat["to_x"])
            if beat.get("pose") in POSES:
                clean["pose"] = beat["pose"]
            if beat.get("facing") in FACINGS:
                clean["facing"] = beat["facing"]
            if beat.get("expression") in EXPRESSIONS:
                clean["expression"] = beat["expression"]
            beats.append(clean)
        focus = shot.get("focus") if shot.get("focus") in cast_ids else (actors[0]["id"] if actors else None)
        if not actors and index == 1:
            errors.append(f"{path}: the first shot needs at least one actor on screen.")
        shots.append({"cue": cue, "location": shot.get("location"), "framing": _choice(shot.get("framing"), FRAMINGS, "medium"),
                      "focus": focus, "transition": _choice(shot.get("transition"), TRANSITIONS, "glide"),
                      "actors": actors, "beats": beats})
    missing = [cue for cue in top_ids if cue not in seen]
    if missing:
        errors.append(f"Every top cue needs a shot; missing {', '.join(missing)}.")
    if errors:
        raise PlanError(" ".join(errors[:12]))
    return {"style": "story", "look": _choice(plan.get("look"), LOOKS, "storybook"),
            "music": _choice(plan.get("music"), MUSIC, "calm"), "cast": cast, "locations": locations, "shots": shots}


def story_to_html(plan: dict, duration_ms: int, title: str = "Frame Studio story") -> str:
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
// Story plan: edit the cast, locations, and shots (who is where, posed how, doing what on which word).
const PLAN = {data};
window.animation = FR.story(PLAN, {int(duration_ms)}).animation;
</script>
</body>
</html>
"""
