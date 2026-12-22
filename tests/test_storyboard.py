from contextlib import ExitStack
import base64
import json
import tempfile
import threading
import unittest
import wave
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from playwright.sync_api import sync_playwright

import app
from pipeline.jobs import JobStore


class StoryboardPlaybackTests(unittest.TestCase):
    def test_sisyphus_stills_seek_contact_and_loop_on_saved_audio(self):
        image = (Path(__file__).parent / 'fixtures/sisyphus-poses.jpg').read_bytes()
        sheet = 'data:image/jpeg;base64,' + base64.b64encode(image).decode()
        boundaries = [dict(cue='opening', start=0, end=1000), dict(cue='push', start=1000, end=4000)]
        painted = dict(shots=boundaries, artwork=[sheet, sheet], duration=4000)
        cues = [dict(id=s['cue'], track='top', start_ms=s['start'], end_ms=s['end'],
                     text=s['cue'].title()) for s in boundaries]
        cues.append(dict(id='line', track='bottom', start_ms=1000, end_ms=3900,
                         text='Push the boulder.', words=[dict(text='boulder', start_ms=2500, end_ms=3100)]))
        timeline = dict(schema_version=1, video=dict(width=1080, height=1920, duration_ms=4000, fps=30),
                        cues=cues)
        with ExitStack() as stack:
            tmp = stack.enter_context(tempfile.TemporaryDirectory())
            playwright = stack.enter_context(sync_playwright())
            root = Path(tmp)
            store = JobStore(root / 'jobs.db')
            job = store.enqueue('generate', {}, title='Sisyphus')
            result = dict(html='\nconst plan = ' + json.dumps(painted) + ';', script=json.dumps(timeline),
                          generation=dict(scene_plan=dict(style='painting', shots=boundaries)))
            store.finish(job['id'], 'complete', result)
            directory = root / job['id']
            directory.mkdir()
            with wave.open(str(directory / 'narration.wav'), 'wb') as wav:
                wav.setparams((1, 2, 8000, 0, 'NONE', ''))
                wav.writeframes(bytes(4 * 8000 * 2))
            stack.enter_context(patch.object(app, 'JOBS', store))
            stack.enter_context(patch.object(app, 'PIPELINE_JOBS', root))
            server = stack.enter_context(ThreadingHTTPServer(('127.0.0.1', 0), app.Handler))
            threading.Thread(target=server.serve_forever, daemon=True).start()
            stack.callback(server.shutdown)
            browser = playwright.chromium.launch()
            page = browser.new_page()
            requests = []
            page.on('request', lambda r: requests.append((r.method, r.url)))
            base = f'http://127.0.0.1:{server.server_port}'
            page.goto(base + '/videos/' + job['id'])
            page.wait_for_function('voice.readyState >= 2')
            self.assertTrue(page.locator('#voice').evaluate('v => v.paused'))
            page.locator('.shot').last.click()
            page.wait_for_function('''voice.currentTime === 1 && document.querySelector("#motion-frame")
                .getContext("2d").getImageData(154,322,1,1).data[3] === 255''')
            # Sample the preview at coordinates in the 144 x 256 source poses.
            # The 288 x 512 canvas scales both axes by two.
            def pixel(x, y):
                return page.locator('#motion-frame').evaluate(
                    '(c,p) => Array.from(c.getContext("2d").getImageData(p[0]*2,p[1]*2,1,1).data).slice(0,3)',
                    [x, y])

            def color_at(x, y, rgb):
                self.assertLess(max(abs(a-b) for a, b in zip(pixel(x, y), rgb)), 18)

            rock, hand, slope = (69, 70, 88), (102, 73, 54), (121, 86, 60)
            color_at(77, 161, rock)
            color_at(54, 161, (172, 151, 120))
            page.locator('#voice').evaluate('v => v.currentTime = 2.5')
            page.wait_for_selector('#spoken mark:text-is("boulder")')
            color_at(54, 161, hand)
            color_at(77, 161, rock)
            page.locator('#voice').evaluate('v => v.currentTime = 3.99')
            page.wait_for_function('!voice.seeking && !document.querySelector("#spoken mark")')
            color_at(78, 153, hand)
            color_at(101, 153, rock)
            color_at(125, 188, slope)
            page.locator('#motion-loop').click()
            page.wait_for_function('!voice.paused && voice.currentTime > 3')
            page.wait_for_function('!voice.paused && voice.currentTime < 2')
            page.locator('#motion-loop').click()
            self.assertTrue(page.locator('#voice').evaluate('v => v.paused'))
            for method, url in requests:
                self.assertEqual(method, 'GET')
                self.assertTrue(url.startswith((base + '/', 'data:', 'blob:')))

            # Edits use the same origin as the test server, on its ephemeral port.
            stack.enter_context(patch.object(app.Handler, 'same_origin', return_value=True))
            page.locator('.shot').last.click()
            page.locator('#motion-start').fill('1600')
            page.locator('#try-timing').click()
            page.wait_for_selector('#comparison')
            page.locator('#voice').evaluate('v => v.currentTime = 2.5')
            # The candidate is still on the approach while the original hand touches the boulder.
            page.wait_for_function("""() => {
              const pixel = id => document.getElementById(id).getContext('2d').getImageData(54,161,1,1).data;
              return pixel('approved-frame')[0] < 120 && pixel('candidate-frame')[0] > 150;
            }""")
            page.locator('#accept-shot').click()
            page.wait_for_selector('#comparison', state='hidden')
            page.reload()
            page.wait_for_function('voice.readyState >= 2')
            page.locator('.shot').last.click()
            self.assertEqual(page.locator('#motion-start').input_value(), '1600')
            page.locator('#shot-editor summary').click()
            page.locator('#light-cue').select_option(label='boulder')
            page.locator('#try-layers').click()
            page.wait_for_selector('#comparison')
            page.locator('#accept-shot').click()
            page.wait_for_selector('#comparison', state='hidden')
            page.reload()
            page.wait_for_function('voice.readyState >= 2')
            page.locator('.shot').last.click()
            self.assertEqual(page.locator('#light-cue').input_value(), '1500')
            shot = json.loads((directory / 'storyboard.json').read_text())['shots'][-1]
            self.assertEqual(shot['revisions'][shot['active_revision']]['layers'],
                             dict(x=.5, y=.5, light_ms=1500))
            self.assertEqual(len(store.list()), 1)

    def test_layers_preserve_plate_and_light_starts_on_cue(self):
        sheet = (Path(__file__).parent / 'fixtures/sisyphus-poses.jpg').read_bytes()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page()
            page.add_script_tag(path=Path(__file__).parents[1] / 'pipeline/runtime/paint-frame.js')
            result = page.evaluate("""async uri => {
              const image = new Image();
              image.src = uri;
              await image.decode();
              const c = document.createElement('canvas');
              c.width = 270; c.height = 480;
              const ctx = c.getContext('2d');
              function frame(ms) {
                drawPaintFrame(c, image, ms/1000, {x:.5, y:.5, light_ms:300}, ms);
                return ctx.getImageData(0,0,c.width,c.height).data;
              }
              const a = frame(80), b = frame(300), lit = frame(900), seek = frame(300);
              let sand = 0, outside = 0, light = 0, replay = 0;
              for (let y=0; y<c.height; y++) for (let x=0; x<c.width; x++) {
                const i = 4*(y*c.width+x);
                if (a[i] !== b[i]) {
                  if (x>=125 && x<=145 && y>=240 && y<=321) sand++;
                  else outside++;
                }
                if (lit[i] > b[i] && y<240) light++;
                if (seek[i] !== b[i]) replay++;
              }
              return {sand,outside,light,replay};
            }""", 'data:image/jpeg;base64,' + base64.b64encode(sheet).decode())
            self.assertGreater(result['sand'], 0)
            self.assertEqual(result['outside'], 0)
            self.assertGreater(result['light'], 0)
            self.assertEqual(result['replay'], 0)
            browser.close()
