"""Bundled animation runtime (anime.js, Frame Studio runtime, caption overlay, fonts)."""
from __future__ import annotations

import base64
import re
import shutil
from functools import lru_cache
from pathlib import Path

RUNTIME_DIR = Path(__file__).resolve().parent / "runtime"
RUNTIME_FILES = (
    "anime.umd.min.js",
    "frame-runtime.js",
    "icons.js",
    "templates.js",
    "story.js",
    "frame-runtime.css",
    "captions.js",
    "captions.css",
    "fonts/inter-latin-wght-normal.woff2",
    "fonts/space-grotesk-latin-wght-normal.woff2",
    "fonts/fraunces-latin-full-normal.woff2",
)
RUNTIME_TAGS = (
    '<link rel="stylesheet" href="runtime/frame-runtime.css">\n'
    '<script src="runtime/anime.umd.min.js"></script>\n'
    '<script src="runtime/frame-runtime.js"></script>\n'
    '<script src="runtime/icons.js"></script>\n'
    '<script src="runtime/templates.js"></script>\n'
    '<script src="runtime/story.js"></script>'
)
_USES_RUNTIME = re.compile(r"\bFR\s*\.\s*(?:movie|fromPlan|story)\s*\(")
_HEAD = re.compile(r"<head\b[^>]*>", re.IGNORECASE)


def install_runtime(job_dir: Path) -> Path:
    """Copy the runtime into job_dir/runtime so animations load it without network access."""
    target = job_dir / "runtime"
    if target.is_symlink():
        raise OSError("Refusing to install the runtime through a symlink.")
    for name in RUNTIME_FILES:
        source, destination = RUNTIME_DIR / name, target / name
        if destination.is_file() and destination.stat().st_size == source.stat().st_size \
                and destination.stat().st_mtime >= source.stat().st_mtime:
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
    return target


def ensure_runtime_tags(html: str) -> str:
    """Add the runtime tags to HTML that calls FR.movie() but forgot to load it."""
    if not _USES_RUNTIME.search(html):
        return html
    if "runtime/frame-runtime.js" in html:
        missing = [name for name in ("icons.js", "templates.js", "story.js") if f"runtime/{name}" not in html]
        if not missing:
            return html
        # Older pages load only part of the runtime; add the rest right after the core.
        tags = "".join(f'\n<script src="runtime/{name}"></script>' for name in missing)
        return html.replace('<script src="runtime/frame-runtime.js"></script>',
                            '<script src="runtime/frame-runtime.js"></script>' + tags, 1)
    head = _HEAD.search(html)
    if head:
        return html[:head.end()] + "\n" + RUNTIME_TAGS + "\n" + html[head.end():]
    return RUNTIME_TAGS + "\n" + html


def apply_neon_style(html: str) -> str:
    """Embed the illustration helpers and palette in drafts, previews and exported HTML."""
    js = (RUNTIME_DIR / "neon.js").read_text(encoding="utf-8")
    css = (RUNTIME_DIR / "neon.css").read_text(encoding="utf-8")
    tags = f"<style>{css}</style><script>{js}</script>"
    head = _HEAD.search(html)
    if head:
        return html[:head.end()] + tags + html[head.end():]
    first_script = re.search(r"<script\b", html, re.IGNORECASE)
    index = first_script.start() if first_script else len(html)
    return html[:index] + tags + html[index:]


def api_reference() -> str:
    return (RUNTIME_DIR / "API.md").read_text(encoding="utf-8")


def _inline_fonts(css: str) -> str:
    def replace(match: re.Match) -> str:
        path = RUNTIME_DIR / match.group(1)
        data = base64.b64encode(path.read_bytes()).decode("ascii")
        return f'url("data:font/woff2;base64,{data}")'
    return re.sub(r'url\("(fonts/[a-z0-9.-]+\.woff2)"\)', replace, css)


@lru_cache(maxsize=1)
def preview_bundle() -> dict[str, str]:
    """Self-contained runtime for the sandboxed browser preview (fonts as data URIs)."""
    read = lambda name: (RUNTIME_DIR / name).read_text(encoding="utf-8")
    return {
        "runtime_css": _inline_fonts(read("frame-runtime.css")),
        "anime_js": read("anime.umd.min.js"),
        "runtime_js": read("frame-runtime.js"),
        "icons_js": read("icons.js"),
        "templates_js": read("templates.js"),
        "story_js": read("story.js"),
        "captions_css": _inline_fonts(read("captions.css")),
        "captions_js": read("captions.js"),
    }
