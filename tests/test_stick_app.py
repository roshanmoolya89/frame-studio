"""The app's Stick Figure style, wide and vertical, with every Gemini call faked."""
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pipeline import stick
from pipeline.framing import FRAME_CHECKS, FRAMING_RULES, SCRIPT_RULE, STAGING_RULES
from pipeline.generate import GenerationBrief, GenerationError, generate_video_inputs, review_scenes
from pipeline.jobs import JobStore, Worker
from pipeline.render import RenderError, validate_animation
from pipeline.review import contact_sheet
from pipeline.tasks import make_handlers
from pipeline.timeline import VERTICAL, WIDE, TimelineError

KEY = "test-provider-key"
SCRIPT = {"title": "Hello", "music": "calm", "sections": [
    {"heading": "One", "lines": ["The robot waves hello to you."] * 4},
    {"heading": "Two", "lines": ["The guard says no to them."] * 3}]}
WAVE = "view('{}', v => web() + who('bit', {{ x: 960, t: v.t, B: mixP([.1, .3], [.2, -.2], v.on('hello')) }}));"
STOP = "view('{}', v => gate(v.on('no')) + who('guard', {{ x: 700 }}), {{ pops: ['no'] }});"
IDS = [f"s1_{n}" for n in range(1, 5)] + [f"s2_{n}" for n in range(1, 4)]
VIEWS = {"helpers": "", "views": [{"at": at, "code": (WAVE if at < "s2" else STOP).format(at)} for at in IDS]}


def brief(topic="A robot meets a guard", seconds=16, mode="adapt", shape="wide"):
    return GenerationBrief(topic, "", "", seconds, "", "", style="stick-figure", script_mode=mode, shape=shape)


def swap(at, code):
    return {"helpers": "", "views": [{"at": at, "code": code}]}


def example_answer():
    """The hand-written example, cut up the way Gemini returns it."""
    helpers, views = [], []
    for block in re.split(r"(?m)^(?=view\(|const |function |//)", (stick.EXAMPLE / "views.js").read_text(encoding="utf-8")):
        name = re.match(r"view\('([^']+)'", block)
        views.append({"at": name[1], "code": block}) if name else helpers.append(block)
    return {"helpers": "".join(helpers), "views": views}


class StickScriptTests(unittest.TestCase):
    def test_exact_words_keep_their_order_and_fit_the_captions(self):
        source = "First thought. Second one!\nA third.\n\n" + "word " * 40 + "end."
        script = stick.script_from_text(source)
        self.assertEqual([len(section["lines"]) for section in script["sections"]], [3, 2])
        self.assertEqual(stick.transcript(script).split(), source.split())
        stick.check_lines(script)
        self.assertEqual((stick.draft_timeline(script).width, stick.draft_timeline(script).height), WIDE)

    def test_scripts_of_the_wrong_length_are_refused_before_recording(self):
        with self.assertRaisesRegex(TimelineError, "42 spoken words; write about 312"):
            stick.parse_script(json.dumps(SCRIPT), 120)
        for broken in ("[]", '{"sections": []}', '{"sections": [{"lines": "x"}]}'):
            with self.subTest(broken), self.assertRaises(TimelineError):
                stick.parse_script(broken, 16)

    def test_only_this_style_may_run_past_two_minutes(self):
        with patch("pipeline.generate._gemini_json", side_effect=GenerationError("stop", stage="timeline")):
            with self.assertRaisesRegex(GenerationError, "stop"):
                generate_video_inputs(brief(seconds=240), "m", KEY)
            with self.assertRaisesRegex(GenerationError, "15 to 120"):
                generate_video_inputs(GenerationBrief("x", "", "", 240, "", ""), "m", KEY)


class StickDrawingTests(unittest.TestCase):
    def generate(self, *answers, **options):
        replies = [answer if isinstance(answer, Exception) else json.dumps(answer) for answer in answers]
        with patch("pipeline.generate._gemini_json", side_effect=replies) as calls:
            try:
                result = generate_video_inputs(options.pop("brief", brief()), "gemini-test", KEY, **options)
            except GenerationError as error:
                result = error
        self.assertEqual(calls.call_count, len(answers), result)
        return result, [call.args[2] for call in calls.call_args_list]

    def test_a_clean_draft_costs_two_calls_and_uses_the_shared_rules(self):
        (timeline, html, metadata), (script, views) = self.generate(SCRIPT, VIEWS)
        self.assertEqual((timeline.width, timeline.height), WIDE)
        self.assertEqual((metadata["art_style"], metadata["vision_review"]), ("stick-figure", None))
        self.assertIn(SCRIPT_RULE, script)
        for part in (FRAMING_RULES, STAGING_RULES, stick.KIT.read_text(encoding="utf-8"), "s2_3 ("):
            self.assertIn(part, views)
        self.assertNotIn(KEY, json.dumps(metadata) + html)
        self.assertEqual(len(stick.inspect(html)), 7)

    def test_a_vertical_draft_costs_the_same_and_is_drawn_for_the_tall_frame(self):
        tall = json.loads(json.dumps(VIEWS).replace("x: 960", "x: 540").replace("gate(v.on('no'))", "gate(v.on('no'), 660)").replace("x: 700", "x: 400"))
        long = json.loads(json.dumps(SCRIPT))
        long["sections"][0]["lines"][3] = "The robot waves hello to you, and then it waves hello to everyone else as well."
        (timeline, html, metadata), (script, views) = self.generate(long, tall, brief=brief(seconds=20, shape="vertical"))
        self.assertEqual((timeline.width, timeline.height), VERTICAL)
        self.assertEqual(metadata["brief"]["shape"], "vertical")
        self.assertIsNone(metadata["vision_review"])
        self.assertEqual([cue.id for cue in timeline.cues][3:5], ["s1_4-1", "s1_4-2"])  # short captions, whole lines for the views
        self.assertEqual([view["at"] for view in stick.inspect(html)], IDS)
        self.assertIn("vertical video for Shorts and Reels", script)
        self.assertIn("x 0 to 1080", views)
        self.assertNotIn("1920 wide", views)
        self.assertNotIn("tall('", views.split("Example narration")[1])
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "animation.html"
            path.write_text(html, encoding="utf-8")
            validate_animation(path, timeline)

    def test_vertical_repairs_keep_the_vertical_instructions(self):
        wide_label = {"helpers": "", "views": [{"at": "s1_1", "code": "view('s1_1', v => web() + text(1000, 300, 'off the side', 90));"}]}
        (_, _, metadata), prompts = self.generate(SCRIPT, wide_label, wide_label, brief=brief(shape="vertical"))
        self.assertIn("'off the side' run off the edge", metadata["vision_review"]["issues"][1])
        self.assertIn("x 0 to 1080", prompts[2])

    def test_vertical_limits_are_checked_before_any_call(self):
        for bad, message in ((brief(seconds=180, shape="vertical"), "15 to 150"), (brief(shape="square"), "Shape must be")):
            with self.subTest(message):
                self.assertIn(message, str(self.generate(brief=bad)[0]))
        words = "Go on. " * 60 + "This is a much longer sentence that will need two of the short captions. " * 45
        with patch("pipeline.narration.create_narration") as record:
            error, _ = self.generate(brief=brief(words, mode="exact", shape="vertical"), narration_voice="Kore", narration_dir="unused")
        self.assertIn("the words need 150 captions (limit 120)", str(error))
        record.assert_not_called()

    def test_the_vertical_example_draws_in_the_tall_frame(self):
        script = json.loads((stick.EXAMPLE / "script.json").read_text(encoding="utf-8"))
        views = stick.inspect(stick.page(script, stick.vertical_example(), stick.vertical(stick.draft_timeline(script))))
        self.assertGreater(len(views), 20)
        self.assertEqual([view["clipped"] for view in views if view["clipped"]], [])

    def test_only_failing_views_are_sent_back_and_all_are_named(self):
        broken = json.loads(json.dumps(VIEWS))
        broken["views"][1]["code"] = WAVE.format("s1_2").replace("'hello'", "'goodbye'")
        broken["views"][5]["code"] = "view('s2_2', v => web( );;)"
        # Syntax is checked first, because one unreadable view stops all the others from loading.
        (_, html, _), prompts = self.generate(SCRIPT, broken, swap("s2_2", STOP.format("s2_2")), swap("s1_2", WAVE.format("s1_2")))
        self.assertEqual(len(stick.inspect(html)), 7)
        self.assertIn("s2_2: ", prompts[2])
        self.assertIn('s1_2: "goodbye" is not spoken', prompts[3])
        self.assertNotIn("at s2_2:\n", prompts[3])
        self.assertLess(len(prompts[3]), len(prompts[1]))

    def test_unsafe_code_is_refused(self):
        bad = swap("s1_1", "view('s1_1', v => put(Math.random(), 0, web()));")
        bad["views"] += VIEWS["views"][1:]
        _, prompts = self.generate(SCRIPT, bad, swap("s1_1", WAVE.format("s1_1")))
        self.assertIn("s1_1: 'Math.random' is not allowed.", prompts[2])

    def test_repairs_stop_and_the_script_is_kept(self):
        bad = {"helpers": "", "views": [{"at": "s1_1", "code": "view('s1_1', v => nowhere);"}]}
        error, _ = self.generate(SCRIPT, bad, bad, bad)
        self.assertEqual(error.stage, "views")
        self.assertIn("nowhere is not defined", str(error))
        self.assertIn(stick.VIEWS_START, error.html)
        self.assertEqual(json.loads(error.retry_manifest)["sections"][1]["id"], "s2")
        (_, html, _), _ = self.generate(VIEWS, retry_manifest=error.retry_manifest)  # no second script
        self.assertIn("The guard says no", html)

    def test_a_still_view_or_lost_label_gets_one_repair_and_is_then_reported(self):
        still = {"helpers": "", "views": [
            {"at": "s1_1", "code": "view('s1_1', v => web() + text(1900, 300, 'far too wide', 90));"}]}
        (_, _, metadata), prompts = self.generate(SCRIPT, still, still)
        issues = metadata["vision_review"]["issues"]
        self.assertRegex(issues[0], "^s1_1: holds still for ")
        self.assertIn("'far too wide' run off the edge", issues[1])
        self.assertIn(issues[0], prompts[2])

    def test_the_example_passes_every_check_sent_to_gemini(self):
        script = json.loads((stick.EXAMPLE / "script.json").read_text(encoding="utf-8"))
        answer = example_answer()
        html, problems = stick.draw_views(script, stick.draft_timeline(script), brief(), lambda prompt, schema: json.dumps(answer))
        self.assertEqual(len(answer["views"]), 41)
        self.assertEqual(problems, [])
        self.assertIn("Who Guards the AI", json.dumps(script))
        self.assertGreater(len(stick.split_page(html)[1]), 20_000)


class StickReviewTests(unittest.TestCase):
    def setUp(self):
        self.script = stick.parse_script(json.dumps(SCRIPT), 16)
        self.timeline = stick.draft_timeline(self.script)
        self.html = stick.page(self.script, "\n".join(view["code"] for view in VIEWS["views"]), self.timeline)

    def review(self, *answers):
        with patch("pipeline.generate._gemini_json", side_effect=[json.dumps(answer) for answer in answers]) as calls:
            html, report = review_scenes(self.html, self.timeline, "stick-figure", "gemini-test", KEY)
        self.assertEqual(calls.call_count, len(answers), report)
        return html, report, [call.args[2] for call in calls.call_args_list]

    def test_review_sees_wide_frames_and_only_the_views_code(self):
        html, report, (parts,) = self.review({"problems": []})
        self.assertEqual((html, report["reviewed"], report["issues"]), (self.html, True, []))
        self.assertIn(FRAME_CHECKS, parts[0]["text"])
        self.assertIn("16:9 stick figure video", parts[0]["text"])
        self.assertIn("view('s1_1'", parts[0]["text"])
        self.assertNotIn("function finish", parts[0]["text"])
        self.assertEqual([part["type"] for part in parts], ["text", "image", "image"])  # 14 frames, 12 per sheet

    def test_a_repair_that_breaks_the_staging_checks_is_dropped(self):
        fix = {"line": 5, "problem": "Guard is hidden", "edits": [{"find": "view('s2_1', v => gate(v.on('no'))",
                                                                   "replace": "view('s2_1', v => gate(0) + text(1910, 300, 'halt there', 80)"}]}
        html, report, _ = self.review({"problems": [fix]})
        self.assertEqual(html, self.html)
        self.assertIn("leaves the picture", report["rejected"][0]["reason"])

    def test_a_better_view_is_kept(self):
        fix = {"line": 5, "problem": "Guard is small", "edits": [{"find": "view('s2_1', v => gate(v.on('no')) + who('guard', { x: 700 })",
                                                                  "replace": "view('s2_1', v => gate(v.on('no')) + who('guard', { x: 700, k: 1.3 })"}]}
        html, report, _ = self.review({"problems": [fix]}, {"worse": False, "issues": []})
        self.assertIn("k: 1.3", html)
        self.assertEqual((len(report["applied"]), report["issues"]), (1, []))


class StickJobTests(unittest.TestCase):
    def test_a_topic_becomes_a_rendered_wide_video(self):
        self.render_topic("wide")

    def test_a_topic_becomes_a_rendered_vertical_video(self):
        self.render_topic("vertical")

    def render_topic(self, shape):
        """The whole app route with a local voice stand-in: script, recording, drawing, review, export."""
        def speak(cue, voice, rate, cache, *_):
            path = Path(cache) / "tone.wav"
            if not path.exists():
                import wave
                path.parent.mkdir(parents=True, exist_ok=True)
                with wave.open(str(path), "wb") as wav:
                    wav.setparams((2, 2, 48000, 0, "NONE", ""))
                    wav.writeframes(bytes(4 * 48000 // 2))
            return path, 500
        script = {"title": "Hi", "music": "calm", "sections": [{"heading": "One", "lines": ["The robot waves hello."]}]}
        answers = [json.dumps(answer) for answer in (script, swap("s1_1", WAVE.format("s1_1")), {"problems": []})]
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            store = JobStore(root / "jobs.db")
            payload = {"topic": "A robot", "style": "stick-figure", "shape": shape, "duration_seconds": 15, "auto_render": True, "voice": "test", "model": "m"}
            job = store.enqueue("generate", payload)
            with (patch("pipeline.generate._gemini_json", side_effect=answers) as calls, patch("pipeline.tts.synthesize", side_effect=speak),
                  patch("pipeline.stick.WORDS_PER_SECOND", .27), patch("pipeline.tts.tts_engine", return_value="say"),
                  patch("pipeline.service.tts_engine", return_value="say"), patch("pipeline.service.available_voices", return_value=["test"]),
                  patch.dict("os.environ", {"GEMINI_API_KEY": KEY, "VISION_REVIEW": "1"})):
                worker = Worker(store, make_handlers(root / "jobs", root / "tts"))
                worker.run_once()
                done = store.get(job["id"])
                self.assertEqual(done["status"], "complete", done["error"])
                self.assertEqual(calls.call_count, 3)
                worker.run_once()
            render = store.get(store.latest_render(job["id"]))
            self.assertEqual(render["status"], "complete", render["error"])
            self.assertEqual(render["result"]["report"]["sound"]["music"], "calm")
            video = json.loads((root / "jobs" / render["id"] / "manifest.json").read_text(encoding="utf-8"))["video"]
            self.assertEqual((video["width"], video["height"]), VERTICAL if shape == "vertical" else WIDE)
            self.assertTrue((root / "jobs" / render["id"] / "video.mp4").is_file())  # size, codec and length are verified on export


if __name__ == "__main__":
    unittest.main()
