import base64
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch
import wave

from pipeline.exact_script import exact_manifest
from pipeline.narration import align_cues, create_narration
from pipeline.timeline import Cue, parse_json


def mark(word, index):
    return SimpleNamespace(
        type="word_info", text=word, start_offset=f"{index * 0.2}s", end_offset=f"{index * 0.2 + 0.15}s"
    )


class ExactScriptTests(unittest.TestCase):
    def test_omission_flags_only_affected_line_and_keeps_last_occurrence(self):
        lines = ["the first desert", "the silent desert", "the last desert"]
        cues = [Cue(str(i), "bottom", i * 1000, i * 1000 + 1000, text) for i, text in enumerate(lines)]
        marks = [
            mark(word, i) for i, word in enumerate("the first desert the desert the last desert".split())
        ]
        aligned = align_cues(cues, marks, 2000)
        self.assertEqual([c.phrase_only for c in aligned], [False, True, False])
        self.assertEqual(aligned[2].words[-1].start_ms, 1400)
        self.assertEqual([c.text for c in aligned], lines)

    def test_recording_survives_alignment_failure_and_short_exact_reading(self):
        source = "still desert\n\nreborn desert"
        timeline = parse_json(exact_manifest(source, 15000, "story"))
        with io.BytesIO() as data:
            with wave.open(data, "wb") as wav:
                wav.setparams((1, 2, 24000, 0, "NONE", ""))
                wav.writeframes(bytes(48000))
            encoded = base64.b64encode(data.getvalue()).decode()
        client = MagicMock()
        annotations = [mark(w, i) for i, w in enumerate(source.split())]
        client.interactions.create.side_effect = [
            SimpleNamespace(output_audio=SimpleNamespace(data=encoded)),
            TimeoutError("alignment timeout"),
            SimpleNamespace(steps=[SimpleNamespace(content=[SimpleNamespace(annotations=annotations)])]),
        ]
        with tempfile.TemporaryDirectory() as root, patch("google.genai.Client", return_value=client):

            def run(job, counts):
                return create_narration(
                    timeline, "Charon", Path(root) / job, source=source, api_key="dummy-key", metrics=counts
                )

            first, second, third = {}, {}, {}
            with self.assertRaisesRegex(ValueError, "alignment timeout"):
                run("first", first)
            aligned = run("retry", second)
            self.assertLess(aligned.duration_ms, 45000)
            self.assertEqual(aligned, run("reuse", third))
            self.assertEqual(first, {"tts_calls": 1, "alignment_calls": 1})
            self.assertEqual(second, {"alignment_calls": 1})
            self.assertEqual(third, {})
            self.assertTrue((Path(root) / "retry" / "narration.wav").is_file())
        self.assertEqual([c.text for c in aligned.cues if c.track == "bottom"], source.split("\n\n"))
