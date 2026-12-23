"""The Cartoon style: script, pauses, paintings, drawing, review and export, with every Gemini call faked."""
import array
import json
import re
import tempfile
import unittest
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from pipeline import cartoon, stick
from pipeline.framing import FRAMING_RULES, SCRIPT_RULE, STAGING_RULES
from pipeline.generate import GenerationBrief, GenerationError, generate_video_inputs, review_scenes
from pipeline.generation_metrics import measure_requests
from pipeline.jobs import JobStore, Worker
from pipeline.narration import insert_pauses
from pipeline.render import RenderError
from pipeline.tasks import make_handlers
from pipeline.timeline import VERTICAL, Cue, Timeline, TimelineError, Word
from tools import stick_video

KEY = "test-provider-key"
PICTURE = (cartoon.EXAMPLE / "places/sky.jpg").read_bytes()
SCRIPT = {"title": "The Goat", "subtitle": "a tall tale", "music": "curious",
          "places": [{"id": "Hill Top", "description": "A green hill."}, {"id": "barn", "description": "A red barn."}],
          "sections": [{"heading": "One", "lines": [{"text": "The goat climbs the hill. It waits.", "pause": 0}, {"text": "Nobody asked it to do that.", "pause": 9}]},
                       {"heading": "Two", "lines": [{"text": "The farmer waves at the goat.", "pause": 0}, {"text": "The goat does not wave back.", "pause": .1}]}]}
CAST = "CAST.goat = { kind: 'animal', ears: 'pointy' }; CAST.farmer = { hat: 'cap' };"
IDS = ["s1_1", "s1_2", "s2_1", "s2_2"]


def drawn(at, place="hill_top", who="goat", extra=""):
    word = {"s1_1": "climbs", "s1_2": "asked", "s2_1": "waves", "s2_2": "wave"}[at]
    return {"at": at, "code": f"view('{at}', v => place('{place}', {{ zoom: 1.2 }}, act('{who}', {{ x: mix(300, 600, v.on('{word}', 1)), y: 800{extra} }})));"}


VIEWS = {"helpers": CAST, "views": [drawn("s1_1"), drawn("s1_2"), drawn("s2_1", "barn", "farmer"), drawn("s2_2")]}


def brief(topic="A goat on a hill", seconds=15, mode="adapt"):
    return GenerationBrief(topic, "", "", seconds, "", "", style="cartoon", script_mode=mode)


def tone(path, milliseconds, rate=48000):
    with wave.open(str(path), "wb") as wav:
        wav.setparams((2, 2, rate, 0, "NONE", ""))
        wav.writeframes(array.array("h", [1000] * (rate * milliseconds // 1000 * 2)).tobytes())


class CartoonScriptTests(unittest.TestCase):
    def test_the_script_is_cleaned_and_pauses_are_limited(self):
        script = cartoon.parse_script(json.dumps(SCRIPT), 15)
        self.assertEqual([place["id"] for place in script["places"]], ["hill_top", "barn"])
        self.assertEqual(script["pauses"], {"s1_2": cartoon.MAX_PAUSE_SECONDS})
        self.assertEqual(script["sections"][1]["id"], "s2")

    def test_a_split_line_keeps_its_pause_at_the_end(self):
        long = {**SCRIPT, "sections": [{"heading": "", "lines": [{"text": "word " * 30 + "end.", "pause": 1}]}]}
        self.assertEqual(cartoon.parse_script(json.dumps(long), 15)["pauses"], {"s1_2": 1})

    def test_a_sentence_is_never_stopped_halfway(self):
        rows = [{"text": "So he made wings, out of feathers...", "pause": 1.5}, {"text": "...and wax.", "pause": 1}, {"text": "It held.", "pause": 0}]
        script = cartoon.parse_script(json.dumps({**SCRIPT, "sections": [{"heading": "", "lines": rows + [{"text": "word " * 14 + "end.", "pause": 0}]}]}), 15)
        self.assertEqual(script["sections"][0]["lines"][0], "So he made wings, out of feathers... and wax.")
        self.assertEqual(script["pauses"], {"s1_1": 1})
        timeline = stick.draft_timeline(script)
        self.assertEqual(cartoon.captions(timeline).cues[0].text, "So he made wings, out of feathers... and wax.")
        by_hand = {"sections": [{"id": "a", "lines": ["He made wings, and", "he left."]}], "pauses": {"a_1": 1}}
        with self.assertRaisesRegex(ValueError, "middle of a sentence"):
            stick.check_lines(by_hand)

    def test_unusable_scripts_are_refused_before_anything_is_paid_for(self):
        for change, message in (({"places": []}, "at least one place"), ({"title": "\u0917"}, "plain letters"), ({"sections": [{"lines": ["x"]}]}, "spoken lines")):
            with self.subTest(message), self.assertRaisesRegex(TimelineError, message):
                cartoon.parse_script(json.dumps({**SCRIPT, **change}), 15)

    def test_short_videos_pay_for_fewer_paintings(self):
        self.assertEqual([cartoon.place_limit(seconds) for seconds in (15, 60, 90, 120, 170)], [2, 4, 5, 6, 6])
        many = {**SCRIPT, "places": [{"id": f"p{n}", "description": "x"} for n in range(9)]}
        self.assertEqual(len(cartoon.parse_script(json.dumps(many), 15)["places"]), 2)

    def test_supplied_words_are_kept_and_only_the_staging_is_asked_for(self):
        plan = {"title": "Goat", "subtitle": "", "music": "calm", "places": SCRIPT["places"], "pauses": [{"line": "s1_1", "seconds": 1}, {"line": "s9_9", "seconds": 1}]}
        source = "The goat sat down. Then it left."
        ask = MagicMock(return_value=json.dumps(plan))
        script = cartoon.plan_supplied_words(source, brief(source, mode="exact"), ask)
        self.assertEqual((stick.transcript(script).split(), script["pauses"], ask.call_count), (source.split(), {"s1_1": 1}, 1))
        with self.assertRaisesRegex(cartoon.SuppliedWordsError, "split it into two"):
            cartoon.plan_supplied_words("Far too many words here. " * 90, brief(), ask)
        self.assertEqual(ask.call_count, 1)

    def test_captions_never_show_the_next_sentence(self):
        timeline = stick.draft_timeline(cartoon.parse_script(json.dumps(SCRIPT), 15))
        self.assertEqual([cue.text for cue in cartoon.captions(timeline).cues][:3], ["The goat climbs the hill.", "It waits.", "Nobody asked it to do that."])
        self.assertEqual((cartoon.captions(timeline).width, cartoon.captions(timeline).height), VERTICAL)


class PauseTests(unittest.TestCase):
    timeline = Timeline(3000, *VERTICAL, 30, (Cue("a", "bottom", 0, 900, "One two.", (Word("One", 0, 400), Word("two.", 450, 900))),
                                              Cue("b", "bottom", 1100, 2000, "Three.")))

    def test_silence_goes_between_the_lines_and_moves_the_later_words(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "narration.wav"
            tone(path, 2500)
            later = insert_pauses(self.timeline, path, {"a": 1.5, "b": .5})
            with wave.open(str(path)) as wav:
                sound = array.array("h", wav.readframes(wav.getnframes()))
        self.assertEqual([(cue.start_ms, cue.end_ms) for cue in later.cues], [(0, 900), (2600, 3500)])
        self.assertEqual((later.duration_ms, later.cues[0].words[1].start_ms), (5000, 450))
        self.assertEqual(len(sound), 96 * 4000)  # the last pause only holds the picture
        self.assertEqual(set(sound[96 * 1000:96 * 2500]), {0})
        self.assertEqual((sound[96 * 900], sound[96 * 2600]), (1000, 1000))

    def test_the_pause_goes_in_the_quietest_moment_when_word_times_are_off(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "narration.wav"
            tone(path, 2500)
            with wave.open(str(path)) as wav:
                params, sound = wav.getparams(), array.array("h", wav.readframes(wav.getnframes()))
            sound[96 * 1080:96 * 1160] = array.array("h", bytes(2 * 96 * 80))  # the breath is later than the times say
            with wave.open(str(path), "wb") as wav:
                wav.setparams(params)
                wav.writeframes(sound.tobytes())
            insert_pauses(self.timeline, path, {"a": 1})
            with wave.open(str(path)) as wav:
                after = array.array("h", wav.readframes(wav.getnframes()))
        self.assertEqual(sum(1 for value in after if value == 1000), sum(1 for value in sound if value == 1000))  # no speech was faded

    def test_nothing_changes_without_pauses(self):
        self.assertIs(insert_pauses(self.timeline, Path("missing.wav"), {}), self.timeline)


class PaintingTests(unittest.TestCase):
    PLACES = [{"id": "hill", "description": "A hill."}, {"id": "barn", "description": "A barn."}]

    def paint(self, answers, cache, places=PLACES):
        metrics = {}
        with patch("pipeline.cartoon._paint", side_effect=answers) as calls, measure_requests(metrics):
            try:
                return cartoon.paint_places(places, "", KEY, Path(cache)), calls, metrics
            except ValueError as error:
                return error, calls, metrics

    def test_paintings_are_paid_for_once(self):
        with tempfile.TemporaryDirectory() as cache:
            painted, _, metrics = self.paint([PICTURE, PICTURE], cache)
            self.assertEqual((list(painted), metrics), (["hill", "barn"], {"image_calls": 2}))
            again, calls, metrics = self.paint([], cache)
            self.assertEqual((again, calls.call_count, metrics), (painted, 0, {}))

    def test_a_failed_painting_is_tried_once_more_and_the_others_are_kept(self):
        with tempfile.TemporaryDirectory() as cache:
            painted, _, metrics = self.paint([RuntimeError("busy"), PICTURE], cache, self.PLACES[:1])
            self.assertEqual((list(painted), metrics["image_calls"]), (["hill"], 2))
            error, _, metrics = self.paint([RuntimeError("busy")] * 2, cache)
            self.assertIn("'barn' could not be painted: busy", str(error))
            self.assertEqual(metrics["image_calls"], 2)

    def test_the_request_uses_the_shared_look_and_the_result_is_small(self):
        import base64
        client = MagicMock()
        client.__enter__.return_value = client
        client.interactions.create.return_value = SimpleNamespace(output_image=SimpleNamespace(data=base64.b64encode(PICTURE).decode()))
        with patch("google.genai.Client", return_value=client):
            picture = cartoon._paint(cartoon.place_prompt("A barn."), "image-model", KEY)
        request = client.interactions.create.call_args.kwargs
        self.assertEqual((request["model"], request["response_format"]["aspect_ratio"]), ("image-model", "5:4"))
        self.assertEqual([part["type"] for part in request["input"]], ["image", "text"])
        self.assertLessEqual(len(picture), cartoon.MAX_PLACE_BYTES)


class CartoonDrawingTests(unittest.TestCase):
    def generate(self, *answers, **options):
        with (patch("pipeline.generate._gemini_json", side_effect=[json.dumps(answer) for answer in answers]) as calls, tempfile.TemporaryDirectory() as cache,
              patch.object(cartoon, "ROOT", Path(cache)), patch("pipeline.cartoon._paint", return_value=PICTURE) as paint):
            try:
                result = generate_video_inputs(options.pop("brief", brief()), "gemini-test", KEY, **options)
            except GenerationError as error:
                result = error
        self.assertEqual(calls.call_count, len(answers), result)
        return result, [call.args[2] for call in calls.call_args_list], paint.call_count

    def test_a_clean_draft_costs_two_text_calls_and_one_painting_per_place(self):
        (timeline, html, metadata), (script, drawing), paintings = self.generate(SCRIPT, VIEWS)
        self.assertIn(SCRIPT_RULE, script)
        self.assertIn(FRAMING_RULES, drawing[0]["text"])
        self.assertIn(STAGING_RULES, drawing[0]["text"])
        self.assertIn("[then 2.5 silent seconds for a visual gag]", drawing[0]["text"])
        self.assertEqual([part["type"] for part in drawing], ["text", "text", "text", "image", "text", "image"])  # it sees the real paintings
        self.assertEqual((timeline.width, timeline.height), VERTICAL)
        self.assertEqual((metadata["art_style"], metadata["vision_review"], paintings), ("cartoon", None, 2))
        self.assertLess(len(html), cartoon.MAX_HTML_BYTES)

    def test_only_the_failing_view_is_redrawn(self):
        for code, problem in ((drawn("s2_1", "moon", "farmer"), "there is no place 'moon'"), (drawn("s2_1", "barn", "wolf"), "'wolf' is not in CAST"),
                              (drawn("s2_1", "barn", "farmer", ", mood: 'hangry'"), "there is no mood 'hangry'"),
                              (drawn("s2_1", "barn", "farmer", ", L: 'sideways'"), "there is no pose 'sideways'"),
                              ({"at": "s2_1", "code": "view('s2_1', v => act('farmer', { x: 500 }));"}, "inside one place()"),
                              (drawn("s2_1", "barn", "farmer", ", hop: -500"), "farmer's face is cut off")):
            with self.subTest(problem):
                broken = {"helpers": CAST, "views": [code if view["at"] == "s2_1" else view for view in VIEWS["views"]]}
                (_, _, metadata), prompts, paintings = self.generate(SCRIPT, broken, {"helpers": "", "views": [VIEWS["views"][2]]})
                self.assertIn(problem, prompts[2][0]["text"])
                self.assertNotIn("at s1_1:\n", prompts[2][0]["text"])
                self.assertEqual((metadata["vision_review"], paintings), (None, 2))

    def test_a_cut_inside_a_phrase_is_sent_back(self):
        late = {"at": "s2_1@at the", "code": drawn("s2_2")["code"].replace("s2_2", "s2_1@at the").replace("'wave'", "'goat'")}
        broken = {"helpers": CAST, "views": [*VIEWS["views"][:3], late, VIEWS["views"][3]]}
        (_, _, metadata), prompts, _ = self.generate(SCRIPT, broken, {"helpers": "", "views": [{"at": "s2_1@at the", "code": ""}]})
        self.assertIn("s2_1@at the: cuts in the middle of a phrase, right after 'waves'", prompts[2][0]["text"])
        self.assertIsNone(metadata["vision_review"])

    def test_a_failed_painting_keeps_the_script_and_is_not_retried_automatically(self):
        with patch("pipeline.cartoon.paint_places", side_effect=ValueError("no quota " + KEY)):
            error, _, _ = self.generate(SCRIPT)
        self.assertEqual((error.stage, json.loads(error.retry_manifest)["title"]), ("artwork", "The Goat"))
        self.assertNotIn(KEY, str(error))

    def test_supplied_words_that_are_too_long_stop_before_any_call(self):
        error, _, paintings = self.generate(brief=brief("Far too many words here. " * 90, mode="exact"))
        self.assertEqual((error.stage, paintings), ("request", 0))

    def test_cartoons_keep_the_two_minute_limit(self):
        error, _, _ = self.generate(brief=brief(seconds=150))
        self.assertIn("15 to 120", str(error))

    def test_review_sends_the_views_but_not_the_embedded_paintings(self):
        script = cartoon.parse_script(json.dumps(SCRIPT), 15)
        timeline = stick.vertical(stick.draft_timeline(script))
        html = cartoon.page(script, "\n".join([CAST, *(view["code"] for view in VIEWS["views"])]), timeline, {"hill_top": PICTURE, "barn": PICTURE})
        with patch("pipeline.generate._gemini_json", return_value=json.dumps({"problems": []})) as calls:
            kept, report = review_scenes(html, cartoon.captions(timeline), "cartoon", "gemini-test", KEY)
        self.assertEqual((kept, report["reviewed"], calls.call_count), (html, True, 1), report)
        text = calls.call_args.args[2][0]["text"]
        self.assertIn("9:16 2D cartoon", text)
        self.assertIn("view('s1_1'", text)
        self.assertNotIn("base64", text)


class CartoonExampleTests(unittest.TestCase):
    def test_the_example_passes_every_check_and_obeys_the_script_limits(self):
        script = json.loads((cartoon.EXAMPLE / "script.json").read_text(encoding="utf-8"))
        stick.check_lines(script)
        self.assertLessEqual(max(script["pauses"].values()), cartoon.MAX_PAUSE_SECONDS)
        views = (cartoon.EXAMPLE / "views.js").read_text(encoding="utf-8")
        self.assertIsNone(stick._FORBIDDEN.search(views))
        timeline = insert_pauses(stick.vertical(stick.draft_timeline(script)), None, script["pauses"])
        places = stick_video.cartoon_places(script, cartoon.EXAMPLE)
        report = stick.inspect(cartoon.page(script, views, timeline, places))
        self.assertEqual(stick.staging_problems(report), [])
        used = {match for match in re.findall(r"place\('(\w+)'", views)}
        self.assertEqual(used, set(places))

    def test_things_change_material_and_rays_stay_behind_faces(self):
        script = cartoon.parse_script(json.dumps(SCRIPT), 15)
        timeline = stick.vertical(stick.draft_timeline(script))
        change = "prop('chicken', 700, 700, { into: 'gold', turned: %s }), act('goat', { x: 300, y: 800, into: 'stone', turned: 1 }), shine(1, 300, 500)"

        def draw(turned, material="gold"):
            return (CAST + "".join(f"view('{at}', v => place('hill_top', {{}}, {change % turned}, C(100 + v.t * 40, 600, 20, 'red')));" for at in IDS)).replace("'gold'", f"'{material}'")

        def markup(turned):
            page = cartoon.page(script, draw(turned), timeline, {"hill_top": PICTURE, "barn": PICTURE})
            return stick._in_browser(lambda tab: (tab.set_content(page, wait_until="load"), tab.evaluate("window.animation.renderAt(1500, window.STICK.timeline)"), tab.content())[2])

        plain, gold = markup("0"), markup("1")
        self.assertNotIn('<g filter="url(#gold)"', plain)
        self.assertIn('<g filter="url(#gold)"', gold)
        self.assertLess(gold.index('data-back="1"'), gold.index('<g filter="url(#gold)"'))  # rays first, so never over a face
        with self.assertRaisesRegex(RenderError, "nothing can turn into 'cheese'"):
            stick.inspect(cartoon.page(script, draw("1", "cheese"), timeline, {"hill_top": PICTURE, "barn": PICTURE}))

    def staged(self, drawing, helpers=""):
        """The kit's report for the first view when every view shows this drawing."""
        script = cartoon.parse_script(json.dumps(SCRIPT), 15)
        views = CAST + helpers + "".join(f"view('{at}', v => place('hill_top', {{}}, {drawing}, C(100 + v.t * 40, 840, 5, 'red')));" for at in IDS)
        report = stick.inspect(cartoon.page(script, views, stick.vertical(stick.draft_timeline(script)), {"hill_top": PICTURE, "barn": PICTURE}))
        return report[0], stick.staging_problems(report)

    def test_things_that_are_never_seen_are_reported(self):
        report, problems = self.staged("prop('star', 540, 600, { k: .5 }), prop('house', 540, 790), prop('key', 1500, 300), prop('coin', 100, 300)")
        self.assertEqual(report["unseen"], ["star", "key"])  # one covered by the house, one outside the picture
        self.assertIn("s1_1: star is drawn but never seen", problems[0])
        self.assertEqual(self.staged("prop('house', 540, 790), prop('star', 540, 600, { k: .5 })")[1], [])

    def test_a_mark_stays_beside_the_head_and_one_on_a_face_is_reported(self):
        self.assertEqual(self.staged("prop('question', 540, 400), act('farmer', { x: 540 }), prop('question', 540, 400)")[0]["covered"], [["question", "farmer"]])
        for pose in ("mark: 'sweat'", "mark: 'heart', look: 'right'", "mark: 'question', flip: true, look: 'left', r: 15", "mark: 'alert', R: 'up'"):
            for who in ("farmer", "goat", "ghost"):
                with self.subTest(pose, who=who):
                    self.assertEqual(self.staged(f"act('{who}', {{ x: 540, {pose} }})", "CAST.ghost = { kind: 'shadow', horns: true };")[1], [])

    def test_a_hand_that_cannot_reach_is_reported(self):
        near, far = ("act('farmer', { x: 640, y: 790, L: reach('down', { at: topOf('chest', %d, 790, 1.2) }, 1) })" % x for x in (430, 100))
        self.assertEqual((self.staged(near)[0]["missed"], self.staged(far)[0]["missed"]), ([], ["farmer"]))
        self.assertEqual(self.staged(far.replace(", 1) })", ", 0) })"))[0]["missed"], [])  # it has not started to reach

    def test_things_stand_on_each_other_whatever_their_sizes(self):
        script = cartoon.parse_script(json.dumps(SCRIPT), 15)
        stack = "prop('table', 540, 800, { k: 1.2, on: { prop: 'chest', k: .7, on: { prop: 'cactus', k: .5 } } })"
        views = CAST + "".join(f"view('{at}', v => place('hill_top', {{}}, {stack}));" for at in IDS)
        page = cartoon.page(script, views, stick.vertical(stick.draft_timeline(script)), {"hill_top": PICTURE, "barn": PICTURE})
        boxes = stick._in_browser(lambda tab: (tab.set_content(page), tab.evaluate("""() => { STICK.check = true; window.animation.renderAt(100); return Object.fromEntries(
            [...document.querySelectorAll('[data-item]')].map(e => [e.dataset.item, [...e.children].filter(c => !c.dataset.item && !c.querySelector('[data-item]')).map(c => c.getBoundingClientRect()).reduce((a, r) => [Math.min(a[0], r.top), Math.max(a[1], r.bottom), Math.max(a[2], r.width)], [1e9, 0, 0])])); }"""))[1])
        self.assertAlmostEqual(boxes["chest"][1], boxes["table"][0], delta=12)
        self.assertLess(boxes["cactus"][1], boxes["chest"][1] - 60)
        self.assertAlmostEqual(boxes["chest"][2], 192 * .7, delta=12)  # sizes are not multiplied by the table's
        with self.assertRaisesRegex(RenderError, "take it off before the lid opens"):
            self.staged("prop('chest', 540, 800, { open: 1, on: 'cactus' })")

    def test_captions_break_before_a_joining_word(self):
        text = "Weeping, Midas sprinted to the river Pactolus to wash away his greedy blessing."
        timeline = Timeline(5000, *VERTICAL, 30, (Cue("a", "bottom", 0, 4000, text),))
        self.assertEqual([cue.text for cue in cartoon.captions(timeline).cues], ["Weeping, Midas sprinted to the river Pactolus", "to wash away his greedy blessing."])

    def test_every_name_in_the_reference_really_exists(self):
        """The prompt describes the kit by its comment, so the two must not drift apart."""
        reference, kit = cartoon.kit_reference(), cartoon.KIT.read_text(encoding="utf-8")
        props = set(re.findall(r"'(\w+)'", reference.split("  Standing, with")[1].split("bubble(")[0]))
        body = kit.split("const PROPS = {")[1].split("\nfunction prop(")[0]
        self.assertEqual({name for name in props if not re.search(rf"\b{name}: \(", body)}, set())
        self.assertGreater(len(props), 50)
        poses = re.search(r"poses: (.+?)\.", reference)[1]
        self.assertEqual(set(re.findall(r"'(\w+)'", poses)), set(re.findall(r"(\w+): \[", kit.split("const POSES = {")[1].split("};")[0])))
        moods = reference.split("mood: ")[1].split(",\n")[0]
        self.assertEqual(set(re.findall(r"'(\w+)'", moods)), set(re.findall(r"(\w+): \[", kit.split("const MOODS = {")[1].split("};")[0])))

    def test_the_command_line_refuses_missing_paintings_without_paying(self):
        with tempfile.TemporaryDirectory() as folder, patch("pipeline.cartoon.paint_places") as paint:
            with self.assertRaisesRegex(ValueError, "No painting for hill"):
                stick_video.cartoon_places({"places": [{"id": "hill", "description": "x"}]}, Path(folder))
        paint.assert_not_called()


class CartoonJobTests(unittest.TestCase):
    def test_a_topic_becomes_a_rendered_cartoon(self):
        """The whole app route with a local voice stand-in: script, recording, pauses, paintings, drawing, review, export."""
        def speak(cue, voice, rate, cache, *_):
            path = Path(cache) / "tone.wav"
            if not path.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
                tone(path, 500)
            return path, 500
        script = {**SCRIPT, "sections": [{"heading": "One", "lines": [{"text": "The goat climbs the hill.", "pause": .6}, {"text": "Nobody asked it to.", "pause": 0}]}]}
        answers = [json.dumps(answer) for answer in (script, {"helpers": CAST, "views": VIEWS["views"][:2]}, {"problems": []})]
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            store = JobStore(root / "jobs.db")
            job = store.enqueue("generate", {"topic": "A goat", "style": "cartoon", "duration_seconds": 15, "auto_render": True, "voice": "test", "model": "m"})
            with (patch("pipeline.generate._gemini_json", side_effect=answers) as calls, patch("pipeline.cartoon._paint", return_value=PICTURE),
                  patch("pipeline.tts.synthesize", side_effect=speak), patch("pipeline.stick.WORDS_PER_SECOND", .7), patch("pipeline.tts.tts_engine", return_value="say"),
                  patch("pipeline.service.tts_engine", return_value="say"), patch("pipeline.service.available_voices", return_value=["test"]),
                  patch.dict("os.environ", {"GEMINI_API_KEY": KEY, "VISION_REVIEW": "1"})):
                worker = Worker(store, make_handlers(root / "jobs", root / "tts"))
                worker.run_once()
                done = store.get(job["id"])
                self.assertEqual(done["status"], "complete", done["error"])
                self.assertEqual((calls.call_count, done["result"]["generation"]["metrics"]["image_calls"]), (3, 2))
                worker.run_once()
            render = store.get(store.latest_render(job["id"]))
            self.assertEqual(render["status"], "complete", render["error"])
            video = json.loads((root / "jobs" / render["id"] / "manifest.json").read_text(encoding="utf-8"))["video"]
            self.assertEqual((video["width"], video["height"]), VERTICAL)
            self.assertEqual(video["duration_ms"], 200 + 500 + 450 + 600 + 500 + 450 + 400)  # the pause is in the finished video
            self.assertTrue((root / "jobs" / render["id"] / "video.mp4").is_file())


if __name__ == "__main__":
    unittest.main()
