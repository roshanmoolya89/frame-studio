import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from pipeline.narration import align_cues
from pipeline.render import RenderError, validate_animation
from pipeline.runtime_assets import (
    RUNTIME_FILES, ensure_runtime_tags, install_runtime, preview_bundle,
)
from pipeline.timeline import Cue, TimelineError, parse_json


ROOT = Path(__file__).resolve().parents[1]


def timeline_with_words(words):
    return json.dumps({
        "schema_version": 1,
        "video": {"duration_ms": 4000, "width": 1080, "height": 1920, "fps": 30},
        "cues": [
            {"id": "t1", "track": "top", "start_ms": 0, "end_ms": 4000, "text": "HEADLINE"},
            {"id": "b1", "track": "bottom", "start_ms": 100, "end_ms": 2000,
             "text": "Hello there world", "words": words},
        ],
    })


class WordTimingTests(unittest.TestCase):
    def test_word_timings_round_trip_through_canonical_json(self):
        words = [{"text": "Hello", "start_ms": 100, "end_ms": 500},
                 {"text": "there", "start_ms": 520, "end_ms": 900},
                 {"text": "world", "start_ms": 950, "end_ms": 1900}]
        timeline = parse_json(timeline_with_words(words))
        again = parse_json(timeline.canonical_json())
        self.assertEqual(again, timeline)
        self.assertEqual(again.as_dict()["cues"][1]["words"], words)
        self.assertNotIn("words", again.as_dict()["cues"][0])

    def test_rejects_word_timings_outside_the_cue(self):
        with self.assertRaisesRegex(TimelineError, "inside the cue"):
            parse_json(timeline_with_words([{"text": "Hello", "start_ms": 50, "end_ms": 400}]))

    def test_maps_spoken_words_to_display_tokens(self):
        spoken = [SimpleNamespace(text=t, start_offset=f"{s}s", end_offset=f"{e}s")
                  for t, s, e in (("well", 0.1, 0.3), ("half", 0.4, 0.6), ("life", 0.6, 0.9))]
        words = align_cues([Cue("line", "bottom", 0, 1000, "Well — half-life")], spoken, 1000)[0].words
        self.assertEqual([w.text for w in words], ["Well —", "half-life"])
        self.assertEqual([(w.start_ms, w.end_ms) for w in words], [(100, 300), (400, 900)])


class RuntimeAssetTests(unittest.TestCase):
    def test_install_runtime_copies_every_file(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = install_runtime(Path(temporary))
            for name in RUNTIME_FILES:
                self.assertTrue((target / name).is_file(), name)

    def test_ensure_runtime_tags_only_when_runtime_is_used(self):
        plain = "<html><head></head><body><script>window.animation={}</script></body></html>"
        self.assertEqual(ensure_runtime_tags(plain), plain)
        uses = "<html><head><title>x</title></head><body><script>FR.movie({durationMs:1})</script></body></html>"
        fixed = ensure_runtime_tags(uses)
        self.assertIn('src="runtime/frame-runtime.js"', fixed)
        self.assertLess(fixed.index("runtime/anime.umd.min.js"), fixed.index("runtime/frame-runtime.js"))
        self.assertEqual(ensure_runtime_tags(fixed), fixed)

    def test_preview_bundle_inlines_fonts(self):
        bundle = preview_bundle()
        self.assertIn("data:font/woff2;base64,", bundle["runtime_css"])
        self.assertNotIn('url("fonts/', bundle["captions_css"])


class RuntimeRenderTests(unittest.TestCase):
    def test_runtime_animation_with_scene_errors_fails_validation(self):
        timeline = parse_json((ROOT / "examples/ship-script.json").read_text(encoding="utf-8"))
        html = """<!doctype html><html><head>
<link rel="stylesheet" href="runtime/frame-runtime.css">
<script src="runtime/anime.umd.min.js"></script><script src="runtime/frame-runtime.js"></script></head><body>
<script>const movie = FR.movie({durationMs: 41540});
movie.scene({id: 'a', cue: 'missing_cue', build() {}});
window.animation = movie.animation;</script></body></html>"""
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "animation.html"
            path.write_text(html, encoding="utf-8")
            with self.assertRaisesRegex(RenderError, "unknown cue missing_cue"):
                validate_animation(path, timeline)


if __name__ == "__main__":
    unittest.main()
