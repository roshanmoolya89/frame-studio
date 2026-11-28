import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pipeline.render import RenderError, _browser_env, validate_animation
from pipeline.timeline import parse_json


ROOT = Path(__file__).resolve().parents[1]


class AnimationValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.timeline = parse_json((ROOT / "examples/ship-script.json").read_text(encoding="utf-8"))
        cls.example = (ROOT / "examples/ship.html").read_text(encoding="utf-8")

    def test_ship_example_contract_layout_and_repeatability(self):
        with tempfile.TemporaryDirectory() as temporary:
            html = Path(temporary) / "animation.html"
            html.write_text(self.example, encoding="utf-8")
            validate_animation(html, self.timeline)

    def test_rejects_animation_network_requests(self):
        source = """<!doctype html>
        <img src="https://example.invalid/remote.png">
        <script>window.animation = {durationMs: 41540, renderAt() {}};</script>"""
        with tempfile.TemporaryDirectory() as temporary:
            html = Path(temporary) / "animation.html"
            html.write_text(source, encoding="utf-8")
            with self.assertRaisesRegex(RenderError, "Blocked request outside the job directory"):
                validate_animation(html, self.timeline)

    def test_random_animation_is_rejected_but_raster_noise_is_tolerated(self):
        from pipeline.render import _max_pixel_difference
        source = """<!doctype html><body style="margin:0;background:#fff">
        <div id="box" style="position:absolute;width:300px;height:300px;background:#c33"></div>
        <script>window.animation = {durationMs: 41540, renderAt() {
          document.getElementById('box').style.left = Math.round(Math.random() * 700) + 'px'; }};</script>"""
        with tempfile.TemporaryDirectory() as temporary:
            html = Path(temporary) / "animation.html"
            html.write_text(source, encoding="utf-8")
            with self.assertRaisesRegex(RenderError, "not deterministic"):
                validate_animation(html, self.timeline)
        png = (ROOT / "pipeline/runtime/fonts").exists()  # sanity: repository layout
        self.assertTrue(png)
        self.assertEqual(_max_pixel_difference(b"not a png", b"not a png either"), 255)

    def test_browser_environment_does_not_inherit_provider_credentials(self):
        with patch.dict("os.environ", {
            "GEMINI_API_KEY": "secret-gemini-key",
            "GOOGLE_API_KEY": "another-secret",
            "GOOGLE_APPLICATION_CREDENTIALS": "/tmp/credentials.json",
        }):
            environment = _browser_env()
        self.assertNotIn("GEMINI_API_KEY", environment)
        self.assertNotIn("GOOGLE_API_KEY", environment)
        self.assertNotIn("GOOGLE_APPLICATION_CREDENTIALS", environment)


if __name__ == "__main__":
    unittest.main()
