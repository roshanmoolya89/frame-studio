import base64
import json
import unittest

from pipeline.generate import _PLAN_SCHEMA
from pipeline.plan import validate_plan
from pipeline.review import keyframe_times, review_plan
from tests.test_plan import A, TIMELINE


class VisionReviewTests(unittest.TestCase):
    def test_applies_valid_fixes_and_rejects_invalid_ones(self):
        plan = validate_plan(A, TIMELINE)
        seen = {}

        def ask(parts, schema):
            seen["parts"], seen["schema"] = parts, schema
            return json.dumps({"fixes": [
                {"scene": 2, "problem": "Sparse frame", "revised": {
                    "cue": "ignored", "template": "list", "placement": "below",
                    "data": {"items": [{"label": "Rot", "icon": "droplet"}, {"label": "Swap", "icon": "hammer"}]}}},
                {"scene": 3, "problem": "Wrong chart", "revised": {
                    "template": "bars", "placement": "right", "data": {"items": []}}},
            ]})

        revised, report = review_plan(plan, TIMELINE, TIMELINE.duration_ms, "sections", ask,
                                      _PLAN_SCHEMA["properties"]["scenes"]["items"])
        image = seen["parts"][1]
        self.assertEqual(image["type"], "image")
        self.assertEqual(base64.b64decode(image["data"])[:2], b"\xff\xd8")  # JPEG contact sheet
        self.assertIn("6 frames", seen["parts"][0]["text"])
        self.assertEqual(revised["scenes"][1]["template"], "list")
        self.assertEqual(revised["scenes"][1]["cue"], "title_2")  # cue can't be changed by the review
        self.assertEqual(revised["scenes"][2]["template"], "stat")  # invalid fix rejected
        self.assertEqual([item["scene"] for item in report["applied"]], [2])
        self.assertEqual([item["scene"] for item in report["rejected"]], [3])

    def test_keyframes_fall_late_in_each_section(self):
        times = keyframe_times(TIMELINE)
        self.assertEqual(len(times), 6)
        self.assertTrue(all(0 < t < TIMELINE.duration_ms for t in times))
        self.assertEqual(times, sorted(times))


if __name__ == "__main__":
    unittest.main()
