from __future__ import annotations

import base64
import math
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import unquote, urlparse

from .runtime_assets import install_runtime
from .timeline import Timeline


class RenderError(RuntimeError):
    pass


def _browser_env() -> dict[str, str]:
    secret_names = {
        "GEMINI_API_KEY",
        "GOOGLE_API_KEY",
        "GOOGLE_APPLICATION_CREDENTIALS",
    }
    return {name: value for name, value in os.environ.items() if name not in secret_names}


def _playwright():
    try:
        from playwright.sync_api import Error as PlaywrightError
        from playwright.sync_api import sync_playwright
    except ImportError as error:
        raise RenderError(
            "Browser rendering needs Playwright. Install requirements.txt, then run "
            "'python -m playwright install chromium'."
        ) from error
    return sync_playwright, PlaywrightError


_BASE_CSS = """
html, body { width: %dpx !important; height: %dpx !important; margin: 0 !important; overflow: hidden !important; }
*, *::before, *::after { animation: none !important; transition: none !important; caret-color: transparent !important; }
"""
_RENDER_FRAME = """async ({timeMs, timeline}) => {
    await window.animation.renderAt(timeMs, timeline);
    window.FrameCaptions.render(timeMs, timeline);
}"""


def _prepare_overlay(page, job_root: Path, timeline: Timeline) -> None:
    """Add the shared caption overlay (same files the browser preview uses)."""
    runtime = job_root / "runtime"
    page.add_style_tag(content=_BASE_CSS % (timeline.width, timeline.height))
    page.add_style_tag(url=(runtime / "captions.css").as_uri())
    page.add_script_tag(url=(runtime / "captions.js").as_uri())
    page.evaluate("async () => await window.FrameCaptions.ready()")


# Chrome can rasterise the same frame a few levels apart (antialiasing, cached blurs).
# Real non-determinism (randomness, clocks) moves things and differs far more.
RASTER_TOLERANCE = 6


def _max_pixel_difference(first: bytes, second: bytes) -> int:
    """Largest per-pixel difference (0-255) between two PNG screenshots."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return 255
    with tempfile.TemporaryDirectory() as temporary:
        a, b = Path(temporary) / "a.png", Path(temporary) / "b.png"
        a.write_bytes(first)
        b.write_bytes(second)
        result = subprocess.run(
            [ffmpeg, "-hide_banner", "-i", str(a), "-i", str(b), "-filter_complex",
             "[0]format=gbrp[x];[1]format=gbrp[y];[x][y]blend=all_mode=difference,"
             "extractplanes=g+b+r[g][bb][r];[g][bb]blend=all_mode=lighten[gb];[gb][r]blend=all_mode=lighten,"
             "signalstats,metadata=print:key=lavfi.signalstats.YMAX",
             "-f", "null", "-"], capture_output=True, text=True, timeout=60)
    values = [int(line.rsplit("=", 1)[1]) for line in result.stderr.splitlines() if "signalstats.YMAX=" in line]
    return max(values) if values else 255


def _frame_capture(page):
    """Lossless viewport PNG via Chrome's fast encoder (~2.4x faster than page.screenshot)."""
    try:
        session = page.context.new_cdp_session(page)
        params = {"format": "png", "optimizeForSpeed": True}
        base64.b64decode(session.send("Page.captureScreenshot", params)["data"])
    except Exception:
        return lambda: page.screenshot(type="png")
    return lambda: base64.b64decode(session.send("Page.captureScreenshot", params)["data"])


def validate_animation(html_path: Path, timeline: Timeline) -> None:
    sync_playwright, _ = _playwright()
    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(headless=True, env=_browser_env())
        except Exception as error:
            raise RenderError(f"Unable to launch Chromium: {error}") from error
        context = browser.new_context(
            viewport={"width": timeline.width, "height": timeline.height},
            device_scale_factor=1,
            service_workers="block",
        )
        errors: list[str] = []
        job_root = html_path.parent.resolve()

        def guard_request(route):
            url = urlparse(route.request.url)
            if url.scheme in ("data", "blob"):
                route.continue_()
                return
            if url.scheme == "file":
                requested = Path(unquote(url.path)).resolve()
                if requested == job_root or job_root in requested.parents:
                    route.continue_()
                    return
            errors.append(f"Blocked request outside the job directory: {route.request.url}")
            route.abort()

        context.route("**/*", guard_request)
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(f"Browser exception: {error}"))
        page.on("console", lambda message: errors.append(f"Console error: {message.text}")
                if message.type == "error" else None)
        try:
            install_runtime(job_root)
            page.goto(html_path.as_uri(), wait_until="load", timeout=30_000)
            page.evaluate("() => document.fonts.ready")
            contract = page.evaluate("""() => ({
                exists: !!window.animation,
                durationMs: window.animation && window.animation.durationMs,
                renderAt: typeof (window.animation && window.animation.renderAt)
            })""")
            if not contract["exists"] or contract["renderAt"] != "function":
                raise RenderError("HTML must define window.animation with a renderAt(timeMs, timeline) function.")
            if contract["durationMs"] != timeline.duration_ms:
                raise RenderError(
                    f"Animation duration {contract['durationMs']} ms does not match "
                    f"manifest duration {timeline.duration_ms} ms."
                )
            _prepare_overlay(page, job_root, timeline)
            layout_errors = []
            for cue in timeline.cues:
                metrics = page.evaluate(
                    "({track, text}) => window.FrameCaptions.measure(track, text)",
                    {"track": cue.track, "text": cue.text},
                )
                if metrics["lines"] > 2 or metrics["height"] > metrics["box"]:
                    layout_errors.append(
                        f"Cue {cue.id} exceeds the {cue.track} text safe area: "
                        f"{metrics['lines']} lines, {metrics['height']} px in a {metrics['box']} px band."
                    )
            if layout_errors:
                raise RenderError(" ".join(layout_errors))
            checkpoints = {0, max(0, timeline.duration_ms - 1)}
            checkpoints.update(cue.start_ms for cue in timeline.cues)
            for time_ms in sorted(checkpoints):
                args = {"timeMs": time_ms, "timeline": timeline.as_dict()}
                page.evaluate(_RENDER_FRAME, args)
                first = page.screenshot(type="png")
                page.evaluate(_RENDER_FRAME, args)
                second = page.screenshot(type="png")
                if first != second and _max_pixel_difference(first, second) > RASTER_TOLERANCE:
                    raise RenderError(f"Animation is not deterministic at {time_ms} ms.")
            if errors:
                raise RenderError("HTML validation failed: " + "; ".join(errors[:8]))
        except Exception as error:
            if isinstance(error, RenderError):
                raise
            raise RenderError(f"HTML validation failed: {error}") from error
        finally:
            browser.close()


def motion_blur_samples() -> int:
    """Sub-frames blended per output frame (MOTION_BLUR_SAMPLES, 1-4; 1 = off)."""
    try:
        return min(4, max(1, int(os.environ.get("MOTION_BLUR_SAMPLES", "1"))))
    except ValueError:
        return 1


def render_video(html_path: Path, timeline: Timeline, manifest: dict, silent_video: Path,
                 progress=None, *, frames=None) -> list:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RenderError("FFmpeg is required to render the video.")
    sync_playwright, _ = _playwright()
    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(headless=True, env=_browser_env())
        except Exception as error:
            raise RenderError(f"Unable to launch Chromium: {error}") from error
        context = browser.new_context(
            viewport={"width": timeline.width, "height": timeline.height},
            device_scale_factor=1,
            service_workers="block",
        )
        errors: list[str] = []
        job_root = html_path.parent.resolve()

        def guard_request(route):
            url = urlparse(route.request.url)
            if url.scheme in ("data", "blob"):
                route.continue_()
                return
            if url.scheme == "file":
                requested = Path(unquote(url.path)).resolve()
                if requested == job_root or job_root in requested.parents:
                    route.continue_()
                    return
            errors.append(f"Blocked request outside the job directory: {route.request.url}")
            route.abort()

        context.route("**/*", guard_request)
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(f"Browser exception: {error}"))
        page.on("console", lambda message: errors.append(f"Console error: {message.text}")
                if message.type == "error" else None)
        process = None
        stderr = None
        try:
            install_runtime(job_root)
            page.goto(html_path.as_uri(), wait_until="load", timeout=30_000)
            page.evaluate("() => document.fonts.ready")
            contract = page.evaluate("""() => ({
                durationMs: window.animation && window.animation.durationMs,
                renderAt: typeof (window.animation && window.animation.renderAt)
            })""")
            if contract["renderAt"] != "function" or contract["durationMs"] != timeline.duration_ms:
                raise RenderError("Animation contract or duration changed after validation.")
            _prepare_overlay(page, job_root, timeline)
            capture = _frame_capture(page)
            silent_video.parent.mkdir(parents=True, exist_ok=True)
            stderr = tempfile.TemporaryFile()
            samples = motion_blur_samples()
            blend = ([] if samples == 1 else
                     ["-vf", f"tmix=frames={samples},select='eq(mod(n\\,{samples})\\,{samples - 1})',"
                             f"setpts=N/({timeline.fps}*TB)", "-r", str(timeline.fps)])
            total_frames = math.ceil(timeline.duration_ms * timeline.fps / 1000)
            if frames is None:
                frames = range(total_frames)
            process = subprocess.Popen(
                [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-f", "image2pipe",
                 "-vcodec", "png", "-framerate", str(timeline.fps * samples), "-i", "pipe:0",
                 *blend,
                 "-frames:v", str(len(frames)),
                 "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                 "-pix_fmt", "yuv420p", "-fs", "1073741824",
                 "-movflags", "+faststart", str(silent_video)],
                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=stderr,
            )
            canonical = timeline.as_dict()
            frame_ms = 1000 / timeline.fps
            for frame in frames:
                for sample in range(samples):
                    # Sub-frames span a 180-degree shutter centred on the frame time.
                    offset = (sample / samples - (samples - 1) / (2 * samples)) * 0.5 if samples > 1 else 0
                    time_ms = max(0.0, min(timeline.duration_ms, (frame + offset) * frame_ms))
                    page.evaluate(_RENDER_FRAME, {"timeMs": time_ms, "timeline": canonical})
                    process.stdin.write(capture())
                if progress:
                    progress(frame + 1, total_frames)
            process.stdin.close()
            return_code = process.wait(timeout=1800)
            if return_code:
                stderr.seek(0)
                raise RenderError("FFmpeg video encoding failed: " + stderr.read().decode(errors="replace")[-2000:])
            if errors:
                raise RenderError("Animation failed during rendering: " + "; ".join(errors[:8]))
            events = page.evaluate(
                "() => (window.animation.soundEvents ? window.animation.soundEvents() : [])")
            return events if isinstance(events, list) else []
        except Exception as error:
            if process and process.poll() is None:
                process.kill()
                process.wait()
            silent_video.unlink(missing_ok=True)
            if isinstance(error, RenderError):
                raise
            raise RenderError(f"Frame rendering failed: {error}") from error
        finally:
            if process and process.stdin and not process.stdin.closed:
                try:
                    process.stdin.close()
                except BrokenPipeError:
                    pass
            if stderr:
                stderr.close()
            browser.close()


def capture_frames(html_path: Path, timeline: Timeline, times_ms: list[float]) -> list[bytes]:
    """Render selected frames (with captions) as PNG bytes, e.g. keyframes for visual review."""
    sync_playwright, _ = _playwright()
    job_root = html_path.parent.resolve()
    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(headless=True, env=_browser_env())
        except Exception as error:
            raise RenderError(f"Unable to launch Chromium: {error}") from error
        try:
            context = browser.new_context(viewport={"width": timeline.width, "height": timeline.height},
                                          device_scale_factor=1, service_workers="block")
            errors: list[str] = []

            def guard_request(route):
                url = urlparse(route.request.url)
                if url.scheme in ("data", "blob"):
                    return route.continue_()
                if url.scheme == "file":
                    requested = Path(unquote(url.path)).resolve()
                    if requested == job_root or job_root in requested.parents:
                        return route.continue_()
                errors.append(f"Blocked request outside the job directory: {route.request.url}")
                route.abort()

            context.route("**/*", guard_request)
            page = context.new_page()
            page.on("pageerror", lambda error: errors.append(f"Browser exception: {error}"))
            install_runtime(job_root)
            page.goto(html_path.as_uri(), wait_until="load", timeout=30_000)
            _prepare_overlay(page, job_root, timeline)
            canonical = timeline.as_dict()
            frames = []
            for time_ms in times_ms:
                page.evaluate(_RENDER_FRAME, {"timeMs": time_ms, "timeline": canonical})
                frames.append(page.screenshot(type="png"))
            if errors:
                raise RenderError("Keyframe rendering failed: " + "; ".join(errors[:5]))
            return frames
        except RenderError:
            raise
        except Exception as error:
            raise RenderError(f"Keyframe rendering failed: {error}") from error
        finally:
            browser.close()
