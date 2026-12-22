import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pipeline.render import motion_blur_samples
from pipeline.sound import _segments, build_sfx, choose_mood, mix_soundtrack


def probe(path):
    result = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=sample_rate,channels:format=duration",
                             "-of", "json", str(path)], capture_output=True, text=True, check=True)
    return json.loads(result.stdout)


class SoundDesignTests(unittest.TestCase):
    def test_mood_selection(self):
        events = [{"t": 0, "kind": "music", "mood": "tense"}]
        self.assertEqual(choose_mood(events, "auto"), "tense")
        self.assertEqual(choose_mood(events, "calm"), "calm")
        self.assertIsNone(choose_mood(events, "off"))
        self.assertEqual(choose_mood([], "auto"), "curious")

    def test_chords_change_at_scenes_and_split_long_ones(self):
        segments = _segments([{"t": 5000, "kind": "scene"}], 25000)
        self.assertEqual(segments[0], (0, 5000))
        self.assertEqual(segments[-1][1], 25000)
        self.assertTrue(all(b - a <= 8000 for a, b in segments))

    def test_no_effects_without_events(self):
        with tempfile.TemporaryDirectory() as temporary:
            self.assertIsNone(build_sfx([], 4000, Path(temporary) / "sfx.wav"))

    def test_mixes_voice_music_and_effects_to_the_video_length(self):
        with tempfile.TemporaryDirectory() as temporary:
            work = Path(temporary)
            voice = work / "voice.wav"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=f=220:d=3", "-ar", "48000",
                            "-ac", "2", str(voice)], check=True)
            events = [{"t": 0, "kind": "scene"}, {"t": 2500, "kind": "scene"},
                      {"t": 2000, "kind": "whoosh", "ms": 1000, "strength": .6},
                      {"t": 600, "kind": "pop", "strength": .5}]
            summary = mix_soundtrack(voice, 5000, work / "mix.wav", events, "uplifting", True, work)
            info = probe(work / "mix.wav")
            self.assertAlmostEqual(float(info["format"]["duration"]), 5.0, delta=0.05)
            self.assertEqual(info["streams"][0]["sample_rate"], "48000")
            self.assertEqual(summary["music"], "uplifting")
            self.assertEqual((summary["whooshes"], summary["pops"]), (1, 1))
            self.assertFalse((work / "music.wav").exists())
            mix_soundtrack(voice, 5000, work / "voice-only.wav", [], "off", False, work)
            self.assertAlmostEqual(float(probe(work / "voice-only.wav")["format"]["duration"]), 5.0, delta=.05)

    def test_motion_blur_samples_are_clamped(self):
        for value, expected in (("1", 1), ("3", 3), ("9", 4), ("x", 1)):
            with patch.dict("os.environ", {"MOTION_BLUR_SAMPLES": value}):
                self.assertEqual(motion_blur_samples(), expected)


if __name__ == "__main__":
    unittest.main()
