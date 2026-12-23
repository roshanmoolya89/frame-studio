"""Shot framing, action and character rules shared by every prompt, plus the checks story plans must pass."""
from __future__ import annotations

import re
from itertools import combinations

from .timeline import Timeline

SCRIPT_RULE = (
    "Give each section one event in one place. Start a new section when the narration moves to a different event, "
    "place, time, or group of characters, because each section is drawn as its own view. "
    "Give every section something the viewer can see happen; turn an abstract line into a visible result. "
    "Never put two events in one caption line; break the line at the pause between them so the picture can cut there. "
    "Never stop for a joke or a silence inside a sentence; finish the sentence first."
)

FRAMING_RULES = """Framing (applies to every style):
- One event per view. When the narration moves to a different event, place, or group of characters, cut to a new view composed around that event. Hold a view only while the same action or explanation continues.
- Show only the characters and objects the current line needs. Once an opening view has established someone, leave them out of the next view unless they act in it. If a character witnesses an event, show the event itself in its own view.
- Never add small figures to an existing wide view to show something happening far away. Draw the people performing the action large and standing on the ground of their own setting, never on a background skyline, mountain ridge, or roofline.
- Keep scale believable: buildings, trees, and mountains are clearly larger than people, and people sharing a view and a distance match in size.
- Make each cut a clear change of shot size, angle, or setting. A nearly identical view looks like a mistake. Place cuts at pauses in the narration, between sentences or clauses. Never cut in the middle of a phrase, and stay in one view until a short sentence ends.
- Show events in the order they happen, with a cause before its result: the bird loses its feathers before anyone holds the finished wings.
- Keep screen direction consistent: characters who are talking stay on their own sides, and someone who leaves to the right keeps travelling right in the next view.
- Extend scenery past every edge the camera can reach.
- Keep each character's colors, clothing, and props the same across cuts, and give characters who could be confused different silhouettes (for example, only one of them wears a crown)."""

ACTION_RULE = """- Show the line instead of having characters stand while it is narrated. Every view contains a visible action or its result, including abstract lines ("nobody could die" becomes a fallen soldier getting back up)."""
PACING_RULE = """- Change something meaningful every 3-4 seconds: a gesture, movement, reaction, reveal, or new view. Spread these changes through the whole section. Camera drift and idle motion do not count."""
CHARACTER_RULE = """- Make every character recognizable from their outline alone. Vary build, headwear, garment, beard, and carried prop as well as color; only one character wears a crown. Introduce each new character clearly in the foreground."""
CONTACT_RULE = """- Make contact visible: hands meet the object or person they hold, push, or strike, feet rest on the ground or slope, and nothing hovers or passes through anything else. Do not let props or wings hide the action or a face."""
STAGING_RULES = f"""Action and characters (applies to every style):
{ACTION_RULE}
{PACING_RULE}
{CONTACT_RULE}
{CHARACTER_RULE}"""

# What to look for in finished frames when a scene is code, so its plan cannot be checked.
FRAME_CHECKS = """Problems to look for in the finished frames:
- the line's action or result is not visible, or the frames contradict the narration
- a separate event is squeezed into an existing view, or shows as small background figures
- the view stays the same after the event, place or characters change
- a character or prop the line needs is missing, cut off, hidden, or too small to read on a phone
- hands miss what they hold, push or strike, feet float, limbs detach, or shapes pass through each other
- two characters are easy to confuse because their outlines, headwear or colors match
- the frame is mostly empty, shows an unpainted edge, or artwork collides with the headline or captions
- nothing meaningful changes for several lines in a row
- text on screen states a number, name or claim that the narration does not
- the view only shows a card or board of text where characters or objects could act the line out"""

# Actors further apart than this share of a location force the camera back until they look tiny.
MAX_SPREAD = {"wide": .55, "medium": .35}
# Prompts ask for a change every 3-4 seconds; the check allows a short held ending.
MAX_STILL_MS = 5000
# Mirrors the walking speeds and location width in runtime/story.js.
GAIT_SPEED = {"walk": 250, "push": 250, "run": 560}
WALKABLE_WIDTH = 2080


def cut_between_groups(plan: dict) -> dict:
    """Cut, rather than pan, when no character carries over from the previous shot."""
    shots = plan["shots"]
    for previous, shot in zip(shots, shots[1:]):
        shared = {a["id"] for a in previous["actors"]} & {a["id"] for a in shot["actors"]}
        if not shared and shot["transition"] == "glide":
            shot["transition"] = "cut"
    return plan


def framing_problems(plan: dict) -> list[str]:
    """Describe shots that repeat the previous view or shrink their characters."""
    problems = []
    previous = None
    for index, shot in enumerate(plan["shots"], start=1):
        framing = shot["framing"]
        if previous and (shot["location"], framing) == (previous["location"], previous["framing"]) and (
                framing != "close" or shot["focus"] == previous["focus"]):
            problems.append(f"shot {index}: repeats the {framing} view of {shot['location']} from shot {index - 1}; "
                            "change the framing or location and show only the characters this section needs.")
        xs = [actor["x"] for actor in shot["actors"]]
        if framing in MAX_SPREAD and xs and max(xs) - min(xs) > MAX_SPREAD[framing]:
            problems.append(f"shot {index}: characters stand too far apart for a {framing} view and will look tiny; "
                            "move them closer or show only those performing the action.")
        previous = shot
    return problems


def character_problems(plan: dict) -> list[str]:
    """Describe characters a viewer could mistake for one another."""
    problems = []
    for a, b in combinations(plan["cast"], 2):
        if a["hair"] == b["hair"] == "crown":
            reason = "both wear a crown; keep it for one and give the other different headwear"
        elif all(a[key] == b[key] for key in ("build", "garment", "hair", "beard", "prop")):
            reason = "share the same outline; change the build, headwear, garment, beard, or prop"
        elif (a["hair"], a["outfit"]) == (b["hair"], b["outfit"]):
            reason = "share the same hair or headwear and outfit color; change one of them"
        else:
            continue
        problems.append(f"cast: {a['id']} and {b['id']} {reason}.")
    introduced = set()
    for index, shot in enumerate(plan["shots"], start=1):
        for actor in shot["actors"]:
            if actor["id"] not in introduced and actor["lane"] == 1:
                problems.append(f"shot {index}: introduce {actor['id']} in the front lane (lane 0).")
            introduced.add(actor["id"])
    return problems


def _normal(text: str) -> str:
    return re.sub(r"[^\w]", "", text.lower())


def _spoken_words(timeline: Timeline, start: int, end: int) -> list[tuple[str, int]]:
    words = []
    for cue in timeline.cues:
        if cue.track != "bottom" or not start <= cue.start_ms < end:
            continue
        if cue.words:
            words += [(_normal(word.text), word.start_ms) for word in cue.words]
        else:  # estimate as wordsOf() does in runtime/frame-runtime.js
            parts = cue.text.split()
            span = 0 if cue.phrase_only else (cue.end_ms - cue.start_ms) * .92
            total, spoken = sum(len(part) + 1 for part in parts), 0
            for part in parts:
                words.append((_normal(part), round(cue.start_ms + span * spoken / total)))
                spoken += len(part) + 1
    return words


def _changes(shot: dict, timeline: Timeline, start: int, end: int) -> list[tuple[int, int]]:
    """Return (start, stop) for each visible change. Beats that alter nothing are ignored."""
    words = _spoken_words(timeline, start, end)

    def spoken_at(phrase: str, fallback: int) -> int:
        target = [_normal(part) for part in phrase.split() if _normal(part)]
        for k in range(len(words) - len(target) + 1 if target else 0):
            if all(words[k + j][0].startswith(part) for j, part in enumerate(target)):
                return words[k][1]
        return fallback

    changes = []
    state = {actor["id"]: dict(actor) for actor in shot["actors"]}
    timed = [(spoken_at(beat["at"], start + (end - start) * k // (len(shot["beats"]) + 1)), beat)
             for k, beat in enumerate(shot["beats"], start=1)]
    for at, beat in sorted(timed, key=lambda item: item[0]):
        actor = state.get(beat["actor"])
        if actor is None:
            continue
        stop = at
        if beat["action"] in GAIT_SPEED:
            distance = abs(beat["to_x"] - actor["x"]) * WALKABLE_WIDTH
            if distance > 60:
                stop = at + min(4000, max(400, round(distance / GAIT_SPEED[beat["action"]] * 1000)))
        # An expression alone is too small to read in a wide view.
        visible = ("pose", "facing") if shot["framing"] == "wide" else ("pose", "facing", "expression")
        altered = any(key in beat and beat[key] != actor[key] for key in visible)
        if stop > at or altered or beat["action"] in ("sit", "reach"):
            changes.append((at, min(end, stop)))
        actor.update({key: beat[key] for key in ("pose", "facing", "expression") if key in beat})
        actor["x"] = beat.get("to_x", actor["x"])
    for obj in shot["objects"]:
        if obj.get("to_x", obj["x"]) != obj["x"]:  # ground objects travel until the shot ends
            changes.append((spoken_at(obj.get("at", ""), start), end))
    return sorted(changes)


def action_problems(plan: dict, timeline: Timeline) -> list[str]:
    """Describe shots where nothing happens, or where the view holds still for too long."""
    problems = []
    starts = {cue.id: cue.start_ms for cue in timeline.cues}
    shots = plan["shots"]
    for index, shot in enumerate(shots):
        start = 0 if index == 0 else starts[shot["cue"]]
        end = starts[shots[index + 1]["cue"]] if index + 1 < len(shots) else timeline.duration_ms
        changes = _changes(shot, timeline, start, end)
        if not changes:
            problems.append(f"shot {index + 1}: nothing visibly happens; add beats that act out the narration.")
            continue
        settled, longest = start, (0, start)
        for at, stop in [*changes, (end, end)]:
            longest = max(longest, (at - settled, settled))
            settled = max(settled, stop)
        if longest[0] > MAX_STILL_MS:
            problems.append(f"shot {index + 1}: holds still for {longest[0] / 1000:.1f} seconds starting "
                            f"{(longest[1] - start) / 1000:.1f} seconds into the shot; add a beat there.")
    return problems


def staging_problems(plan: dict, timeline: Timeline) -> list[str]:
    """Every rule violation found in a validated story plan."""
    return framing_problems(plan) + character_problems(plan) + action_problems(plan, timeline)
