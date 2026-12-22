import copy
import json
import tempfile
import unittest
from pathlib import Path

from playwright.sync_api import sync_playwright

from pipeline.plan import PlanError
from pipeline.runtime_assets import install_runtime
from pipeline.story_plan import story_to_html, validate_story
from test_story import SHORT, SHORT_PLAN
from pipeline.timeline import parse_json


def action_scene(actor, action):
    script = copy.deepcopy(SHORT)
    line = script['cues'][1]
    line.update(text='Now move.', words=[dict(text='Now', start_ms=700, end_ms=900),
                                        dict(text='move.', start_ms=1800, end_ms=2200)])
    if actor == 'potter':
        script['cues'][0]['text'] = 'AT THE WHEEL'
        line['text'] = 'Clay waits.'
        for word, label in zip(line['words'], ['Clay', 'waits.']):
            word['text'] = label
    timeline = parse_json(json.dumps(script))
    story = copy.deepcopy(SHORT_PLAN)
    story['cast'][0].update(id=actor, prop='none', build='adult')
    if actor == 'potter':
        story['look'] = 'storybook'
        story['locations'][0].update(kind='village', time='day')
        story['cast'][0].update(outfit='jade', garment='tunic', hair='bun')
    shot = story['shots'][0]
    shot['actors'][0].update(id=actor, x=.4)
    beat = dict(action=action, at='waits' if actor == 'potter' else 'move', actor=actor)
    if action != 'sit':
        beat['object_id'] = 'stone'
        obj = dict(id='stone', x=.52, size=.8, color='#786349',
                   outline='0,18 25,0 80,0 100,20 100,84 77,100 10,100 0,85', anchor='ground')
        if action == 'push':
            beat['to_x'] = .57
            obj.update(anchor='push', actor=actor)
            story['locations'][0]['slope'] = 'up_right'
        shot['objects'] = [obj]
    shot['beats'] = [beat]
    return story, timeline


class ActionTests(unittest.TestCase):
    def test_requires_matching_prop(self):
        story, timeline = action_scene('worker', 'push')
        story['shots'][0]['beats'][0]['object_id'] = 'missing'
        with self.assertRaisesRegex(PlanError, 'object_id'):
            validate_story(story, timeline)

    def test_word_contact_planted_feet_push_and_reuse(self):
        with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
            root = Path(tmp)
            install_runtime(root)
            browser = pw.chromium.launch()
            page = browser.new_page(viewport=dict(width=1080, height=1920))
            for actor, action in [('monk', 'sit'), ('sisyphus', 'push'), ('traveler', 'reach'), ('potter', 'sit')]:
                with self.subTest(actor=actor):
                    story, timeline = action_scene(actor, action)
                    plan = validate_story(story, timeline)
                    path = root / (actor + '.html')
                    path.write_text(story_to_html(plan, timeline.duration_ms))
                    page.goto(path.as_uri())
                    def sample(ms):
                        return page.evaluate("""async ([ms,timeline]) => {
                          await animation.renderAt(ms,timeline);
                          const el = name => document.querySelector('[data-joint='+name+']');
                          const num = (name,attr) => Number(el(name).getAttribute(attr));
                          const stone = document.querySelector('[data-object=stone]');
                          const hand = el('hand');
                          const pt = new DOMPoint(num('hand','cx'),num('hand','cy')).matrixTransform(hand.getScreenCTM());
                          const rect = stone?.getBoundingClientRect();
                          return {foot:[num('foot','cx'),num('foot','cy')], knee:num('thigh','x2'),
                            hip:num('thigh','y1'), hand:[pt.x,pt.y], edge:rect?.left, top:rect?.top};
                        }""", [ms, timeline.as_dict()])
                    start, midway, contact, after = [sample(t) for t in (1121, 1480, 1800, 2250)]
                    self.assertEqual(contact, sample(1800))
                    if action == 'sit':
                        for initial, final in zip(start['foot'], contact['foot']):
                            self.assertAlmostEqual(initial, final, delta=.2)
                        self.assertLess(start['knee'], midway['knee'])
                        self.assertLess(midway['knee'], contact['knee'])
                        self.assertGreater(contact['hip'], start['hip'])
                    else:
                        self.assertGreater(contact['hand'][0], start['hand'][0])
                        self.assertLess(abs(contact['hand'][0] - contact['edge']), 45)
                        self.assertTrue(0 < contact['edge'] < 1080 and 0 < contact['top'] < 1920)
                        if action == 'push':
                            self.assertGreater(after['edge'], contact['edge'])
                            self.assertLess(after['top'], contact['top'])
            browser.close()
