import copy
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from google import genai

from pipeline.generate import GenerationBrief, generate_video_inputs
from pipeline.plan import PlanError
from pipeline.render import validate_animation
from pipeline.story_plan import stage_story, story_to_html, validate_story
from pipeline.timeline import parse_json

ROOT = Path(__file__).resolve().parents[1]
TIMELINE = parse_json((ROOT / "examples/ship-script.json").read_text(encoding="utf-8"))

PLAN = {"look": "storybook", "music": "calm",
 "cast": [{"id": "monk", "build": "elder", "skin": "tan", "outfit": "saffron", "garment": "robe", "hair": "bald", "beard": True, "prop": "staff"},
          {"id": "traveler", "build": "adult", "skin": "medium", "outfit": "indigo", "garment": "tunic", "hair": "hat", "prop": "basket"},
          {"id": "child", "build": "child", "skin": "light", "outfit": "jade", "garment": "dress", "hair": "bun", "hair_color": "brown"}],
 "locations": [{"id": "weeds", "kind": "weeds", "time": "dusk", "weather": "wind"}, {"id": "temple", "kind": "temple", "time": "night", "weather": "clear"},
               {"id": "river", "kind": "river", "time": "dawn", "weather": "fog"}, {"id": "village", "kind": "village", "time": "day", "weather": "rain"}],
 "shots": [
  {"cue": "title_1", "location": "weeds", "framing": "wide", "focus": "traveler", "actors": [{"id": "traveler", "x": .3, "pose": "stand", "facing": "right"}], "beats": [{"at": "replaced", "actor": "traveler", "action": "walk", "to_x": .55}]},
  {"cue": "title_2", "location": "weeds", "framing": "medium", "focus": "traveler", "actors": [{"id": "traveler", "x": .55, "pose": "crouch", "facing": "right", "expression": "worried"}, {"id": "monk", "x": .72, "pose": "stand", "facing": "left"}], "beats": [{"at": "rotted", "actor": "monk", "action": "pose", "pose": "point"}, {"at": "swapped", "actor": "traveler", "action": "pose", "pose": "look_up", "expression": "surprised"}]},
  {"cue": "title_3", "location": "temple", "framing": "wide", "transition": "fade", "actors": [{"id": "monk", "x": .45, "pose": "meditate", "facing": "right", "expression": "peaceful"}, {"id": "child", "x": .3, "pose": "pray", "facing": "right"}]},
  {"cue": "title_4", "location": "temple", "framing": "close", "focus": "monk", "actors": [{"id": "monk", "x": .45, "pose": "meditate", "facing": "right", "expression": "peaceful"}]},
  {"cue": "title_5", "location": "river", "framing": "medium", "focus": "traveler", "actors": [{"id": "traveler", "x": .3, "pose": "stand", "facing": "right"}, {"id": "monk", "x": .15, "pose": "stand", "facing": "right"}], "beats": [{"at": "collects", "actor": "traveler", "action": "walk", "to_x": .6}, {"at": "real", "actor": "traveler", "action": "turn", "facing": "left"}]},
  {"cue": "title_6", "location": "village", "framing": "wide", "actors": [{"id": "traveler", "x": .45, "pose": "arms_up", "facing": "right", "expression": "happy"}, {"id": "monk", "x": .6, "pose": "bow", "facing": "left"}, {"id": "child", "x": .3, "pose": "wave", "facing": "right", "expression": "laughing"}]}
 ]}


class StoryPlanTests(unittest.TestCase):
    def test_normalizes_appearance_and_keeps_staging(self):
        raw = copy.deepcopy(PLAN)
        raw["cast"][0]["outfit"] = "neon"
        raw["shots"][0]["actors"][0]["x"] = 7
        plan = validate_story(raw, TIMELINE)
        self.assertEqual(plan["style"], "story")
        self.assertEqual(plan["cast"][0]["outfit"], "brown")
        self.assertEqual(plan["shots"][0]["actors"][0]["x"], 1.0)
        self.assertEqual(plan["shots"][1]["beats"][0], {"at": "rotted", "actor": "monk", "action": "pose", "pose": "point"})

    def test_required_objects_and_attachment_survive_normalization(self):
        raw = copy.deepcopy(PLAN)
        obj = dict(id="parcel", outline="0,0 100,0 100,100 0,100", size=.4, color="#aa7733",
                   x=.3, anchor="hand", actor="traveler")
        required = {"title_1": ["parcel"]}
        with self.assertRaisesRegex(PlanError, "missing narrated objects: parcel"):
            validate_story(raw, TIMELINE, required)
        raw["shots"][0]["objects"] = [obj]
        raw["locations"][0]["slope"] = "up_right"
        plan = validate_story(raw, TIMELINE, required)
        self.assertEqual(plan, validate_story(plan, TIMELINE, required))
        staging = {"title_1": {"incline": True, "interactions": [{"object": "parcel", "motion": "pushed"}]}}
        with self.assertRaisesRegex(PlanError, "must be staged as pushed"):
            validate_story(raw, TIMELINE, required, staging)
        obj["anchor"] = "push"
        validate_story(raw, TIMELINE, required, staging)
        raw["locations"][0]["slope"] = "flat"
        with self.assertRaisesRegex(PlanError, "requires sloping ground"):
            validate_story(raw, TIMELINE, required, staging)
        raw["shots"][0]["beats"] = []
        repaired = stage_story(raw, TIMELINE, required, staging)
        self.assertEqual(repaired["locations"][0]["slope"], "up_right")
        walk, = repaired["shots"][0]["beats"]
        self.assertEqual((walk["actor"], walk["action"]), ("traveler", "walk"))
        self.assertGreater(walk["to_x"], raw["shots"][0]["actors"][0]["x"])
        self.assertEqual(stage_story(repaired, TIMELINE, required, staging), repaired)
        obj["actor"] = "child"
        with self.assertRaisesRegex(PlanError, "on-screen actor"):
            validate_story(raw, TIMELINE, required)

    def test_reports_structural_problems(self):
        raw = copy.deepcopy(PLAN)
        raw["shots"][1]["location"] = "atlantis"
        raw["shots"][2]["actors"].append({"id": "ghost", "x": .5})
        raw["shots"][4]["beats"].append({"at": "x", "actor": "monk", "action": "walk"})
        raw["shots"] = raw["shots"][:5]
        with self.assertRaises(PlanError) as caught:
            validate_story(raw, TIMELINE)
        message = str(caught.exception)
        for fragment in ("'atlantis' is not defined", "'ghost' is not in the cast", "walk needs to_x", "missing title_6"):
            self.assertIn(fragment, message)

    def test_every_look_renders_deterministically(self):
        for look in ("storybook", "ink", "silhouette"):
            with self.subTest(look=look), tempfile.TemporaryDirectory() as temporary:
                plan = validate_story(dict(PLAN, look=look), TIMELINE)
                plan["locations"][0]["slope"] = "up_right"
                parcel = dict(id="parcel", color="#8f6b42", size=.8, x=.3, roll=False,
                              outline="0,0 100,0 100,100 0,100")
                for shot, anchor in zip(plan["shots"], ("push", "ground", "hand")):
                    shot["objects"] = [dict(parcel, anchor=anchor, actor=shot["actors"][0]["id"])]
                path = Path(temporary) / "animation.html"
                path.write_text(story_to_html(plan, TIMELINE.duration_ms), encoding="utf-8")
                validate_animation(path, TIMELINE)


SHORT = {
    "schema_version": 1, "format": "story",
    "video": {"duration_ms": 15000, "width": 1080, "height": 1920, "fps": 30},
    "cues": [
        {"id": "title_1", "track": "top", "start_ms": 0, "end_ms": 15000, "text": "THE WEEDS", "required_objects": []},
        {"id": "line_1", "track": "bottom", "start_ms": 0, "end_ms": 3500, "text": "A monk walked into the weeds."},
    ],
}
SHORT_PLAN = {"look": "ink", "music": "calm",
              "cast": [{"id": "monk", "build": "elder", "outfit": "grey", "garment": "robe", "hair": "bald"}],
              "locations": [{"id": "weeds", "kind": "weeds", "time": "dusk"}],
              "shots": [{"cue": "title_1", "location": "weeds", "framing": "wide",
                         "actors": [{"id": "monk", "x": .3}], "beats": [{"at": "weeds", "actor": "monk", "action": "walk", "to_x": .6}]}]}


class StoryGenerationTests(unittest.TestCase):
    def run_generation(self, style, timeline):
        outputs = iter([json.dumps(timeline), json.dumps(SHORT_PLAN)])
        calls = []

        class FakeInteractions:
            def create(self, **kwargs):
                calls.append(kwargs)
                return SimpleNamespace(output_text=next(outputs))

        client = SimpleNamespace(interactions=FakeInteractions(), close=lambda: None)
        brief = GenerationBrief("The man in the weeds", "", "", 15, "", "", style=style)
        with patch.dict("os.environ", {"GENERATION_MODE": "plan", "VISION_REVIEW": "0"}),                 patch.object(genai, "Client", return_value=client):
            _, html, metadata = generate_video_inputs(brief, "gemini-test", "test-key")
        return calls, html, metadata

    def test_auto_style_follows_the_timeline_format(self):
        calls, html, metadata = self.run_generation("auto", SHORT)
        self.assertIn("film director", calls[1]["input"])
        self.assertIn("FR.story(PLAN, 15000)", html)
        self.assertEqual((metadata["video_format"], metadata["scene_plan"]["look"]), ("story", "ink"))

    def test_forced_story_style_overrides_an_explainer_label(self):
        calls, html, metadata = self.run_generation("story", dict(SHORT, format="explainer"))
        self.assertIn('Set "format" to "story"', calls[0]["input"])
        self.assertEqual(metadata["video_format"], "story")


if __name__ == "__main__":
    unittest.main()
