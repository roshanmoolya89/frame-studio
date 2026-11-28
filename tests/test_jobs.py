import tempfile
import threading
import time
import unittest
from pathlib import Path

from pipeline.jobs import JobFailed, JobStore, Worker


class JobStoreTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.path = Path(self.temporary.name) / "jobs.db"
        self.store = JobStore(self.path)

    def tearDown(self):
        self.temporary.cleanup()

    def test_jobs_run_in_submission_order_and_report_queue_position(self):
        first = self.store.enqueue("render", {"n": 1}, "first")
        second = self.store.enqueue("render", {"n": 2}, "second")
        self.assertEqual(self.store.get(second["id"])["queue_position"], 2)
        claimed = self.store.claim_next()
        self.assertEqual((claimed["id"], claimed["status"], claimed["payload"]), (first["id"], "running", {"n": 1}))
        self.assertEqual(self.store.get(second["id"])["queue_position"], 2)
        self.assertEqual(self.store.claim_next()["id"], second["id"])
        self.assertIsNone(self.store.claim_next())

    def test_state_survives_a_new_store_instance(self):
        job = self.store.enqueue("generate", {"topic": "x"}, "persist me")
        reopened = JobStore(self.path)
        self.assertEqual(reopened.get(job["id"])["title"], "persist me")

    def test_restart_requeues_interrupted_jobs_once(self):
        job = self.store.enqueue("render", {}, "interrupted")
        self.store.claim_next()
        self.assertEqual(JobStore(self.path).recover(), 1)
        self.assertEqual(self.store.get(job["id"])["status"], "queued")
        self.store.claim_next()  # second attempt also interrupted
        self.store.recover()
        failed = self.store.get(job["id"])
        self.assertEqual((failed["status"], failed["error"]), ("failed", "Interrupted by a server restart."))

    def test_cancel_queued_immediately(self):
        job = self.store.enqueue("render", {}, "")
        self.assertEqual(self.store.cancel(job["id"])["status"], "cancelled")
        self.assertIsNone(self.store.claim_next())
        self.assertEqual(self.store.retry(job["id"])["status"], "queued")


class WorkerTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.store = JobStore(Path(self.temporary.name) / "jobs.db")

    def tearDown(self):
        self.temporary.cleanup()

    def test_success_failure_and_partial_results(self):
        def ok(job, ctx):
            ctx.report(50, "Halfway")
            return {"value": job["payload"]["n"] * 2}

        def boom(job, ctx):
            raise RuntimeError("exploded")

        def partial(job, ctx):
            raise JobFailed("needs edits", {"html": "<p>draft</p>"})

        worker = Worker(self.store, {"ok": ok, "boom": boom, "partial": partial})
        jobs = [self.store.enqueue(kind, {"n": 21}, kind) for kind in ("ok", "boom", "partial", "mystery")]
        while worker.run_once():
            pass
        done = [self.store.get(job["id"]) for job in jobs]
        self.assertEqual([job["status"] for job in done], ["complete", "failed", "failed", "failed"])
        self.assertEqual((done[0]["result"], done[0]["progress"]), ({"value": 42}, 100))
        self.assertEqual(done[1]["error"], "exploded")
        self.assertEqual((done[2]["error"], done[2]["result"]), ("needs edits", {"html": "<p>draft</p>"}))
        self.assertIn("Unknown job type", done[3]["error"])

    def test_running_job_stops_at_next_checkpoint_when_cancelled(self):
        started = threading.Event()

        def slow(job, ctx):
            started.set()
            for step in range(200):
                ctx.report(step / 2, "Working")
                time.sleep(0.02)
            return {}

        worker = Worker(self.store, {"slow": slow}, idle_seconds=0.05).start()
        try:
            job = self.store.enqueue("slow", {}, "slow")
            worker.notify()
            self.assertTrue(started.wait(5))
            self.store.cancel(job["id"])
            for _ in range(100):
                if self.store.get(job["id"])["status"] == "cancelled":
                    break
                time.sleep(0.05)
            self.assertEqual(self.store.get(job["id"])["status"], "cancelled")
        finally:
            worker.stop()

    def test_background_worker_picks_up_new_jobs(self):
        worker = Worker(self.store, {"echo": lambda job, ctx: job["payload"]}, idle_seconds=0.05).start()
        try:
            job = self.store.enqueue("echo", {"hello": "world"}, "")
            worker.notify()
            for _ in range(100):
                if self.store.get(job["id"])["status"] == "complete":
                    break
                time.sleep(0.05)
            self.assertEqual(self.store.get(job["id"])["result"], {"hello": "world"})
        finally:
            worker.stop()


if __name__ == "__main__":
    unittest.main()
