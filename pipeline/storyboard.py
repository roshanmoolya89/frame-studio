"""Persist shot selections alongside a painted draft and upgrade saved drafts on open."""
from contextlib import contextmanager
import base64
import fcntl
import hashlib
import json
import os
import subprocess
import tempfile
import uuid
from pathlib import Path

from .timeline import parse_json


def painted_plan(html):
    # The runtime embeds a JSON literal. Never execute draft JavaScript in the detail page.
    _, marker, source = html.partition('\nconst plan = ')
    if marker:
        try:
            plan, _ = json.JSONDecoder().raw_decode(source)
            if isinstance(plan, dict):
                return plan
        except ValueError:
            pass
    return {}


def initial_storyboard(result):
    generation = result.get('generation') or {}
    scene = generation.get('scene_plan') or {}
    if scene.get('style') != 'painting':
        return None
    painted = painted_plan(result.get('html', ''))
    try:
        timeline = parse_json(result.get('script', ''))
    except ValueError:
        return None
    headings = [cue for cue in timeline.cues if cue.track == 'top']
    shots = []
    sheets = painted.get('artwork')
    if not headings or not isinstance(sheets, list) or len(sheets) != len(headings):
        return None
    boundaries = [
        {'cue': cue.id, 'start': cue.start_ms,
         'end': headings[i + 1].start_ms if i + 1 < len(headings) else timeline.duration_ms}
        for i, cue in enumerate(headings)
    ]
    if scene.get('shots') != boundaries or painted.get('shots') != boundaries:
        return None
    for index, (heading, boundary, sheet) in enumerate(zip(headings, boundaries, sheets)):
        if not isinstance(sheet, str) or not sheet.startswith('data:image/jpeg;base64,'):
            return None
        lines = [cue.id for cue in timeline.cues if cue.track == 'bottom'
                 and heading.start_ms <= cue.start_ms < boundary['end']]
        revision = {
            'artwork_index': index, 'artwork_sha256': hashlib.sha256(sheet.encode()).hexdigest(),
            'required_objects': (generation.get('required_objects') or {}).get(heading.id, []),
            'staging': (scene.get('staging') or {}).get(heading.id),
        }
        shots.append({
            'id': heading.id, 'start_ms': heading.start_ms, 'end_ms': boundary['end'],
            'narration_cue_ids': lines, 'depends_on': [headings[index - 1].id] if index else [],
            'active_revision': 'original', 'candidate_revision': None,
            'revisions': {'original': revision},
        })
    return {'schema_version': 1, 'renderer': 'painting', 'shots': shots}


def open_storyboard(directory: Path, result: dict):
    path = directory / 'storyboard.json'
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except FileNotFoundError:
        pass
    storyboard = initial_storyboard(result)
    if storyboard is None or not directory.is_dir():
        return None
    # Concurrent first opens must see a complete file and never overwrite a selection.
    with tempfile.NamedTemporaryFile(dir=directory, mode='w', encoding='utf-8') as temporary:
        json.dump(storyboard, temporary, ensure_ascii=False, indent=2)
        temporary.flush()
        try:
            os.link(temporary.name, path)
        except FileExistsError:
            return json.loads(path.read_text(encoding='utf-8'))
    return storyboard


@contextmanager
def locked_board(directory):
    with (directory / '.storyboard.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield json.loads((directory / 'storyboard.json').read_text())


def save_board(directory, board):
    with tempfile.NamedTemporaryFile(mode='w', dir=directory, delete=False) as temp:
        try:
            json.dump(board, temp, ensure_ascii=False)
            temp.flush()
            os.replace(temp.name, directory / 'storyboard.json')
        finally:
            Path(temp.name).unlink(missing_ok=True)


def snapshot_export(directory, payload):
    """Freeze selected sheets, motion and revision IDs in the queued render payload."""
    if not (directory / 'storyboard.json').is_file():
        return
    with locked_board(directory) as board:
        selected = {shot['id']: shot['active_revision'] for shot in board['shots']}
        payload['shot_revisions'] = selected
        if all(value == 'original' for value in selected.values()):
            return
        plan = painted_plan(payload['html'])
        for index, shot in enumerate(board['shots']):
            revision = shot['revisions'][shot['active_revision']]
            if revision.get('artwork_job'):
                sheet = directory.parent / revision['artwork_job'] / 'painting.jpg'
                plan['artwork'][index] = 'data:image/jpeg;base64,' + base64.b64encode(sheet.read_bytes()).decode()
            if hashlib.sha256(plan['artwork'][index].encode()).hexdigest() != revision['artwork_sha256']:
                raise ValueError('The saved painting does not match the accepted revision.')
            motion = plan['shots'][index]
            motion['motion_start_ms'] = revision.get('motion_start_ms', 0)
            motion['motion_end_ms'] = revision.get('motion_end_ms', motion['end'] - motion['start'])
            if 'layers' in revision:
                motion['layers'] = revision['layers']
        from .painting import painting_html
        payload['html'] = painting_html(plan)


class RevisionConflict(ValueError):
    pass


def edit_shot(directory, store, request):
    with locked_board(directory) as board:
        shot = next((s for s in board['shots'] if s['id'] == request.get('shot_id')), None)
        if not shot:
            raise ValueError('Unknown shot.')
        version = shot.get('edit_version', 0)
        if request.get('version') != version:
            raise RevisionConflict('This shot changed. Review the current version.')
        action = request.get('action')
        candidate = shot['candidate_revision']
        revisions = shot['revisions']
        active = revisions[shot['active_revision']]
        if action in ('timing', 'paint', 'layers', 'poses'):
            if candidate:
                raise RevisionConflict('Accept or discard the existing candidate first.')
            revision = dict(active)
            if action == 'poses':
                revision.pop('layers', None)
                candidate = uuid.uuid4().hex
            elif action == 'layers':
                x, y, light = (request.get(key) for key in ('x', 'y', 'light_ms'))
                if any(type(v) not in (float, int) or not 0 <= v <= 1 for v in (x, y)):
                    raise ValueError('Choose a sand origin inside the painting.')
                if type(light) is not int or not 0 <= light < shot['end_ms'] - shot['start_ms']:
                    raise ValueError('Choose a light cue within the selected shot.')
                revision['layers'] = dict(x=x, y=y, light_ms=light)
                candidate = uuid.uuid4().hex
            elif action == 'timing':
                start, end = request.get('motion_start_ms'), request.get('motion_end_ms')
                if (type(start) is not int or type(end) is not int
                        or not 0 <= start < end <= shot['end_ms'] - shot['start_ms']):
                    raise ValueError('Motion must start and finish within this shot, in milliseconds.')
                revision.update(motion_start_ms=start, motion_end_ms=end)
                candidate = uuid.uuid4().hex
            else:
                direction = request.get('direction', '')
                if not isinstance(direction, str) or len(direction) > 2000:
                    raise ValueError('Painting direction must be text under 2001 characters.')
                reference = next((s for s in board['shots'] if s['id'] in shot['depends_on']), shot)
                payload = dict(shot_id=shot['id'], direction=direction,
                               reference=reference['revisions'][reference['active_revision']])
                job = store.enqueue('painting', payload, title='Retry painting', parent_id=directory.name)
                candidate = job['id']
                revision['pending_job'] = candidate
            shot['candidate_revision'] = candidate
            revisions[candidate] = revision
        elif action in ('accept', 'discard'):
            if not candidate:
                raise RevisionConflict('There is no candidate for this shot.')
            if action == 'accept':
                if revisions[candidate].get('pending_job'):
                    raise RevisionConflict('The painting is not ready.')
                shot['active_revision'] = candidate
            else:
                if revisions[candidate].get('pending_job'):
                    store.cancel(candidate)
                del revisions[candidate]
            shot['candidate_revision'] = None
        else:
            raise ValueError('Unknown shot action.')
        shot['edit_version'] = version + 1
        save_board(directory, board)
        return shot


def retry_painting(job, ctx, jobs_dir):
    from google import genai
    from .jobs import JobCancelled, JobFailed
    from .generation_metrics import measure_requests
    from .painting import STYLE_REFERENCE, image_part, pose_sheet, request_painting

    directory = jobs_dir / job['parent_id']
    payload = job['payload']

    def reserved_shot(board):
        shot = next(s for s in board['shots'] if s['id'] == payload['shot_id'])
        if shot['candidate_revision'] != job['id']:
            raise JobCancelled()
        return shot

    with locked_board(directory) as board:
        shot = reserved_shot(board)
    ctx.report(5, 'Preparing shot reference')
    result = ctx.store.get(job['parent_id'], full=True)['result']
    generation = result['generation']
    brief = generation.get('brief') or {}
    cues = {c.id: c for c in parse_json(result['script']).cues}
    reference = payload['reference']
    if reference.get('artwork_job'):
        sheet = (jobs_dir / reference['artwork_job'] / 'painting.jpg').read_bytes()
    else:
        sheets = painted_plan(result['html'])['artwork']
        sheet = base64.b64decode(sheets[reference['artwork_index']].split(',', 1)[1], validate=True)
    frame = subprocess.run(['ffmpeg', '-v', 'error', '-i', 'pipe:0', '-vf', 'crop=iw/4:ih/4:0:0',
                            '-frames:v', '1', '-c:v', 'mjpeg', '-f', 'image2pipe', '-'],
                           input=sheet, capture_output=True, check=True, timeout=30).stdout
    active = shot['revisions'][shot['active_revision']]
    key = os.environ.get('GEMINI_API_KEY', '').strip()
    if not key:
        raise JobFailed('Configure GEMINI_API_KEY to retry a painting.')
    ctx.report(15, 'Painting this shot')
    metrics = {}
    try:
        with (measure_requests(metrics), genai.Client(api_key=key, http_options={'timeout': 240_000}) as client):
            raw, _ = request_painting(client, generation['scene_plan']['image_model'],
                image_part(STYLE_REFERENCE.read_bytes(), 'image/jpeg'), image_part(frame, 'image/jpeg'),
                brief.get('topic', ''), '\n'.join(filter(None, [brief.get('visual_style'), payload['direction']])),
                cues[shot['id']].text, ' '.join(cues[i].text for i in shot['narration_cue_ids']),
                active.get('required_objects', []), active.get('staging') or {})
    except Exception as error:
        raise JobFailed(str(error).replace(key, '[redacted]')[:900], {'metrics': metrics}) from None
    ctx.report(75, 'Preparing painted poses')
    sheet = pose_sheet(raw, 6_000_000 // len(board['shots']))
    output = jobs_dir / job['id']
    output.mkdir(exist_ok=True)
    (output / 'painting.jpg').write_bytes(sheet)
    with locked_board(directory) as board:
        shot = reserved_shot(board)
        ctx.check_cancel()
        revision = shot['revisions'][job['id']]
        del revision['pending_job']
        revision.pop('artwork_index', None)
        revision.update(artwork_job=job['id'], artwork_sha256=hashlib.sha256(
            b'data:image/jpeg;base64,' + base64.b64encode(sheet)).hexdigest(), metrics=metrics)
        save_board(directory, board)
    return {'metrics': metrics}
