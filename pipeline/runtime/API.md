# Frame Studio runtime (anime.js v4) — authoring reference

The runtime turns an animation into **one continuous world**. Each scene is a 1080×1920 board placed somewhere in that world; a camera glides, zooms, or dives between boards, so related sections can flow into each other. Use a `cut` transition when the event, place or characters change. Background depth (soft orbs, dust, bokeh), film grain, vignette, parallax, motion blur during camera moves, and depth-of-field on out-of-focus scenes are automatic.

Everything is deterministic: anime.js timelines are *seeked*, never played. Never use `Date`, `performance.now`, `requestAnimationFrame`, `setTimeout`, CSS animations/transitions, or `Math.random` (use `s.rng`).

## Required page shape

```html
<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<link rel="stylesheet" href="runtime/frame-runtime.css">
<script src="runtime/anime.umd.min.js"></script>
<script src="runtime/frame-runtime.js"></script>
<script src="runtime/icons.js"></script>
<script src="runtime/templates.js"></script>
<style>/* scene-specific CSS */</style>
</head><body>
<script>
const movie = FR.movie({ durationMs: 52000, theme: 'midnight' });
movie.scene({ id: 'intro', cue: 'title_1', build(s) { /* ... */ } });
movie.scene({ id: 'how', cue: 'title_2', transition: { type: 'zoom' }, build(s) { /* ... */ } });
window.animation = movie.animation;   // { durationMs, renderAt(timeMs, timeline) }
</script>
</body></html>
```

## FR.movie(options)

| option | default | meaning |
|---|---|---|
| `durationMs` | required | must equal the timeline duration |
| `theme` | `'midnight'` | `midnight`, `paper` (light editorial), `ember`, `ocean`, `forest`, `mono` |
| `palette` | – | override tokens, e.g. `{ accent: '#ff5d73', 'bg-2': '#1a1030' }` (sets `--fr-<name>`) |
| `layout` | `'path'` | auto placement for scenes without `at`: `path` (zig-zag journey), `row`, `column`, `grid` |
| `thread` | `false` | draw a dotted line through the world that connects scenes as the camera travels |
| `intro` | `true` | gentle push-in on the first scene |
| `particles`, `grain`, `vignette`, `motionBlur`, `depthOfField` | `true` | atmosphere toggles |
| `seed` | `7` | seed for background placement |

`movie.build(ctx => …)` runs after all scenes are built (ctx: `world`, `overlay`, `scenes`, `anim`, `every`, `el`, `svg`, `rng`, `word`). Use `ctx.overlay` for a persistent element fixed to the screen across scenes, or `ctx.world` for something spanning several scenes in world coordinates.

## movie.scene(def)

| field | meaning |
|---|---|
| `id` | unique scene id |
| `cue` | top-cue id; the scene starts at that cue. Scenes default to the timeline's sections in order. |
| `from` / `to` | alternatively start at a cue id / end at a cue's end |
| `at` | world placement: `{x, y}` absolute, `{dx, dy}` relative to the previous scene (≈1400–1600 sideways or ≈2200–2400 vertically keeps neighbours off-screen), `rotate` (deg, the camera tilts to match), or `{inside: 'sceneId', x, y, scale}` to nest a small board inside another scene at board coords (x, y) — the camera *dives* into it (great for "zoom into the detail"). |
| `transition` | `{type, ms, lead, ease}`; types: `glide` (default, camera travels), `zoom` (pull back, travel, push in), `dive` (default for `inside`), `whip` (fast, strong blur), `cut`. `lead` = ms the move starts before the scene's start (default 40% of ms). |
| `shots` | in-scene camera moves: `[{at, x, y, zoom, rotate, ms}]` — `at` is ms after scene start or a spoken word/phrase; `x, y` are board coords to centre on; `zoom` 1 = whole board. |
| `focus` | `false` to opt out of depth-of-field dimming |
| `build(s)` | create the scene's elements and schedule its animation |

Adjacent scenes stay alive in the world: when the camera leaves, the previous scene stays in its final state and is visible in passing. Plan positions so related ideas sit next to each other, and nest details inside their parent with `inside`.

## Scene API (`s` in build)

Board coordinates: 1080 × 1920. **Keep important artwork within y = 470…1380** — the pipeline draws headline captions above and narration captions below. Never draw cue text yourself.

Elements
- `s.el` – the board `<div>` (position children absolutely). `s.svg` – full-board `<svg viewBox="0 0 1080 1920">`. `s.safe` – a div covering the safe region (60, 470, 960×910).
- `s.add(tag, props, parent?)` – HTML element; `props`: `class`, `style` (string/object), `text`, `html`, any attribute.
- `s.svgEl(tag, attrs, parent?)` / `FR.svg(tag, attrs, parent)` – SVG element (parent defaults to `s.svg`).

Timing (every `at` below accepts: ms offset from the scene start, or a spoken word/phrase string such as `'oxygen'` or `'two ships'`, which resolves to the moment it is spoken inside this scene)
- `s.start`, `s.end`, `s.duration`, `s.lines` (spoken cues with `words`), `s.title`
- `s.word(phrase, fallbackOffset)` → absolute ms when the phrase is spoken; `s.line(i)` → `{start, end, text}`; `s.t(offset)`, `s.at(fraction)` → absolute ms. When you compute a number from these, pass `value - s.start` as an offset.

Animation (all chainable)
- `s.anim(targets, params, at)` – raw anime.js v4 tween on the master timeline. Params: `opacity`, `translateX/Y`, `scale`, `rotate`, `fill`, `stroke`, `d`, CSS props, `[from, to]` arrays, `duration`, `ease` (`'outExpo'`, `'inOutCubic'`, `'outBack(1.6)'`, `'inOutSine'`, `'linear'`…), `delay: FR.anime.stagger(80)`.
- `s.reveal(targets, at, {from:'up'|'down'|'left'|'right'|'scale'|'pop', distance, stagger, duration, blur, rotate})` – entrance with blur-to-sharp.
- `s.exit(targets, at, {to:'up'|'down'|'scale', duration})`
- `s.type(node, at)` – split text into words and reveal them through masks (editorial headline).
- `s.draw(svgShapes, at, {duration, stagger})` – draw strokes on (paths, lines, circles, polylines).
- `s.morph(path, targetPath, at, {duration})` – morph one SVG path into another.
- `s.follow(target, path, at, {duration})` – move an element along an SVG path (auto-rotates).
- `s.count(node, from, to, at, {duration, decimals, prefix, suffix})` – animated number.
- `s.pulse(targets, at, {scale})` – emphasis beat.
- `s.every((t, local, s) => …)` – per-frame procedural motion (waves, orbiting, flowing particles). Must be a pure function of `t`.
- `s.rng()` – seeded random in [0,1); `s.rng.range(a,b)`, `s.rng.int(a,b)`, `s.rng.pick(list)`.

### Rules that prevent broken frames
- **SVG transforms:** anime.js animates CSS transforms, which *replace* an SVG `transform="…"` attribute. Put positioned SVG groups inside an un-transformed wrapper `<g>` and animate the wrapper, or position with x/y/cx/cy instead. Add class `gb` (centre origin) or `gb-bottom` (bottom-centre origin) to SVG shapes you scale or rotate.
- **Centering HTML:** don't centre with `transform: translate(-50%)` on an element you animate (the animation overwrites it). Use `left:0; right:0; margin:0 auto; width:max-content`, or flexbox on a parent.
- Elements with an entrance are hidden before it automatically; anything you never animate is visible from the scene's start.
- Only animate an element's same property in non-overlapping time windows.
- No external URLs, images, fonts, or imports. Draw with SVG/CSS.

## Templates and icons (templates.js, icons.js)

- `FR.fromPlan(plan, durationMs)` builds a whole movie from a scene plan (see `pipeline/plan.py` for the template catalogue). `FR.templates.<name>(s, data)` can also be called from your own scene's `build`.
- `FR.icon(parent, name, {x, y, size, stroke, width})` draws one of the bundled Lucide icons (names in `icons.js`) and returns `{g, parts}`; animate the strokes with `s.draw(icon.parts, at)`.
- `FR.badge(s, {x, y, r, name, tone, parent})` draws a dimensional icon badge (glow, glass disc, accent ring) and returns `{wrap, ring, icon}`; reveal it with `s.reveal(b.wrap, at, {from: 'pop'})`.
- `s.shot(at, {x, y, zoom, ms})` schedules an in-scene camera move from inside `build`.
- `s.sfx(at, kind, strength)` adds a sound effect (`'pop'` or `'whoosh'`, strength 0–1). Camera moves add whooshes automatically; `FR.badge` reveals add pops. `FR.movie({music: 'calm' | 'curious' | 'uplifting' | 'tense'})` sets the music mood.

## Story mode (story.js)

`FR.story(plan, durationMs).animation` acts out a story plan (see `pipeline/story_plan.py` for every allowed value): a `cast` of posable characters, `locations` laid side by side in one landscape (each with `kind`, `time`, `weather`), and one shot per section (`cue`, `location`, `framing`, `focus`, `transition`, `actors` with `x`/`pose`/`facing`/`expression`, and word-timed `beats`). Looks: `storybook`, `ink`, `silhouette`.

## Styling kit (frame-runtime.css)

Fonts: `Inter` (body), `Space Grotesk` (display/numbers), `Fraunces` (serif display). Classes: `.gb`/`.gb-bottom` (SVG transform origin), `.fr-display`, `.fr-serif`, `.fr-label` (small caps label), `.fr-body`, `.fr-number`, `.fr-card` (glass card), `.fr-pill` + `.fr-dot` (chip), `.fr-ring`, `.fr-glow`, `.fr-accent`, `.fr-accent-2`, `.fr-accent-3`. Colour tokens: `var(--fr-ink)`, `--fr-muted`, `--fr-line`, `--fr-surface`, `--fr-surface-strong`, `--fr-accent`, `--fr-accent-2`, `--fr-accent-3`, `--fr-glow`, `--fr-bg-1..3`. Use SVG `linearGradient`/`radialGradient` fills and soft shadow ellipses for dimensional objects.

## Example scene

```js
movie.scene({
  id: 'heart', cue: 'title_2', at: { dx: 1500, dy: 300 }, transition: { type: 'zoom' },
  shots: [{ at: 'left ventricle', x: 620, y: 1000, zoom: 1.6, ms: 1400 }],
  build(s) {
    const card = s.add('div', { class: 'fr-card', style: 'left:90px;top:520px;width:900px;height:820px' });
    const label = s.add('div', { class: 'fr-label', text: 'Four chambers', style: 'position:absolute;left:150px;top:570px' });
    const wrap = s.svgEl('g', { class: 'gb' });      // anime.js animates the wrapper (CSS transform)
    const beat = s.svgEl('g', {}, wrap);             // every() drives this one via the SVG attribute
    const heart = s.svgEl('g', { transform: 'translate(540 960)' }, beat);
    s.svgEl('path', { d: 'M0 140 C-260 -40 -150 -260 0 -130 C150 -260 260 -40 0 140Z', fill: 'var(--fr-accent-3)' }, heart);
    const vessels = [1, 2, 3].map(i => s.svgEl('path', { d: `M${-60 + i * 40} -150 q0 -120 ${i * 30} -180`, stroke: 'var(--fr-accent-2)', 'stroke-width': 14, fill: 'none', 'stroke-linecap': 'round' }, heart));
    s.reveal(card, 0, { from: 'scale', scaleFrom: .92 });
    s.reveal(label, 200, { from: 'left', distance: 40 });
    s.reveal(wrap, 300, { from: 'pop' });
    s.draw(vessels, 'arteries', { stagger: 150 });
    s.every(t => { const k = 1 + .04 * Math.max(0, Math.sin(t / 130)) ** 8; beat.setAttribute('transform', `translate(540 960) scale(${k}) translate(-540 -960)`); });
  },
});
```

## Spoken contact in character stories

In an `FR.story` shot, set a beat’s `actor` to an on-screen cast ID and `at` to the contact word. The rig computes intermediate poses when seeking and playing. A sit beat lowers the actor over planted feet. A reach beat names a ground object with `object_id`. A push beat names an object with `anchor: "push"` and the same actor, and sets `to_x` to the actor’s destination after contact.

```json
{"action":"push","actor":"sisyphus","object_id":"stone","at":"pushes","to_x":0.64}
```
