"""Create a narrated video from a script and scene plan written by Claude (or by hand).

Runs the same generate and render job handlers as the app, on this machine, but
answers the two writing requests from local files instead of asking Gemini.

    python tools/claude_video.py rules               # the direction rules Gemini also receives
    python tools/claude_video.py preview DIR_OR_JOB   # free keyframe sheets
    python tools/claude_video.py draft DIR            # record narration, validate, save a draft
    python tools/claude_video.py render JOB           # export the MP4

A plan.json with "scenes" is an explainer; one with "shots" is a character story.
DIR holds script.json, plan.json and any JavaScript named by a scene's "code_files".
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
import time
import uuid
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from multiprocessing import get_context
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline import generate  # noqa: E402
from pipeline.framing import FRAME_CHECKS, FRAMING_RULES, SCRIPT_RULE, STAGING_RULES, cut_between_groups, staging_problems  # noqa: E402
from pipeline.jobs import MAX_ATTEMPTS, JobStore, Worker  # noqa: E402
from pipeline.plan import PlanError, plan_to_html, validate_plan  # noqa: E402
from pipeline.story_plan import catalog as story_catalog, stage_story, story_to_html  # noqa: E402
from pipeline.tasks import REQUEST_SECRETS, make_handlers  # noqa: E402
from pipeline.timeline import Timeline, TimelineError, parse_json  # noqa: E402

AUTHOR = "claude"
WORDS_PER_SECOND = 2.0  # provisional pace; Gemini narration replaces these times
PREVIEW_POINTS = (0.12, 0.3, 0.48, 0.65, 0.82, 0.97)


class AuthoringError(ValueError):
    pass


def load_env(path: Path) -> None:
    """Read the .env file Docker Compose uses, without overriding the shell."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        if "=" not in line or line.lstrip().startswith("#"):
            continue
        key, value = (part.strip() for part in line.split("=", 1))
        if len(value) > 1 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        os.environ.setdefault(key, value)


def build_timeline(script: dict, story: bool = False) -> dict:
    """Turn titled sections of spoken lines into a provisional cue manifest."""
    sections = script.get("sections")
    if not isinstance(script.get("title"), str) or not script["title"].strip():
        raise AuthoringError("script.json needs a title.")
    if not isinstance(sections, list) or not sections:
        raise AuthoringError("script.json needs a list of sections.")
    problems = []
    for number, section in enumerate(sections, start=1):
        heading, lines = section.get("heading"), section.get("lines")
        if not isinstance(heading, str) or not isinstance(lines, list) or not lines:
            raise AuthoringError(f"Section {number} needs a heading and at least one line.")
        for text, track in [(heading, "top"), *((line, "bottom") for line in lines)]:
            limit = generate.MAX_CUE_CHARS[track]
            if not isinstance(text, str) or not text.strip():
                problems.append(f"section {number} has an empty line")
            elif len(text) > limit:
                problems.append(f"{text!r} is {len(text)} characters (limit {limit})")
    if problems:
        raise AuthoringError("Fix the script: " + "; ".join(problems) + ".")
    words = sum(len(line.split()) for section in sections for line in section["lines"])
    seconds = max(15, round(words / WORDS_PER_SECOND))
    if seconds > generate.MAX_GENERATION_SECONDS:
        raise AuthoringError(f"The script has {words} words; keep it under "
                             f"{int(generate.MAX_GENERATION_SECONDS * WORDS_PER_SECOND)}.")
    duration = seconds * 1000
    # Weight by words, plus a constant so very short lines still have room.
    total = sum(len(line.split()) + 1 for section in sections for line in section["lines"])
    cues, cursor, count = [], 200, 0
    for number, section in enumerate(sections, start=1):
        start = 0 if number == 1 else cursor
        for line in section["lines"]:
            count += 1
            length = (duration - 600) * (len(line.split()) + 1) // total
            cues.append({"id": f"line_{count}", "track": "bottom", "start_ms": cursor,
                         "end_ms": cursor + length - 80, "text": line})
            cursor += length
        title = {"id": f"title_{number}", "track": "top", "start_ms": start,
                 "end_ms": duration if number == len(sections) else cursor, "text": section["heading"]}
        if story:
            title.update(required_objects=section.get("required_objects", []), incline=section.get("incline") is True,
                         interactions=section.get("interactions", []))
        cues.append(title)
    return {"schema_version": 1, "format": "story" if story else "explainer",
            "video": {"duration_ms": duration, "width": 1080, "height": 1920, "fps": 30}, "cues": cues}


def is_story(plan: dict) -> bool:
    return isinstance(plan, dict) and "shots" in plan


def check_plan(plan: dict, data: dict) -> tuple[dict, str, list[str]]:
    """Return the validated plan, its page, and the staging problems the app's own story planner would fix."""
    timeline = parse_json(json.dumps(data))
    if not is_story(plan):
        clean = validate_plan(plan, timeline)
        return clean, plan_to_html(clean, timeline.duration_ms), []
    top = [cue for cue in data["cues"] if cue["track"] == "top"]
    clean = cut_between_groups(stage_story(
        plan, timeline, {cue["id"]: cue["required_objects"] for cue in top},
        {cue["id"]: {"incline": cue["incline"], "interactions": cue["interactions"]} for cue in top}))
    return clean, story_to_html(clean, timeline.duration_ms), staging_problems(clean, timeline)


def rules() -> str:
    """The same direction Gemini receives, for whoever writes the script and plan by hand."""
    return "\n\n".join((f"Script:\n- {SCRIPT_RULE}", FRAMING_RULES, STAGING_RULES, FRAME_CHECKS, f"Story plan vocabulary:\n{story_catalog()}"))


def load_project(folder: Path) -> tuple[str, dict, dict]:
    """Return (title, timeline, plan), checked before anything is recorded."""
    try:
        script = json.loads((folder / "script.json").read_text(encoding="utf-8"))
        plan = json.loads((folder / "plan.json").read_text(encoding="utf-8"))
        for scene in plan.get("scenes", []):
            files = scene.pop("code_files", None)
            if files:
                scene["code"] = "\n".join((folder / name).read_text(encoding="utf-8") for name in files)
    except (OSError, json.JSONDecodeError) as error:
        raise AuthoringError(f"Could not read the video folder: {error}") from error
    timeline = build_timeline(script, is_story(plan))
    check_plan(plan, timeline)
    return script["title"].strip(), timeline, plan


class OwnedJobStore(JobStore):
    """Starts a job as already running, so an open app's worker can't claim it."""

    _owned: str | None = None

    def start(self, kind: str, payload: dict, title: str, parent_id: str | None = None) -> str:
        job_id, now = uuid.uuid4().hex, time.time()
        with self._lock, self._connect() as db:
            # At MAX_ATTEMPTS, an app that restarts meanwhile fails this job instead of rerunning it with Gemini.
            db.execute("INSERT INTO jobs (id, kind, status, stage, title, payload, parent_id, attempts, created, started) "
                       "VALUES (?, ?, 'running', 'Starting', ?, ?, ?, ?, ?, ?)",
                       (job_id, kind, title[:200], json.dumps(payload), parent_id, MAX_ATTEMPTS, now, now))
        self._owned = job_id
        return job_id

    def claim_next(self) -> dict | None:
        job_id, self._owned = self._owned, None
        return self.get(job_id, full=True) if job_id else None


@contextmanager
def authored_answers(timeline: dict, plan: dict):
    """Answer the pipeline's writing requests from the given script and plan."""
    answers = {"timeline generation": timeline, "story planning" if is_story(plan) else "scene planning": plan}
    ask, create = generate._gemini_json, generate.generate_video_inputs
    saved = {name: os.environ.get(name) for name in ("VISION_REVIEW", "GENERATION_MODE")}

    def answer(api_key, model, prompt, schema, stage):
        if stage not in answers:
            raise generate.GenerationError(f"No authored answer for {stage}.", stage="authoring")
        return json.dumps(answers[stage])

    def create_inputs(brief, model, api_key, feedback="", **options):
        if feedback:  # the same files would fail again; hand the problem back to the author
            raise generate.GenerationError(feedback, stage="authoring")
        result, html, metadata = create(brief, model, api_key, feedback, **options)
        metadata.update(provider="Claude", html_model=model)
        return result, html, metadata

    generate._gemini_json, generate.generate_video_inputs = answer, create_inputs
    os.environ.update(VISION_REVIEW="0", GENERATION_MODE="plan")
    try:
        yield
    finally:
        generate._gemini_json, generate.generate_video_inputs = ask, create
        for name, value in saved.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def _worker(outputs: Path) -> tuple[OwnedJobStore, Worker]:
    jobs = outputs / "pipeline-jobs"
    jobs.mkdir(parents=True, exist_ok=True)
    store = OwnedJobStore(outputs / "jobs.db")
    return store, Worker(store, make_handlers(jobs, outputs / ".tts-cache"))


def create_draft(folder: Path, outputs: Path, engine: str, voice: str) -> dict:
    title, timeline, plan = load_project(folder)
    store, worker = _worker(outputs)
    payload = {"topic": title, "style": "story" if is_story(plan) else "informative", "model": AUTHOR, "voice": voice, "rate": 175,
               "tail_margin_ms": 0 if engine == "say" else 100, "engine": engine,
               "duration_seconds": timeline["video"]["duration_ms"] // 1000}
    job_id = store.start("generate", payload, title)
    if engine == "say":
        REQUEST_SECRETS[job_id] = "local-speech-needs-no-key"  # satisfies the brief check; never sent
    with authored_answers(timeline, plan):
        worker.run_once()
    return store.get(job_id, full=True)


def render_draft(draft_id: str, outputs: Path, music: str = "auto", sfx: bool = True) -> dict:
    store, worker = _worker(outputs)
    draft = store.get(draft_id, full=True)
    if not draft or draft["kind"] != "generate" or draft["status"] != "complete":
        raise AuthoringError(f"{draft_id} is not a finished draft.")
    result, request = draft["result"], draft["payload"]
    if request.get("engine"):
        os.environ["TTS_ENGINE"] = request["engine"]
    job_id = store.start("render", {
        "html": result["html"], "script": result["script"], "script_format": "json",
        "generation_job_id": draft_id, "voice": request["voice"], "rate": request["rate"],
        "tail_margin_ms": request["tail_margin_ms"], "music": music, "sfx": sfx,
    }, draft["title"], draft_id)
    worker.run_once()
    return store.get(job_id)


def _sheet(html: str, script: str, times: list[int], destination: str) -> str:
    from pipeline.render import capture_frames
    from pipeline.review import contact_sheet
    with tempfile.TemporaryDirectory() as temporary:
        page = Path(temporary) / "animation.html"
        page.write_text(html, encoding="utf-8")
        frames = capture_frames(page, parse_json(script), times)
        Path(destination).write_bytes(contact_sheet(frames, Path(temporary)))
    return destination


def preview(html: str, timeline: Timeline, folder: Path) -> list[str]:
    """Write one contact sheet per two sections, one row per section."""
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("sheet-*.jpg"):
        old.unlink()
    top = [cue for cue in timeline.cues if cue.track == "top"]
    rows = []
    for index, cue in enumerate(top):
        end = top[index + 1].start_ms if index + 1 < len(top) else timeline.duration_ms
        rows.append([round(cue.start_ms + (end - cue.start_ms) * point) for point in PREVIEW_POINTS])
    # Three browsers at once keeps this quick without crowding out other work.
    with ProcessPoolExecutor(max_workers=3, mp_context=get_context("spawn")) as pool:
        sheets = [pool.submit(_sheet, html, timeline.canonical_json(), sum(rows[start:start + 2], []),
                              str(folder / f"sheet-{start // 2 + 1}.jpg")) for start in range(0, len(rows), 2)]
        return [sheet.result() for sheet in sheets]


def choose_voice(engine: str, voice: str) -> str:
    from pipeline.tts import available_voices
    voices = available_voices(engine)
    if voice and voice not in voices:
        raise AuthoringError(f"Voice {voice!r} is not available. Choose from: {', '.join(voices)}.")
    return voice or next((name for name in ("Kore", "Samantha") if name in voices), voices[0])


def report(problems: list[str]) -> None:
    for problem in problems:
        print(f"staging: {problem}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--outputs", type=Path, default=ROOT / "outputs", help="where jobs and videos are saved")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("rules", help="print the shared script, framing and staging rules")
    show = commands.add_parser("preview", help="write keyframe sheets for a folder or a draft")
    show.add_argument("source")
    draft = commands.add_parser("draft", help="record narration and save a validated draft")
    draft.add_argument("folder", type=Path)
    draft.add_argument("--engine", choices=("gemini", "say"), default="gemini",
                       help="gemini uses your API key; say is the free macOS voice")
    draft.add_argument("--voice", default="")
    render = commands.add_parser("render", help="export a draft as an MP4")
    render.add_argument("job")
    render.add_argument("--music", default="auto", choices=("auto", "off", "calm", "curious", "uplifting", "tense"))
    render.add_argument("--no-sfx", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "rules":
        print(rules())
        return 0
    outputs = args.outputs.resolve()
    load_env(ROOT / ".env")
    if not shutil.which("ffmpeg"):
        raise AuthoringError("FFmpeg is required. Install it and try again.")

    if args.command == "preview":
        folder = Path(args.source)
        if folder.is_dir():
            _, data, plan = load_project(folder)
            timeline = parse_json(json.dumps(data))
            _, html, problems = check_plan(plan, data)
            report(problems)
        else:
            job = JobStore(outputs / "jobs.db").get(args.source)
            if not job or not (job["result"] or {}).get("html"):
                raise AuthoringError(f"{args.source} is not a video folder or a saved draft.")
            html, timeline = job["result"]["html"], parse_json(job["result"]["script"])
        for sheet in preview(html, timeline, outputs / "previews" / folder.resolve().name):
            print(sheet)
        return 0

    if args.command == "draft":
        os.environ["TTS_ENGINE"] = args.engine
        job = create_draft(args.folder, outputs, args.engine, choose_voice(args.engine, args.voice))
    else:
        job = render_draft(args.job, outputs, args.music, not args.no_sfx)
    if job["status"] != "complete":
        print(f"{args.command} {job['status']}: {job['error']}", file=sys.stderr)
        return 1
    if args.command == "draft":
        timeline = parse_json(job["result"]["script"])
        report((job["result"]["generation"].get("vision_review") or {}).get("staging_problems", []))
        unsure = [cue.text for cue in timeline.cues if cue.phrase_only]
        print(f"draft: {job['id']}\nduration: {timeline.duration_ms / 1000:g} s")
        if unsure:
            print("captions without word highlighting: " + " | ".join(unsure))
    else:
        print(f"video: {outputs / 'pipeline-jobs' / job['id'] / 'video.mp4'}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (AuthoringError, PlanError, TimelineError) as error:
        raise SystemExit(f"error: {error}")
