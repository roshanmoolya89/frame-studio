"""Job handlers run by the background worker: generate a draft, render a video."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import time
from pathlib import Path

from .generation_metrics import measure_requests
from .jobs import JobContext, JobFailed
from .storyboard import open_storyboard, retry_painting, snapshot_export

DEFAULT_STYLE = 'Bold, clear visual storytelling with a cohesive color palette.'
DEFAULT_AUDIENCE = 'A curious general audience; explain any specialized idea in plain language.'
RETRYABLE_VALIDATION = ('Cue ', 'HTML validation failed', 'Animation duration', 'HTML must define')
# API keys typed into a request are kept in memory only, never in the job database.
REQUEST_SECRETS: dict[str, str] = {}


def generation_duration_for_topic(topic: str, style: str = 'auto') -> int:
    if style == 'stick-figure':
        return 120
    if style == 'cartoon':
        return 60
    word_count = len(topic.split())
    if word_count <= 15:
        return 60
    if word_count <= 35:
        return 75
    if word_count <= 70:
        return 90
    return 105


def copy_matching_narration(request: dict, job_dir: Path) -> None:
    """Reuse a draft's recorded narration when the script and voice are unchanged."""
    generation = request.get('generation_metadata')
    if not isinstance(generation, dict):
        return
    source_dir = request.get('generation_source_dir')
    source_hash = generation.get('source_sha256', {}).get('timeline')
    if (source_dir and source_hash == hashlib.sha256(request['script'].encode()).hexdigest()
            and request.get('voice') == generation.get('narration_voice')
            and generation.get('narration_rate', request.get('rate', 175)) == request.get('rate', 175)):
        source_audio = Path(source_dir) / 'narration.wav'
        if source_audio.is_file():
            job_dir.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source_audio, job_dir / 'narration.wav')


def _write_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')


def make_handlers(jobs_dir: Path, tts_cache: Path) -> dict:
    def generate(job: dict, ctx: JobContext) -> dict:
        from .generate import DRAWN_STYLES, REVIEWED_STYLES, GenerationBrief, GenerationError, generate_video_inputs, review_scenes
        from .service import PipelineError, validate_job
        from .tts import tts_engine

        request = job['payload']
        job_dir = jobs_dir / job['id']
        api_key = REQUEST_SECRETS.pop(job['id'], '') or os.environ.get('GEMINI_API_KEY', '').strip()
        model = request.get('model', '').strip() or os.environ.get('GEMINI_MODEL', '').strip()
        brief = GenerationBrief(
            topic=request.get('topic', ''),
            visual_style=request.get('visual_style') or DEFAULT_STYLE,
            audience=request.get('audience') or DEFAULT_AUDIENCE,
            duration_seconds=request.get('duration_seconds', generation_duration_for_topic(
                request.get('topic', ''), request.get('style', 'auto'))),
            must_include=request.get('must_include', ''),
            must_avoid=request.get('must_avoid', ''),
            style=request.get('style', 'auto'),
            script_mode=request.get('script_mode','adapt'),
            shape=request.get('shape', 'wide'),
        )
        voice, rate, tail = request.get('voice', ''), request.get('rate', 175), request.get('tail_margin_ms', 100)
        narration = {'narration_voice': voice, 'narration_dir': str(job_dir)} if tts_engine() == 'gemini' else {}
        if (brief.script_mode == 'exact' or brief.style in DRAWN_STYLES) and not narration:
            narration = dict(narration_voice=voice, narration_dir=str(job_dir), local_speech=(tts_cache, rate))
        metrics = {'tts_calls': 0, 'alignment_calls': 0, 'planning_and_review_calls': 0, 'image_calls': 0}
        durations = {}
        last_stage, last_time = '', time.monotonic()
        def record_stage(label, progress):
            nonlocal last_stage, last_time
            now = time.monotonic()
            if last_stage:
                durations[last_stage] = round(durations.get(last_stage, 0) + now-last_time, 3)
            last_stage, last_time = label, now
            ctx.report(progress, label + retry_note)

        retry_manifest = None
        feedback, html, script, generation = '', '', '', None
        try:
            for attempt in range(3):
                retry_note = f' (attempt {attempt + 1} of 3)' if attempt else ''
                try:
                    with measure_requests(metrics):
                        timeline, html, generation = generate_video_inputs(
                            brief, model, api_key, feedback, on_stage=record_stage, metrics=metrics, retry_manifest=retry_manifest, **narration)
                except GenerationError as error:
                    retry_manifest = error.retry_manifest
                    if error.stage in ('timeline', 'narration', 'html', 'plan') and attempt < 2:
                        feedback = str(error)[:1000]
                        continue
                    raise
                record_stage('Validating the draft', 90)
                if 'local_speech' in narration:
                    generation['narration_rate'] = rate
                generation['phrase_only_cues'] = [c.id for c in timeline.cues if c.phrase_only]
                script = timeline.canonical_json()
                job_dir.mkdir(parents=True, exist_ok=True)
                (job_dir / 'animation.html').write_text(html, encoding='utf-8')
                (job_dir / 'script.txt').write_text(script, encoding='utf-8')
                (job_dir / 'timeline.json').write_text(script, encoding='utf-8')
                _write_json(job_dir / 'generation.json', generation)
                ctx.report(90, 'Validating the draft' + retry_note)
                try:
                    _, _, manifest = validate_job(html, script, 'json', voice, rate, tail, job_dir, tts_cache)
                    break
                except PipelineError as error:
                    report = error.report
                    errors = report.get('errors', [str(error)])
                    if attempt < 2 and any(e.startswith(RETRYABLE_VALIDATION) for e in errors):
                        feedback = '; '.join(errors)[:2000]
                        # Keep a script that is already recorded; only its drawings need another try.
                        retry_manifest = json.dumps(generation['stick_script']) if 'stick_script' in generation else None
                        continue
                    manifest_path = job_dir / 'manifest.json'
                    if manifest_path.is_file():
                        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
                        manifest['generation'] = generation
                        _write_json(manifest_path, manifest)
                    _write_json(job_dir / 'report.json', report)
                    raise JobFailed('The generated draft needs edits before it can render.', {
                        'draft_status': 'invalid', 'job_id': job['id'], 'html': html, 'script': script,
                        'generation': generation, 'report': report, 'errors': errors,
                    })
        except GenerationError as error:
            job_dir.mkdir(parents=True, exist_ok=True)
            script, html = error.script or script, error.html or html
            if html:
                (job_dir / 'animation.html').write_text(html, encoding='utf-8')
            if script:
                (job_dir / 'script.txt').write_text(script, encoding='utf-8')
            report = {'valid': False, 'stage': error.stage, 'errors': [str(error)],
                      'timeline': [], 'cue_measurements': []}
            (job_dir / 'error.txt').write_text(str(error), encoding='utf-8')
            _write_json(job_dir / 'report.json', report)
            raise JobFailed(str(error), {'draft_status': 'invalid', 'job_id': job['id'], 'html': html,
                                         'script': script, 'report': report, 'errors': report['errors']})

        # Reviewed once, after validation, so a retried draft never pays for a second review.
        if generation.get('art_style') in REVIEWED_STYLES and os.environ.get('VISION_REVIEW', '1').strip() != '0':
            record_stage('Reviewing the frames', 93)
            with measure_requests(metrics):
                reviewed, generation['vision_review'] = review_scenes(
                    html, timeline, generation['art_style'], model, api_key)
            if reviewed != html:
                html = reviewed
                generation['source_sha256']['html'] = hashlib.sha256(html.encode()).hexdigest()
                _, _, manifest = validate_job(html, script, 'json', voice, rate, tail, job_dir, tts_cache)
        record_stage('Draft ready', 96)
        generation['metrics'] = dict(metrics, stage_seconds=durations)
        _write_json(job_dir / 'generation.json', generation)
        manifest['generation'] = generation
        _write_json(job_dir / 'manifest.json', manifest)
        report = json.loads((job_dir / 'report.json').read_text(encoding='utf-8'))
        result = {'draft_status': 'draft_ready', 'job_id': job['id'], 'html': html, 'script': script,
                  'generation': generation, 'report': report}
        open_storyboard(job_dir, result)
        issues = (generation.get('vision_review') or {}).get('issues')
        if issues:
            result['draft_status'] = 'needs_visual_review'
        if request.get('auto_render') and not issues:
            payload = {
                'html': html, 'script': script, 'script_format': 'json', 'generation_job_id': job['id'],
                'voice': voice, 'rate': rate, 'tail_margin_ms': tail,
                'music': request.get('music', 'auto'), 'sfx': request.get('sfx', True),
            }
            snapshot_export(job_dir, payload)
            render = ctx.enqueue('render', payload, title=job['title'])
            result['render_job_id'] = render['id']
        return result

    def render(job: dict, ctx: JobContext) -> dict:
        from .service import PipelineError, render_job

        request = dict(job['payload'])
        job_dir = jobs_dir / job['id']
        generation_job_id = request.get('generation_job_id', '')
        if generation_job_id:
            metadata_path = jobs_dir / generation_job_id / 'generation.json'
            if metadata_path.is_file():
                request['generation_metadata'] = json.loads(metadata_path.read_text(encoding='utf-8'))
                request['generation_source_dir'] = str(metadata_path.parent)
        ctx.report(1, 'Validating inputs')

        next_progress_update = 0.0

        def on_frames(done: int, total: int) -> None:
            nonlocal next_progress_update
            if done >= total:
                ctx.report(95, 'Mixing sound and encoding')
            elif (now := time.monotonic()) >= next_progress_update:
                next_progress_update = now + 0.5
                ctx.report(3 + 91 * done / total, f'Rendering frames ({done}/{total})')

        try:
            generation = request.get('generation_metadata')
            if isinstance(generation, dict):
                job_dir.mkdir(parents=True, exist_ok=True)
                _write_json(job_dir / 'generation.json', generation)
                copy_matching_narration(request, job_dir)
            music = request.get('music', 'auto')
            report = render_job(
                request['html'], request['script'], request['script_format'],
                request.get('voice', ''), request.get('rate', 175), request.get('tail_margin_ms', 100),
                job_dir, tts_cache, on_frames,
                music=music if isinstance(music, str) else 'auto',
                sfx=request.get('sfx', True) is not False,
                **({'shot_cache': metadata_path.parent / '.shot-cache'}
                   if generation_job_id and metadata_path.is_file() and request.get('shot_revisions') else {}),
            )
            if isinstance(generation, dict):
                manifest_path = job_dir / 'manifest.json'
                manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
                manifest['generation'] = generation
                if 'shot_revisions' in request:
                    manifest['shot_revisions'] = request['shot_revisions']
                _write_json(manifest_path, manifest)
        except PipelineError as error:
            job_dir.mkdir(parents=True, exist_ok=True)
            _write_json(job_dir / 'report.json', error.report)
            (job_dir / 'error.txt').write_text(str(error), encoding='utf-8')
            raise JobFailed(str(error), {'report': error.report})
        return {'report': report, 'video_url': f'/pipeline/jobs/{job["id"]}/video.mp4',
                'report_url': f'/pipeline/jobs/{job["id"]}/report.json'}

    return {'generate': generate, 'render': render,
            'painting': lambda job, ctx: retry_painting(job, ctx, jobs_dir)}
