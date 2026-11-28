"""Frame Studio web app: creation UI, job queue API, library, and converter. Requires FFmpeg."""
from email.parser import BytesParser
from email.policy import default
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
import json
import hashlib
import os
import re
import shutil
import subprocess
import tempfile
import threading
import uuid

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / 'outputs'
OUTPUT.mkdir(exist_ok=True)
MAX_UPLOAD = 350 * 1024 * 1024
MAX_PIPELINE_REQUEST = 12 * 1024 * 1024
PIPELINE_JOBS = OUTPUT / 'pipeline-jobs'
TTS_CACHE = OUTPUT / '.tts-cache'
PIPELINE_JOBS.mkdir(exist_ok=True)
validate_slots = threading.BoundedSemaphore(1)  # synchronous validation runs beside the worker
pipeline_state_lock = threading.Lock()
generation_sessions = {}
MAX_GENERATION_ATTEMPTS = 3
MAX_GENERATION_REQUEST = 64 * 1024

from pipeline.jobs import JobStore, Worker  # noqa: E402
from pipeline.tasks import (  # noqa: E402,F401 - re-exported for compatibility
    REQUEST_SECRETS, copy_matching_narration, generation_duration_for_topic, make_handlers,
)

JOBS = JobStore(OUTPUT / 'jobs.db')
WORKER = None


def notify_worker():
    if WORKER is not None:
        WORKER.notify()


def public_job(job, full=False):
    """Job JSON for the browser. Lists carry a small result summary; a single job carries everything."""
    if job is None:
        return None
    data = {key: value for key, value in job.items() if key != 'payload'}
    data['job_id'] = data['id']
    result = data.get('result') or {}
    if full:
        for key in ('video_url', 'report_url', 'report'):
            if key in result:
                data[key] = result[key]
    else:
        data['result'] = {key: result[key] for key in ('draft_status', 'video_url', 'render_job_id')
                          if key in result} or None
    return data


SIZES = {'9:16': (1080, 1920), '4:5': (1080, 1350), '1:1': (1080, 1080), '16:9': (1920, 1080)}
MODES = {'blur', 'fit', 'crop'}

def video_filter(width, height, mode):
    dimensions = f'{width}:{height}'
    if mode == 'crop':
        return (f'[0:v]scale={dimensions}:force_original_aspect_ratio=increase,'
                f'crop={dimensions},setsar=1[v]')
    if mode == 'fit':
        return (f'[0:v]scale={dimensions}:force_original_aspect_ratio=decrease,'
                f'pad={dimensions}:(ow-iw)/2:(oh-ih)/2:color=0x0b1726,setsar=1[v]')
    return (f'[0:v]split=2[bg][fg];'
            f'[bg]scale={dimensions}:force_original_aspect_ratio=increase,'
            f'crop={dimensions},boxblur=25:8[back];'
            f'[fg]scale={dimensions}:force_original_aspect_ratio=decrease[front];'
            f'[back][front]overlay=(W-w)/2:(H-h)/2:shortest=1,setsar=1[v]')

def convert(source, destination, ratio, mode):
    width, height = SIZES[ratio]
    command = [
        'ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', '-i', str(source),
        '-filter_complex', video_filter(width, height, mode), '-map', '[v]',
        '-map', '0:a?', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20',
        '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart',
        str(destination),
    ]
    try:
        subprocess.run(command, check=True, capture_output=True, timeout=1800)
    except subprocess.CalledProcessError as error:
        raise ValueError(error.stderr.decode(errors='replace')[-1200:]) from error

class Handler(BaseHTTPRequestHandler):
    def send_bytes(self, content, mime, status=200, download=None):
        self.send_response(status)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(content)))
        self.send_header('Cache-Control', 'no-store')
        if download:
            self.send_header('Content-Disposition', f'attachment; filename="{download}"')
        self.end_headers()
        self.wfile.write(content)

    def send_json(self, data, status=200):
        self.send_bytes(json.dumps(data).encode(), 'application/json', status)

    def send_path(self, path, mime, download=None):
        size = path.stat().st_size
        self.send_response(200)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(size))
        self.send_header('Cache-Control', 'no-store')
        if download:
            self.send_header('Content-Disposition', f'attachment; filename="{download}"')
        self.end_headers()
        with path.open('rb') as source:
            shutil.copyfileobj(source, self.wfile, length=1024 * 1024)

    def pipeline_request(self):
        try:
            length = int(self.headers.get('Content-Length', '0'))
        except ValueError:
            return None, ('Invalid Content-Length.', 400)
        if not 0 < length <= MAX_PIPELINE_REQUEST:
            return None, ('Pipeline request must be under 12 MB.', 413)
        try:
            request = json.loads(self.rfile.read(length))
        except (json.JSONDecodeError, UnicodeDecodeError):
            return None, ('Expected a UTF-8 JSON request.', 400)
        if not isinstance(request, dict):
            return None, ('Request body must be an object.', 400)
        html = request.get('html', '')
        script = request.get('script', '')
        if not isinstance(html, str) or len(html.encode('utf-8')) > 10 * 1024 * 1024:
            return None, ('HTML must be text under 10 MB.', 413)
        if not isinstance(script, str) or len(script.encode('utf-8')) > 1024 * 1024:
            return None, ('Script must be text under 1 MB.', 413)
        if request.get('script_format') not in ('json', 'inline'):
            return None, ('script_format must be "json" or "inline".', 400)
        return request, None

    def generation_request(self):
        try:
            length = int(self.headers.get('Content-Length', '0'))
        except ValueError:
            return None, ('Invalid Content-Length.', 400)
        if not 0 < length <= MAX_GENERATION_REQUEST:
            return None, ('Generation request must be under 64 KB.', 413)
        try:
            request = json.loads(self.rfile.read(length))
        except (json.JSONDecodeError, UnicodeDecodeError):
            return None, ('Expected a UTF-8 JSON request.', 400)
        if not isinstance(request, dict):
            return None, ('Request body must be an object.', 400)
        text_fields = ('topic', 'visual_style', 'audience', 'must_include', 'must_avoid',
                       'model', 'api_key', 'voice', 'session_id', 'style')
        if any(not isinstance(request.get(field, ''), str) for field in text_fields):
            return None, ('Generation text fields must be strings.', 400)
        if request.get('style', 'auto') not in ('auto', 'explainer', 'story'):
            return None, ('Style must be auto, explainer, or story.', 400)
        if request.get('provider') != 'google-gemini':
            return None, ('Only the Google Gemini provider is configured.', 400)
        if not re.fullmatch(r'[a-f0-9-]{1,36}', request.get('session_id', '')):
            return None, ('Invalid generation session ID.', 400)
        return request, None

    def same_origin(self):
        origin = self.headers.get('Origin')
        host = self.headers.get('Host')
        return not origin or (host in ('127.0.0.1:8765', 'localhost:8765') and origin == f'http://{host}')

    def generate_draft(self):
        """Queue a generation job; it keeps running in the background if the page is closed."""
        if not self.same_origin():
            return self.send_json({'error': 'Cross-origin generation requests are not allowed.'}, 403)
        request, error = self.generation_request()
        if error:
            return self.send_json({'error': error[0]}, error[1])
        topic = request.get('topic', '').strip()
        if not topic:
            return self.send_json({'error': 'Enter a topic to generate a video.'}, 400)
        session_id = request['session_id']
        with pipeline_state_lock:
            if session_id not in generation_sessions and len(generation_sessions) >= 2048:
                generation_sessions.pop(next(iter(generation_sessions)))
            attempts = generation_sessions.get(session_id, 0) + 1
            if attempts > MAX_GENERATION_ATTEMPTS:
                return self.send_json({
                    'error': f'Generation is limited to {MAX_GENERATION_ATTEMPTS} attempts per session.',
                }, 429)
            generation_sessions[session_id] = attempts
        api_key = request.pop('api_key', '').strip()
        payload = {key: value for key, value in request.items() if key not in ('provider', 'session_id')}
        payload['auto_render'] = request.get('auto_render') is True
        job = JOBS.enqueue('generate', payload, title=topic[:120])
        if api_key:
            REQUEST_SECRETS[job['id']] = api_key
        notify_worker()
        return self.send_json({'job_id': job['id'], 'status': 'queued', 'job': public_job(job)}, 202)

    def job_action(self, route):
        parts = route.strip('/').split('/')
        if len(parts) != 4 or not re.fullmatch(r'[a-f0-9]{32}', parts[2]) or parts[3] not in ('cancel', 'retry'):
            return self.send_error(404)
        if not self.same_origin():
            return self.send_json({'error': 'Cross-origin job requests are not allowed.'}, 403)
        if JOBS.get(parts[2]) is None:
            return self.send_json({'error': 'Unknown job ID.'}, 404)
        if parts[3] == 'cancel':
            return self.send_json({'job': public_job(JOBS.cancel(parts[2]))})
        job = JOBS.retry(parts[2])
        if job is None:
            return self.send_json({'error': 'Only failed or cancelled jobs can be retried.'}, 409)
        notify_worker()
        return self.send_json({'job': public_job(job)}, 202)

    def do_GET(self):
        route = urlparse(self.path).path
        if route == '/':
            return self.send_path(ROOT / 'index.html', 'text/html; charset=utf-8')
        if route == '/library':
            return self.send_path(ROOT / 'library.html', 'text/html; charset=utf-8')
        if route == '/api/library':
            from pipeline.library import list_videos
            return self.send_json({'videos': list_videos(OUTPUT, PIPELINE_JOBS)})
        if route == '/api/config':
            return self.send_json({
                'provider': 'google-gemini',
                'model': os.environ.get('GEMINI_MODEL', ''),
                'api_key_configured': bool(os.environ.get('GEMINI_API_KEY')),
            })
        if route == '/runtime/bundle.json':
            from pipeline.runtime_assets import preview_bundle
            return self.send_json(preview_bundle())
        if route == '/sample.mp4':
            return self.send_path(ROOT / 'sample.mp4', 'video/mp4')
        examples = {
            '/examples/ship.html': ('ship.html', 'text/html; charset=utf-8'),
            '/examples/ship-script.json': ('ship-script.json', 'application/json'),
            '/examples/ship-script.txt': ('ship-script.txt', 'text/plain; charset=utf-8'),
        }
        if route in examples:
            filename, mime = examples[route]
            return self.send_path(ROOT / 'examples' / filename, mime)
        if route == '/pipeline/voices':
            from pipeline.tts import TTSUnavailable, tts_engine, voice_options
            try:
                engine = tts_engine()
                return self.send_json({'engine': engine, 'voices': voice_options(engine)})
            except (TTSUnavailable, subprocess.SubprocessError) as error:
                return self.send_json({'error': str(error)}, 503)
        if route == '/api/jobs':
            return self.send_json({
                'jobs': [public_job(job) for job in JOBS.list(40)],
                'worker': {'running': WORKER is not None, 'busy': bool(WORKER and WORKER.current)},
            })
        if route.startswith('/api/jobs/') or (route.startswith('/pipeline/jobs/') and route.count('/') == 3):
            job_id = route.rstrip('/').rsplit('/', 1)[-1]
            job = JOBS.get(job_id) if re.fullmatch(r'[a-f0-9]{32}', job_id) else None
            if job is None:
                return self.send_json({'error': 'Unknown or expired job ID.'}, 404)
            return self.send_json(public_job(job, full=True))
        if route.startswith('/pipeline/jobs/'):
            parts = route.strip('/').split('/')
            if len(parts) == 4 and parts[2].replace('-', '').isalnum():
                job_dir = PIPELINE_JOBS / parts[2]
                if parts[3] == 'video.mp4' and (job_dir / 'video.mp4').is_file():
                    return self.send_path(job_dir / 'video.mp4', 'video/mp4', 'video.mp4')
                if parts[3] == 'report.json' and (job_dir / 'report.json').is_file():
                    return self.send_path(job_dir / 'report.json', 'application/json', 'report.json')
                if (re.fullmatch(r'[a-f0-9]{32}', parts[2]) and not job_dir.is_symlink()
                        and job_dir.is_dir()):
                    if parts[3] == 'animation.html':
                        source = job_dir / 'animation.html'
                        if source.is_file() and not source.is_symlink():
                            return self.send_path(
                                source, 'text/html; charset=utf-8', 'animation.html'
                            )
                    if parts[3] == 'timeline.json':
                        manifest_path = job_dir / 'manifest.json'
                        if manifest_path.is_file() and not manifest_path.is_symlink():
                            try:
                                manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
                            except (OSError, UnicodeDecodeError, json.JSONDecodeError):
                                manifest = {}
                            video = manifest.get('video') if isinstance(manifest, dict) else None
                            cues = manifest.get('cues') if isinstance(manifest, dict) else None
                            if isinstance(video, dict) and isinstance(cues, list):
                                timeline = json.dumps({
                                    'schema_version': 1, 'video': video, 'cues': cues,
                                }, ensure_ascii=False, indent=2).encode('utf-8')
                                return self.send_bytes(
                                    timeline, 'application/json', download='cues.json'
                                )
                return self.send_json({'error': 'Job artifact not found.'}, 404)
        if route.startswith('/outputs/'):
            filename = route.removeprefix('/outputs/')
            if '/' not in filename and filename.endswith('.mp4') and (OUTPUT / filename).is_file():
                return self.send_path(OUTPUT / filename, 'video/mp4', download=filename)
        self.send_error(404)

    def do_DELETE(self):
        route = urlparse(self.path).path
        prefix = '/api/library/'
        if not route.startswith(prefix):
            return self.send_error(404)
        origin = self.headers.get('Origin')
        host = self.headers.get('Host')
        if origin and (host not in ('127.0.0.1:8765', 'localhost:8765')
                       or origin != f'http://{host}'):
            return self.send_json({'error': 'Cross-origin library requests are not allowed.'}, 403)
        from pipeline.library import delete_video
        try:
            deleted = delete_video(OUTPUT, PIPELINE_JOBS, route.removeprefix(prefix))
        except OSError:
            return self.send_json({'error': 'Unable to delete video from the library.'}, 500)
        if not deleted:
            return self.send_json({'error': 'Video not found in the library.'}, 404)
        return self.send_json({'deleted': True})

    def do_POST(self):
        if self.path == '/pipeline/generate' or self.path == '/api/jobs/generate':
            return self.generate_draft()
        if self.path.startswith('/api/jobs/') and self.path.count('/') == 4:
            return self.job_action(self.path)
        if self.path in ('/pipeline/validate', '/pipeline/render', '/api/jobs/render'):
            if not self.same_origin():
                return self.send_json({'error': 'Cross-origin pipeline requests are not allowed.'}, 403)
            request, error = self.pipeline_request()
            if error:
                return self.send_json({'error': error[0]}, error[1])
            generation_job_id = request.get('generation_job_id', '')
            if generation_job_id:
                if not re.fullmatch(r'[a-f0-9]{32}', generation_job_id):
                    return self.send_json({'error': 'Invalid generation job ID.'}, 400)
                metadata_path = PIPELINE_JOBS / generation_job_id / 'generation.json'
                if not metadata_path.is_file():
                    return self.send_json({'error': 'Generated draft metadata is unavailable.'}, 400)
            if self.path != '/pipeline/validate':
                payload = {key: request[key] for key in (
                    'html', 'script', 'script_format', 'voice', 'rate', 'tail_margin_ms',
                    'music', 'sfx', 'generation_job_id') if key in request}
                title = request.get('title') or ''
                if not title and generation_job_id:
                    parent = JOBS.get(generation_job_id)
                    title = parent['title'] if parent else ''
                job = JOBS.enqueue('render', payload, title=str(title)[:120] or 'Rendered video')
                notify_worker()
                return self.send_json({'job_id': job['id'], 'status': 'queued', 'job': public_job(job)}, 202)
            if generation_job_id:
                request['generation_metadata'] = json.loads(metadata_path.read_text(encoding='utf-8'))
                request['generation_source_dir'] = str(metadata_path.parent)
            if not validate_slots.acquire(blocking=False):
                return self.send_json({'error': 'Another validation is running; try again shortly.'}, 429)
            job_id = uuid.uuid4().hex
            job_dir = PIPELINE_JOBS / job_id
            from pipeline.service import PipelineError, validate_job
            try:
                copy_matching_narration(request, job_dir)
                validate_job(
                    request['html'], request['script'], request['script_format'],
                    request.get('voice', ''), request.get('rate', 175),
                    request.get('tail_margin_ms', 100), job_dir, TTS_CACHE,
                )
                report = json.loads((job_dir / 'report.json').read_text(encoding='utf-8'))
                return self.send_json({'job_id': job_id, 'status': 'validated', 'report': report})
            except PipelineError as error:
                job_dir.mkdir(parents=True, exist_ok=True)
                (job_dir / 'report.json').write_text(
                    json.dumps(error.report, ensure_ascii=False, indent=2), encoding='utf-8'
                )
                return self.send_json({
                    'job_id': job_id, 'status': 'invalid', 'report': error.report, 'error': str(error),
                }, 422)
            except Exception as error:
                report = {'valid': False, 'errors': [f'Validation failed: {error}']}
                job_dir.mkdir(parents=True, exist_ok=True)
                (job_dir / 'report.json').write_text(
                    json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8'
                )
                return self.send_json({'job_id': job_id, 'status': 'invalid', 'report': report,
                                       'error': report['errors'][0]}, 500)
            finally:
                validate_slots.release()
        if self.path != '/convert':
            return self.send_error(404)
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= MAX_UPLOAD:
                return self.send_json({'error': 'Upload must be under 350 MB.'}, 413)
            content_type = self.headers.get('Content-Type', '')
            if not content_type.startswith('multipart/form-data;'):
                return self.send_json({'error': 'Expected a form upload.'}, 400)
            message = BytesParser(policy=default).parsebytes(
                f'Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n'.encode() + self.rfile.read(length)
            )
            fields = {}
            for part in message.iter_parts():
                name = part.get_param('name', header='content-disposition')
                if name:
                    fields[name] = part
            ratio = fields['ratio'].get_content().strip()
            mode = fields['mode'].get_content().strip()
            if ratio not in SIZES or mode not in MODES:
                return self.send_json({'error': 'Choose a valid ratio and framing option.'}, 400)
            upload = fields.get('video')
            with tempfile.TemporaryDirectory() as temp:
                source = ROOT / 'sample.mp4'
                if upload and upload.get_filename():
                    source = Path(temp) / 'input.mp4'
                    source.write_bytes(upload.get_payload(decode=True))
                filename = f'video_{ratio.replace(":", "x")}_{mode}_{uuid.uuid4().hex[:8]}.mp4'
                destination = OUTPUT / filename
                try:
                    if source == ROOT / 'sample.mp4' and ratio == '9:16':
                        shutil.copyfile(source, destination)
                    else:
                        convert(source, destination, ratio, mode)
                except Exception:
                    destination.unlink(missing_ok=True)
                    raise
            self.send_json({'url': f'/outputs/{filename}', 'filename': filename})
        except (KeyError, ValueError) as error:
            self.send_json({'error': str(error)}, 400)
        except subprocess.TimeoutExpired:
            self.send_json({'error': 'Conversion timed out.'}, 500)
        except Exception as error:
            self.send_json({'error': f'Conversion failed: {error}'}, 500)

if __name__ == '__main__':
    if not shutil.which('ffmpeg'):
        raise SystemExit('FFmpeg is required. Install it and try again.')
    WORKER = Worker(JOBS, make_handlers(PIPELINE_JOBS, TTS_CACHE),
                    concurrency=max(1, int(os.environ.get('WORKER_CONCURRENCY', '1') or 1))).start()
    print('Background job worker started; open http://127.0.0.1:8765 in your browser', flush=True)
    ThreadingHTTPServer((os.environ.get('APP_HOST', '127.0.0.1'), 8765), Handler).serve_forever()
