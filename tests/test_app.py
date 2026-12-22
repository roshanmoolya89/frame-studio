import hashlib
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import app
from pipeline.jobs import JobStore, Worker
from pipeline.tasks import make_handlers
from pipeline.timeline import parse_json

TIMELINE = parse_json(json.dumps({
    "schema_version": 1,
    "video": {"duration_ms": 15000, "width": 1080, "height": 1920, "fps": 30},
    "cues": [
        {"id": "title", "track": "top", "start_ms": 0, "end_ms": 15000, "text": "A TEST"},
        {"id": "line", "track": "bottom", "start_ms": 0, "end_ms": 3500, "text": "A short narration line."},
    ],
}))
HTML = "<!doctype html><script>window.animation={durationMs:15000,renderAt(){}}</script>"
GENERATION = {
    "provider": "Google Gemini", "model": "gemini-test", "brief": {"topic": "Test generated draft"},
    "source_sha256": {"html": "html-hash", "timeline": "timeline-hash"},
}


def fake_validate(html_source, script_source, script_format, voice, rate, tail_margin_ms, job_dir, cache_dir):
    manifest = TIMELINE.as_dict()
    manifest["voice"] = {"name": voice}
    report = {"valid": True, "errors": [], "timeline": manifest["cues"], "cue_measurements": [],
              "video": manifest["video"]}
    (job_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (job_dir / "report.json").write_text(json.dumps(report), encoding="utf-8")
    return TIMELINE, job_dir / "animation.html", manifest


class QueuedPipelineTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        root = Path(self.temporary.name)
        self.jobs_dir = root / "pipeline-jobs"
        self.jobs_dir.mkdir()
        self.store = JobStore(root / "jobs.db")
        self.worker = Worker(self.store, make_handlers(self.jobs_dir, root / ".tts-cache"))

    def tearDown(self):
        self.temporary.cleanup()

    def test_render_job_keeps_generation_metadata_in_manifest(self):
        draft = self.jobs_dir / uuid4().hex
        draft.mkdir()
        (draft / "generation.json").write_text(json.dumps(GENERATION), encoding="utf-8")
        job = self.store.enqueue("render", {"html": "<html></html>", "script": "{}", "script_format": "json",
                                            "generation_job_id": draft.name}, "Test")

        def fake_render(*args, **kwargs):
            self.assertEqual(kwargs, {"music": "auto", "sfx": True})
            args[8](5, 10)  # progress callback
            args[6].mkdir(parents=True, exist_ok=True)
            (args[6] / "manifest.json").write_text(json.dumps({"video": {}}), encoding="utf-8")
            return {"valid": True, "status": "complete"}

        with patch("pipeline.service.render_job", side_effect=fake_render):
            self.assertTrue(self.worker.run_once())
        done = self.store.get(job["id"])
        self.assertEqual(done["status"], "complete", done["error"])
        self.assertEqual(done["result"]["video_url"], f"/pipeline/jobs/{job['id']}/video.mp4")
        manifest = json.loads((self.jobs_dir / job["id"] / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["generation"], GENERATION)

    def test_generation_saves_original_painted_revision_after_validation_retry(self):
        from pipeline.service import PipelineError

        boundaries = [{"cue": "title", "start": 0, "end": 15000}]
        scene = {"style": "painting", "shots": boundaries}
        def painting(sheet):
            return "\nconst plan = " + json.dumps({"shots": boundaries, "artwork": [sheet]}) + ";"

        job = self.store.enqueue("generate", {"topic": "A painting"})
        generation = dict(GENERATION, scene_plan=scene)
        first = (TIMELINE, painting("data:image/jpeg;base64,AAAA"), generation)
        second = (TIMELINE, painting("data:image/jpeg;base64,BBBB"), generation)
        def validate(*args):
            if args[0] == first[1]:
                raise PipelineError("retry", {"errors": ["HTML validation failed"]})
            return fake_validate(*args)

        with (patch("pipeline.generate.generate_video_inputs", side_effect=[first, second]),
              patch("pipeline.service.validate_job", side_effect=validate),
              patch("pipeline.tts.tts_engine", return_value="espeak-ng")):
            self.worker.run_once()
        done = self.store.get(job["id"])
        self.assertEqual(done["status"], "complete", done["error"])
        shot = json.loads((self.jobs_dir / job["id"] / "storyboard.json").read_text())["shots"][0]
        self.assertEqual((shot["id"], shot["active_revision"]), ("title", "original"))
        self.assertEqual(shot["revisions"]["original"]["artwork_sha256"],
                         hashlib.sha256(b"data:image/jpeg;base64,BBBB").hexdigest())

    def test_unresolved_visual_issue_keeps_auto_render_as_an_editable_draft(self):
        job = self.store.enqueue("generate", {"topic": "A porter moves a crate", "auto_render": True})
        metadata = dict(GENERATION, vision_review={"issues": ["Shot 2: crate is hidden"]})
        with (patch("pipeline.generate.generate_video_inputs", return_value=(TIMELINE, HTML, metadata)),
              patch("pipeline.service.validate_job", side_effect=fake_validate),
              patch("pipeline.tts.tts_engine", return_value="espeak-ng")):
            self.worker.run_once()
        result = self.store.get(job["id"])["result"]
        self.assertEqual(result["draft_status"], "needs_visual_review")
        self.assertEqual(result["html"], HTML)
        self.assertIsNone(self.store.latest_render(job["id"]))

    def test_queued_generation_never_stores_the_api_key_and_can_chain_a_render(self):
        api_key = "test-gemini-api-key-never-save"
        request = {"provider": "google-gemini", "model": "gemini-test", "api_key": api_key,
                   "session_id": uuid4().hex, "topic": "A safe test topic", "duration_seconds": 15,
                   "voice": "en-us", "rate": 175, "tail_margin_ms": 100, "auto_render": True}

        class StubHandler:
            def generation_request(self):
                return dict(request), None

            def same_origin(self):
                return True

            def send_json(self, data, status=200):
                return status, data

        seen_keys = []

        def fake_generate(brief, model, key, feedback, on_stage=None, **narration):
            seen_keys.append(key)
            on_stage("Writing the script", 5)
            return TIMELINE, HTML, GENERATION

        with (
            patch.object(app, "JOBS", self.store),
            patch.dict(app.generation_sessions, {}, clear=True),
            patch("pipeline.generate.generate_video_inputs", side_effect=fake_generate),
            patch("pipeline.service.validate_job", side_effect=fake_validate),
            patch("pipeline.tts.tts_engine", return_value="espeak-ng"),
        ):
            status, queued = app.Handler.generate_draft(StubHandler())
            self.assertEqual((status, queued["status"]), (202, "queued"))
            self.assertTrue(self.worker.run_once())

        job = self.store.get(queued["job_id"])
        self.assertEqual(job["status"], "complete", job["error"])
        self.assertEqual(job["result"]["draft_status"], "draft_ready")
        self.assertEqual(seen_keys, [api_key])
        render = self.store.get(job["result"]["render_job_id"])
        self.assertEqual((render["kind"], render["status"], render["parent_id"]), ("render", "queued", job["id"]))
        stored = "\n".join(path.read_text(encoding="utf-8") for path in (self.jobs_dir / job["id"]).iterdir()
                           if path.is_file())
        self.assertNotIn(api_key, stored)
        self.assertNotIn(api_key.encode(), self.store.path.read_bytes())


class JobApiTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.store = JobStore(Path(self.temporary.name) / "jobs.db")
        self.patch = patch.object(app, "JOBS", self.store)
        self.patch.start()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.patch.stop()
        self.temporary.cleanup()

    def call(self, path, body=None):
        request = urllib.request.Request(self.base + path, method="POST" if body is not None else "GET",
                                         data=json.dumps(body).encode() if body is not None else None,
                                         headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read())

    def test_submit_list_cancel_and_retry(self):
        status, queued = self.call("/api/jobs/generate", {
            "provider": "google-gemini", "session_id": uuid4().hex, "topic": "Why the sky is blue"})
        self.assertEqual(status, 202)
        job_id = queued["job_id"]
        status, listing = self.call("/api/jobs")
        self.assertEqual(listing["jobs"][0]["id"], job_id)
        self.assertEqual(listing["jobs"][0]["title"], "Why the sky is blue")
        status, job = self.call(f"/pipeline/jobs/{job_id}")
        self.assertEqual((job["status"], job["queue_position"]), ("queued", 1))
        status, cancelled = self.call(f"/api/jobs/{job_id}/cancel", {})
        self.assertEqual(cancelled["job"]["status"], "cancelled")
        status, retried = self.call(f"/api/jobs/{job_id}/retry", {})
        self.assertEqual((status, retried["job"]["status"]), (202, "queued"))
        self.assertNotEqual(retried["job"]["id"], job_id)

    def test_painted_shots_survive_reopen_and_render_retry(self):
        boundary = {"cue": "title", "start": 0, "end": 15000}
        scene = {"style": "painting", "shots": [boundary]}
        painted = {"shots": [boundary], "artwork": ["data:image/jpeg;base64,/9j/"]}
        html = "\nconst plan = " + json.dumps(painted) + ";"
        draft = self.store.enqueue("generate", {})
        job_id = draft["id"]
        result = {"html": html, "script": TIMELINE.canonical_json(),
                  "generation": {"scene_plan": scene}}
        self.store.finish(job_id, "complete", result)
        root = Path(self.temporary.name)
        directory = root / job_id
        directory.mkdir()
        with patch.object(app, "PIPELINE_JOBS", root):
            status, first = self.call("/api/jobs/" + job_id)
            self.assertEqual(status, 200)
            path = directory / "storyboard.json"
            saved = json.loads(path.read_text())
            self.assertEqual(first["storyboard"], saved)
            shot = saved["shots"][0]
            self.assertEqual((shot["id"], shot["start_ms"], shot["end_ms"],
                              shot["narration_cue_ids"]), ("title", 0, 15000, ["line"]))
            self.assertIsNone(shot["candidate_revision"])
            shot["candidate_revision"] = "retry-1"
            shot["revisions"]["retry-1"] = dict(shot["revisions"]["original"], artwork_index=1)
            path.write_text(json.dumps(saved))
            render = self.store.enqueue("render", {"generation_job_id": job_id}, parent_id=job_id)
            self.store.finish(render["id"], "failed")
            status, retry = self.call(f"/api/jobs/{render['id']}/retry", {})
            self.assertEqual(status, 202)
            reopened = self.call("/api/jobs/" + retry["job"]["parent_id"])[1]
            self.assertEqual(reopened["storyboard"], saved)
            self.assertEqual(reopened["storyboard"]["shots"][0]["active_revision"], "original")

    def test_export_pins_approved_motion_and_preserves_previous_video_on_failure(self):
        from pipeline.storyboard import edit_shot, painted_plan
        boundary = dict(cue='title', start=0, end=15000)
        painted = dict(shots=[boundary], duration=15000, artwork=['data:image/jpeg;base64,AAAA'])
        result = dict(html='\nconst plan = ' + json.dumps(painted), script=TIMELINE.canonical_json(),
                      generation=dict(scene_plan=dict(style='painting', shots=[boundary])))
        draft = self.store.enqueue('generate', dict(voice='Test'))
        self.store.finish(draft['id'], 'complete', result)
        root = Path(self.temporary.name)
        directory = root / draft['id']
        directory.mkdir()
        prior = self.store.enqueue('render', {}, parent_id=draft['id'])
        self.store.finish(prior['id'], 'complete')
        previous_video = root / prior['id'] / 'video.mp4'
        previous_video.parent.mkdir()
        previous_video.write_bytes(b'previous export')
        url = '/api/jobs/' + draft['id']
        with patch.object(app, 'PIPELINE_JOBS', root):
            self.call(url)
            def edit(action, version, **values):
                return edit_shot(directory, self.store, dict(action=action, shot_id='title',
                                                            version=version, **values))
            edit('timing', 0, motion_start_ms=500, motion_end_ms=10000)
            accepted = edit('accept', 1)['active_revision']
            edit('timing', 2, motion_start_ms=3000, motion_end_ms=8000)
            status, response = self.call(url + '/export', {})
            self.assertEqual(status, 202)
            job_id = response['job_id']
            edit('accept', 3)
            payload = self.store.get(job_id, full=True)['payload']
            self.assertEqual(payload['shot_revisions'], {'title': accepted})
            self.assertEqual(payload['script'], result['script'])
            self.assertEqual(painted_plan(payload['html'])['shots'][0]['motion_start_ms'], 500)
            self.call('/api/jobs/' + job_id + '/cancel', {})
            self.assertEqual(self.call(url)[1]['playable_render_id'], prior['id'])
            retry = self.call('/api/jobs/' + job_id + '/retry', {})[1]['job']['id']
            self.assertEqual(self.store.get(retry, full=True)['payload'], payload)
            with patch('pipeline.service.render_job', side_effect=OSError(28, 'No space left on device')):
                Worker(self.store, make_handlers(root, root / 'cache')).run_once()
            self.assertEqual(self.store.get(retry)['status'], 'failed')
            self.assertEqual(self.call(url)[1]['playable_render_id'], prior['id'])
            self.assertEqual(previous_video.read_bytes(), b'previous export')

    def test_draft_without_separable_artwork_keeps_editor_inputs(self):
        job = self.store.enqueue("generate", {})
        result = {"html": HTML, "script": TIMELINE.canonical_json(),
                  "generation": {"scene_plan": {"style": "painting"}}}
        self.store.finish(job["id"], "complete", result)
        status, reopened = self.call("/api/jobs/" + job["id"])
        self.assertEqual(status, 200)
        self.assertIsNone(reopened["storyboard"])
        self.assertEqual(reopened["result"], result)

    def test_render_submission_is_queued(self):
        status, queued = self.call("/api/jobs/render", {"html": HTML, "script": TIMELINE.canonical_json(),
                                                        "script_format": "json", "title": "Manual video"})
        self.assertEqual(status, 202)
        job = self.store.get(queued["job_id"], full=True)
        self.assertEqual((job["kind"], job["title"]), ("render", "Manual video"))
        self.assertEqual(job["payload"]["html"], HTML)

    def test_rejects_empty_topics_and_unknown_jobs(self):
        status, body = self.call("/api/jobs/generate", {"provider": "google-gemini", "session_id": uuid4().hex,
                                                        "topic": "  "})
        self.assertEqual(status, 400)
        self.assertEqual(self.call("/api/jobs/" + "a" * 32)[0], 404)


if __name__ == "__main__":
    unittest.main()
