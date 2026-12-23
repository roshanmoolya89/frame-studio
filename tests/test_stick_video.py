import base64
import io
import json
import os
import tempfile
import unittest
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from pipeline.render import RenderError, capture_frames
from pipeline.sound import MAX_POPS, _limit
from pipeline.stick import MAX_LINE_CHARS, TALL_CAPTION_CHARS, draft_timeline
from pipeline.timeline import VERTICAL, WIDE, TimelineError, parse_json, parse_sized
from tools import stick_video

SCRIPT = {"title": "Test", "sections": [
    {"id": "a", "heading": "One", "lines": ["The robot waves hello.", "Then it stops."]},
    {"id": "b", "heading": "Two", "lines": ["The guard says no."]}]}
VIEWS = """
view('a_1', v => web() + who('bit', { x: 960, t: v.t, B: mixP([.1, .3], [.2, -.2], v.on('waves')) }));
view('b_1', v => gate(v.on('no')) + who('guard', { ...walk(v.t, 0, 1, 300, 700) }), { pops: ['no'] });
"""


class StickVideoTests(unittest.TestCase):
    def timeline(self, length=2000):
        with patch("tools.stick_video.synthesize", return_value=(Path("line.wav"), length)) as speak:
            timeline, audio = stick_video.build_timeline(SCRIPT, Path("cache"))
        self.assertTrue(all(call.args[4] == "say" for call in speak.call_args_list))  # never the paid voice
        self.assertEqual(sorted(audio), ["a_1", "a_2", "b_1"])
        return timeline

    def test_lines_follow_the_recorded_voice_without_overlapping(self):
        timeline = self.timeline()
        self.assertEqual((timeline.width, timeline.height), WIDE)
        starts = [(cue.start_ms, cue.end_ms) for cue in timeline.cues]
        self.assertEqual(starts, [(350, 2350), (2610, 4610), (5260, 7260)])
        self.assertEqual(timeline.duration_ms, 7260 + stick_video.ENDING_MS)

    def test_other_styles_still_accept_only_vertical_timelines(self):
        source = self.timeline().canonical_json()
        self.assertEqual(parse_json(source, WIDE).width, 1920)
        self.assertEqual(parse_sized(source).width, 1920)  # the app validates and renders either size
        with self.assertRaisesRegex(TimelineError, "only 1080x1920"):
            parse_json(source)

    def test_views_cut_with_the_narration_and_seek_deterministically(self):
        timeline = self.timeline()
        views = stick_video.inspect(stick_video.page(SCRIPT, VIEWS, timeline))
        self.assertEqual([(v["at"], v["start"]) for v in views], [("a_1", 0), ("b_1", 5140)])
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "animation.html"
            path.write_text(stick_video.page(SCRIPT, VIEWS, timeline), encoding="utf-8")
            first, _, again = capture_frames(path, timeline, [1000, 6500, 1000])
        self.assertEqual(first, again)
        self.assertEqual((int.from_bytes(first[16:20]), int.from_bytes(first[20:24])), WIDE)

    def test_long_holds_are_reported_even_when_the_character_idles(self):
        views = stick_video.inspect(stick_video.page(SCRIPT, VIEWS, self.timeline(4000)))
        problems = stick_video.staging_problems(views)
        self.assertEqual(len(problems), 1)
        self.assertRegex(problems[0], r"^a_1: holds still for [6-8]\.\d seconds")

    def test_unspoken_phrases_are_all_reported_with_their_view(self):
        broken = VIEWS.replace("'waves'", "'dances'").replace("v.on('no')", "v.on('yes')")
        with self.assertRaises(RenderError) as caught:
            stick_video.inspect(stick_video.page(SCRIPT, broken, self.timeline()))
        self.assertIn('a_1: "dances" is not spoken', str(caught.exception))
        self.assertIn('b_1: "yes" is not spoken', str(caught.exception))

    def test_long_videos_keep_sound_effects_to_the_end(self):
        self.assertEqual(_limit(MAX_POPS, 120_000), MAX_POPS)
        self.assertEqual(_limit(MAX_POPS, 180_000), 90)

    def test_example_lines_fit_the_captions(self):
        script = json.loads((stick_video.ROOT / "examples/ai-guard/script.json").read_text(encoding="utf-8"))
        lines = [line for section in script["sections"] for line in section["lines"]]
        self.assertTrue(all(len(line) <= MAX_LINE_CHARS for line in lines))

    def test_vertical_pages_reframe_every_view(self):
        timeline = stick_video.vertical(self.timeline())
        with self.assertRaisesRegex(RenderError, "b_1: is not framed for vertical"):
            stick_video.inspect(stick_video.page(SCRIPT, VIEWS, timeline, "tall('a_1', [500, 1420]);"))
        with self.assertRaisesRegex(RenderError, "z_9: there is no such view"):
            stick_video.inspect(stick_video.page(SCRIPT, VIEWS, timeline, "tall('z_9', [0, 900]);"))
        html = stick_video.page(SCRIPT, VIEWS, timeline, "tall('a_1', [500, 1420]); tall('b_1', v => web() + put(540, 40, text(0, 0, 'far too wide a label', 200)));")
        problems = stick_video.staging_problems(stick_video.inspect(html))
        self.assertTrue(any("b_1" in p and "run off the edge" in p for p in problems))
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "animation.html"
            path.write_text(html, encoding="utf-8")
            first, _, again = capture_frames(path, stick_video.vertical_captions(timeline), [1000, 6500, 1000])
        self.assertEqual(first, again)
        self.assertEqual((int.from_bytes(first[16:20]), int.from_bytes(first[20:24])), VERTICAL)

    def test_vertical_captions_are_short_and_keep_every_word_and_time(self):
        script = json.loads((stick_video.ROOT / "examples/ai-guard/script.json").read_text(encoding="utf-8"))
        timeline = draft_timeline(script)
        captions = parse_json(stick_video.vertical_captions(timeline).canonical_json())  # valid, ordered and not overlapping
        self.assertEqual(" ".join(cue.text for cue in captions.cues), " ".join(cue.text for cue in timeline.cues))
        self.assertLessEqual(max(len(cue.text) for cue in captions.cues), TALL_CAPTION_CHARS + 14)
        self.assertEqual({cue.start_ms for cue in timeline.cues} - {cue.start_ms for cue in captions.cues}, set())
        self.assertEqual(captions.duration_ms, timeline.duration_ms)

    def test_the_vertical_example_has_no_staging_problems(self):
        folder = stick_video.ROOT / "examples/ai-guard"
        script = json.loads((folder / "script.json").read_text(encoding="utf-8"))
        html = stick_video.page(script, (folder / "views.js").read_text(encoding="utf-8"), stick_video.vertical(draft_timeline(script)),
                                (folder / "views-tall.js").read_text(encoding="utf-8"))
        self.assertEqual(stick_video.staging_problems(stick_video.inspect(html)), [])


def gemini_client(seconds, words):
    """A stand-in for Gemini: a silent recording, then one time mark every 0.4 s per word."""
    data = io.BytesIO()
    with wave.open(data, "wb") as wav:
        wav.setparams((1, 2, 24000, 0, "NONE", ""))
        wav.writeframes(bytes(48000 * seconds))
    marks = [SimpleNamespace(type="word_info", text=word, start_offset=f"{n * .4:.1f}s", end_offset=f"{n * .4 + .3:.1f}s")
             for n, word in enumerate(words)]
    client = MagicMock()
    client.interactions.create.side_effect = [
        SimpleNamespace(output_audio=SimpleNamespace(data=base64.b64encode(data.getvalue()).decode())),
        SimpleNamespace(steps=[SimpleNamespace(content=[SimpleNamespace(annotations=marks)])])]
    return client


class GeminiVoiceTests(unittest.TestCase):
    WORDS = " ".join(line for section in SCRIPT["sections"] for line in section["lines"]).split()

    def record(self, root, client):
        with patch("google.genai.Client", return_value=client), patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
            return stick_video.gemini_timeline(SCRIPT, Path(root) / "narration" / "test", "Kore")

    def test_one_reading_times_every_word_and_is_reused_free(self):
        client = gemini_client(6, self.WORDS)
        with tempfile.TemporaryDirectory() as root:
            timeline, audio, requests = self.record(root, client)
            self.assertEqual(requests, {"tts_calls": 1, "alignment_calls": 1})
            again, _, repeat = self.record(root, client)
            self.assertTrue(audio.is_file())
        self.assertEqual((again, repeat), (timeline, {}))
        self.assertEqual(((timeline.width, timeline.height), timeline.duration_ms), (WIDE, 6000 + stick_video.ENDING_MS))
        sent = client.interactions.create.call_args_list[0].kwargs["input"][0]["content"][0]["text"]
        self.assertEqual(sent, "The robot waves hello.\nThen it stops.\n\nThe guard says no.")
        # Views cut and act on the recorded word times: "The guard" is the 8th word, "no" the 11th.
        views = stick_video.inspect(stick_video.page(SCRIPT, VIEWS, timeline))
        self.assertEqual(views[1]["start"], 7 * 400 - 120)

    def test_readings_may_run_past_two_minutes_only_here(self):
        with tempfile.TemporaryDirectory() as root:
            timeline, _, _ = self.record(root, gemini_client(200, self.WORDS))
            self.assertEqual(timeline.duration_ms, 200_000 + stick_video.ENDING_MS)
        with tempfile.TemporaryDirectory() as root, self.assertRaisesRegex(ValueError, "exceeds 5 minutes"):
            self.record(root, gemini_client(300, self.WORDS))

    def test_paid_voice_is_opt_in_and_needs_a_known_voice_and_key(self):
        example = str(stick_video.ROOT / "examples/ai-guard")
        stop = RuntimeError("stop")
        with patch("tools.stick_video.create_narration") as paid, patch("tools.stick_video.load_env"), \
                patch("tools.stick_video.build_timeline", side_effect=stop):
            with self.assertRaisesRegex(RuntimeError, "stop"):
                stick_video.main(["preview", example])
            with patch.dict(os.environ, {"GEMINI_API_KEY": ""}), self.assertRaisesRegex(ValueError, "GEMINI_API_KEY"):
                stick_video.main(["preview", example, "--engine", "gemini"])
            with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}), self.assertRaisesRegex(ValueError, "Choose a Gemini voice"):
                stick_video.main(["preview", example, "--engine", "gemini", "--voice", "Nobody"])
            paid.assert_not_called()


if __name__ == "__main__":
    unittest.main()
