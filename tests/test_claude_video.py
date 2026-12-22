import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pipeline import generate
from pipeline.jobs import JobStore
from pipeline.timeline import parse_json
from tools import claude_video

EXAMPLE = Path(__file__).resolve().parent.parent / 'examples' / 'noise-cancelling'


class ClaudeVideoTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.outputs = Path(temporary.name)

    def draft(self, validate=None):
        def record(timeline, voice, job_dir, **options):
            return timeline

        def accept(html, script, script_format, voice, rate, tail, job_dir, cache):
            (job_dir / 'report.json').write_text('{"valid": true}')
            return None, None, {}

        environment = {'GEMINI_API_KEY': 'test-key', 'TTS_ENGINE': 'gemini'}
        with patch.dict(os.environ, environment), \
                patch('pipeline.narration.create_narration', side_effect=record) as narration, \
                patch('pipeline.service.validate_job', side_effect=validate or accept):
            return claude_video.create_draft(EXAMPLE, self.outputs, 'gemini', 'Kore'), narration

    def test_example_builds_a_valid_timeline_and_inlines_scene_code(self):
        title, timeline, plan = claude_video.load_project(EXAMPLE)
        self.assertIn('noise cancelling', title)
        self.assertEqual(len([c for c in parse_json(json.dumps(timeline)).cues if c.track == 'top']), 6)
        self.assertIn("'headphones'", plan['scenes'][0]['code'])
        self.assertNotIn('code_files', plan['scenes'][0])

    def test_overlong_caption_is_reported_before_recording(self):
        script = {'title': 'T', 'sections': [{'heading': 'H', 'lines': ['word ' * 12]}]}
        with self.assertRaisesRegex(claude_video.AuthoringError, 'limit 42'):
            claude_video.build_timeline(script)

    def test_draft_uses_authored_files_and_restores_the_pipeline(self):
        ask, create = generate._gemini_json, generate.generate_video_inputs
        job, narration = self.draft()
        self.assertEqual(job['status'], 'complete', job['error'])
        self.assertEqual(job['result']['generation']['provider'], 'Claude')
        self.assertIn('Noise cancelling', job['result']['html'])
        narration.assert_called_once()
        self.assertIs(generate._gemini_json, ask)
        self.assertIs(generate.generate_video_inputs, create)

    def test_validation_failure_is_returned_without_retrying(self):
        from pipeline.service import PipelineError
        job, narration = self.draft(validate=PipelineError('HTML validation failed: broken scene'))
        self.assertEqual(job['status'], 'failed')
        self.assertIn('broken scene', job['error'])
        narration.assert_called_once()

    def test_running_app_cannot_claim_or_requeue_the_job(self):
        store = claude_video.OwnedJobStore(self.outputs / 'jobs.db')
        job_id = store.start('generate', {}, 'Title')
        app = JobStore(self.outputs / 'jobs.db')
        self.assertIsNone(app.claim_next())
        self.assertEqual(app.recover(), 0)
        self.assertEqual(app.get(job_id)['status'], 'failed')


if __name__ == '__main__':
    unittest.main()
