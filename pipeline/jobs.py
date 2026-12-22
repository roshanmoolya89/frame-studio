"""Persistent job queue: a SQLite store plus background worker threads.

Jobs survive page refreshes, closed tabs, and server restarts (the database lives
in the outputs volume). A job interrupted by a restart is requeued automatically.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
import traceback
import uuid
from pathlib import Path
from typing import Callable

ACTIVE = ("queued", "running")
FINISHED = ("complete", "failed", "cancelled")
MAX_ATTEMPTS = 2  # a job interrupted by a restart runs at most twice in total
_COLUMNS = ("id", "kind", "status", "stage", "progress", "title", "error", "parent_id", "attempts",
            "cancel_requested", "created", "started", "finished")


class JobCancelled(Exception):
    pass


class JobFailed(Exception):
    """Fail a job while still keeping a partial result (e.g. an editable draft)."""

    def __init__(self, message: str, result: dict | None = None):
        super().__init__(message)
        self.result = result or {}


class JobStore:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        with self._connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("""CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY, kind TEXT NOT NULL, status TEXT NOT NULL, stage TEXT DEFAULT '',
                progress REAL DEFAULT 0, title TEXT DEFAULT '', payload TEXT NOT NULL, result TEXT,
                error TEXT, parent_id TEXT, attempts INTEGER DEFAULT 0, cancel_requested INTEGER DEFAULT 0,
                created REAL NOT NULL, started REAL, finished REAL)""")
            db.execute("CREATE INDEX IF NOT EXISTS jobs_status_created ON jobs(status, created)")
            db.execute("CREATE INDEX IF NOT EXISTS jobs_parent_created ON jobs(parent_id, created)")
            # Older editor submissions kept their draft link only in the render payload.
            db.execute("""UPDATE jobs SET parent_id=json_extract(payload, '$.generation_job_id')
                          WHERE kind='render' AND parent_id IS NULL AND EXISTS (
                            SELECT 1 FROM jobs AS draft WHERE draft.kind='generate'
                            AND draft.id=json_extract(jobs.payload, '$.generation_job_id'))""")

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        db.row_factory = sqlite3.Row
        return db

    @staticmethod
    def _row(row: sqlite3.Row | None, full: bool = False) -> dict | None:
        if row is None:
            return None
        job = {key: row[key] for key in _COLUMNS}
        job["cancel_requested"] = bool(job["cancel_requested"])
        job["result"] = json.loads(row["result"]) if row["result"] else None
        if full:
            job["payload"] = json.loads(row["payload"])
        return job

    def enqueue(self, kind: str, payload: dict, title: str = "", parent_id: str | None = None) -> dict:
        job_id = uuid.uuid4().hex
        with self._lock, self._connect() as db:
            db.execute("INSERT INTO jobs (id, kind, status, title, payload, parent_id, created) "
                       "VALUES (?, ?, 'queued', ?, ?, ?, ?)",
                       (job_id, kind, title[:200], json.dumps(payload), parent_id, time.time()))
        return self.get(job_id)

    def claim_next(self) -> dict | None:
        """Atomically move the oldest queued job to running."""
        with self._lock, self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT id FROM jobs WHERE status='queued' ORDER BY created, rowid LIMIT 1").fetchone()
            if row is None:
                db.execute("COMMIT")
                return None
            db.execute("UPDATE jobs SET status='running', started=?, attempts=attempts+1, stage='Starting', "
                       "progress=0 WHERE id=?", (time.time(), row["id"]))
            db.execute("COMMIT")
        return self.get(row["id"], full=True)

    def update(self, job_id: str, **fields) -> None:
        if not fields:
            return
        if "result" in fields:
            fields["result"] = json.dumps(fields["result"]) if fields["result"] is not None else None
        assignments = ", ".join(f"{key}=?" for key in fields)
        with self._lock, self._connect() as db:
            db.execute(f"UPDATE jobs SET {assignments} WHERE id=?", (*fields.values(), job_id))

    def finish(self, job_id: str, status: str, result: dict | None = None, error: str | None = None) -> None:
        fields = dict(status=status, result=result, error=error, finished=time.time(),
                      stage={"complete": "Done", "failed": "Failed", "cancelled": "Cancelled"}[status])
        if status == "complete":
            fields["progress"] = 100
        self.update(job_id, **fields)

    def get(self, job_id: str, full: bool = False) -> dict | None:
        with self._connect() as db:
            job = self._row(db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone(), full)
            if job and job["status"] == "queued":
                job["queue_position"] = db.execute(
                    "SELECT COUNT(*) FROM jobs WHERE status IN ('queued','running') AND created <= ?",
                    (job["created"],)).fetchone()[0]
        return job

    def video_activity(self) -> list[dict]:
        """Latest stage of each video that still has a draft or a job to follow."""
        with self._connect() as db:
            rows = db.execute("""SELECT * FROM (
                SELECT id, kind, title, status, parent_id, created,
                       json_extract(result, '$.draft_status') AS draft_status,
                       ROW_NUMBER() OVER (PARTITION BY COALESCE(parent_id, id)
                                          ORDER BY created DESC, rowid DESC) AS position
                FROM jobs WHERE kind IN ('generate', 'render')
            ) WHERE position=1 AND (kind='generate' OR status!='complete') ORDER BY created DESC""")
            return [dict(row) for row in rows]

    def latest_render(self, generation_id: str) -> str | None:
        with self._connect() as db:
            row = db.execute("SELECT id FROM jobs WHERE parent_id=? AND kind='render' ORDER BY created DESC LIMIT 1",
                             (generation_id,)).fetchone()
            return row[0] if row else None

    def completed_renders(self, generation_id):
        with self._connect() as db:
            return [row[0] for row in db.execute(
                "SELECT id FROM jobs WHERE parent_id=? AND kind='render' AND status='complete' "
                "ORDER BY created DESC", (generation_id,))]

    def list(self, limit: int = 30) -> list[dict]:
        with self._connect() as db:
            rows = db.execute("SELECT * FROM jobs ORDER BY created DESC LIMIT ?", (limit,)).fetchall()
        return [self._row(row) for row in rows]

    def cancel_requested(self, job_id: str) -> bool:
        with self._connect() as db:
            row = db.execute("SELECT cancel_requested FROM jobs WHERE id=?", (job_id,)).fetchone()
        return bool(row and row[0])

    def cancel(self, job_id: str) -> dict | None:
        """Queued jobs are cancelled immediately; running jobs stop at their next checkpoint."""
        with self._lock, self._connect() as db:
            db.execute("UPDATE jobs SET status='cancelled', stage='Cancelled', finished=? "
                       "WHERE id=? AND status='queued'", (time.time(), job_id))
            db.execute("UPDATE jobs SET cancel_requested=1, stage='Cancelling' WHERE id=? AND status='running'",
                       (job_id,))
        return self.get(job_id)

    def retry(self, job_id: str) -> dict | None:
        job = self.get(job_id, full=True)
        if job is None or job["kind"] == "painting" or job["status"] not in ("failed", "cancelled"):
            return None
        return self.enqueue(job["kind"], job["payload"], job["title"], job["parent_id"])

    def recover(self) -> int:
        """Requeue jobs that were running when the server stopped."""
        with self._lock, self._connect() as db:
            requeued = db.execute(
                "UPDATE jobs SET status='queued', stage='Requeued after restart', progress=0 "
                "WHERE status='running' AND kind!='painting' AND attempts < ? AND cancel_requested=0", (MAX_ATTEMPTS,)).rowcount
            db.execute("UPDATE jobs SET status='failed', stage='Failed', finished=?, "
                       "error='Interrupted by a server restart.' WHERE status='running'", (time.time(),))
        return requeued


class JobContext:
    """Passed to handlers: report progress and stage, and honour cancellation."""

    def __init__(self, store: JobStore, job: dict, notify: Callable[[], None]):
        self.store, self.job, self.notify = store, job, notify
        self._last = (None, -1.0, 0.0)

    def report(self, progress: float | None = None, stage: str | None = None) -> None:
        stage = stage if stage is not None else self._last[0]
        progress = progress if progress is not None else self._last[1]
        now = time.monotonic()
        if stage != self._last[0] or abs(progress - self._last[1]) >= 1 or now - self._last[2] > 5:
            self.store.update(self.job["id"], progress=round(max(0.0, progress), 1), stage=stage or "")
            self._last = (stage, progress, now)
        self.check_cancel()

    def check_cancel(self) -> None:
        if self.store.cancel_requested(self.job["id"]):
            raise JobCancelled()

    def enqueue(self, kind: str, payload: dict, title: str = "") -> dict:
        job = self.store.enqueue(kind, payload, title, parent_id=self.job["id"])
        self.notify()
        return job


class Worker:
    def __init__(self, store: JobStore, handlers: dict[str, Callable[[dict, JobContext], dict]],
                 concurrency: int = 1, idle_seconds: float = 2.0):
        self.store, self.handlers = store, handlers
        self.concurrency, self.idle_seconds = max(1, concurrency), idle_seconds
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._threads: list[threading.Thread] = []
        self.current: dict[str, str] = {}

    def start(self) -> "Worker":
        self.store.recover()
        for index in range(self.concurrency):
            thread = threading.Thread(target=self._loop, name=f"frame-studio-worker-{index}", daemon=True)
            thread.start()
            self._threads.append(thread)
        return self

    def notify(self) -> None:
        self._wake.set()

    def stop(self, timeout: float = 5) -> None:
        self._stop.set()
        self._wake.set()
        for thread in self._threads:
            thread.join(timeout)

    def run_once(self) -> bool:
        """Run one queued job if there is one. Returns whether a job ran."""
        job = self.store.claim_next()
        if job is None:
            return False
        name = threading.current_thread().name
        self.current[name] = job["id"]
        context = JobContext(self.store, job, self.notify)
        try:
            handler = self.handlers.get(job["kind"])
            if handler is None:
                raise JobFailed(f"Unknown job type {job['kind']!r}.")
            result = handler(job, context)
            self.store.finish(job["id"], "complete", result=result)
        except JobCancelled:
            self.store.finish(job["id"], "cancelled", error="Cancelled.")
        except JobFailed as error:
            status = "cancelled" if self.store.cancel_requested(job["id"]) else "failed"
            self.store.finish(job["id"], status, result=error.result or None, error=str(error)[:4000])
        except Exception as error:  # noqa: BLE001 - a job must never kill its worker
            status = "cancelled" if self.store.cancel_requested(job["id"]) else "failed"
            detail = str(error) or error.__class__.__name__
            self.store.finish(job["id"], status, error=detail[:4000])
            if status == "failed":
                traceback.print_exc()
        finally:
            self.current.pop(name, None)
        return True

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                if self.run_once():
                    continue
            except Exception:  # noqa: BLE001 - keep the worker alive on store errors
                traceback.print_exc()
            self._wake.wait(self.idle_seconds)
            self._wake.clear()
