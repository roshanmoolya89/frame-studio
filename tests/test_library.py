import json
import tempfile
import unittest
from pathlib import Path

from pipeline.library import delete_video, list_videos


class LibraryTests(unittest.TestCase):
    def test_lists_converted_and_completed_pipeline_videos(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            output = root / "outputs"
            jobs = output / "pipeline-jobs"
            output.mkdir()
            jobs.mkdir()
            converted = output / "video_9x16_fit_1234abcd.mp4"
            converted.write_bytes(b"mp4")
            job_id = "a" * 32
            job_dir = jobs / job_id
            job_dir.mkdir()
            (job_dir / "animation.html").write_text("<html></html>", encoding="utf-8")
            (job_dir / "video.mp4").write_bytes(b"rendered")
            (job_dir / "manifest.json").write_text(json.dumps({
                "video": {"duration_ms": 15000},
                "cues": [{"id": "line_1"}],
                "voice": {"name": "en-us"},
            }), encoding="utf-8")
            (job_dir / "generation.json").write_text(json.dumps({
                "provider": "Google Gemini",
                "brief": {"topic": "Library test animation"},
            }), encoding="utf-8")
            incomplete = jobs / ("b" * 32)
            incomplete.mkdir()

            videos = list_videos(output, jobs)

        self.assertEqual(len(videos), 2)
        by_kind = {item["kind"]: item for item in videos}
        self.assertIn("Converted video", by_kind)
        generated = by_kind["LLM generated"]
        self.assertEqual(generated["title"], "Library test animation")
        self.assertEqual(generated["duration_ms"], 15000)
        self.assertEqual(generated["cue_count"], 1)
        self.assertEqual(generated["voice"], "en-us")
        self.assertEqual(generated["url"], f"/pipeline/jobs/{job_id}/video.mp4")
        self.assertEqual(generated["source_url"], f"/pipeline/jobs/{job_id}")
        self.assertNotIn("source_url", by_kind["Converted video"])

    def test_delete_removes_only_the_converted_video(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            output = root / "outputs"
            jobs = output / "pipeline-jobs"
            output.mkdir()
            jobs.mkdir()
            video = output / "export.mp4"
            video.write_bytes(b"mp4")
            other_file = output / "keep.json"
            other_file.write_text("keep", encoding="utf-8")

            self.assertTrue(delete_video(output, jobs, "converted-export.mp4"))
            self.assertFalse(video.exists())
            self.assertTrue(other_file.exists())
            self.assertFalse(delete_video(output, jobs, "converted-../keep.mp4"))
            self.assertFalse(delete_video(output, jobs, "converted-missing.mp4"))

    def test_delete_removes_only_completed_pipeline_video(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            output = root / "outputs"
            jobs = output / "pipeline-jobs"
            job_id = "a" * 32
            job_dir = jobs / job_id
            job_dir.mkdir(parents=True)
            video = job_dir / "video.mp4"
            video.write_bytes(b"mp4")
            manifest = job_dir / "manifest.json"
            manifest.write_text("{}", encoding="utf-8")

            self.assertTrue(delete_video(output, jobs, f"job-{job_id}"))
            self.assertFalse(video.exists())
            self.assertTrue(manifest.exists())
            self.assertFalse(delete_video(output, jobs, "job-../../outside"))


if __name__ == "__main__":
    unittest.main()
