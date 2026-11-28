/*
 * Frame Studio scene templates. Each template turns a small data object into a
 * polished, word-synced scene on the runtime (frame-runtime.js), and
 * FR.fromPlan(plan, durationMs) turns a whole scene plan into a continuous movie.
 * Board coordinates are 1080x1920; content stays inside y 470..1380.
 */
(function (global) {
  'use strict';
  const FR = global.FR;
  if (!FR) throw new Error('templates.js needs frame-runtime.js loaded first.');
  const ICONS = global.FR_ICONS || {};
  const svg = FR.svg;
  const ACCENTS = { accent: 'var(--fr-accent)', 'accent-2': 'var(--fr-accent-2)', 'accent-3': 'var(--fr-accent-3)', ink: 'var(--fr-ink)' };
  const color = c => ACCENTS[c] || (typeof c === 'string' && /^#[0-9a-f]{3,8}$/i.test(c) ? c : ACCENTS.accent);
  const ROTATE = ['accent', 'accent-2', 'accent-3'];
  let uid = 0;

  // ---------- shared building blocks ----------
  function icon(parent, name, { x, y, size = 120, stroke = 'var(--fr-ink)', width = 1.7 } = {}) {
    const nodes = ICONS[name] || ICONS.sparkles || [];
    const g = svg('g', { transform: `translate(${x - size / 2} ${y - size / 2}) scale(${size / 24})`, fill: 'none', stroke, 'stroke-width': width, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' }, parent);
    const parts = nodes.map(([tag, attrs]) => svg(tag, attrs, g));
    return { g, parts };
  }

  // A dimensional icon badge: glow, glass disc, accent ring, stroke icon.
  function badge(s, { x, y, r = 120, name = 'sparkles', tone = 'accent', parent } = {}) {
    const c = color(tone), id = `fr-badge-${++uid}`;
    const wrap = svg('g', { class: 'gb' }, parent || s.svg);
    const defs = svg('defs', {}, wrap);
    const glow = svg('radialGradient', { id: `${id}-glow` }, defs);
    svg('stop', { offset: '0', 'stop-color': c, 'stop-opacity': '.38' }, glow);
    svg('stop', { offset: '1', 'stop-color': c, 'stop-opacity': '0' }, glow);
    const disc = svg('linearGradient', { id: `${id}-disc`, x1: 0, y1: 0, x2: 0, y2: 1 }, defs);
    svg('stop', { offset: '0', 'stop-color': 'var(--fr-surface-strong)' }, disc);
    svg('stop', { offset: '1', 'stop-color': 'var(--fr-surface)' }, disc);
    svg('circle', { cx: x, cy: y, r: r * 1.7, fill: `url(#${id}-glow)` }, wrap);
    svg('ellipse', { cx: x, cy: y + r * 1.05, rx: r * .8, ry: r * .14, fill: 'rgba(0,0,0,.28)' }, wrap);
    svg('circle', { cx: x, cy: y, r, fill: `url(#${id}-disc)`, stroke: 'var(--fr-line)', 'stroke-width': 3 }, wrap);
    const ring = svg('circle', { cx: x, cy: y, r: r * .86, fill: 'none', stroke: c, 'stroke-width': Math.max(3, r * .035), 'stroke-dasharray': `${r * .5} ${r * .16}`, opacity: .7 }, wrap);
    const ic = icon(wrap, name, { x, y, size: r * 1.05, stroke: c, width: 1.6 });
    return { wrap, ring, icon: ic, x, y, r };
  }
  function showBadge(s, b, at) {
    s.reveal(b.wrap, at, { from: 'pop', duration: 900 });
    s.sfx(at, 'pop', Math.min(1, b.r / 200));
    s.draw(b.icon.parts, offset(s, at) + 250, { duration: 1100, stagger: 90 });
    s.draw(b.ring, offset(s, at) + 150, { duration: 1300 });
  }
  // SVG layer painted above HTML cards (z-index), for badges/icons/arrows that sit on cards.
  const topLayer = s => svg('svg', { class: 'fr-svg', viewBox: '0 0 1080 1920', style: 'z-index:1;pointer-events:none' }, s.el);
  // Skeleton shown as the camera arrives, so word-synced beats never leave an empty frame.
  function ghostCard(s, style, at = 150) {
    const g = s.add('div', { style: `position:absolute;border:3px dashed var(--fr-line);border-radius:30px;${style}` });
    s.reveal(g, at, { from: 'scale', scaleFrom: .96, duration: 700 });
    return g;
  }
  const offset = (s, at) => typeof at === 'number' ? at : s.word(at, 0) - s.start;
  const text = (s, cls, content, style) => s.add('div', { class: cls, text: content || '', style: `position:absolute;${style}` });
  const centered = (s, cls, content, top, extra = '') => text(s, cls, content, `left:0;right:0;margin:0 auto;width:max-content;max-width:900px;text-align:center;top:${top}px;${extra}`);

  // Beat times (offsets from scene start) for n items: their trigger word, else their line, else spread out.
  function beats(s, items, base = 250) {
    const n = items.length, out = [];
    for (let i = 0; i < n; i++) {
      const it = items[i] || {};
      let t = null;
      if (it.at) { const w = FR.findWord(s.timeline, it.at, { after: s.start - 1, before: s.end + 1 }); if (w) t = w.start - s.start; }
      if (t === null && s.lines.length >= n && n > 1) t = s.lines[i].start_ms - s.start + (i === 0 ? base : 120);
      if (t === null) t = base + (s.duration * .72 - base) * (n > 1 ? i / (n - 1) : 0);
      // Word sync, but never let the last items arrive after ~70% of the section.
      const latest = Math.max(base, s.duration * .7 - (n - 1 - i) * 350);
      out.push(Math.max(i ? out[i - 1] + 220 : base, Math.min(t, latest, s.duration - 600)));
    }
    return out;
  }
  function kicker(s, data, at = 120) {
    if (!data.label) return null;
    const k = s.add('div', { class: 'fr-pill', html: '<span class="fr-dot"></span>', style: 'position:absolute;left:0;right:0;margin:0 auto;width:max-content;top:492px;font-size:26px;letter-spacing:.08em;text-transform:uppercase' });
    k.appendChild(document.createTextNode(data.label));
    s.reveal(k, at, { from: 'down', distance: 30 });
    return k;
  }
  const fmtNum = (v, d = {}) => (d.prefix || '') + Number(v).toLocaleString('en-US', { minimumFractionDigits: d.decimals || 0, maximumFractionDigits: d.decimals || 0 }) + (d.suffix || '');
  const items = (data, max) => (Array.isArray(data.items) ? data.items : []).slice(0, max);

  // ---------- templates ----------
  const T = {};

  // One big idea: a large icon badge in orbit, with an optional heading.
  T.hero = (s, d) => {
    kicker(s, d);
    const at = 200, beat = d.at ? offset(s, d.at) : null;
    const orbit = svg('g', {}, s.svg);
    const ring = svg('circle', { cx: 540, cy: 900, r: 330, fill: 'none', stroke: 'var(--fr-line)', 'stroke-width': 3, 'stroke-dasharray': '4 18', 'stroke-linecap': 'round' }, orbit);
    const sats = [0, 1, 2].map(i => svg('circle', { cx: 540 + 330 * Math.cos(i * 2.1), cy: 900 + 330 * Math.sin(i * 2.1), r: 12 - i * 2, fill: color(ROTATE[i]) }, orbit));
    s.draw(ring, at, { duration: 1800 });
    s.reveal(sats, at + 600, { from: 'pop', stagger: 150 });
    s.every(t => orbit.setAttribute('transform', `rotate(${(t / 120) % 360} 540 900)`));
    const b = badge(s, { x: 540, y: 900, r: 210, name: d.icon, tone: d.tone });
    showBadge(s, b, at);
    s.every(t => b.ring.setAttribute('transform', `rotate(${(-t / 60) % 360} 540 900)`));
    if (beat !== null && beat > at + 1200) s.pulse(b.wrap, beat, { scale: 1.1 });
    if (d.heading) { const h = centered(s, 'fr-display', d.heading, 1255, 'font-size:76px'); s.type(h, beat !== null ? Math.max(at + 700, beat) : at + 700); }
    (d.items || []).slice(0, 3).forEach((it, i) => {
      const angle = -2.4 + i * 1.2, x = 540 + 400 * Math.cos(angle), y = 900 + 330 * Math.sin(angle) - 40;
      const chip = s.add('div', { class: 'fr-pill', text: it.label || '', style: `position:absolute;left:${Math.round(x - 150)}px;top:${Math.round(y)}px;width:300px;justify-content:center;font-size:26px` });
      s.reveal(chip, beats(s, d.items.slice(0, 3))[i] + 400, { from: 'scale' });
    });
  };

  // Ordered steps down a connector line; each step lights up on its beat.
  T.process = (s, d) => {
    kicker(s, d);
    const list = items(d, 5), n = list.length; if (!n) return;
    const top = 640, gap = Math.min(220, 680 / Math.max(1, n - 1)), times = beats(s, list);
    const ys = list.map((_, i) => top + 40 + i * gap + (n < 4 ? 60 : 0));
    const track = svg('line', { x1: 160, y1: ys[0], x2: 160, y2: ys[n - 1], stroke: 'var(--fr-line)', 'stroke-width': 3, 'stroke-dasharray': '3 12', 'stroke-linecap': 'round', opacity: .7 }, s.svg);
    s.draw(track, 100, { duration: 900 });
    const ghosts = ys.map(y => svg('circle', { cx: 160, cy: y, r: 46, fill: 'none', stroke: 'var(--fr-line)', 'stroke-width': 3, 'stroke-dasharray': '6 8', class: 'gb' }, s.svg));
    s.reveal(ghosts, 200, { from: 'scale', scaleFrom: .5, stagger: 90 });
    list.forEach((_, i) => s.svgEl('rect', { x: 340, y: ys[i] - 16, width: 260, height: 14, rx: 7, fill: 'var(--fr-line)', opacity: .5 }));
    list.forEach((it, i) => {
      const c = color(it.tone || ROTATE[i % 3]), y = ys[i];
      if (i) { const seg = svg('line', { x1: 160, y1: ys[i - 1] + 50, x2: 160, y2: y - 50, stroke: 'var(--fr-line)', 'stroke-width': 6, 'stroke-linecap': 'round' }, s.svg); s.draw(seg, times[i] - 450, { duration: 500 }); }
      const node = svg('g', { class: 'gb' }, s.svg);
      const disc = svg('circle', { cx: 160, cy: y, r: 46, fill: 'var(--fr-surface-strong)', stroke: c, 'stroke-width': 4 }, node);
      const num = svg('text', { x: 160, y: y + 14, 'text-anchor': 'middle', 'font-family': 'Space Grotesk', 'font-weight': 700, 'font-size': 40, fill: 'var(--fr-ink)', text: String(i + 1) }, node);
      s.reveal(node, times[i], { from: 'pop' });
      s.anim(disc, { fill: ['rgba(0,0,0,0)', c], duration: 600, ease: 'outCubic' }, times[i] + 300);
      s.anim(num, { fill: ['#ffffff', '#0b0f19'], duration: 600 }, times[i] + 300);
      const ic = icon(s.svg, it.icon, { x: 275, y, size: 66, stroke: c });
      s.draw(ic.parts, times[i] + 150, { duration: 900 });
      const label = text(s, 'fr-display', it.label, `left:340px;top:${y - (it.detail ? 52 : 28)}px;width:680px;font-size:48px`);
      s.reveal(label, times[i] + 100, { from: 'left', distance: 50 });
      if (it.detail) { const det = text(s, 'fr-body', it.detail, `left:340px;top:${y + 6}px;width:680px;font-size:30px`); s.reveal(det, times[i] + 250, { from: 'left', distance: 50 }); }
    });
    const dot = svg('circle', { r: 12, cx: 160, cy: ys[0], fill: 'var(--fr-accent)', class: 'fr-glow' }, s.svg);
    s.every(t => {
      const local = t - s.start; let y = ys[0];
      for (let i = 1; i < n; i++) y = FR.lerp(y, ys[i], FR.progress(local, times[i] - 450, times[i] + 50, 'inOutCubic'));
      dot.setAttribute('cy', y.toFixed(1)); dot.setAttribute('opacity', local > times[0] ? 1 : 0);
    });
  };

  // Two options side by side with a VS divider.
  T.compare = (s, d) => {
    kicker(s, d);
    const sides = [d.left || {}, d.right || {}];
    const t0 = sides.map((side, i) => side.at ? offset(s, side.at) : (s.lines[i] ? s.lines[i].start_ms - s.start + 150 : 300 + i * 1500));
    if (t0[1] <= t0[0]) t0[1] = t0[0] + 600;
    [70, 560].forEach((x, i) => ghostCard(s, `left:${x}px;top:620px;width:450px;height:720px;border-radius:36px`, 150 + i * 120));
    const top = topLayer(s);
    sides.forEach((side, i) => {
      const x = i ? 560 : 70, cx = x + 225, tone = side.tone || (i ? 'accent' : 'accent-2');
      const card = s.add('div', { class: 'fr-card', style: `left:${x}px;top:620px;width:450px;height:720px` });
      s.reveal(card, t0[i], { from: i ? 'right' : 'left', distance: 90 });
      const b = badge(s, { x: cx, y: 770, r: 92, name: side.icon, tone, parent: top });
      showBadge(s, b, t0[i] + 200);
      const label = text(s, 'fr-display', side.label, `left:${x + 25}px;top:890px;width:400px;text-align:center;font-size:50px`);
      s.reveal(label, t0[i] + 300, { from: 'up', distance: 40 });
      (side.points || []).slice(0, 3).forEach((pt, k) => {
        const row = s.add('div', { class: 'fr-body', style: `position:absolute;left:${x + 40}px;top:${1000 + k * 105}px;width:380px;font-size:29px;line-height:1.25;color:var(--fr-ink);display:flex;gap:16px` });
        const dot = s.add('span', { style: `flex:none;width:14px;height:14px;border-radius:50%;margin-top:12px;background:${color(tone)}` }, row);
        row.appendChild(document.createTextNode(pt));
        s.reveal(row, t0[i] + 600 + k * 260, { from: 'up', distance: 30 });
      });
    });
    const vs = svg('g', { class: 'gb' }, top);
    svg('circle', { cx: 540, cy: 770, r: 46, fill: 'var(--fr-bg-2)', stroke: 'var(--fr-line)', 'stroke-width': 3 }, vs);
    svg('text', { x: 540, y: 783, 'text-anchor': 'middle', 'font-family': 'Space Grotesk', 'font-weight': 700, 'font-size': 34, fill: 'var(--fr-ink)', text: d.divider || 'VS' }, vs);
    s.reveal(vs, t0[1] - 100, { from: 'pop' });
  };

  // One big number with a progress ring and supporting chips.
  T.stat = (s, d) => {
    kicker(s, d);
    const at = d.at ? offset(s, d.at) : 300, dur = Math.min(2400, Math.max(1200, s.duration * .3));
    const frac = d.max ? FR.clamp(d.value / d.max) : 1, R = 285, C = 2 * Math.PI * R, c = color(d.tone);
    svg('circle', { cx: 540, cy: 900, r: R, fill: 'none', stroke: 'var(--fr-line)', 'stroke-width': 22 }, s.svg);
    const arc = svg('circle', { cx: 540, cy: 900, r: R, fill: 'none', stroke: c, 'stroke-width': 22, 'stroke-linecap': 'round', transform: 'rotate(-90 540 900)', 'stroke-dasharray': `0 ${C}`, class: 'fr-glow' }, s.svg);
    s.every(t => { const p = FR.progress(t, s.start + at, s.start + at + dur, 'outCubic') * frac; arc.setAttribute('stroke-dasharray', `${(C * p).toFixed(1)} ${C}`); });
    const num = centered(s, 'fr-number', '', 790, `font-size:${String(fmtNum(d.value ?? 0, d)).length > 6 ? 150 : 200}px;color:${c};text-shadow:0 0 50px var(--fr-glow)`);
    s.count(num, d.from ?? 0, d.value ?? 0, at, { duration: dur, decimals: d.decimals || 0, prefix: d.prefix || '', suffix: d.suffix || '' });
    s.reveal(num, at, { from: 'scale', scaleFrom: .7 });
    if (d.heading) { const h = centered(s, 'fr-label', d.heading, 1010, 'font-size:28px;max-width:440px;text-align:center;white-space:normal'); s.reveal(h, at + 400, { from: 'up', distance: 20 }); }
    const list = items(d, 3), times = beats(s, list, at + dur * .6);
    list.forEach((it, i) => {
      const chip = s.add('div', { class: 'fr-pill', html: '<span class="fr-dot"></span>', style: `position:absolute;top:${1240 + (list.length > 2 && i === 2 ? 80 : 0)}px;left:${list.length === 1 ? 0 : list.length === 2 ? (i ? 540 : 0) : (i === 2 ? 0 : i ? 540 : 0)}px;width:${list.length === 1 ? 1080 : 540}px;justify-content:center;font-size:26px;background:none;border:none` });
      chip.appendChild(document.createTextNode(it.label || ''));
      s.reveal(chip, times[i], { from: 'up', distance: 30 });
    });
  };

  // Animated bar chart.
  T.bars = (s, d) => {
    kicker(s, d);
    const list = items(d, 6), n = list.length; if (!n) return;
    const max = Math.max(...list.map(i => Math.abs(i.value || 0)), 1), base = 1220, h = 520, slot = 860 / n, bw = Math.min(150, slot * .62);
    const hi = d.highlight ?? list.reduce((b, it, i) => (it.value || 0) > (list[b].value || 0) ? i : b, 0);
    svg('line', { x1: 100, y1: base, x2: 980, y2: base, stroke: 'var(--fr-line)', 'stroke-width': 4 }, s.svg);
    for (let g = 1; g <= 3; g++) svg('line', { x1: 100, y1: base - h * g / 3, x2: 980, y2: base - h * g / 3, stroke: 'var(--fr-line)', 'stroke-width': 2, 'stroke-dasharray': '6 12', opacity: .6 }, s.svg);
    const times = beats(s, list);
    list.forEach((it, i) => {
      const x = 110 + slot * i + (slot - bw) / 2, bh = Math.max(8, h * Math.abs(it.value || 0) / max), c = i === hi ? 'var(--fr-accent)' : 'var(--fr-accent-2)';
      const id = `fr-bar-${++uid}`, gr = svg('linearGradient', { id, x1: 0, y1: 0, x2: 0, y2: 1 }, svg('defs', {}, s.svg));
      svg('stop', { offset: '0', 'stop-color': c }, gr); svg('stop', { offset: '1', 'stop-color': c, 'stop-opacity': '.35' }, gr);
      const bar = svg('rect', { x, y: base - bh, width: bw, height: bh, rx: Math.min(18, bw / 4), fill: `url(#${id})`, class: 'gb-bottom' }, s.svg);
      s.anim(bar, { scaleY: [0, 1], duration: 1200, ease: 'outExpo' }, times[i]);
      const val = text(s, 'fr-number', '', `left:${x - 40}px;width:${bw + 80}px;text-align:center;top:${base - bh - 74}px;font-size:${bw < 110 ? 40 : 52}px;color:${i === hi ? 'var(--fr-accent)' : 'var(--fr-ink)'}`);
      s.count(val, 0, it.value || 0, times[i], { duration: 1200, decimals: d.decimals || 0, prefix: d.prefix || '', suffix: d.suffix || '' });
      s.reveal(val, times[i] + 100, { from: 'up', distance: 20, blur: false });
      const lab = text(s, 'fr-label', it.label, `left:${x - 40}px;width:${bw + 80}px;text-align:center;top:${base + 24}px;font-size:22px;letter-spacing:.06em;white-space:normal;line-height:1.2;color:var(--fr-ink)`);
      s.reveal(lab, times[i], { from: 'down', distance: 20 });
    });
    if (d.heading) { const hd = text(s, 'fr-body', d.heading, 'left:100px;top:590px;width:880px;font-size:30px'); s.reveal(hd, 300, { from: 'left', distance: 30 }); }
  };

  // Dates or milestones along a vertical line.
  T.timeline = (s, d) => {
    kicker(s, d);
    const list = items(d, 5), n = list.length; if (!n) return;
    const top = 650, gap = Math.min(190, 640 / Math.max(1, n - 1)), times = beats(s, list);
    const ys = list.map((_, i) => top + i * gap + (n < 4 ? 70 : 20));
    const line = svg('line', { x1: 240, y1: ys[0] - 40, x2: 240, y2: ys[n - 1] + 60, stroke: 'var(--fr-line)', 'stroke-width': 5, 'stroke-linecap': 'round' }, s.svg);
    s.draw(line, 100, { duration: Math.max(900, times[n - 1] + 400), ease: 'inOutSine' });
    s.reveal(ys.map(y => svg('circle', { cx: 240, cy: y, r: 9, fill: 'var(--fr-line)', class: 'gb' }, s.svg)), 300, { from: 'pop', stagger: 120 });
    list.forEach((it, i) => {
      const y = ys[i], c = color(it.tone || (i === n - 1 ? 'accent' : 'accent-2'));
      const pulse = svg('circle', { cx: 240, cy: y, r: 30, fill: 'none', stroke: c, 'stroke-width': 3, class: 'gb' }, s.svg);
      const dot = svg('circle', { cx: 240, cy: y, r: 15, fill: c, class: 'gb fr-glow' }, s.svg);
      s.reveal(dot, times[i], { from: 'pop' });
      s.anim(pulse, { scale: [.4, 1.8], opacity: [.9, 0], duration: 1200, ease: 'outCubic' }, times[i]);
      const when = text(s, 'fr-number', it.label, `left:290px;top:${y - 44}px;font-size:58px;color:${c}`);
      s.reveal(when, times[i] + 80, { from: 'left', distance: 40 });
      if (it.detail) { const det = text(s, 'fr-body', it.detail, `left:292px;top:${y + 22}px;width:720px;font-size:30px;color:var(--fr-ink)`); s.reveal(det, times[i] + 220, { from: 'left', distance: 40 }); }
      if (it.icon) { const ic = icon(s.svg, it.icon, { x: 140, y, size: 58, stroke: c }); s.draw(ic.parts, times[i] + 200); }
    });
  };

  // A loop of stages around a circle with a travelling marker.
  T.cycle = (s, d) => {
    kicker(s, d);
    const list = items(d, 6), n = list.length; if (n < 2) return;
    const cx = 540, cy = 930, R = 300, times = beats(s, list);
    const ang = i => -Math.PI / 2 + i * 2 * Math.PI / n;
    const trackRing = svg('circle', { cx, cy, r: R, fill: 'none', stroke: 'var(--fr-line)', 'stroke-width': 3, 'stroke-dasharray': '3 14', 'stroke-linecap': 'round', opacity: .8 }, s.svg);
    s.draw(trackRing, 100, { duration: 1400 });
    s.reveal(list.map((_, i) => svg('circle', { cx: cx + R * Math.cos(ang(i)), cy: cy + R * Math.sin(ang(i)), r: 66, fill: 'none', stroke: 'var(--fr-line)', 'stroke-width': 3, 'stroke-dasharray': '6 8', class: 'gb' }, s.svg)), 250, { from: 'scale', scaleFrom: .5, stagger: 90 });
    list.forEach((it, i) => {
      const a0 = ang(i) + .3, a1 = ang(i + 1) - .3;
      const arc = svg('path', { d: `M${cx + R * Math.cos(a0)} ${cy + R * Math.sin(a0)} A${R} ${R} 0 0 1 ${cx + R * Math.cos(a1)} ${cy + R * Math.sin(a1)}`, fill: 'none', stroke: 'var(--fr-line)', 'stroke-width': 6, 'stroke-linecap': 'round' }, s.svg);
      const tip = svg('path', { d: 'M-12 -12 L6 0 L-12 12', fill: 'none', stroke: 'var(--fr-line)', 'stroke-width': 6, 'stroke-linecap': 'round', 'stroke-linejoin': 'round', transform: `translate(${cx + R * Math.cos(a1)} ${cy + R * Math.sin(a1)}) rotate(${a1 * 180 / Math.PI + 90})` }, s.svg);
      s.draw(arc, times[i] + 300, { duration: 800 });
      s.reveal(tip, times[i] + 1000, { from: 'pop', duration: 400 });
    });
    list.forEach((it, i) => {
      const x = cx + R * Math.cos(ang(i)), y = cy + R * Math.sin(ang(i));
      const b = badge(s, { x, y, r: 66, name: it.icon, tone: it.tone || ROTATE[i % 3] });
      showBadge(s, b, times[i]);
      const below = Math.sin(ang(i)) > -.2;
      const lab = text(s, 'fr-label', it.label, `left:${Math.round(x - 150)}px;width:300px;text-align:center;top:${Math.round(below ? y + 78 : y - 118)}px;font-size:25px;color:var(--fr-ink);white-space:normal;line-height:1.15`);
      s.reveal(lab, times[i] + 150, { from: below ? 'up' : 'down', distance: 20 });
    });
    if (d.heading || d.icon) {
      const h = d.heading ? centered(s, 'fr-display', d.heading, cy - 34, 'font-size:52px;max-width:330px;white-space:normal;text-align:center') : null;
      if (h) s.type(h, times[0] + 300);
    }
    const marker = svg('circle', { r: 13, fill: 'var(--fr-accent)', class: 'fr-glow' }, s.svg);
    s.every(t => { const local = t - s.start - times[n - 1] - 900; const a = ang(0) + Math.max(0, local) / 2600 * Math.PI * 2; marker.setAttribute('cx', cx + R * Math.cos(a)); marker.setAttribute('cy', cy + R * Math.sin(a)); marker.setAttribute('opacity', local > 0 ? 1 : 0); });
  };

  // A central idea with connected satellites.
  T.hub = (s, d) => {
    kicker(s, d);
    const list = items(d, 6), n = list.length, cx = 540, cy = 930, R = 335;
    const at = d.at ? offset(s, d.at) : 200;
    const times = beats(s, list, at + 900);
    const ang = i => -Math.PI / 2 + (i + (n % 2 ? 0 : .5)) * 2 * Math.PI / Math.max(1, n);
    const flows = [];
    s.reveal(list.map((_, i) => svg('circle', { cx: cx + R * Math.cos(ang(i)), cy: cy + R * Math.sin(ang(i)), r: 62, fill: 'none', stroke: 'var(--fr-line)', 'stroke-width': 3, 'stroke-dasharray': '6 8', class: 'gb' }, s.svg)), 300, { from: 'scale', scaleFrom: .5, stagger: 90 });
    list.forEach((it, i) => {
      const a = ang(i), x = cx + R * Math.cos(a), y = cy + R * Math.sin(a);
      const ln = svg('line', { x1: cx + 140 * Math.cos(a), y1: cy + 140 * Math.sin(a), x2: x - 70 * Math.cos(a), y2: y - 70 * Math.sin(a), stroke: 'var(--fr-line)', 'stroke-width': 5, 'stroke-dasharray': '2 12', 'stroke-linecap': 'round' }, s.svg);
      s.draw(ln, times[i] - 300, { duration: 600 });
      const p = svg('circle', { r: 7, fill: color(it.tone || ROTATE[i % 3]) }, s.svg); flows.push({ p, a, t: times[i] });
      const b = badge(s, { x, y, r: 62, name: it.icon, tone: it.tone || ROTATE[i % 3] });
      showBadge(s, b, times[i]);
      const below = Math.sin(a) > -.3;
      const lab = text(s, 'fr-label', it.label, `left:${Math.round(x - 140)}px;width:280px;text-align:center;top:${Math.round(below ? y + 74 : y - 112)}px;font-size:24px;color:var(--fr-ink);white-space:normal;line-height:1.15`);
      s.reveal(lab, times[i] + 150, { from: below ? 'up' : 'down', distance: 20 });
    });
    const center = badge(s, { x: cx, y: cy, r: 135, name: d.icon, tone: d.tone });
    showBadge(s, center, at);
    s.every(t => flows.forEach(f => { const k = ((t - s.start - f.t) / 1400) % 1; const r = 145 + (R - 215) * (k < 0 ? 0 : k); f.p.setAttribute('cx', cx + r * Math.cos(f.a)); f.p.setAttribute('cy', cy + r * Math.sin(f.a)); f.p.setAttribute('opacity', t - s.start > f.t ? (1 - k).toFixed(2) : 0); }));
    if (d.heading) { const h = centered(s, 'fr-display', d.heading, 1300, 'font-size:44px'); s.reveal(h, at + 500, { from: 'up', distance: 30 }); }
  };

  // Key points as cards that slide in.
  T.list = (s, d) => {
    kicker(s, d);
    const list = items(d, 4), n = list.length; if (!n) return;
    const h = Math.min(190, (720 - (n - 1) * 26) / n), top = 600 + (720 - n * h - (n - 1) * 26) / 2 + 20, times = beats(s, list);
    list.forEach((_, i) => ghostCard(s, `left:90px;top:${top + i * (h + 26)}px;width:900px;height:${h}px`, 150 + i * 90));
    const layer = topLayer(s);
    list.forEach((it, i) => {
      const y = top + i * (h + 26), tone = it.tone || ROTATE[i % 3];
      const card = s.add('div', { class: 'fr-card', style: `left:90px;top:${y}px;width:900px;height:${h}px;border-radius:30px` });
      s.reveal(card, times[i], { from: 'right', distance: 160 });
      const b = badge(s, { x: 185, y: y + h / 2, r: Math.min(56, h * .32), name: it.icon, tone, parent: layer });
      showBadge(s, b, times[i] + 150);
      const label = text(s, 'fr-display', it.label, `left:270px;top:${y + h / 2 - (it.detail ? 50 : 26)}px;width:690px;font-size:44px`);
      s.reveal(label, times[i] + 200, { from: 'right', distance: 50 });
      if (it.detail) { const det = text(s, 'fr-body', it.detail, `left:270px;top:${y + h / 2 + 4}px;width:690px;font-size:28px;line-height:1.25`); s.reveal(det, times[i] + 320, { from: 'right', distance: 50 }); }
    });
  };

  // Cause → effect chain with drawn arrows.
  T.chain = (s, d) => {
    kicker(s, d);
    const list = items(d, 4), n = list.length; if (!n) return;
    const box = 150, gap = Math.min(120, (760 - n * box) / Math.max(1, n - 1)), top = 610 + (780 - n * box - (n - 1) * gap) / 2, times = beats(s, list);
    list.forEach((_, i) => ghostCard(s, `left:150px;top:${top + i * (box + gap)}px;width:780px;height:${box}px;border-radius:28px`, 150 + i * 90));
    const layer = topLayer(s);
    list.forEach((it, i) => {
      const y = top + i * (box + gap), tone = it.tone || (i === n - 1 ? 'accent' : 'accent-2');
      if (i) {
        const ay0 = y - gap + 14, ay1 = y - 14;
        const shaft = svg('line', { x1: 540, y1: ay0, x2: 540, y2: ay1, stroke: color(tone), 'stroke-width': 7, 'stroke-linecap': 'round' }, s.svg);
        const head = svg('path', { d: `M520 ${ay1 - 18} L540 ${ay1} L560 ${ay1 - 18}`, fill: 'none', stroke: color(tone), 'stroke-width': 7, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' }, s.svg);
        s.draw(shaft, times[i] - 450, { duration: 450 });
        s.reveal(head, times[i] - 60, { from: 'pop', duration: 300 });
      }
      const card = s.add('div', { class: 'fr-card', style: `left:150px;top:${y}px;width:780px;height:${box}px;border-radius:28px;${i === n - 1 ? 'border-color:' + color(tone) : ''}` });
      s.reveal(card, times[i], { from: 'scale', scaleFrom: .85 });
      const ic = icon(layer, it.icon, { x: 240, y: y + box / 2, size: 70, stroke: color(tone) });
      s.draw(ic.parts, times[i] + 150);
      const label = text(s, 'fr-display', it.label, `left:310px;top:${y + box / 2 - (it.detail ? 46 : 26)}px;width:590px;font-size:44px`);
      s.reveal(label, times[i] + 150, { from: 'up', distance: 30 });
      if (it.detail) { const det = text(s, 'fr-body', it.detail, `left:310px;top:${y + box / 2 + 6}px;width:590px;font-size:27px`); s.reveal(det, times[i] + 260, { from: 'up', distance: 30 }); }
    });
  };

  // A short quotation in editorial serif.
  T.quote = (s, d) => {
    kicker(s, d);
    const at = d.at ? offset(s, d.at) : 250;
    const mark = text(s, 'fr-serif', '“', 'left:80px;top:430px;font-size:420px;line-height:1;color:var(--fr-accent);opacity:.9');
    s.reveal(mark, at, { from: 'scale', scaleFrom: .5 });
    const q = text(s, 'fr-serif', d.quote || d.heading || '', `left:110px;top:720px;width:860px;font-size:${(d.quote || '').length > 90 ? 58 : 70}px;line-height:1.12`);
    s.type(q, at + 250, { stagger: 55 });
    if (d.author) {
      const rule = s.add('div', { style: 'position:absolute;left:114px;top:1250px;height:4px;width:80px;background:var(--fr-accent);border-radius:4px' });
      const who = text(s, 'fr-label', d.author, 'left:214px;top:1234px;font-size:28px');
      s.reveal([rule, who], at + 1400, { from: 'left', distance: 40, stagger: 120 });
    }
  };

  // Area-true circles comparing magnitudes.
  T.sizes = (s, d) => {
    kicker(s, d);
    const list = items(d, 5), n = list.length; if (!n) return;
    const max = Math.max(...list.map(i => Math.abs(i.value || 0)), 1), maxD = Math.min(460, 900 / n * 1.6), base = 1200, times = beats(s, list);
    const ds = list.map(it => Math.max(18, maxD * Math.sqrt(Math.abs(it.value || 0) / max)));
    const total = ds.reduce((a, b) => a + b, 0) + (n - 1) * 30, scale = Math.min(1, 940 / total);
    let x = 540 - (total * scale) / 2;
    const baseLine = svg('line', { x1: 80, y1: base + 2, x2: 1000, y2: base + 2, stroke: 'var(--fr-line)', 'stroke-width': 4, 'stroke-linecap': 'round' }, s.svg);
    s.draw(baseLine, 100, { duration: 900 });
    list.forEach((it, i) => {
      const dd = ds[i] * scale, cx = x + dd / 2, cy = base - dd / 2, c = color(it.tone || ROTATE[i % 3]);
      const circ = svg('circle', { cx, cy, r: dd / 2, fill: c, 'fill-opacity': .22, stroke: c, 'stroke-width': 4, class: 'gb-bottom' }, s.svg);
      s.anim(circ, { scale: [0, 1], duration: 1100, ease: 'outBack(1.3)' }, times[i]);
      if (it.icon && dd > 90) { const ic = icon(s.svg, it.icon, { x: cx, y: cy, size: Math.min(110, dd * .45), stroke: c }); s.draw(ic.parts, times[i] + 300); }
      const lab = text(s, 'fr-label', it.label, `left:${Math.round(cx - 110)}px;width:220px;text-align:center;top:${base + 22}px;font-size:22px;color:var(--fr-ink);white-space:normal;line-height:1.15`);
      s.reveal(lab, times[i] + 200, { from: 'up', distance: 20 });
      if (it.value !== undefined) { const v = text(s, 'fr-number', fmtNum(it.value, d), `left:${Math.round(cx - 120)}px;width:240px;text-align:center;top:${Math.round(base - dd - 64)}px;font-size:42px;color:${c}`); s.reveal(v, times[i] + 400, { from: 'up', distance: 20 }); }
      x += dd + 30 * scale;
    });
  };

  // Escape hatch: plan-supplied code using the scene API.
  T.custom = (s, d, def) => { new Function('s', 'data', 'FR', def.code || '')(s, d, FR); };

  // ---------- plan → movie ----------
  const DIRS = { right: [1500, 0], left: [-1500, 0], below: [0, 2300], above: [0, -2300] };
  function fromPlan(plan, durationMs) {
    const movie = FR.movie({ durationMs, theme: plan.theme || 'midnight', palette: plan.palette, thread: plan.thread ?? true, seed: plan.seed || 7, music: plan.music });
    const placed = []; let anchor = null; let prevId = null;
    const R = FR.rng(plan.seed || 7);
    (plan.scenes || []).forEach((sc, i) => {
      const id = sc.id || `s${i + 1}`;
      let at;
      if (i > 0 && sc.placement === 'inside') at = { inside: prevId, x: 540, y: 925, scale: .22 };
      else {
        let x = 0, y = 0;
        if (anchor) {
          const dir = DIRS[sc.placement] || DIRS[['right', 'below', 'right', 'above'][i % 4]];
          const jitter = dir[0] ? [0, R.range(-280, 280)] : [R.range(-220, 220), 0];
          x = anchor.x + dir[0] + jitter[0]; y = anchor.y + dir[1] + jitter[1];
          for (let k = 0; k < 12 && placed.some(p => Math.abs(p.x - x) < 1350 && Math.abs(p.y - y) < 2150); k++) { x += dir[0] || 0; y += dir[1] || 0; }
        }
        at = { x, y };
        anchor = { x, y }; placed.push(anchor);
      }
      const type = sc.transition || (at.inside ? 'dive' : ['glide', 'glide', 'zoom'][i % 3]);
      movie.scene({
        id, cue: sc.cue, at, transition: { type },
        build(s) {
          const fn = T[sc.template] || T.hero;
          fn(s, sc.data || {}, sc);
        },
      });
      prevId = id;
    });
    return movie;
  }

  FR.templates = T;
  FR.icon = icon;
  FR.badge = badge;
  FR.fromPlan = fromPlan;
})(window);
