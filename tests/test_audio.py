import tempfile
import unittest
import wave
from pathlib import Path

from pipeline.timeline import Cue
from pipeline.tts import SAMPLE_RATE, _parse_espeak_voices, assemble_audio


class AudioAssemblyTests(unittest.TestCase):
    def test_parses_offline_espeak_voice_list(self):
        output = """Pty Language Age/Gender VoiceName File Other Languages
 5  en-us          M  english-us          en-us          (en 2)
 5  en-gb          M  english             en             (en 2)
"""
        self.assertEqual(
            _parse_espeak_voices(output),
            [("english", "en-gb"), ("english-us", "en-us")],
        )

    def test_audio_is_placed_at_cue_start_and_silence_fills_full_duration(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "clip.wav"
            with wave.open(str(source), "wb") as clip:
                clip.setnchannels(2)
                clip.setsampwidth(2)
                clip.setframerate(SAMPLE_RATE)
                clip.writeframes(b"\x01\x00\x01\x00" * SAMPLE_RATE)
            cue = Cue("line_1", "bottom", 500, 1800, "Test line.")
            result = root / "full.wav"
            assemble_audio((cue,), {"line_1": source}, 2000, result)

            with wave.open(str(result), "rb") as audio:
                self.assertEqual(audio.getnframes(), 2 * SAMPLE_RATE)
                self.assertEqual(audio.readframes(SAMPLE_RATE // 2), bytes(SAMPLE_RATE * 2))
                self.assertEqual(audio.readframes(SAMPLE_RATE), b"\x01\x00\x01\x00" * SAMPLE_RATE)
                self.assertEqual(audio.readframes(SAMPLE_RATE // 2), bytes(SAMPLE_RATE * 2))

    def test_rejects_audio_that_overlaps_the_next_cue(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "clip.wav"
            with wave.open(str(source), "wb") as clip:
                clip.setnchannels(2)
                clip.setsampwidth(2)
                clip.setframerate(SAMPLE_RATE)
                clip.writeframes(b"\x01\x00\x01\x00" * SAMPLE_RATE)
            cues = (
                Cue("line_1", "bottom", 0, 1000, "First."),
                Cue("line_2", "bottom", 500, 1800, "Second."),
            )
            with self.assertRaisesRegex(ValueError, "overlap"):
                assemble_audio(cues, {"line_1": source, "line_2": source}, 2000, root / "full.wav")


if __name__ == "__main__":
    unittest.main()
