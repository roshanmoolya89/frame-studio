import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pipeline.framing import FRAME_CHECKS
from pipeline.generate import GenerationError, review_scenes
from pipeline.jobs import JobStore, Worker
from pipeline.service import PipelineError
from pipeline.tasks import make_handlers
from pipeline.timeline import parse_json
from tests.test_app import GENERATION, fake_validate
from tools import claude_video

TIMELINE = parse_json(json.dumps({
    "schema_version": 1, "video": {"duration_ms": 15000, "width": 1080, "height": 1920, "fps": 30},
    "cues": [{"id": "title_1", "track": "top", "start_ms": 0, "end_ms": 15000, "text": "The hill"},
             {"id": "line_1", "track": "bottom", "start_ms": 0, "end_ms": 5000, "text": "He pushed the boulder."},
             {"id": "line_2", "track": "bottom", "start_ms": 6000, "end_ms": 12000, "text": "It rolled away."}]}))
HTML = """<!doctype html><body style="margin:0"><div id="b" style="position:absolute;top:800px;width:200px;height:200px"></div>
<script>window.animation = {durationMs: 15000, renderAt(t) {
  const b = document.getElementById('b');
  b.style.background = 'red';
  b.style.left = (t < 5500 ? 100 : 700) + 'px';
}};</script></body>"""


def problem(find="'red'", replace="'blue'", line=1):
    return {"line": line, "problem": "Boulder is hard to see", "edits": [{"find": find, "replace": replace}]}


class PaperCutReviewTests(unittest.TestCase):
    def review(self, *answers):
        replies = [a if isinstance(a, Exception) else json.dumps(a) for a in answers]
        with patch("pipeline.generate._gemini_json", side_effect=replies) as calls:
            html, report = review_scenes(HTML, TIMELINE, "paper-cut", "gemini-test", "test-provider-key")
        self.assertEqual(calls.call_count, len(answers), report)
        return html, report, [c.args[2] for c in calls.call_args_list]

    def test_clear_draft_costs_one_call_and_is_unchanged(self):
        html, report, (parts,) = self.review({"problems": []})
        self.assertEqual((html, report["issues"], report["reviewed"]), (HTML, [], True))
        self.assertIn(FRAME_CHECKS, parts[0]["text"])
        self.assertIn(HTML, parts[0]["text"])
        self.assertEqual([p["type"] for p in parts], ["text", "image"])
        self.assertIn(FRAME_CHECKS, claude_video.rules())  # the skill checks frames against the same list

    def test_verified_repair_is_kept_and_remaining_issues_are_reported(self):
        html, report, prompts = self.review({"problems": [problem(), problem("missing code", "x", 2)]},
                                            {"worse": False, "issues": ["Line 2: boulder leaves the frame"]})
        self.assertEqual(html, HTML.replace("'red'", "'blue'"))
        self.assertEqual([len(report[k]) for k in ("applied", "rejected")], [1, 1])
        self.assertEqual(report["issues"], ["Line 2: boulder leaves the frame"])
        self.assertIn("in this order: [1, 2]", prompts[1][0]["text"])  # line 2 changed with the shared code
        self.assertEqual([p["type"] for p in prompts[1]], ["text", "text", "image", "text", "image"])

    def test_unusable_repairs_keep_the_original_without_a_second_call(self):
        for name, fix in (("ambiguous", problem("b.style")), ("broken", problem("'red'", "nowhere.color")),
                          ("invisible", problem("'red'", "'#f00'")),
                          ("duration", problem("durationMs: 15000", "durationMs: 9000"))):
            with self.subTest(name):
                html, report, _ = self.review({"problems": [fix]})
                self.assertEqual(html, HTML)
                self.assertEqual((report["applied"], len(report["rejected"])), ([], 1))
                self.assertEqual(report["issues"], ["Line 1: Boulder is hard to see"])

    def test_worse_or_unverified_repair_keeps_the_original_and_its_known_issues(self):
        for answer in ({"worse": True, "issues": []}, GenerationError("offline", stage="vision review")):
            with self.subTest(str(answer)):
                html, report, _ = self.review({"problems": [problem()]}, answer)
                self.assertEqual((html, report["applied"]), (HTML, []))
                self.assertEqual(report["issues"], ["Line 1: Boulder is hard to see"])

    def test_failed_review_keeps_the_draft(self):
        html, report, _ = self.review(GenerationError("no test-provider-key", stage="vision review"))
        self.assertEqual(html, HTML)
        self.assertEqual(report["error"], "no [redacted]")

    def test_long_videos_are_split_across_sheets(self):
        cues = [{"id": "title_1", "track": "top", "start_ms": 0, "end_ms": 15000, "text": "The hill"}] + [
            {"id": f"line_{n}", "track": "bottom", "start_ms": n * 1000, "end_ms": n * 1000 + 900, "text": "Push."}
            for n in range(13)]
        timeline = parse_json(json.dumps(dict(TIMELINE.as_dict(), cues=cues)))
        with patch("pipeline.generate._gemini_json", return_value='{"problems": []}') as call:
            review_scenes(HTML, timeline, "paper-cut", "gemini-test", "test-provider-key")
        self.assertEqual([p["type"] for p in call.call_args.args[2]], ["text", "image", "image"])


class PaperCutJobTests(unittest.TestCase):
    def run_job(self, validate=fake_validate, style="paper-cut", enabled="1", issues=()):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            store = JobStore(root / "jobs.db")
            job = store.enqueue("generate", {"topic": "Sisyphus", "auto_render": True})
            metadata = dict(GENERATION, art_style=style, source_sha256=dict(GENERATION["source_sha256"]))
            with (patch("pipeline.generate.generate_video_inputs", return_value=(TIMELINE, HTML, metadata)),
                  patch("pipeline.generate.review_scenes",
                        return_value=("<p>fixed</p>", {"issues": list(issues)})) as review,
                  patch("pipeline.service.validate_job", side_effect=validate),
                  patch("pipeline.tts.tts_engine", return_value="espeak-ng"),
                  patch.dict("os.environ", {"VISION_REVIEW": enabled})):
                Worker(store, make_handlers(root / "jobs", root / "tts")).run_once()
            done = store.get(job["id"])
            self.assertEqual(done["status"], "complete", done["error"])
            return done["result"], review, store.latest_render(job["id"])

    def test_retried_draft_is_reviewed_once_and_the_repair_is_used(self):
        failures = iter([PipelineError("HTML validation failed: x", {"errors": ["HTML validation failed: x"]})])

        def validate(*args):
            error = next(failures, None)
            if error:
                raise error
            return fake_validate(*args)
        result, review, render = self.run_job(validate)
        self.assertEqual(review.call_count, 1)
        self.assertEqual((result["html"], result["draft_status"]), ("<p>fixed</p>", "draft_ready"))
        self.assertNotEqual(result["generation"]["source_sha256"]["html"], "html-hash")
        self.assertIsNotNone(render)

    def test_remaining_issues_stop_automatic_rendering(self):
        result, _, render = self.run_job(issues=["Line 1: hidden"])
        self.assertEqual(result["draft_status"], "needs_visual_review")
        self.assertIsNone(render)

    def test_other_styles_and_disabled_review_make_no_call(self):
        for options in ({"style": "neon"}, {"enabled": "0"}):
            with self.subTest(options):
                self.assertEqual(self.run_job(**options)[1].call_count, 0)


if __name__ == "__main__":
    unittest.main()
