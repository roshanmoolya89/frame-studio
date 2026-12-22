import base64
import json
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from pipeline.jobs import JobStore, Worker
from pipeline.storyboard import RevisionConflict, edit_shot, open_storyboard
from pipeline.tasks import make_handlers


class ShotEditTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.store = JobStore(root / 'jobs.db')
        self.worker = Worker(self.store, make_handlers(root, root / 'cache'))
        draft = self.store.enqueue('generate', {})
        self.directory = root / draft['id']
        self.directory.mkdir()
        self.sheet = (Path(__file__).parent / 'fixtures/sisyphus-poses.jpg').read_bytes()
        uri = 'data:image/jpeg;base64,' + base64.b64encode(self.sheet).decode()
        shots = [dict(cue='opening', start=0, end=1000), dict(cue='final', start=1000, end=4000)]
        timeline = dict(schema_version=1, video=dict(width=1080, height=1920, fps=30, duration_ms=4000),
                        cues=[dict(id=s['cue'], text=s['cue'], track='top',
                                   start_ms=s['start'], end_ms=s['end']) for s in shots])
        result = dict(html='\nconst plan = ' + json.dumps(dict(shots=shots, artwork=[uri, uri])),
                      script=json.dumps(timeline), generation=dict(scene_plan=dict(style='painting',
                          image_model='test', shots=shots)))
        self.store.finish(draft['id'], 'complete', result)
        self.original = open_storyboard(self.directory, result)['shots']
        self.client = MagicMock()
        self.create = self.client.return_value.__enter__.return_value.interactions.create
        self.create.return_value = SimpleNamespace(output_image=SimpleNamespace(
            data=base64.b64encode(self.sheet), mime_type='image/jpeg'))
        self.enterContext(patch('google.genai.Client', self.client))
        self.enterContext(patch.dict('os.environ', GEMINI_API_KEY='test-key'))
        self.enterContext(patch('pipeline.painting.pose_sheet', return_value=self.sheet))

    def edit(self, action, version, **kwargs):
        return edit_shot(self.directory, self.store, dict(action=action, version=version, shot_id='final', **kwargs))

    def shots(self):
        return json.loads((self.directory / 'storyboard.json').read_text())['shots']

    def test_timing_survives_acceptance_without_a_provider_call(self):
        with self.assertRaises(ValueError):
            self.edit('timing', 0, motion_start_ms=-1, motion_end_ms=3001)
        pending = self.edit('timing', 0, motion_start_ms=500, motion_end_ms=2300)
        self.assertEqual(pending['active_revision'], 'original')
        self.edit('accept', 1)
        first, last = self.shots()
        self.assertEqual(first, self.original[0])
        self.assertEqual(last['active_revision'], pending['candidate_revision'])
        revision = last['revisions'][last['active_revision']]
        self.assertEqual((revision['motion_start_ms'], revision['motion_end_ms']), (500, 2300))
        self.assertEqual(revision['artwork_sha256'], last['revisions']['original']['artwork_sha256'])
        self.client.assert_not_called()

    def test_concurrent_retry_creates_one_candidate_and_one_request(self):
        def submit(_):
            try:
                return self.edit('paint', 0)['candidate_revision']
            except RevisionConflict:
                return None
        with ThreadPoolExecutor(max_workers=2) as pool:
            queued = [job for job in pool.map(submit, range(2)) if job]
        self.assertEqual(len(queued), 1)
        self.assertTrue(self.worker.run_once())
        self.assertFalse(self.worker.run_once())
        self.create.assert_called_once()
        self.assertEqual(self.store.get(queued[0])['result']['metrics'], {'image_calls': 1})
        self.assertEqual(self.shots()[-1]['active_revision'], 'original')
        self.edit('accept', 1)
        first, last = self.shots()
        self.assertEqual(first, self.original[0])
        self.assertEqual(last['revisions'][last['active_revision']]['artwork_job'], queued[0])

    def test_cancel_during_provider_request_preserves_approved_artwork(self):
        entered, release = threading.Event(), threading.Event()

        def create(**kwargs):
            entered.set()
            release.wait(10)
            return self.create.return_value

        self.create.side_effect = create
        pending = self.edit('paint', 0)
        with ThreadPoolExecutor(max_workers=1) as pool:
            worked = pool.submit(self.worker.run_once)
            try:
                self.assertTrue(entered.wait(5))
                self.edit('discard', 1)
            finally:
                release.set()
            self.assertTrue(worked.result())
        self.assertEqual(self.store.get(pending['candidate_revision'])['status'], 'cancelled')
        _, last = self.shots()
        self.assertIsNone(last['candidate_revision'])
        self.assertEqual(last['revisions'], self.original[-1]['revisions'])

    def test_failed_or_interrupted_painting_requires_explicit_new_retry(self):
        pending = self.edit('paint', 0)
        self.create.side_effect = ValueError('provider error')
        self.worker.run_once()
        self.assertEqual(self.store.get(pending['candidate_revision'])['status'], 'failed')
        with self.assertRaises(RevisionConflict):
            self.edit('accept', 1)
        self.edit('discard', 1)
        next_job = self.edit('paint', 2)['candidate_revision']
        self.store.claim_next()
        self.store.recover()
        self.assertEqual(self.store.get(next_job)['status'], 'failed')
        self.assertIsNone(self.store.retry(next_job))
        self.create.assert_called_once()
