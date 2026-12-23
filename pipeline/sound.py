"""Sound design: a generated music bed that follows the scenes, transition whooshes,
reveal pops, ducking under the narration, and loudness normalization.

Everything is synthesized deterministically with FFmpeg filters, so there are no
audio assets to license. Events come from the animation runtime
(window.animation.soundEvents()), so sound lands on the same frames as the visuals.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

SAMPLE_RATE = 48_000
MOODS: dict[str, dict] = {
    # MIDI chords (cycled at scene changes), tempo, filter brightness, layers.
    "calm": {"chords": [[57, 60, 64, 67], [53, 57, 60, 64], [48, 55, 60, 64], [55, 59, 62, 67]],
             "bpm": 70, "bright": 2200, "arp": False, "pulse": False},
    "curious": {"chords": [[50, 57, 60, 65], [48, 55, 60, 64], [46, 53, 58, 62], [45, 52, 57, 60]],
                "bpm": 96, "bright": 3200, "arp": True, "pulse": True},
    "uplifting": {"chords": [[48, 55, 60, 64], [55, 59, 62, 67], [57, 60, 64, 69], [53, 57, 60, 65]],
                  "bpm": 108, "bright": 4200, "arp": True, "pulse": True},
    "tense": {"chords": [[40, 47, 52, 55], [41, 48, 53, 56], [40, 47, 52, 55], [38, 45, 50, 53]],
              "bpm": 84, "bright": 1800, "arp": False, "pulse": True},
}
DEFAULT_MOOD = "curious"
MAX_SEGMENT_MS = 8_000
RELEASE_S = 1.6
MAX_WHOOSHES = 40
MAX_POPS = 50
PENTATONIC = (72, 74, 76, 79, 81, 84)


class SoundError(RuntimeError):
    pass


def _hz(midi: float) -> float:
    return 440.0 * 2 ** ((midi - 69) / 12)


def _ffmpeg() -> str:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise SoundError("FFmpeg is required for sound design.")
    return ffmpeg


def _run(args: list[str]) -> None:
    result = subprocess.run([_ffmpeg(), "-y", "-hide_banner", "-loglevel", "error", *args],
                            capture_output=True, text=True, timeout=900)
    if result.returncode:
        raise SoundError(f"FFmpeg sound design failed: {result.stderr[-1500:]}")


def choose_mood(events: list[dict], requested: str) -> str | None:
    """'off' disables music; a mood name forces it; 'auto' uses the animation's mood."""
    if requested == "off":
        return None
    if requested in MOODS:
        return requested
    for event in events:
        if event.get("kind") == "music" and event.get("mood") in MOODS:
            return event["mood"]
    return DEFAULT_MOOD


def _segments(events: list[dict], duration_ms: int) -> list[tuple[int, int]]:
    starts = sorted({0, *(int(e["t"]) for e in events
                          if e.get("kind") == "scene" and 0 < int(e.get("t", 0)) < duration_ms - 1500)})
    bounds = starts + [duration_ms]
    segments = []
    for a, b in zip(bounds, bounds[1:]):
        parts = max(1, -(-(b - a) // MAX_SEGMENT_MS))
        step = (b - a) / parts
        segments.extend((round(a + k * step), round(a + (k + 1) * step)) for k in range(parts))
    return segments


def _segment_expr(chord: list[int], length_s: float, mood: dict, channel: int) -> str:
    beat = 60 / mood["bpm"]
    detune = 1.004 if channel == 0 else 0.996
    env = f"min(t/1.2\\,1)*min(1\\,max(0\\,({length_s:.3f}-t)/{RELEASE_S}))"
    pad = "+".join(
        f"0.055*(sin(2*PI*{_hz(n):.3f}*t)+0.6*sin(2*PI*{_hz(n) * detune:.3f}*t+{k + channel}))"
        for k, n in enumerate(chord))
    parts = [f"({pad})"]
    if mood["pulse"]:
        root = _hz(chord[0] - 12)
        parts.append(f"0.11*sin(2*PI*{root:.3f}*t)*(0.45+0.55*exp(-5*mod(t\\,{beat:.4f})))")
    if mood["arp"]:
        step = beat / 2
        notes = [_hz(n + 12) for n in chord]
        index = f"mod(floor(t/{step:.4f})\\,{len(notes)})"
        freq = f"{notes[-1]:.3f}"
        for k in range(len(notes) - 2, -1, -1):
            freq = f"if(eq({index}\\,{k})\\,{notes[k]:.3f}\\,{freq})"
        pan = 0.8 if channel == 0 else 1.2
        parts.append(f"0.05*{pan}*sin(2*PI*{freq}*t)*exp(-9*mod(t\\,{step:.4f}))")
    return f"({'+'.join(parts)})*{env}"


def build_music(events: list[dict], duration_ms: int, mood_name: str, out: Path) -> Path:
    mood = MOODS[mood_name]
    duration_s = duration_ms / 1000
    filters, labels = [], []
    for index, (a, b) in enumerate(_segments(events, duration_ms)):
        chord = mood["chords"][index % len(mood["chords"])]
        length = (b - a) / 1000 + RELEASE_S
        exprs = "|".join(_segment_expr(chord, length, mood, ch) for ch in (0, 1))
        filters.append(f"aevalsrc=exprs={exprs}:s={SAMPLE_RATE}:d={length:.3f},adelay={a}|{a}[p{index}]")
        labels.append(f"[p{index}]")
    filters.append(
        f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0,"
        f"lowpass=f={mood['bright']},highpass=f=45,aecho=0.8:0.55:90|170:0.32|0.22,"
        f"atrim=0:{duration_s:.3f},afade=t=in:d=1.5,afade=t=out:st={max(0.0, duration_s - 2.5):.3f}:d=2.5[out]")
    _run(["-filter_complex", ";".join(filters), "-map", "[out]", "-ar", str(SAMPLE_RATE),
          "-ac", "2", "-c:a", "pcm_s16le", str(out)])
    return out


def _limit(cap: int, duration_ms: int) -> int:
    """Videos over two minutes get room for one effect every two seconds, so their endings keep sound."""
    return cap if duration_ms <= 120_000 else max(cap, duration_ms // 2000)


def _thin(events: list[dict], kind: str, gap_ms: int, cap: int) -> list[dict]:
    kept: list[dict] = []
    for event in sorted((e for e in events if e.get("kind") == kind), key=lambda e: e["t"]):
        if not kept or event["t"] - kept[-1]["t"] >= gap_ms:
            kept.append(event)
    return kept[:cap]


def build_sfx(events: list[dict], duration_ms: int, out: Path) -> Path | None:
    whooshes = _thin(events, "whoosh", 400, _limit(MAX_WHOOSHES, duration_ms))
    pops = _thin(events, "pop", 280, _limit(MAX_POPS, duration_ms))
    if not whooshes and not pops:
        return None
    filters, labels = [], []
    for index, event in enumerate(whooshes):
        d = min(1.6, max(0.35, event.get("ms", 1000) * 0.9 / 1000))
        gain = 0.55 * float(event.get("strength", 0.6))
        start = max(0, int(event["t"]))
        filters.append(
            f"anoisesrc=color=pink:seed={index + 11}:d={d:.3f}:a=0.6:r={SAMPLE_RATE},"
            f"highpass=f=260,lowpass=f=3600,aformat=channel_layouts=stereo,"
            f"aeval=exprs=val(0)*pow(sin(PI*t/{d:.3f})\\,2)*(1-0.6*t/{d:.3f})|"
            f"val(1)*pow(sin(PI*t/{d:.3f})\\,2)*(0.4+0.6*t/{d:.3f}),"
            f"volume={gain:.3f},adelay={start}|{start}[w{index}]")
        labels.append(f"[w{index}]")
    for index, event in enumerate(pops):
        f = _hz(PENTATONIC[index % len(PENTATONIC)])
        gain = 0.32 * float(event.get("strength", 0.6))
        start = max(0, int(event["t"]))
        expr = f"{gain:.3f}*sin(2*PI*({f:.2f}+420*exp(-40*t))*t)*exp(-20*t)"
        filters.append(f"aevalsrc=exprs={expr}|{expr}:s={SAMPLE_RATE}:d=0.4,adelay={start}|{start}[q{index}]")
        labels.append(f"[q{index}]")
    filters.append(f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0,"
                   f"apad,atrim=0:{duration_ms / 1000:.3f}[out]")
    _run(["-filter_complex", ";".join(filters), "-map", "[out]", "-ar", str(SAMPLE_RATE),
          "-ac", "2", "-c:a", "pcm_s16le", str(out)])
    return out


def mix_soundtrack(voice: Path, duration_ms: int, out: Path, events: list[dict],
                   music: str = "auto", sfx: bool = True, work_dir: Path | None = None) -> dict:
    """Mix narration with music and effects. Returns a summary for the manifest."""
    work = work_dir or out.parent
    mood = choose_mood(events, music)
    music_path = build_music(events, duration_ms, mood, work / "music.wav") if mood else None
    sfx_path = build_sfx(events, duration_ms, work / "sfx.wav") if sfx else None
    inputs = ["-i", str(voice)]
    seconds = f"{duration_ms / 1000:.3f}"
    graph = [f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,apad=whole_dur={seconds},asplit=2[v][key]"]
    mix = ["[v]"]
    if music_path:
        inputs += ["-i", str(music_path)]
        graph.append(f"[{len(inputs) // 2 - 1}:a]volume=0.55[m]")
        graph.append("[m][key]sidechaincompress=threshold=0.015:ratio=9:attack=25:release=500[md]")
        mix.append("[md]")
    else:
        graph.append("[key]anullsink")
    if sfx_path:
        inputs += ["-i", str(sfx_path)]
        graph.append(f"[{len(inputs) // 2 - 1}:a]volume=0.8[s]")
        mix.append("[s]")
    graph.append(f"{''.join(mix)}amix=inputs={len(mix)}:normalize=0,atrim=0:{seconds},"
                 f"loudnorm=I=-16:TP=-1.5:LRA=11,aresample={SAMPLE_RATE}[out]")
    try:
        _run([*inputs, "-filter_complex", ";".join(graph), "-map", "[out]", "-ac", "2",
              "-c:a", "pcm_s16le", str(out)])
    finally:
        for path in (music_path, sfx_path):
            if path:
                path.unlink(missing_ok=True)
    return {"music": mood or "off", "sfx": bool(sfx_path),
            "whooshes": len(_thin(events, "whoosh", 400, _limit(MAX_WHOOSHES, duration_ms))) if sfx else 0,
            "pops": len(_thin(events, "pop", 280, _limit(MAX_POPS, duration_ms))) if sfx else 0,
            "loudness_lufs": -16}
