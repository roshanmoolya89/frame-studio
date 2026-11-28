import tempfile
import unittest
from pathlib import Path

from pipeline.plan import PlanError, TEMPLATES, plan_to_html, validate_plan
from pipeline.render import validate_animation
from pipeline.runtime_assets import RUNTIME_TAGS
from pipeline.timeline import parse_json


ROOT = Path(__file__).resolve().parents[1]
TIMELINE = parse_json((ROOT / "examples/ship-script.json").read_text(encoding="utf-8"))

# Two plans that together use every template except "custom" (tested separately).
A = {"theme": "midnight", "scenes": [
 {"cue": "title_1", "template": "hero", "data": {"icon": "sailboat", "heading": "A ship, rebuilt", "label": "Thought experiment", "at": "Ship"}},
 {"cue": "title_2", "template": "process", "placement": "below", "data": {"label": "Repair routine", "items": [
   {"label": "Plank rots", "detail": "Salt and time weaken the wood", "icon": "droplet", "at": "rotted"},
   {"label": "Swap it out", "detail": "Carpenters fit fresh timber", "icon": "hammer", "at": "swapped"},
   {"label": "Repeat", "detail": "One plank at a time, for years", "icon": "repeat", "at": "One plank"}]}},
 {"cue": "title_3", "template": "stat", "placement": "right", "data": {"label": "After 40 years", "value": 100, "max": 100, "suffix": "%", "heading": "of planks replaced", "items": [{"label": "No original wood"}]}},
 {"cue": "title_4", "template": "compare", "placement": "inside", "data": {"left": {"label": "Then", "icon": "archive", "points": ["Original planks", "Theseus sailed it"]}, "right": {"label": "Now", "icon": "sparkles", "points": ["All new wood", "Same shape"]}, "divider": "=?"}},
 {"cue": "title_5", "template": "hub", "placement": "right", "transition": "zoom", "data": {"icon": "ship", "heading": "Which is real?", "items": [{"label": "Old planks", "icon": "archive", "at": "collects"}, {"label": "New planks", "icon": "hammer", "at": "builds"}, {"label": "The name", "icon": "file-text", "at": "Two ships"}, {"label": "The story", "icon": "book-open", "at": "real"}]}},
 {"cue": "title_6", "template": "cycle", "placement": "below", "data": {"heading": "You", "items": [{"label": "Cells die", "icon": "skull"}, {"label": "Cells divide", "icon": "dna"}, {"label": "Tissue renews", "icon": "sprout"}, {"label": "Still you", "icon": "user"}]}},
]}
B = {"theme": "paper", "accent": "#d94f30", "scenes": [
 {"cue": "title_1", "template": "quote", "data": {"quote": "If every part is replaced, is it still the same thing?", "author": "Plutarch, paraphrased"}},
 {"cue": "title_2", "template": "list", "data": {"items": [{"label": "Rotten plank", "detail": "removed from the hull", "icon": "trash"}, {"label": "New plank", "detail": "fitted in its place", "icon": "hammer"}, {"label": "Same ship?", "detail": "the question begins", "icon": "search"}]}},
 {"cue": "title_3", "template": "timeline", "placement": "below", "data": {"items": [{"label": "Year 1", "detail": "The first plank is swapped"}, {"label": "Year 20", "detail": "Half the hull is new"}, {"label": "Year 40", "detail": "Not one original piece"}]}},
 {"cue": "title_4", "template": "chain", "data": {"items": [{"label": "Replace parts", "icon": "wrench"}, {"label": "Keep the form", "icon": "sailboat"}, {"label": "Same identity?", "icon": "fingerprint-pattern"}]}},
 {"cue": "title_5", "template": "bars", "placement": "above", "data": {"heading": "Original wood in each ship", "suffix": "%", "items": [{"label": "Ship A", "value": 0}, {"label": "Ship B", "value": 100}]}},
 {"cue": "title_6", "template": "sizes", "data": {"label": "Cells replaced per day", "suffix": "B", "items": [{"label": "Blood", "value": 200, "icon": "droplet"}, {"label": "Gut", "value": 50, "icon": "apple"}, {"label": "Skin", "value": 30, "icon": "hand"}]}},
]}


class PlanValidationTests(unittest.TestCase):
    def test_sample_plans_cover_every_template(self):
        used = {scene["template"] for plan in (A, B) for scene in plan["scenes"]}
        self.assertEqual(used | {"custom"}, set(TEMPLATES))

    def test_unknown_icons_fall_back_instead_of_failing(self):
        plan = validate_plan({"theme": "mono", "scenes": [dict(A["scenes"][0], data={"icon": "Rocket ship"})] + A["scenes"][1:]}, TIMELINE)
        self.assertEqual(plan["scenes"][0]["data"]["icon"], "rocket")

    def test_reports_structural_problems_together(self):
        broken = {"theme": "neon", "scenes": [{"cue": "title_1", "template": "bars", "data": {"items": [{"label": "x"}]}}]}
        with self.assertRaises(PlanError) as caught:
            validate_plan(broken, TIMELINE)
        message = str(caught.exception)
        for fragment in ("theme must be one of", "needs 2-6 items", "needs a numeric value", "missing title_2"):
            self.assertIn(fragment, message)

    def test_nesting_is_capped_at_two_levels(self):
        scenes = [dict(scene, placement="inside") for scene in A["scenes"]]
        plan = validate_plan({"theme": "midnight", "scenes": scenes}, TIMELINE)
        self.assertEqual([scene["placement"] for scene in plan["scenes"]],
                         ["right", "inside", "inside", "right", "inside", "inside"])

    def test_overlong_text_is_rejected(self):
        plan = {"theme": "midnight", "scenes": [dict(scene) for scene in A["scenes"]]}
        plan["scenes"][0] = dict(plan["scenes"][0], data={"icon": "ship", "heading": "x" * 80})
        with self.assertRaisesRegex(PlanError, "heading is 80 characters"):
            validate_plan(plan, TIMELINE)

    def test_html_escapes_script_terminators(self):
        plan = validate_plan(A, TIMELINE)
        plan["scenes"][0]["data"]["heading"] = "</script><b>"
        html = plan_to_html(plan, TIMELINE.duration_ms)
        self.assertEqual(html.count("</script>"), RUNTIME_TAGS.count("</script>") + 1)  # runtime + plan script


class PlanRenderTests(unittest.TestCase):
    def check(self, plan):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "animation.html"
            path.write_text(plan_to_html(validate_plan(plan, TIMELINE), TIMELINE.duration_ms), encoding="utf-8")
            validate_animation(path, TIMELINE)

    def test_every_template_renders_deterministically(self):
        self.check(A)
        self.check(B)

    def test_custom_scene_code_runs_with_the_scene_api(self):
        scenes = [dict(scene) for scene in A["scenes"]]
        scenes[1] = {"cue": "title_2", "template": "custom", "placement": "below", "data": {"label": "Custom"},
                     "code": "const c = s.svgEl('circle', {cx: 540, cy: 900, r: 200, fill: 'var(--fr-accent)'}); s.reveal(c, 'rotted', {from: 'pop'});"}
        self.check({"theme": "ember", "scenes": scenes})


if __name__ == "__main__":
    unittest.main()
