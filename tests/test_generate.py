import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from google import genai

from pipeline.generate import GenerationBrief, GenerationError, generate_video_inputs


TIMELINE = {
    "schema_version": 1,
    "video": {"duration_ms": 15000, "width": 1080, "height": 1920, "fps": 30},
    "cues": [
        {"id": "title_1", "track": "top", "start_ms": 0, "end_ms": 15000, "text": "A SMALL IDEA"},
        {"id": "line_1", "track": "bottom", "start_ms": 0, "end_ms": 3500, "text": "Start with one clear thought."},
    ],
}
HTML = """<!doctype html><script>
window.animation = {
  durationMs: 15000,
  renderAt(timeMs, timeline) { document.body.dataset.time = String(timeMs); }
};
</script>"""


class GenerationTests(unittest.TestCase):
    @patch.dict("os.environ", {"GENERATION_MODE": "freeform"})
    def test_requests_structured_timeline_then_html_without_persisting_key(self):
        key = "test-gemini-api-key-not-for-storage"
        outputs = iter([
            json.dumps(TIMELINE),
            json.dumps({"html": HTML}),
        ])
        calls = []

        class FakeInteractions:
            def create(self, **kwargs):
                calls.append(kwargs)
                return SimpleNamespace(output_text=next(outputs))

        client = SimpleNamespace(interactions=FakeInteractions(), close=lambda: None)
        brief = GenerationBrief(
            topic="Explain one small idea",
            visual_style="Bold geometric paper shapes",
            audience="General audience",
            duration_seconds=15,
            must_include="",
            must_avoid="",
        )
        with patch.object(genai, "Client", return_value=client) as client_factory:
            timeline, html, metadata = generate_video_inputs(brief, "gemini-test", key)

        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0]["response_format"]["mime_type"], "application/json")
        self.assertIn(timeline.canonical_json(), calls[1]["input"])
        self.assertTrue(all(key not in call["input"] for call in calls))
        self.assertEqual(html, HTML)
        self.assertEqual(timeline.duration_ms, 15000)
        self.assertNotIn(key, json.dumps(metadata))
        self.assertEqual(client_factory.call_count, 2)

    def test_plan_mode_builds_runtime_html_from_a_validated_scene_plan(self):
        plan = {"theme": "ocean", "scenes": [{
            "cue": "title_1", "template": "process", "placement": "right",
            "data": {"items": [{"label": "Notice", "icon": "eye", "at": "Start"},
                               {"label": "Name it", "icon": "not-a-real-icon"}]},
        }]}
        outputs = iter([json.dumps(TIMELINE), json.dumps(plan)])
        calls = []

        class FakeInteractions:
            def create(self, **kwargs):
                calls.append(kwargs)
                return SimpleNamespace(output_text=next(outputs))

        client = SimpleNamespace(interactions=FakeInteractions(), close=lambda: None)
        brief = GenerationBrief("Explain one small idea", "", "", 15, "", "")
        with patch.dict("os.environ", {"GENERATION_MODE": "plan", "VISION_REVIEW": "0"}), \
                patch.object(genai, "Client", return_value=client):
            _, html, metadata = generate_video_inputs(brief, "gemini-test", "test-key-plan")

        self.assertIn("Templates:", calls[1]["input"])
        self.assertIn('"process"', json.dumps(calls[1]["response_format"]["schema"]))
        self.assertIn("FR.fromPlan(PLAN, 15000)", html)
        self.assertIn('src="runtime/templates.js"', html)
        self.assertEqual(metadata["generation_mode"], "plan")
        self.assertEqual(metadata["scene_plan"]["scenes"][0]["data"]["items"][1]["icon"], "sparkles")

    @patch.dict("os.environ", {"GENERATION_MODE": "freeform", "VISION_REVIEW": "0"})
    def test_explicit_art_styles_select_their_renderer_and_persist_the_choice(self):
        from tests.test_story import SHORT
        routes = {"painting": ("pipeline.painting.paint_story", "story"),
                  "abstract": ("pipeline.generate._story_html", "story"),
                  "informative": ("pipeline.generate._plan_html", "explainer")}
        for style, (renderer, expected_format) in routes.items():
            with self.subTest(style=style), patch("pipeline.generate._gemini_json", return_value=json.dumps(SHORT)), \
                    patch(renderer, return_value=({"shots": []}, HTML)) as render:
                brief = GenerationBrief("A traveler returns a ticket", "", "", 15, "", "", style=style)
                _, html, metadata = generate_video_inputs(brief, "gemini-test", "test-provider-key")
                render.assert_called_once()
                self.assertEqual(html, HTML)
                self.assertEqual((metadata["video_format"], metadata["art_style"]), (expected_format, style))
                self.assertEqual(metadata["brief"]["style"], style)

    @patch.dict("os.environ", {"GENERATION_MODE": "plan"})
    def test_neon_uses_word_timed_linework_in_plan_mode(self):
        brief = GenerationBrief("How a tuning fork makes sound", "", "", 15, "", "", style="neon")
        outputs = [json.dumps(TIMELINE), json.dumps({"html": HTML})]
        with patch("pipeline.generate._gemini_json", side_effect=outputs) as generate:
            _, html, metadata = generate_video_inputs(brief, "gemini-test", "test-provider-key")
        self.assertIn("#fr-stage .fr-bg-base", html)
        self.assertLess(html.index("window.Neon ="), html.index("window.animation ="))
        self.assertIn("Neon.subject", generate.call_args_list[1].args[2])
        self.assertEqual(metadata["art_style"], "neon")
        self.assertEqual(metadata["video_format"], "explainer")
        self.assertEqual(metadata["generation_mode"], "freeform")
        self.assertIn("Neon linework direction", generate.call_args_list[1].args[2])

    @patch.dict("os.environ", {"GENERATION_MODE": "plan"})
    def test_paper_cut_authors_a_story_from_broad_visual_beats(self):
        brief = GenerationBrief("Sisyphus", "", "", 15, "", "", style="paper-cut")
        outputs = [json.dumps(TIMELINE), json.dumps({"html": HTML})]
        with patch("pipeline.generate._gemini_json", side_effect=outputs) as generate:
            _, _, metadata = generate_video_inputs(brief, "gemini-test", "test-provider-key")
        self.assertIn("recognize in silhouette", generate.call_args_list[0].args[2])
        self.assertIn("Paper Cut direction", generate.call_args_list[1].args[2])
        self.assertEqual(metadata["video_format"], "story")
        self.assertEqual(metadata["art_style"], "paper-cut")
        self.assertEqual(metadata["brief"]["style"], "paper-cut")

    def test_plan_mode_reports_invalid_plans_for_retry(self):
        bad = {"theme": "ocean", "scenes": [{"cue": "nope", "template": "bars", "placement": "right", "data": {}}]}
        outputs = iter([json.dumps(TIMELINE), json.dumps(bad)])
        client = SimpleNamespace(interactions=SimpleNamespace(
            create=lambda **kwargs: SimpleNamespace(output_text=next(outputs))), close=lambda: None)
        brief = GenerationBrief("Explain one small idea", "", "", 15, "", "")
        with patch.dict("os.environ", {"GENERATION_MODE": "plan", "VISION_REVIEW": "0"}), \
                patch.object(genai, "Client", return_value=client):
            with self.assertRaises(GenerationError) as caught:
                generate_video_inputs(brief, "gemini-test", "test-key-plan")
        self.assertEqual(caught.exception.stage, "plan")
        self.assertIn("cue 'nope' is not in the timeline", str(caught.exception))
        self.assertIn("needs 2-6 items", str(caught.exception))

    def test_rejects_an_api_key_in_the_user_brief_before_provider_call(self):
        key = "test-gemini-api-key-not-for-storage"
        brief = GenerationBrief(
            topic=f"Do not include this {key}",
            visual_style="",
            audience="",
            duration_seconds=30,
            must_include="",
            must_avoid="",
        )
        with patch.object(genai, "Client") as client_factory:
            with self.assertRaisesRegex(GenerationError, "Keep the API key out"):
                generate_video_inputs(brief, "gemini-test", key)
        client_factory.assert_not_called()

    def test_rejects_out_of_range_generation_duration(self):
        brief = GenerationBrief("Topic", "", "", 121, "", "")
        with patch.object(genai, "Client") as client_factory:
            with self.assertRaisesRegex(GenerationError, "15 to 120 seconds"):
                generate_video_inputs(brief, "gemini-test", "test-gemini-api-key")
        client_factory.assert_not_called()


if __name__ == "__main__":
    unittest.main()
