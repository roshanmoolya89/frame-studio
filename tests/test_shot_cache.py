import base64
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pipeline.painting import painting_html
from pipeline.render import RenderError
from pipeline.shot_cache import render_painted_cuts
from pipeline.timeline import parse_json


class PaintedCutTests(unittest.TestCase):
    def test_interrupted_revision_preserves_export_and_reuses_completed_cuts(self):
        sheet = (Path(__file__).parent / 'fixtures/sisyphus-poses.jpg').read_bytes()
        artwork = 'data:image/jpeg;base64,' + base64.b64encode(sheet).decode()
        shots = [dict(start=0, end=210), dict(start=210, end=500)]
        plan = dict(duration=500, shots=shots, artwork=[artwork, artwork])
        timeline = parse_json(json.dumps(dict(schema_version=1,
            video=dict(width=1080, height=1920, fps=30, duration_ms=500),
            cues=[dict(id='title', track='top', text='Stone', start_ms=0, end_ms=500)])))
        with tempfile.TemporaryDirectory() as tmp, patch.dict('os.environ', MOTION_BLUR_SAMPLES='1'):
            root = Path(tmp)
            html_path, cache, output = root/'scene.html', root/'cache', root/'output.mp4'

            def export(progress=None, extra=''):
                html = painting_html(plan) + extra
                html_path.write_text(html)
                return render_painted_cuts(html, html_path, timeline, {}, output, progress, cache)

            self.assertIsNone(export(extra='<!-- custom -->'))
            self.assertEqual(export(), dict(reused_shots=0, rendered_shots=2))
            previous = output.read_bytes()
            entries = set(cache.glob('*.mp4'))
            for shot in shots:
                shot.update(motion_start_ms=0, motion_end_ms=shot['end'] - shot['start'])
            shots[1]['layers'] = dict(x=.45, y=.5, light_ms=100)

            def interrupt(frame, total):
                if frame == 9:
                    raise RuntimeError('interrupted')

            with self.assertRaisesRegex(RenderError, 'interrupted'):
                export(interrupt)
            self.assertEqual(output.read_bytes(), previous)
            self.assertEqual(set(cache.glob('*.mp4')), entries)
            self.assertEqual(export(), dict(reused_shots=1, rendered_shots=1))
            self.assertEqual(export(), dict(reused_shots=2, rendered_shots=0))
            frames = subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v:0',
                '-show_entries', 'stream=nb_frames', '-of', 'csv=p=0', str(output)])
            self.assertEqual(int(frames), 15)
