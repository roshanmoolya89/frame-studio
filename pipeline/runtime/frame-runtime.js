/*
 * Frame Studio runtime: deterministic, seekable motion graphics on anime.js v4.
 *
 * One persistent world holds every scene. A camera glides, zooms, or dives
 * between scenes, so sections flow into each other instead of cutting. Every
 * frame is a pure function of timeMs: anime.js timelines are seeked, never
 * played, and procedural motion uses only the frame time and seeded RNGs.
 * See API.md next to this file for the authoring reference.
 */
(function (global) {
  'use strict';
  const A = global.anime;
  if (!A) throw new Error('frame-runtime.js needs anime.umd.min.js loaded first.');
  const W = 1080, H = 1920, CX = 540, CY = 960, FRAME = 1000 / 30;
  const SVG_NS = 'http://www.w3.org/2000/svg';

  // ---------- math ----------
  const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
  const lerp = (a, b, p) => a + (b - a) * p;
  const ease = {
    linear: p => p,
    inOutSine: p => -(Math.cos(Math.PI * p) - 1) / 2,
    outCubic: p => 1 - Math.pow(1 - p, 3),
    inOutCubic: p => p < .5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2,
    inOutQuart: p => p < .5 ? 8 * p ** 4 : 1 - Math.pow(-2 * p + 2, 4) / 2,
    inOutQuint: p => p < .5 ? 16 * p ** 5 : 1 - Math.pow(-2 * p + 2, 5) / 2,
    outExpo: p => p === 1 ? 1 : 1 - Math.pow(2, -10 * p),
    inOutExpo: p => p === 0 ? 0 : p === 1 ? 1 : p < .5 ? Math.pow(2, 20 * p - 10) / 2 : (2 - Math.pow(2, -20 * p + 10)) / 2,
    outBack: p => { const c = 1.70158; return 1 + (c + 1) * Math.pow(p - 1, 3) + c * Math.pow(p - 1, 2); },
  };
  const progress = (t, a, b, e = 'linear') => (typeof e === 'function' ? e : ease[e] || ease.linear)(clamp((t - a) / Math.max(1, b - a)));
  function rng(seed = 1) {
    let s = (typeof seed === 'string' ? [...seed].reduce((h, c) => Math.imul(h ^ c.charCodeAt(0), 2654435761), 7) : seed) >>> 0;
    const next = () => { s = (s + 0x6D2B79F5) >>> 0; let t = s; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
    next.range = (a, b) => a + (b - a) * next();
    next.int = (a, b) => Math.floor(a + (b - a + 1) * next());
    next.pick = list => list[Math.floor(next() * list.length)];
    return next;
  }

  // ---------- DOM ----------
  function applyProps(node, props, isSvg) {
    if (!props) return node;
    for (const [key, value] of Object.entries(props)) {
      if (value === undefined || value === null) continue;
      if (key === 'class') node.setAttribute('class', value);
      else if (key === 'text') node.textContent = value;
      else if (key === 'html') node.innerHTML = value;
      else if (key === 'style' && typeof value === 'object') Object.assign(node.style, value);
      else if (key === 'style') node.style.cssText = value;
      else if (isSvg || key.startsWith('data-') || key.startsWith('aria-')) node.setAttribute(key, value);
      else if (key in node) node[key] = value;
      else node.setAttribute(key, value);
    }
    return node;
  }
  const el = (tag, props, parent) => { const n = applyProps(document.createElement(tag), props, false); if (parent) parent.appendChild(n); return n; };
  const svg = (tag, attrs, parent) => { const n = applyProps(document.createElementNS(SVG_NS, tag), attrs, true); if (parent) parent.appendChild(n); return n; };

  // ---------- timeline queries ----------
  const norm = s => String(s).toLowerCase().replace(/[^\p{L}\p{N}']+/gu, '');
  function spokenCues(timeline) { return timeline.cues.filter(c => c.track === 'bottom').sort((a, b) => a.start_ms - b.start_ms); }
  function wordsOf(cue) {
    if (cue.words && cue.words.length) return cue.words;
    const tokens = cue.text.split(/\s+/).filter(Boolean);
    if (cue.phrase_only) return tokens.map(text => ({ text, start_ms: cue.start_ms, end_ms: cue.end_ms }));
    const total = tokens.reduce((n, w) => n + w.length + 1, 0);
    const span = (cue.end_ms - cue.start_ms) * .92;
    let acc = 0;
    return tokens.map(w => { const s = cue.start_ms + span * acc / total; acc += w.length + 1; return { text: w, start_ms: Math.round(s), end_ms: Math.round(cue.start_ms + span * acc / total) }; });
  }
  function sections(timeline) {
    const top = timeline.cues.filter(c => c.track === 'top').sort((a, b) => a.start_ms - b.start_ms);
    const lines = spokenCues(timeline);
    const end = timeline.video.duration_ms;
    if (!top.length) return lines.map((c, i) => ({ id: c.id, title: '', start: c.start_ms, end: i + 1 < lines.length ? lines[i + 1].start_ms : end, lines: [c] }));
    return top.map((c, i) => {
      const s = i === 0 ? 0 : c.start_ms, e = i + 1 < top.length ? top[i + 1].start_ms : end;
      return { id: c.id, title: c.text, start: s, end: e, lines: lines.filter(l => l.start_ms >= s - 1 && l.start_ms < e) };
    });
  }
  function findWord(timeline, query, opts = {}) {
    const after = opts.after ?? -Infinity, before = opts.before ?? Infinity;
    const target = String(query).split(/\s+/).map(norm).filter(Boolean);
    if (!target.length) return null;
    const flat = [];
    for (const cue of spokenCues(timeline)) for (const w of wordsOf(cue)) flat.push(w);
    for (let i = 0; i + target.length <= flat.length; i++) {
      if (flat[i].start_ms < after || flat[i].start_ms >= before) continue;
      if (target.every((t, k) => norm(flat[i + k].text).startsWith(t))) return { start: flat[i].start_ms, end: flat[i + target.length - 1].end_ms };
    }
    return null;
  }

  // ---------- camera math ----------
  function interpPose(a, b, p, kind) {
    const z = Math.exp(lerp(Math.log(a.z), Math.log(b.z), p));
    // Keep the zoom target steady on screen: position follows zoom, not raw time.
    let w = p;
    if (b.z > a.z * 1.02) w = 1 - (1 - p) * (a.z / z);
    else if (b.z < a.z / 1.02) w = p * (b.z / z);
    const dip = kind === 'zoom' ? .3 : kind === 'glide' ? .07 : 0;
    return { x: lerp(a.x, b.x, w), y: lerp(a.y, b.y, w), z: z * (1 - dip * Math.sin(Math.PI * p)), r: lerp(a.r, b.r, p) };
  }
  const TRANSITIONS = {
    glide: { ms: 1300, ease: 'inOutCubic', blur: 1 },
    zoom: { ms: 1500, ease: 'inOutQuart', blur: 1 },
    dive: { ms: 1700, ease: 'inOutQuart', blur: .6 },
    whip: { ms: 650, ease: 'inOutQuint', blur: 1.8 },
    cut: { ms: 1, ease: 'linear', blur: 0 },
  };

  // ---------- movie ----------
  function movie(options = {}) {
    const cfg = Object.assign({
      durationMs: 0, theme: 'midnight', layout: 'path', drift: .006, motionBlur: true,
      depthOfField: true, grain: true, vignette: true, particles: true, thread: false,
      intro: true, seed: 7, orbs: true,
    }, options);
    if (!cfg.durationMs) throw new Error('FR.movie needs durationMs.');
    const sceneDefs = [], globalBuilders = [], globalUpdaters = [], soundEvents = [];
    let built = null, timelineRef = null, master = null;

    const api = {
      scene(def) { sceneDefs.push(def); return api; },
      // Runs after every scene is built; receives the movie context (world, overlay, anim, ...).
      build(fn) { globalBuilders.push(fn); return api; },
      every(fn) { globalUpdaters.push(fn); return api; },
      // soundEvents(): camera moves, scene starts, and beats for the pipeline's sound design.
      get animation() { return { durationMs: cfg.durationMs, renderAt, soundEvents: () => built ? soundEvents.slice().sort((a, b) => a.t - b.t) : [] }; },
    };

    function makeStage() {
      document.documentElement.setAttribute('data-fr-theme', cfg.theme);
      if (cfg.palette) for (const [k, v] of Object.entries(cfg.palette)) document.documentElement.style.setProperty(`--fr-${k}`, v);
      const stage = el('div', { id: 'fr-stage' }, document.body);
      const bg = el('div', { class: 'fr-bg-base' }, stage);
      if (cfg.background) applyProps(bg, { style: { background: cfg.background } });
      const far = el('div', { class: 'fr-depth' }, stage);
      const mid = el('div', { class: 'fr-depth' }, stage);
      const lens = el('div', { class: 'fr-lens' }, stage);
      const world = el('div', { class: 'fr-world' }, lens);
      const near = el('div', { class: 'fr-depth' }, stage);
      const overlay = el('div', { class: 'fr-overlay' }, stage);
      let turbulence = null;
      if (cfg.grain) {
        const g = svg('svg', { class: 'fr-grain', width: W, height: H }, stage);
        const f = svg('filter', { id: 'fr-grain-f' }, g);
        turbulence = svg('feTurbulence', { type: 'fractalNoise', baseFrequency: '.9', numOctaves: '2', seed: '1', stitchTiles: 'stitch' }, f);
        svg('feColorMatrix', { type: 'saturate', values: '0' }, f);
        svg('rect', { width: W, height: H, filter: 'url(#fr-grain-f)' }, g);
      }
      if (cfg.vignette) el('div', { class: 'fr-vignette' }, stage);
      const defs = svg('svg', { width: 0, height: 0, style: 'position:absolute' }, stage);
      const blurFilter = svg('filter', { id: 'fr-mblur', x: '-10%', y: '-10%', width: '120%', height: '120%' }, defs);
      const blurNode = svg('feGaussianBlur', { stdDeviation: '0 0' }, blurFilter);
      return { stage, bg, far, mid, lens, world, near, overlay, turbulence, blurNode };
    }

    function autoPlace(i) {
      if (cfg.layout === 'column') return { x: 0, y: i * 2300 };
      if (cfg.layout === 'row') return { x: i * 1500, y: 0 };
      if (cfg.layout === 'grid') return { x: (i % 2) * 1500, y: Math.floor(i / 2) * 2300 + (i % 2) * 400 };
      // 'path': a gentle zig-zag journey so every move has both direction and depth.
      return { x: i * 1450, y: (i % 2 ? 1 : -1) * 520 + i * 260 };
    }

    function build(timeline) {
      timelineRef = timeline;
      if (!sceneDefs.length) throw new Error('FR.movie needs at least one movie.scene(...).');
      const ctx = makeStage();
      master = A.createTimeline({ autoplay: false, defaults: { ease: 'outExpo', duration: 800 } });
      const updaters = [];
      const secs = sections(timeline);
      const byId = {};
      const scenes = sceneDefs.map((def, i) => {
        const sec = secs[Math.min(i, secs.length - 1)] || { start: 0, end: cfg.durationMs, lines: [], title: '' };
        let start = def.start, end = def.end;
        if (def.cue) { const cue = timeline.cues.find(c => c.id === def.cue); if (!cue) throw new Error(`Scene ${def.id}: unknown cue ${def.cue}`); start = cue.start_ms; }
        if (def.from) { const cue = timeline.cues.find(c => c.id === def.from); if (!cue) throw new Error(`Scene ${def.id}: unknown cue ${def.from}`); start = cue.start_ms; }
        if (start === undefined) start = sec.start;
        if (i === 0) start = 0;
        return { def, i, id: def.id || `scene${i + 1}`, start, end, sec };
      }).sort((a, b) => a.start - b.start);
      scenes.forEach((s, i) => {
        if (s.def.to) { const cue = timeline.cues.find(c => c.id === s.def.to); s.end = cue ? cue.end_ms : s.end; }
        if (s.end === undefined) s.end = i + 1 < scenes.length ? scenes[i + 1].start : cfg.durationMs;
        s.lines = spokenCues(timeline).filter(l => l.start_ms >= s.start - 1 && l.start_ms < s.end);
        byId[s.id] = s;
      });
      // Placement in the world: explicit, auto, or nested inside another scene for dives.
      scenes.forEach((s, i) => {
        const at = Object.assign({}, autoPlace(i), s.def.at || {});
        let x = at.x, y = at.y, scale = at.scale ?? 1, rot = at.rotate ?? 0;
        if (at.inside) {
          const parent = byId[at.inside];
          if (!parent || !parent.pose) throw new Error(`Scene ${s.id}: 'inside' must name an earlier scene.`);
          const ps = parent.scale, pr = parent.rot * Math.PI / 180;
          const bx = (at.x ?? CX) - CX, by = (at.y ?? CY) - CY;
          x = parent.wx + ps * (bx * Math.cos(pr) - by * Math.sin(pr));
          y = parent.wy + ps * (bx * Math.sin(pr) + by * Math.cos(pr));
          scale = ps * (at.scale ?? .2); rot = parent.rot + (at.rotate ?? 0);
        } else if (s.def.at && s.def.at.dx !== undefined && i > 0) {
          const prev = scenes[i - 1]; x = prev.wx + at.dx; y = prev.wy + (at.dy ?? 0);
        }
        Object.assign(s, { wx: x, wy: y, scale, rot });
        s.pose = { x, y, z: 1 / scale, r: -rot };
        const root = el('div', { class: 'fr-scene', 'data-scene': s.id }, ctx.world);
        root.style.transform = `translate(${x - CX}px, ${y - CY}px) rotate(${rot}deg) scale(${scale})`;
        s.root = root;
      });
      // Build each scene's content.
      for (const s of scenes) {
        const board = el('div', { class: 'fr-board' }, s.root);
        const layer = svg('svg', { class: 'fr-svg', viewBox: `0 0 ${W} ${H}` }, board);
        const safe = el('div', { class: 'fr-safe' }, board);
        const sc = makeSceneApi(s, board, layer, safe, ctx, updaters);
        s.api = sc;
        if (s.def.build) s.def.build(sc);
      }
      // cameraAt(t) is only valid inside every() updaters (after the camera is compiled).
      const movieCtx = { world: ctx.world, overlay: ctx.overlay, backdrop: ctx.bg, stage: ctx.stage, cameraAt: t => cameraAt(t).pose, timeline, scenes: Object.fromEntries(scenes.map(s => [s.id, s.api])),
        anim: (t, p, at) => master.add(t, p, at), every: fn => updaters.push({ fn, scene: null }), el, svg, rng, word: (q, o) => findWord(timeline, q, o) };
      for (const fn of globalBuilders) fn(movieCtx);
      for (const fn of globalUpdaters) updaters.push({ fn, scene: null });

      // Camera keyframes: one move into each scene, plus optional in-scene shots.
      const keys = [];
      scenes.forEach((s, i) => {
        const tr = Object.assign({}, TRANSITIONS[(s.def.transition && s.def.transition.type) || (s.def.at && s.def.at.inside ? 'dive' : 'glide')]);
        const type = (s.def.transition && s.def.transition.type) || (s.def.at && s.def.at.inside ? 'dive' : 'glide');
        Object.assign(tr, s.def.transition || {});
        const lead = tr.lead ?? tr.ms * .4;
        keys.push({ t: i === 0 ? 0 : Math.max(0, s.start - lead), ms: i === 0 ? 1 : tr.ms, type, ease: tr.ease, blur: tr.blur, pose: s.pose, scene: s });
        for (const shot of s.def.shots || []) {
          const bx = (shot.x ?? CX) - CX, by = (shot.y ?? CY) - CY, rr = s.rot * Math.PI / 180;
          const at = typeof shot.at === 'string' ? (findWord(timeline, shot.at, { after: s.start - 1 }) || { start: s.start }).start : s.start + (shot.at || 0);
          keys.push({ t: at, ms: shot.ms ?? 1100, type: 'shot', ease: shot.ease || 'inOutCubic', blur: .5, scene: s,
            pose: { x: s.wx + s.scale * (bx * Math.cos(rr) - by * Math.sin(rr)), y: s.wy + s.scale * (bx * Math.sin(rr) + by * Math.cos(rr)), z: (shot.zoom ?? 1) / s.scale, r: -s.rot - (shot.rotate || 0) } });
        }
      });
      keys.sort((a, b) => a.t - b.t);
      if (cfg.music) soundEvents.push({ t: 0, kind: 'music', mood: String(cfg.music) });
      scenes.forEach(s => soundEvents.push({ t: s.start, kind: 'scene', id: s.id }));
      keys.forEach((k, i) => {
        if (i === 0 || k.type === 'cut' || (k.type === 'shot' && k.ms < 900)) return;
        const strength = { whip: 1, zoom: .8, dive: .8, glide: .6, shot: .3 }[k.type] ?? .5;
        soundEvents.push({ t: Math.round(k.t), kind: 'whoosh', ms: Math.round(k.ms), strength });
      });
      const first = keys[0].pose;
      let startPose = cfg.intro ? { x: first.x, y: first.y + 60 / first.z, z: first.z * .84, r: first.r + 1.5 } : first;
      if (cfg.intro) keys[0].ms = 2000, keys[0].ease = 'outCubic', keys[0].type = 'shot';
      keys.forEach((k, i) => { k.from = startPose; if (i + 1 < keys.length) startPose = segmentPose(k, keys[i + 1].t); });

      // Depth layers: orbs (far), dust (mid), bokeh (near), spread over the world's extent.
      const xs = scenes.map(s => s.wx), ys = scenes.map(s => s.wy);
      const bounds = { x0: Math.min(...xs) - W, x1: Math.max(...xs) + W, y0: Math.min(...ys) - H, y1: Math.max(...ys) + H };
      const R = rng(cfg.seed);
      const layers = [];
      const spread = (layer, depth, count, make) => {
        const items = [];
        for (let i = 0; i < count; i++) {
          const x = lerp(bounds.x0 * depth - W * .5, bounds.x1 * depth + W * .5, R()), y = lerp(bounds.y0 * depth - H * .5, bounds.y1 * depth + H * .5, R());
          items.push(make(x, y, i));
        }
        layers.push({ node: layer, depth, items });
      };
      const orbColors = ['var(--fr-orb-1)', 'var(--fr-orb-2)', 'var(--fr-orb-3)'];
      if (cfg.orbs) spread(ctx.far, .18, Math.ceil((bounds.x1 - bounds.x0 + bounds.y1 - bounds.y0) * .18 / 700) + 6, (x, y, i) => {
        const size = R.range(420, 900);
        return el('div', { class: 'fr-orb', style: { left: `${x - size / 2}px`, top: `${y - size / 2}px`, width: `${size}px`, height: `${size}px`, background: `radial-gradient(circle, ${orbColors[i % 3]} 0%, transparent 70%)` } }, ctx.far);
      });
      const dust = [];
      if (cfg.particles) {
        spread(ctx.mid, .5, 90, (x, y) => { const size = R.range(2, 6); const d = el('div', { class: 'fr-dust', style: { left: `${x}px`, top: `${y}px`, width: `${size}px`, height: `${size}px`, opacity: '0' } }, ctx.mid); dust.push({ d, a: R.range(.08, .4), ph: R() * 6.28, sp: R.range(.3, 1.1) }); return d; });
        spread(ctx.near, 1.6, 7, (x, y) => { const size = R.range(80, 220); return el('div', { class: 'fr-bokeh', style: { left: `${x}px`, top: `${y}px`, width: `${size}px`, height: `${size}px`, opacity: R.range(.025, .07).toFixed(3) } }, ctx.near); });
      }

      // Optional thread: a line drawn through the world connecting scene centers.
      let thread = null;
      if (cfg.thread && scenes.length > 1) {
        const pad = 200, ox = Math.min(...xs) - pad, oy = Math.min(...ys) - pad;
        const tsvg = svg('svg', { class: 'fr-thread', width: Math.max(...xs) - ox + pad, height: Math.max(...ys) - oy + pad, style: `left:${ox}px;top:${oy}px` });
        ctx.world.prepend(tsvg);
        thread = scenes.slice(1).map((s, i) => {
          const a = scenes[i], ax = a.wx - ox, ay = a.wy - oy + 520 * a.scale, bx = s.wx - ox, by = s.wy - oy + 520 * s.scale;
          const path = svg('path', { d: `M${ax} ${ay} C${ax + (bx - ax) * .5} ${ay}, ${ax + (bx - ax) * .5} ${by}, ${bx} ${by}`, fill: 'none', stroke: 'var(--fr-line)', 'stroke-width': 4, 'stroke-linecap': 'round', 'stroke-dasharray': '2 16' }, tsvg);
          const key = keys.find(k => k.scene === s && k.type !== 'shot');
          return { path, key, len: path.getTotalLength() };
        });
      }

      // Prime anime.js so every tween's starting values are applied before first use.
      master.seek(master.duration || 0, true); master.seek(0, true);
      built = { ctx, scenes, keys, layers, dust, thread, updaters };
    }

    function segmentPose(k, t) {
      const p = progress(t, k.t, k.t + k.ms, k.ease || 'inOutCubic');
      const pose = interpPose(k.from, k.pose, p, k.type);
      const hold = Math.max(0, t - (k.t + k.ms)) / 1000;
      pose.z *= 1 + Math.min(.08, cfg.drift * hold);
      return pose;
    }
    function cameraAt(t) {
      const keys = built.keys;
      let k = keys[0];
      for (const key of keys) if (key.t <= t) k = key; else break;
      return { pose: segmentPose(k, t), key: k };
    }
    function screenOf(pose, wx, wy) {
      const c = Math.cos(pose.r * Math.PI / 180), s = Math.sin(pose.r * Math.PI / 180);
      const dx = wx - pose.x, dy = wy - pose.y;
      return { x: CX + pose.z * (dx * c - dy * s), y: CY + pose.z * (dx * s + dy * c) };
    }

    async function renderAt(timeMs, timeline) {
      if (!built) {
        if (document.fonts) {
          await Promise.all(['Inter', 'Space Grotesk', 'Fraunces'].map(f => document.fonts.load(`700 48px "${f}"`).catch(() => null)));
          await document.fonts.ready;
        }
        build(timeline);
      }
      const t = clamp(timeMs, 0, cfg.durationMs);
      master.seek(t, true);
      const { pose, key } = cameraAt(t);
      const { ctx } = built;
      ctx.world.style.transform = `translate(${CX}px, ${CY}px) scale(${pose.z}) rotate(${pose.r}deg) translate(${-pose.x}px, ${-pose.y}px)`;
      // Directional motion blur from on-screen camera velocity.
      if (cfg.motionBlur) {
        const prev = cameraAt(Math.max(0, t - FRAME)).pose;
        const a = screenOf(pose, pose.x, pose.y), b = screenOf(pose, prev.x, prev.y);
        const zv = Math.abs(Math.log(pose.z / prev.z)) * 900;
        const k = key.blur ?? 1;
        const bx = Math.min(14, (Math.abs(a.x - b.x) * .1 + zv * .18) * k), by = Math.min(14, (Math.abs(a.y - b.y) * .1 + zv * .18) * k);
        if (bx + by > 1.5) { ctx.blurNode.setAttribute('stdDeviation', `${bx.toFixed(2)} ${by.toFixed(2)}`); ctx.lens.style.filter = 'url(#fr-mblur)'; }
        else ctx.lens.style.filter = 'none';
      }
      // Parallax depth layers.
      for (const layer of built.layers) {
        const z = Math.pow(pose.z, layer.depth * .5);
        layer.node.style.transform = `translate(${CX}px, ${CY}px) scale(${z}) rotate(${pose.r * layer.depth}deg) translate(${-pose.x * layer.depth}px, ${-pose.y * layer.depth}px) translate(${-CX}px, ${-CY}px)`;
      }
      for (const p of built.dust) p.d.style.opacity = (p.a * (.55 + .45 * Math.sin(t / 1000 * p.sp + p.ph))).toFixed(3);
      if (ctx.turbulence) ctx.turbulence.setAttribute('seed', String(Math.floor(t / FRAME) % 9 + 1));
      // Scene visibility and focus (depth of field) from where the camera is looking.
      for (const s of built.scenes) {
        const c = screenOf(pose, s.wx, s.wy), size = pose.z * s.scale;
        const halfW = CX * size + 500, halfH = CY * size + 500;
        const visible = c.x + halfW > 0 && c.x - halfW < W && c.y + halfH > 0 && c.y - halfH < H && size > .015;
        s.root.style.visibility = visible ? 'visible' : 'hidden';
        if (!visible) continue;
        const dist = Math.hypot(c.x - CX, c.y - CY) / (W * .95);
        // In-scene zooms (shots) up to ~2.4x stay sharp; much larger/smaller boards (dive parents/children) defocus.
        const focus = clamp(1 - dist) * clamp(1 - Math.max(0, Math.abs(Math.log(size)) - Math.log(2.4)) / Math.log(2));
        s.focus = focus;
        if (cfg.depthOfField && s.def.focus !== false) {
          s.root.style.opacity = (.16 + .84 * focus).toFixed(3);
          const blur = (1 - focus) * 4.5;
          s.root.style.filter = blur > .4 ? `blur(${blur.toFixed(1)}px)` : 'none';
        }
      }
      if (built.thread) for (const seg of built.thread) {
        const p = progress(t, seg.key.t, seg.key.t + seg.key.ms, 'inOutCubic');
        seg.path.style.strokeDashoffset = '0';
        seg.path.setAttribute('stroke-dasharray', p >= 1 ? '2 16' : `${(seg.len * p).toFixed(1)} ${seg.len + 20}`);
      }
      for (const u of built.updaters) u.fn(t, u.scene ? t - u.scene.start : t, u.scene ? u.scene.api : null);
    }

    function makeSceneApi(s, board, layer, safe, ctx, updaters) {
      const R = rng(`${cfg.seed}:${s.id}`);
      const resolve = at => {
        if (typeof at === 'number') return s.start + at;
        if (typeof at === 'string') {
          const w = findWord(timelineRef, at, { after: s.start - 1 });
          return w ? w.start : s.start;
        }
        if (at && typeof at === 'object' && 'abs' in at) return at.abs;
        return s.start;
      };
      const targetsOf = t => typeof t === 'string' ? [...board.querySelectorAll(t)] : Array.isArray(t) ? t : (t instanceof NodeList ? [...t] : [t]);
      const sc = {
        id: s.id, el: board, svg: layer, safe, start: s.start, end: s.end, lines: s.lines, title: s.sec.title, rng: R,
        world: ctx.world, overlay: ctx.overlay,
        get duration() { return s.end - s.start; },
        get timeline() { return timelineRef; },
        get focus() { return s.focus ?? 0; },
        t: offset => s.start + offset,
        at: fraction => s.start + (s.end - s.start) * fraction,
        word: (query, fallback = 0) => { const w = findWord(timelineRef, query, { after: s.start - 1, before: s.end + 1 }); return w ? w.start : s.start + fallback; },
        line: i => s.lines[i] ? { start: s.lines[i].start_ms, end: s.lines[i].end_ms, text: s.lines[i].text } : { start: s.start, end: s.end, text: '' },
        add: (tag, props, parent) => el(tag, props, parent || board),
        svgEl: (tag, attrs, parent) => svg(tag, attrs, parent || layer),
        anim(targets, params, at) { master.add(targets, params, resolve(at)); return sc; },
        set(targets, values) { A.utils.set(targets, values); return sc; },
        every(fn) { updaters.push({ fn, scene: s }); return sc; },
        reveal(targets, at, o = {}) {
          const list = targetsOf(targets);
          if (!list.length) return sc;
          const d = o.distance ?? 70, from = o.from || 'up';
          const params = { opacity: [0, 1], duration: o.duration ?? 900, ease: o.ease || 'outExpo', delay: A.stagger(o.stagger ?? 90) };
          if (from === 'up') params.translateY = [d, 0];
          if (from === 'down') params.translateY = [-d, 0];
          if (from === 'left') params.translateX = [-d, 0];
          if (from === 'right') params.translateX = [d, 0];
          if (from === 'scale') params.scale = [o.scaleFrom ?? .6, 1];
          if (from === 'pop') { params.scale = [0, 1]; params.ease = o.ease || 'outBack(1.6)'; }
          if (o.blur !== false && from !== 'pop') params.filter = ['blur(14px)', 'blur(0px)'];
          if (o.rotate) params.rotate = [o.rotate, 0];
          master.add(list, params, resolve(at));
          return sc;
        },
        exit(targets, at, o = {}) {
          const list = targetsOf(targets);
          const params = { opacity: 0, duration: o.duration ?? 500, ease: o.ease || 'inOutCubic' };
          if (o.to === 'down') params.translateY = o.distance ?? 60;
          if (o.to === 'up') params.translateY = -(o.distance ?? 60);
          if (o.to === 'scale') params.scale = o.scaleTo ?? .7;
          master.add(list, params, resolve(at));
          return sc;
        },
        draw(targets, at, o = {}) {
          const list = A.svg.createDrawable(targetsOf(targets));
          master.add(list, { draw: o.from || ['0 0', '0 1'], duration: o.duration ?? 1400, ease: o.ease || 'inOutCubic', delay: A.stagger(o.stagger ?? 120) }, resolve(at));
          return sc;
        },
        morph(path, toPath, at, o = {}) {
          master.add(targetsOf(path), { d: A.svg.morphTo(toPath, o.precision ?? .33), duration: o.duration ?? 1200, ease: o.ease || 'inOutQuart' }, resolve(at));
          return sc;
        },
        follow(target, path, at, o = {}) {
          master.add(targetsOf(target), Object.assign({ duration: o.duration ?? 2000, ease: o.ease || 'inOutSine' }, A.svg.createMotionPath(path)), resolve(at));
          return sc;
        },
        split(node, o = {}) {
          const n = typeof node === 'string' ? board.querySelector(node) : node;
          const words = n.textContent.trim().split(/\s+/);
          n.textContent = '';
          const inner = [];
          words.forEach((w, i) => {
            const mask = el('span', { class: 'fr-mask' }, n);
            inner.push(el('span', { text: w }, mask));
            if (i < words.length - 1) n.appendChild(document.createTextNode(' '));
          });
          return inner;
        },
        type(node, at, o = {}) {
          const words = sc.split(node);
          master.add(words, { translateY: ['110%', '0%'], opacity: [0, 1], duration: o.duration ?? 900, ease: o.ease || 'outExpo', delay: A.stagger(o.stagger ?? 70) }, resolve(at));
          return sc;
        },
        count(node, from, to, at, o = {}) {
          const n = typeof node === 'string' ? board.querySelector(node) : node;
          const start = resolve(at), dur = o.duration ?? 1600, dec = o.decimals ?? 0;
          const fmt = v => (o.prefix || '') + (o.locale === false ? v.toFixed(dec) : v.toLocaleString('en-US', { minimumFractionDigits: dec, maximumFractionDigits: dec })) + (o.suffix || '');
          updaters.push({ scene: s, fn: t => { n.textContent = fmt(lerp(from, to, progress(t, start, start + dur, o.ease || 'outCubic'))); } });
          return sc;
        },
        sfx(at, kind = 'pop', strength = .6) {
          soundEvents.push({ t: Math.round(resolve(at)), kind, strength });
          return sc;
        },
        shot(at, o = {}) {
          (s.def.shots || (s.def.shots = [])).push(Object.assign({}, o, { at: resolve(at) - s.start }));
          return sc;
        },
        pulse(targets, at, o = {}) {
          master.add(targetsOf(targets), { scale: [1, o.scale ?? 1.12, 1], duration: o.duration ?? 700, ease: 'inOutSine' }, resolve(at));
          return sc;
        },
      };
      return sc;
    }

    return api;
  }

  global.FR = { movie, el, svg, rng, clamp, lerp, ease, progress, sections, findWord, wordsOf, anime: A, W, H };
})(window);
