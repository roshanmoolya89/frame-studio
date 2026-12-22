import copy
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from pipeline.framing import (
    ACTION_RULE, CHARACTER_RULE, CONTACT_RULE, FRAMING_RULES, SCRIPT_RULE, STAGING_RULES, action_problems, character_problems,
    cut_between_groups, framing_problems, staging_problems,
)
from pipeline.generate import GenerationBrief, GenerationError, generate_video_inputs
from pipeline.painting import request_painting
from pipeline.render import capture_frames
from pipeline.runtime_assets import RUNTIME_TAGS
from pipeline.story_plan import validate_story
from pipeline.timeline import parse_json

TIMELINE = {
    "schema_version": 1, "format": "story",
    "video": {"duration_ms": 15000, "width": 1080, "height": 1920, "fps": 30},
    "cues": [
        {"id": "title_1", "track": "top", "start_ms": 0, "end_ms": 5000, "text": "Corinth", "required_objects": []},
        {"id": "line_1", "track": "bottom", "start_ms": 0, "end_ms": 4000, "text": "Sisyphus was king of Corinth."},
        {"id": "title_2", "track": "top", "start_ms": 5000, "end_ms": 15000, "text": "Taken", "required_objects": []},
        {"id": "line_2", "track": "bottom", "start_ms": 5000, "end_ms": 9000, "text": "Zeus carried Aegina away."},
    ],
}
CROWDED = {
    "look": "silhouette",
    "cast": [{"id": i, "build": "adult", "outfit": o, "garment": "robe", "hair": h}
             for i, o, h in (("sisyphus", "crimson", "crown"), ("zeus", "white", "long"), ("aegina", "jade", "bun"))],
    "locations": [{"id": "corinth", "kind": "palace", "time": "day", "slope": "flat"},
                  {"id": "path", "kind": "mountain", "time": "day", "slope": "flat"}],
    "shots": [
        {"cue": "title_1", "location": "corinth", "framing": "wide", "actors": [{"id": "sisyphus", "x": .2}]},
        {"cue": "title_2", "location": "corinth", "framing": "wide",
         "actors": [{"id": "sisyphus", "x": .1}, {"id": "zeus", "x": .8}, {"id": "aegina", "x": .9}]},
    ],
}
SEPARATE = copy.deepcopy(CROWDED)
SEPARATE["shots"][0]["beats"] = [{"at": "king", "actor": "sisyphus", "action": "pose", "pose": "arms_up"}]
SEPARATE["shots"][1] = {"cue": "title_2", "location": "path", "framing": "medium",
                        "actors": [{"id": "zeus", "x": .4}, {"id": "aegina", "x": .55}],
                        "beats": [{"at": "carried", "actor": "zeus", "action": "walk", "to_x": .8},
                                  {"at": "", "actor": "aegina", "action": "pose", "pose": "reach"}]}


class FramingCheckTests(unittest.TestCase):
    def plan(self, raw):
        return validate_story(raw, parse_json(json.dumps(TIMELINE)))

    def test_flags_an_event_squeezed_into_the_previous_wide_view(self):
        problems = " ".join(framing_problems(self.plan(CROWDED)))
        self.assertIn("shot 2: repeats the wide view of corinth", problems)
        self.assertIn("too far apart", problems)

    def test_accepts_a_separate_view_and_cuts_to_it(self):
        plan = cut_between_groups(self.plan(SEPARATE))
        self.assertEqual(framing_problems(plan), [])
        self.assertEqual(plan["shots"][1]["transition"], "cut")

    def test_keeps_the_camera_moving_with_a_shared_character(self):
        raw = copy.deepcopy(SEPARATE)
        raw["shots"][1]["actors"].append({"id": "sisyphus", "x": .5})
        self.assertEqual(cut_between_groups(self.plan(raw))["shots"][1]["transition"], "glide")

    def test_close_views_may_alternate_between_characters(self):
        raw = copy.deepcopy(CROWDED)
        for shot, focus in zip(raw["shots"], ("sisyphus", "zeus")):
            shot.update(framing="close", focus=focus)
        self.assertEqual(framing_problems(self.plan(raw)), [])


class StagingCheckTests(unittest.TestCase):
    def setUp(self):
        self.timeline = parse_json(json.dumps(TIMELINE))
        self.raw = copy.deepcopy(SEPARATE)

    def actions(self):
        return action_problems(validate_story(self.raw, self.timeline), self.timeline)

    def characters(self):
        return character_problems(validate_story(self.raw, self.timeline))

    def test_accepts_a_well_staged_story(self):
        self.assertEqual(staging_problems(validate_story(self.raw, self.timeline), self.timeline), [])

    def test_flags_shots_without_a_visible_action(self):
        # Repeating the current pose, or walking nowhere, changes nothing on screen.
        for beats in ([], [{"at": "king", "actor": "sisyphus", "action": "pose", "pose": "stand"}],
                      [{"at": "king", "actor": "sisyphus", "action": "walk", "to_x": .2}],
                      [{"at": "king", "actor": "sisyphus", "action": "expression", "expression": "happy"}]):
            with self.subTest(beats=beats):
                self.raw["shots"][0]["beats"] = beats
                self.assertIn("shot 1: nothing visibly happens", " ".join(self.actions()))

    def test_expression_counts_in_a_closer_view(self):
        self.raw["shots"][0].update(framing="close", beats=[
            {"at": "king", "actor": "sisyphus", "action": "expression", "expression": "happy"}])
        self.assertEqual(self.actions(), [])

    def test_flags_a_long_still_hold_and_locates_it(self):
        self.raw["shots"][1]["beats"] = [{"at": "zeus", "actor": "zeus", "action": "pose", "pose": "point"}]
        self.assertEqual(self.actions(), ["shot 2: holds still for 10.0 seconds starting 0.0 seconds into the shot; "
                                          "add a beat there."])

    def test_a_travelling_object_counts_as_movement(self):
        self.raw["shots"][1]["beats"] = []
        self.raw["shots"][1]["objects"] = [{"id": "boulder", "outline": "0,0 100,0 100,100 0,100", "color": "#777777",
                                             "size": .5, "x": .3, "anchor": "ground", "at": "carried", "to_x": .7}]
        self.assertEqual(self.actions(), [])

    def test_uses_recorded_word_times(self):
        data = copy.deepcopy(TIMELINE)
        data["cues"][1]["words"] = [{"text": text, "start_ms": at, "end_ms": at + 90} for text, at in
                                    (("Sisyphus", 0), ("was", 300), ("king", 3600), ("of", 3800), ("Corinth.", 3900))]
        data["cues"][2]["start_ms"] = 9000
        data["cues"][0]["end_ms"] = 9000
        data["cues"][3].update(start_ms=9000, end_ms=11000)
        self.timeline = parse_json(json.dumps(data))
        self.assertIn("5.4 seconds starting 3.6 seconds", self.actions()[0])

    def test_flags_characters_who_look_alike(self):
        cast = self.raw["cast"]
        original = dict(cast[1])
        for changes, message in (({"hair": "crown"}, "both wear a crown"),
                                 ({"hair": "bun"}, "share the same outline"),
                                 ({"hair": "bun", "outfit": "jade", "beard": True}, "outfit color")):
            with self.subTest(message=message):
                cast[1] = dict(original, **changes)
                problems = self.characters()
                self.assertEqual(len(problems), 1)
                self.assertIn(message, problems[0])

    def test_new_characters_start_in_the_foreground(self):
        self.raw["shots"][1]["actors"][1]["lane"] = 1
        self.assertEqual(self.characters(), ["shot 2: introduce aegina in the front lane (lane 0)."])


class FramingGenerationTests(unittest.TestCase):
    def generate(self, *plans, review="0"):
        brief = GenerationBrief("Sisyphus", "", "", 15, "", "", style="story")
        outputs = [json.dumps(TIMELINE), *(p if isinstance(p, Exception) else json.dumps(p) for p in plans)]
        with patch.dict("os.environ", {"GENERATION_MODE": "plan", "VISION_REVIEW": review}), \
                patch("pipeline.review.capture_frames", return_value=[b"frame"]), \
                patch("pipeline.review.contact_sheet", return_value=b"sheet"), \
                patch("pipeline.generate._gemini_json", side_effect=outputs) as calls:
            _, _, metadata = generate_video_inputs(brief, "gemini-test", "test-provider-key")
        return calls.call_args_list, metadata

    def test_repairs_a_crowded_shot(self):
        calls, metadata = self.generate(CROWDED, SEPARATE)
        self.assertIn("Fix these staging problems", calls[2].args[2])
        self.assertEqual([a["id"] for a in metadata["scene_plan"]["shots"][1]["actors"]], ["zeus", "aegina"])
        self.assertEqual(metadata["vision_review"]["staging_problems"], [])

    def test_failed_repair_keeps_the_usable_plan_and_reports_it(self):
        for second in (CROWDED, {"shots": []}, GenerationError("offline", stage="story planning")):
            with self.subTest(second=type(second).__name__):
                _, metadata = self.generate(CROWDED, second)
                self.assertEqual(len(metadata["scene_plan"]["shots"]), 2)
                self.assertTrue(metadata["vision_review"]["staging_problems"])

    def test_review_cannot_bring_back_a_crowded_shot(self):
        fix = {"fixes": [{"scene": 2, "problem": "missing king", "revised": CROWDED["shots"][1]}]}
        _, metadata = self.generate(SEPARATE, fix, {"issues": []}, review="1")
        self.assertEqual(len(metadata["vision_review"]["rejected"]), 1)
        self.assertEqual(metadata["scene_plan"]["shots"][1]["location"], "path")


class FramingPromptTests(unittest.TestCase):
    def test_every_style_receives_the_rules(self):
        for style in ("paper-cut", "neon", "story", "informative"):
            with self.subTest(style=style), \
                    patch.dict("os.environ", {"GENERATION_MODE": "plan", "VISION_REVIEW": "0"}), \
                    patch("pipeline.generate._gemini_json",
                          side_effect=[json.dumps(TIMELINE), GenerationError("stop", stage="test")]) as calls:
                with self.assertRaises(GenerationError):
                    generate_video_inputs(GenerationBrief("Sisyphus", "", "", 15, "", "", style=style),
                                          "gemini-test", "test-provider-key")
                self.assertIn(SCRIPT_RULE, calls.call_args_list[0].args[2])
                self.assertIn(FRAMING_RULES, calls.call_args_list[1].args[2])
                self.assertIn(STAGING_RULES, calls.call_args_list[1].args[2])

    def test_paintings_receive_the_rules(self):
        sent = []

        def create(**kwargs):
            sent.append(kwargs["input"][-1]["text"])
            return SimpleNamespace(output_image=SimpleNamespace(data="aW1n", mime_type="image/jpeg"))
        client = SimpleNamespace(interactions=SimpleNamespace(create=create))
        request_painting(client, "test", {}, None, "Sisyphus", "", "Taken", "Zeus carried Aegina away.", [], {})
        for rule in (FRAMING_RULES, ACTION_RULE, CONTACT_RULE, CHARACTER_RULE):
            self.assertIn(rule, sent[0])


class MidSectionCutTests(unittest.TestCase):
    def test_a_scene_can_cut_in_on_a_spoken_line(self):
        data = copy.deepcopy(TIMELINE)
        data["cues"].append({"id": "line_3", "track": "bottom", "start_ms": 10000, "end_ms": 14000, "text": "Water flowed."})
        timeline = parse_json(json.dumps(data))
        fill = "build(s) { s.svgEl('rect', { width: 1080, height: 1920, fill: '%s' }); }"
        scenes = [("a", "cue: 'title_1'", "#ff0000"), ("b", "cue: 'title_2'", "#00ff00"), ("c", "from: 'line_3'", "#0000ff")]
        body = "".join(f"movie.scene({{ id: '{i}', {start}, at: {{ x: {n * 1600}, y: 0 }}, transition: {{ type: 'cut' }}, {fill % color} }});"
                       for n, (i, start, color) in enumerate(scenes))
        html = (f"<!doctype html><html><head><meta charset='utf-8'>{RUNTIME_TAGS}</head><body><script>"
                "const movie = FR.movie({ durationMs: 15000, theme: 'paper', orbs: false, particles: false, "
                "grain: false, vignette: false, motionBlur: false, depthOfField: false, intro: false });"
                f"{body} window.animation = movie.animation;</script></body></html>")
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "animation.html"
            path.write_text(html, encoding="utf-8")
            frames = capture_frames(path, timeline, [3000, 9900, 10100])
        dominant = []
        for frame in frames:
            pixel = subprocess.run(["ffmpeg", "-v", "error", "-f", "image2pipe", "-i", "-", "-vf", "crop=2:2:540:960,scale=1:1",
                                    "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                                   input=frame, check=True, capture_output=True, timeout=30).stdout[:3]
            dominant.append(pixel.index(max(pixel)))
        self.assertEqual(dominant, [0, 1, 2])


if __name__ == "__main__":
    unittest.main()
