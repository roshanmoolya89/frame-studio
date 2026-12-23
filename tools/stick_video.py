"""Make a narrated stick figure video (1920x1080) or cartoon (1080x1920) on this machine. The default voice makes no AI calls.

    python tools/stick_video.py preview DIR   # record the free macOS voice, check staging, write keyframe sheets
    python tools/stick_video.py render DIR    # export the MP4

Add --engine gemini to either command for the natural voice. It sends the narration to Google with the key in .env
and is PAID: one reading and one word-timing request per new script or voice. Unchanged scripts reuse the recording.

DIR holds script.json (title, music, voice, rate, and sections with an id and spoken lines) and views.js,
which draws the views with the kit in pipeline/runtime/stick.js. Line ids are <section>_<number>.
Add --vertical for a 1080x1920 version for Shorts and Reels. It reuses the same recording and needs views-tall.js,
which reframes each view (see pipeline/runtime/stick_tall.js).
A cartoon folder also has "places" in script.json, and places/<id>.jpg for each. Its views use pipeline/runtime/cartoon.js, it is
always vertical, and "pauses" in script.json adds silent seconds after a line. See examples/icarus-cartoon.

    python tools/stick_video.py paint DIR     # PAID: paint each missing place with GEMINI_IMAGE_MODEL, one image request each

The direction rules are the shared ones printed by `python tools/claude_video.py rules`.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline import cartoon  # noqa: E402
from pipeline.narration import create_narration, insert_pauses  # noqa: E402
from pipeline.render import capture_frames, render_video, validate_animation  # noqa: E402
from pipeline.service import _verify_output  # noqa: E402
from pipeline.sound import mix_soundtrack  # noqa: E402
from pipeline.stick import (  # noqa: E402
    ENDING_MS, MAX_READING_MS, check_lines, draft_timeline, inspect, page, staging_problems, transcript, vertical, vertical_captions)
from pipeline.timeline import WIDE, Cue, Timeline, parse_json  # noqa: E402
from pipeline.tts import assemble_audio, available_voices, synthesize  # noqa: E402
from tools.claude_video import load_env  # noqa: E402

LINE_GAP_MS, SECTION_GAP_MS, OPENING_MS = 260, 650, 350
WORKERS = 5


def gemini_timeline(script: dict, folder: Path, voice: str) -> tuple[Timeline, Path, dict]:
    """Record the whole script as one Gemini reading (paid once per script and voice) and time its words."""
    requests: dict = {}
    timeline = create_narration(draft_timeline(script), voice, folder, source=transcript(script), metrics=requests,
                                limit_ms=MAX_READING_MS, tail_ms=ENDING_MS)
    return insert_pauses(timeline, folder / "narration.wav", script.get("pauses", {})), folder / "narration.wav", requests


def build_timeline(script: dict, cache: Path) -> tuple[Timeline, dict[str, Path]]:
    """Record each line and lay the lines end to end, so the pictures follow the real voice."""
    cues, audio, cursor = [], {}, OPENING_MS
    for number, section in enumerate(script["sections"]):
        cursor += SECTION_GAP_MS - LINE_GAP_MS if number else 0
        for index, spoken in enumerate(section["lines"], start=1):
            cue = Cue(f"{section['id']}_{index}", "bottom", 0, 1, spoken)
            audio[cue.id], length = synthesize(cue, script.get("voice", "Samantha"), script.get("rate", 175), cache, "say")
            cues.append({"id": cue.id, "track": "bottom", "start_ms": cursor, "end_ms": cursor + length, "text": spoken})
            cursor += length + LINE_GAP_MS + round(1000 * script.get("pauses", {}).get(cue.id, 0))
    video = {"duration_ms": cursor - LINE_GAP_MS + ENDING_MS, "width": WIDE[0], "height": WIDE[1], "fps": 30}
    return parse_json(json.dumps({"schema_version": 1, "video": video, "cues": cues}), WIDE), audio


def _sheet(html: str, timeline: Timeline, times: list[int], destination: str) -> str:
    tall = timeline.height > timeline.width
    size, columns = ("324:576", 6) if tall else ("640:360", 3)
    with tempfile.TemporaryDirectory() as temporary:
        work = Path(temporary)
        (work / "animation.html").write_text(html, encoding="utf-8")
        for index, frame in enumerate(capture_frames(work / "animation.html", timeline, times)):
            (work / f"k{index:03d}.png").write_bytes(frame)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(work / "k%03d.png"), "-vf",
                        f"scale={size},tile={columns}x{-(-len(times) // columns)}:padding=8:margin=8:color=0x808080", "-frames:v", "1",
                        "-q:v", "3", destination], check=True, timeout=120)
    return destination


def _validate(html: str, timeline: Timeline) -> None:
    with tempfile.TemporaryDirectory() as temporary:
        path = Path(temporary) / "animation.html"
        path.write_text(html, encoding="utf-8")
        validate_animation(path, timeline)


def _part(html: str, timeline: Timeline, folder: str, index: int, start: int, stop: int) -> tuple[str, list]:
    work = Path(folder) / str(index)
    work.mkdir()
    (work / "animation.html").write_text(html, encoding="utf-8")
    events = render_video(work / "animation.html", timeline, {}, work / "part.mp4", frames=range(start, stop))
    return str(work / "part.mp4"), events


def preview(html: str, timeline: Timeline, views: list[dict], folder: Path) -> list[str]:
    """One row per view: early, middle and late. Five views per sheet, or six when vertical."""
    count = 6 if timeline.height > timeline.width else 5
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("sheet-*.jpg"):
        old.unlink()
    rows = [[round(v["start"] + (v["end"] - v["start"]) * p) for p in (.12, .55, .95)] for v in views]
    with ProcessPoolExecutor(WORKERS, mp_context=get_context("spawn")) as pool:
        checked = pool.submit(_validate, html, timeline)
        sheets = [pool.submit(_sheet, html, timeline, sum(rows[i:i + count], []), str(folder / f"sheet-{i // count + 1:02d}.jpg"))
                  for i in range(0, len(rows), count)]
        checked.result()
        return [sheet.result() for sheet in sheets]


def render(html: str, timeline: Timeline, audio: dict[str, Path] | Path, output: Path,
           spoken: Timeline | None = None) -> dict:
    """spoken is the timeline the lines were recorded for, when the captions are split differently."""
    frames = -(-timeline.duration_ms * timeline.fps // 1000)
    edges = [frames * i // WORKERS for i in range(WORKERS + 1)]
    with tempfile.TemporaryDirectory() as temporary:
        work = Path(temporary)
        with ProcessPoolExecutor(WORKERS, mp_context=get_context("spawn")) as pool:
            parts = list(pool.map(_part, *zip(*[(html, timeline, temporary, i, a, b) for i, (a, b) in enumerate(zip(edges, edges[1:]))])))
        (work / "parts.txt").write_text("".join(f"file '{path}'\n" for path, _ in parts))
        voice = audio
        if isinstance(audio, dict):
            voice = work / "voice.wav"
            assemble_audio((spoken or timeline).cues, audio, timeline.duration_ms, voice)
        sound = mix_soundtrack(voice, timeline.duration_ms, work / "sound.wav", parts[0][1])
        draft = work / "video.mp4"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(work / "parts.txt"), "-i", str(work / "sound.wav"),
                        "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                        "-t", f"{timeline.duration_ms / 1000:.3f}", "-movflags", "+faststart", str(draft)], check=True, timeout=600)
        _verify_output(draft, timeline, "ffprobe")
        output.parent.mkdir(parents=True, exist_ok=True)
        partial = output.with_suffix(".partial.mp4")
        partial.write_bytes(draft.read_bytes())
        os.replace(partial, output)
    return sound


def cartoon_places(script: dict, folder: Path, paint: bool = False) -> dict[str, bytes]:
    """The folder's paintings. paint makes the missing ones, which is paid."""
    files = {place["id"]: folder / "places" / f"{place['id']}.jpg" for place in script["places"]}
    missing = [place for place in script["places"] if not files[place["id"]].is_file()]
    if missing and not paint:
        raise ValueError(f"No painting for {', '.join(place['id'] for place in missing)}. Add places/<id>.jpg, or run the paid paint command.")
    if missing:
        load_env(ROOT / ".env")
        key = os.environ.get("GEMINI_API_KEY", "").strip()
        if not key:
            raise ValueError("Painting needs GEMINI_API_KEY in .env.")
        painted = cartoon.paint_places(missing, script.get("visual_direction", ""), key, ROOT / "outputs/.place-cache")
        (folder / "places").mkdir(exist_ok=True)
        for name, picture in painted.items():
            files[name].write_bytes(picture)
    return {name: path.read_bytes() for name, path in files.items()}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("preview", "render", "paint"))
    parser.add_argument("folder", type=Path)
    parser.add_argument("--engine", choices=("say", "gemini"), default="say",
                        help="say is the free macOS voice; gemini is paid and uses your API key")
    parser.add_argument("--voice", default="", help="Gemini voice (default Kore); the macOS voice is set in script.json")
    parser.add_argument("--vertical", action="store_true", help="1080x1920 for Shorts and Reels, using views-tall.js")
    parser.add_argument("--outputs", type=Path, default=ROOT / "outputs")
    args = parser.parse_args(argv)
    script = json.loads((args.folder / "script.json").read_text(encoding="utf-8"))
    painted = "places" in script
    if args.command == "paint":
        if not painted:
            raise ValueError("Only a cartoon has places to paint; add them to script.json.")
        print(*cartoon_places(script, args.folder, paint=True), sep="\n")
        return 0
    places = cartoon_places(script, args.folder) if painted else {}
    views_js = (args.folder / "views.js").read_text(encoding="utf-8")
    name = re.sub(r"[^a-z0-9-]+", "-", args.folder.resolve().name.lower())
    check_lines(script)
    if args.engine == "gemini":
        load_env(ROOT / ".env")
        if not os.environ.get("GEMINI_API_KEY", "").strip():
            raise ValueError("The Gemini voice needs GEMINI_API_KEY in .env.")
        voice = args.voice or "Kore"
        if voice not in available_voices("gemini"):
            raise ValueError(f"Choose a Gemini voice from: {', '.join(available_voices('gemini'))}.")
        name += "-gemini"
        timeline, audio, requests = gemini_timeline(script, args.outputs / "narration" / name, voice)
        print(f"paid requests: {sum(requests.values())}")
        unsure = [cue.id for cue in timeline.cues if cue.phrase_only]
        if unsure:
            print("estimated word timing: " + ", ".join(unsure))
    else:
        timeline, audio = build_timeline(script, args.outputs / ".tts-cache")
    captions, tall_js = timeline, ""
    if painted:
        timeline, captions = vertical(timeline), cartoon.captions(timeline)
    elif args.vertical:
        name += "-vertical"
        tall_js = (args.folder / "views-tall.js").read_text(encoding="utf-8")
        timeline, captions = vertical(timeline), vertical_captions(timeline)
    html = cartoon.page(script, views_js, timeline, places) if painted else page(script, views_js, timeline, tall_js)
    views = inspect(html)
    print(f"duration: {timeline.duration_ms / 1000:.1f} s, {len(views)} views")
    for problem in staging_problems(views):
        print(f"staging: {problem}")
    if args.command == "preview":
        print(*preview(html, captions, views, args.outputs / "previews" / name), sep="\n")
        return 0
    output = args.outputs / f"{name}.mp4"
    print(render(html, captions, audio, output, timeline))
    print("chapters:")
    for section in script["sections"]:
        start = next(cue.start_ms for cue in timeline.cues if cue.id == f"{section['id']}_1") // 1000
        start = 0 if section is script["sections"][0] else start
        print(f"  {start // 60}:{start % 60:02d} {section['heading']}")
    print(f"video: {output}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, RuntimeError) as error:
        raise SystemExit(f"error: {error}")
