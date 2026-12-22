"""Reuse independently rendered cuts of canonical painted movies within a saved draft."""
import fcntl
import hashlib
import json
import math
import os
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

from .painting import painting_html
from .render import motion_blur_samples, render_video
from .runtime_assets import RUNTIME_DIR
from .storyboard import painted_plan


@lru_cache(maxsize=1)
def renderer_signature():
    from playwright.sync_api import sync_playwright

    digest = hashlib.sha256()
    with sync_playwright() as playwright:
        browser = Path(playwright.chromium.executable_path)
        digest.update(str(browser).encode())
    digest.update(subprocess.check_output(['ffmpeg', '-version']))
    for path in [Path(__file__), Path(__file__).with_name('render.py'), RUNTIME_DIR / 'paint-frame.js',
                 RUNTIME_DIR / 'painting.html', RUNTIME_DIR / 'captions.js', RUNTIME_DIR / 'captions.css',
                 *sorted((RUNTIME_DIR / 'fonts').glob('*.woff2'))]:
        digest.update(path.read_bytes())
    return digest.hexdigest()


def render_painted_cuts(html, html_path, timeline, manifest, output, progress, directory):
    plan = painted_plan(html)
    shots = plan.get('shots')
    if (not isinstance(shots, list) or len(shots) < 2 or motion_blur_samples() != 1
            or plan.get('duration') != timeline.duration_ms or html != painting_html(plan)
            or len(plan.get('artwork', [])) != len(shots)):
        return None
    end = 0
    spans = []
    for shot in shots:
        if (not isinstance(shot, dict) or shot.get('start') != end or type(shot.get('end')) is not int
                or shot['end'] <= end):
            return None
        first = math.ceil(end * timeline.fps / 1000)
        end = shot['end']
        spans.append(range(first, math.ceil(end * timeline.fps / 1000)))
    if end != timeline.duration_ms:
        return None
    signature = hashlib.sha256(json.dumps(timeline.as_dict(), sort_keys=True).encode())
    signature.update(renderer_signature().encode())
    directory.mkdir(exist_ok=True)
    total = spans[-1].stop
    hits = 0
    with (directory / 'lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        partial = directory / 'partial.mp4'
        try:
            entries = []
            for i, frames in enumerate(spans):
                if not frames:
                    continue
                digest = signature.copy()
                shot = shots[i]
                # The first saved edit spells out the default timing on unchanged shots.
                settings = dict(shot)
                settings.setdefault('motion_start_ms', 0)
                settings.setdefault('motion_end_ms', shot['end'] - shot['start'])
                digest.update(json.dumps(settings, sort_keys=True).encode())
                digest.update(plan['artwork'][i].encode())
                path = directory / f'{i}-{digest.hexdigest()}.mp4'
                if path.exists():
                    hits += 1
                else:
                    render_video(html_path, timeline, manifest, partial, progress, frames=frames)
                    info = subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v:0',
                                                    '-show_entries', 'stream=nb_frames', '-of', 'csv=p=0', str(partial)])
                    if int(info) != len(frames):
                        raise ValueError('Painted shot has an incomplete frame count.')
                    os.replace(partial, path)
                    for old in directory.glob(f'{i}-*.mp4'):
                        if old != path:
                            old.unlink()
                entries.append(f"file '{path.name}'\nduration {len(frames) / timeline.fps:.9f}\n")
                if progress:
                    progress(frames.stop, total)
            with tempfile.NamedTemporaryFile(mode='w', dir=directory) as listing:
                listing.writelines(entries)
                listing.flush()
                subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '1', '-i', listing.name,
                                '-c:v', 'copy', '-movflags', '+faststart', str(output)], check=True,
                               capture_output=True, timeout=1800)
        finally:
            partial.unlink(missing_ok=True)
    return {'reused_shots': hits, 'rendered_shots': len(entries) - hits}
