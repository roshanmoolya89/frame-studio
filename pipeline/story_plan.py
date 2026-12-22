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
ACTIONS = ("sit", "reach", "push", "walk", "run", "pose", "turn", "expression")
TRANSITIONS = ("glide", "fade", "cut", "zoom", "whip")
MUSIC = ("calm", "curious", "uplifting", "tense")
MAX_CAST, MAX_LOCATIONS, MAX_SHOTS, MAX_BEATS = 6, 8, 30, 6
_ID = re.compile(r"^[a-z][a-z0-9_]{0,23}$")


def catalog() -> str:
    return f"""Looks: storybook (warm colour picture book), ink (sumi-e brush on paper: koans, zen, poetry), silhouette (dark figures against glowing skies: myths, legends, epics).
Cast fields: id (lowercase), name, build {BUILDS}, skin {SKINS}, outfit colour {OUTFITS}, garment {GARMENTS}, hair/headwear {HAIRS}, hair_color {HAIR_COLORS}, beard (bool), prop {PROPS}.
Location fields: id, slope (flat, up_left, up_right), kind {KINDS}, time {TIMES}, weather {WEATHER}. Each location is a stretch of one continuous landscape; reuse a location id to return to it.
Shot fields: cue, location, framing {FRAMINGS}, focus (cast id), transition {TRANSITIONS} (fade = time skip / dream / new day), actors [{{id, x (0 = left edge .. 1 = right edge of the location), pose, facing {FACINGS}, expression, lane (0 front, 1 back)}}], beats [{{at (spoken word or short phrase from this section), actor, action {ACTIONS}, to_x, pose, facing, expression}}].
For sit, reach and push the spoken phrase marks contact. Use object_id for reach (stationary ground prop) or push (actor's push prop), stage the prop within arm's reach, and give push a to_x destination.
Characters cannot hold or touch each other: reach is a raised arm aimed at an object, never at a person. Show meetings, gifts and abductions with one character beckoning or pointing and the other reacting, following or walking away beside them.
Poses: {", ".join(POSES)}. Expressions: {", ".join(EXPRESSIONS)}."""


def schema() -> dict:
    s, n, b, i = {"type": "string"}, {"type": "number"}, {"type": "boolean"}, {"type": "integer"}
    enum = lambda values: {"type": "string", "enum": list(values)}  # noqa: E731
    actor = {"type": "object", "properties": {"id": s, "x": n, "pose": enum(POSES), "facing": enum(FACINGS),
                                              "expression": enum(EXPRESSIONS), "lane": i}, "required": ["id", "x"]}
    beat = {"type": "object", "properties": {"at": s, "actor": s, "action": enum(ACTIONS), "object_id": s, "to_x": n, "pose": enum(POSES),
                                             "facing": enum(FACINGS), "expression": enum(EXPRESSIONS)},
            "required": ["at", "actor", "action"]}
    obj = {"type": "object", "properties": {
        "id": s, "outline": s, "color": s, "size": n, "x": n,
        "anchor": enum(("ground", "hand", "push")), "actor": s,
        "at": s, "to_x": n, "roll": b},
        "required": ["id", "outline", "color", "size", "x", "anchor"]}
    shot = {"type": "object", "properties": {
        "cue": s, "location": s, "framing": enum(FRAMINGS), "focus": s, "transition": enum(TRANSITIONS),
        "objects": {"type": "array", "items": obj}, "actors": {"type": "array", "items": actor}, "beats": {"type": "array", "items": beat}},
        "required": ["cue", "location", "framing", "actors"]}
    return {"type": "object", "properties": {
        "look": enum(LOOKS), "music": enum(MUSIC),
        "cast": {"type": "array", "items": {"type": "object", "properties": {
            "id": s, "name": s, "build": enum(BUILDS), "skin": enum(SKINS), "outfit": enum(OUTFITS),
            "garment": enum(GARMENTS), "hair": enum(HAIRS), "hair_color": enum(HAIR_COLORS), "beard": b,
            "prop": enum(PROPS)}, "required": ["id", "build", "outfit", "garment", "hair"]}},
        "locations": {"type": "array", "items": {"type": "object", "properties": {
            "slope": enum(("flat", "up_right", "up_left")), "id": s, "kind": enum(KINDS), "time": enum(TIMES), "weather": enum(WEATHER)},
            "required": ["id", "kind", "time", "slope"]}},
        "shots": {"type": "array", "items": shot},
    }, "required": ["look", "cast", "locations", "shots"]}


def _choice(value, allowed, default):
    return value if value in allowed else default


def _x(value) -> float:
    return min(1.0, max(0.0, float(value))) if isinstance(value, (int, float)) and not isinstance(value, bool) else 0.5


def _objects(shot, actors, path, errors):
    objects = []
    seen = set()
    entries = shot.get("objects", [])
    if not isinstance(entries, list):
        errors.append(f"{path}: objects must be a list.")
        return objects
    for obj in entries:
        if not isinstance(obj, dict) or not isinstance(obj.get("id"), str) or not _ID.fullmatch(obj["id"]) or obj["id"] in seen:
            errors.append(f"{path}: object needs a unique lowercase id.")
            continue
        seen.add(obj["id"])
        points = str(obj.get("outline", "")).split()
        if not 3 <= len(points) <= 64 or any(
            not re.fullmatch(r"(?:100|[0-9]{1,2}),(?:100|[0-9]{1,2})", point) for point in points
        ) or len(set(points)) < 3:
            errors.append(f"{path}: {obj['id']} needs a polygon outline of 3-64 x,y points in 0..100.")
            continue
        coords = [tuple(map(int, point.split(","))) for point in points]
        area = sum(x * v - y * u for (x, y), (u, v) in zip(coords, coords[1:] + coords[:1]))
        if not area:
            errors.append(f"{path}: {obj['id']} needs a visible filled outline.")
            continue
        anchor = obj.get("anchor", "ground")
        if anchor not in ("ground", "hand", "push") or (anchor != "ground" and obj.get("actor") not in actors):
            errors.append(f"{path}: {obj['id']} needs a valid anchor and an on-screen actor for contact.")
            continue
        size = obj.get("size")
        if not isinstance(size, (float, int)) or not .05 <= size <= 1.6:
            errors.append(f"{path}: object size must be 0.05..1.6 actor heights.")
            continue
        clean = dict(id=obj["id"], outline=" ".join(points), anchor=anchor, size=size,
                     color=obj.get("color") if re.fullmatch(r"#[0-9a-fA-F]{6}", str(obj.get("color"))) else "#997654",
                     x=_x(obj.get("x")), roll=obj.get("roll") is True)
        if anchor != "ground":
            clean["actor"] = obj["actor"]
        elif "to_x" in obj:
            clean.update(to_x=_x(obj["to_x"]), at=str(obj.get("at", ""))[:60])
        objects.append(clean)
    return objects


def stage_story(plan, timeline, required_objects, staging):
    """Complete mechanically recoverable directions before the strict coverage check."""
    clean = validate_story(plan, timeline, required_objects)
    locations = {loc["id"]: loc for loc in clean["locations"]}
    for shot in clean["shots"]:
        rules = (staging or {}).get(shot["cue"], {})
        location = locations[shot["location"]]
        actors = {a["id"]: a for a in shot["actors"]}
        objects = {o["id"]: o for o in shot["objects"]}
        for interaction in rules.get("interactions", []):
            obj = objects.get(interaction["object"], {})
            if interaction["motion"] != "pushed" or obj.get("anchor") != "push":
                continue
            actor = actors[obj["actor"]]
            moves = [b for b in shot["beats"] if b["actor"] == actor["id"] and b["action"] in ("walk", "run", "push")]
            if any(abs(b["to_x"] - actor["x"]) > .01 for b in moves):
                continue
            step = -.14 if actor["facing"] == "left" else .14
            target = actor["x"] + step
            if not 0 <= target <= 1:
                target = actor["x"] - step
            if moves:
                moves[0]["to_x"] = target
            elif len(shot["beats"]) < MAX_BEATS:
                shot["beats"].insert(0, {"actor": actor["id"], "action": "walk", "at": "", "to_x": target})
        if rules.get("incline") and location["slope"] == "flat":
            # Screen direction is a staging choice. Use the action and narrated direction where available.
            start = next(c.start_ms for c in timeline.cues if c.id == shot["cue"])
            end = min((c.start_ms for c in timeline.cues if c.track == "top" and c.start_ms > start),
                      default=timeline.duration_ms)
            words = " ".join(c.text for c in timeline.cues if start <= c.start_ms < end).lower()
            downhill = bool(re.search(r"\b(down|downhill|descend\w*)\b", words))
            delta = next((b["to_x"] - actors[b["actor"]]["x"] for b in shot["beats"]
                          if "to_x" in b and b["actor"] in actors),
                         next((o["to_x"] - o["x"] for o in objects.values() if "to_x" in o), 1))
            location["slope"] = "up_right" if (delta >= 0) != downhill else "up_left"
    return validate_story(clean, timeline, required_objects, staging)


def validate_story(plan: object, timeline: Timeline, required_objects=None, staging=None) -> dict:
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
        locations.append({"id": loc["id"], "slope": _choice(loc.get("slope"), ("flat", "up_left", "up_right"), "flat"), "kind": _choice(loc.get("kind"), KINDS, "field"),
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
            if action in ("walk", "run", "push") and not isinstance(beat.get("to_x"), (int, float)):
                errors.append(f"{path}.beats[{k}]: {action} needs to_x.")
                continue
            at = beat.get("at")
            clean = {"at": str(at)[:60] if isinstance(at, str) else "", "actor": beat["actor"], "action": action}
            if action in ("walk", "run", "push"):
                clean["to_x"] = _x(beat["to_x"])
            if action in ("reach", "push"):
                clean["object_id"] = beat.get("object_id")
            if beat.get("pose") in POSES:
                clean["pose"] = beat["pose"]
            if beat.get("facing") in FACINGS:
                clean["facing"] = beat["facing"]
            if beat.get("expression") in EXPRESSIONS:
                clean["expression"] = beat["expression"]
            beats.append(clean)
        objects = _objects(shot, {a["id"] for a in actors}, path, errors)
        for beat in beats:
            action = beat["action"]
            if action not in ("sit", "reach", "push"):
                continue
            if beat["actor"] not in {a["id"] for a in actors}:
                errors.append(f"{path}: {action} requires an on-screen actor.")
            if action == "sit":
                continue
            prop = next((o for o in objects if o["id"] == beat["object_id"]), None)
            if action == "reach" and (not prop or prop["anchor"] != "ground" or prop.get("to_x", prop["x"]) != prop["x"]):
                errors.append(f"{path}: reach needs a stationary ground object_id.")
            if action == "push" and (not prop or prop["anchor"] != "push" or prop["actor"] != beat["actor"]):
                errors.append(f"{path}: push needs its actor's push object_id.")
        missing_objects = set((required_objects or {}).get(cue, [])) - {o["id"] for o in objects}
        if missing_objects:
            errors.append(f"{path}: missing narrated objects: {', '.join(sorted(missing_objects))}.")
        requirements = (staging or {}).get(cue, {})
        location = next((l for l in locations if l["id"] == shot.get("location")), {})
        if requirements.get("incline") and location.get("slope", "flat") == "flat":
            errors.append(f"{path}: narration requires sloping ground.")
        by_id = {o["id"]: o for o in objects}
        for interaction in requirements.get("interactions", []):
            obj = by_id.get(interaction["object"])
            if not obj:
                continue  # Reported by the required-object check.
            motion = interaction["motion"]
            anchor = {"held": "hand", "pushed": "push", "travels": "ground"}[motion]
            if obj["anchor"] != anchor or (motion == "travels" and obj.get("to_x", obj["x"]) == obj["x"]):
                errors.append(f"{path}: {obj['id']} must be staged as {motion}.")
            if motion == "pushed" and not any(b["actor"] == obj.get("actor") and b["action"] in ("walk", "run", "push")
                                               for b in beats):
                errors.append(f"{path}: pushing {obj['id']} needs a movement beat for its actor.")
        focus = shot.get("focus") if shot.get("focus") in cast_ids else (actors[0]["id"] if actors else None)
        if not actors and index == 1:
            errors.append(f"{path}: the first shot needs at least one actor on screen.")
        shots.append({"cue": cue, "location": shot.get("location"), "framing": _choice(shot.get("framing"), FRAMINGS, "medium"),
                      "focus": focus, "transition": _choice(shot.get("transition"), TRANSITIONS, "glide"),
                      "actors": actors, "beats": beats, "objects": objects})
    missing = [cue for cue in top_ids if cue not in seen]
    if not missing and [s["cue"] for s in shots] != top_ids:
        errors.append("Shots must follow top cues in narration order.")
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
