import unittest
import json
from pathlib import Path

from pipeline.timeline import TimelineError, parse_inline, parse_json


JSON_EXAMPLE = """{
  "schema_version": 1,
  "video": {"duration_ms": 9000, "width": 1080, "height": 1920, "fps": 30},
  "cues": [
    {"id": "title_1", "track": "top", "start_ms": 0, "end_ms": 6300, "text": "THE SHIP OF THESEUS"},
    {"id": "line_1", "track": "bottom", "start_ms": 500, "end_ms": 3300, "text": "What makes a ship the same?"},
    {"id": "line_2", "track": "bottom", "start_ms": 3500, "end_ms": 6300, "text": "What makes you the same person?"},
    {"id": "title_2", "track": "top", "start_ms": 6300, "end_ms": 9000, "text": "A QUESTION OF IDENTITY"}
  ]
}"""

INLINE_EXAMPLE = """@video duration=9.000 width=1080 height=1920 fps=30
@cue id=title_1 track=top start=0.000 end=6.300 | THE SHIP OF THESEUS
@cue id=line_1 track=bottom start=0.500 end=3.300 | What makes a ship the same?
@cue id=line_2 track=bottom start=3.500 end=6.300 | What makes you the same person?
@cue id=title_2 track=top start=6.300 end=9.000 | A QUESTION OF IDENTITY"""


class TimelineTests(unittest.TestCase):
    def test_json_and_inline_normalize_to_identical_canonical_json(self):
        self.assertEqual(parse_json(JSON_EXAMPLE).canonical_json(), parse_inline(INLINE_EXAMPLE).canonical_json())

    def test_tracks_can_overlap_and_gaps_are_preserved(self):
        timeline = parse_json(JSON_EXAMPLE)
        self.assertEqual(timeline.active_cue("top", 4000).id, "title_1")
        self.assertEqual(timeline.active_cue("bottom", 3400), None)
        self.assertEqual(timeline.active_cue("top", 6300).id, "title_2")

    def test_rejects_duplicate_ids_and_same_track_overlap(self):
        duplicate = INLINE_EXAMPLE.replace("id=title_2", "id=title_1")
        with self.assertRaisesRegex(TimelineError, "duplicate id"):
            parse_inline(duplicate)

        overlap = INLINE_EXAMPLE.replace("start=3.500 end=6.300", "start=3.000 end=6.300")
        with self.assertRaisesRegex(TimelineError, "overlaps bottom-track"):
            parse_inline(overlap)

    def test_reports_inline_syntax_line(self):
        with self.assertRaisesRegex(TimelineError, "line 2"):
            parse_inline("@video duration=9 width=1080 height=1920 fps=30\n@cue broken")

    def test_ship_example_formats_match_and_preserve_all_narration_text(self):
        root = Path(__file__).resolve().parents[1]
        json_timeline = parse_json((root / "examples/ship-script.json").read_text(encoding="utf-8"))
        inline_timeline = parse_inline((root / "examples/ship-script.txt").read_text(encoding="utf-8"))
        narration = json.loads((root / "timings.json").read_text(encoding="utf-8"))["segments"]

        self.assertEqual(json_timeline.canonical_json(), inline_timeline.canonical_json())
        self.assertEqual(
            " ".join(cue.text for cue in json_timeline.cues if cue.track == "bottom"),
            " ".join(narration),
        )


if __name__ == "__main__":
    unittest.main()
