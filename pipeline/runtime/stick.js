/* Wide (1920x1080) stick figure kit: views timed to spoken words, posable characters and props.
 * Every drawing is a pure function of time. pipeline/stick.py builds the page and defines
 * window.STICK = { timeline, music }. inspect() turns STICK.check on, which removes idle motion so held views can be measured. */
const INK = '#2b2a33', PAPER = '#fffdf6', GROUND = 800;
// Vertical exports load stick_tall.js, which reframes these views.
const TALL = STICK.timeline.video.height > STICK.timeline.video.width, ART_W = TALL ? 1080 : 1920, ART_H = TALL ? 1380 : 930, PAGE_H = TALL ? 1920 : 1080;
const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const mix = (a, b, p) => a + (b - a) * p;
const mixP = (a, b, p) => a.map((v, i) => mix(v, b[i], p));
const smooth = p => { p = clamp(p); return p * p * (3 - 2 * p); };
const back = p => { p = clamp(p) - 1; return 1 + 2.4 * p * p * p + 1.4 * p * p; };
const wave = (t, speed = 1, size = 1) => STICK.check ? 0 : Math.sin(t * speed * Math.PI * 2) * size;
const n = v => (Math.round(v * 10) / 10).toString();
const P = l => l.map(p => n(p[0]) + ',' + n(p[1])).join(' ');

// ---------- shapes ----------
const line = (l, w = 9, c = INK) => `<polyline points="${P(l)}" fill="none" stroke="${c}" stroke-width="${n(w)}" stroke-linecap="round" stroke-linejoin="round"/>`;
const dash = (l, w, c, gap = 20) => `<polyline points="${P(l)}" fill="none" stroke="${c}" stroke-width="${n(w)}" stroke-dasharray="${gap}" stroke-linecap="round"/>`;
const poly = (l, fill, w = 7, c = INK) => `<polygon points="${P(l)}" fill="${fill}" stroke="${w ? c : 'none'}" stroke-width="${n(w)}" stroke-linejoin="round"/>`;
const circ = (x, y, r, fill, w = 7, c = INK) => `<circle cx="${n(x)}" cy="${n(y)}" r="${n(Math.max(0, r))}" fill="${fill}" stroke="${w ? c : 'none'}" stroke-width="${n(w)}"/>`;
const oval = (x, y, rx, ry, fill, w = 7, c = INK) => `<ellipse cx="${n(x)}" cy="${n(y)}" rx="${n(rx)}" ry="${n(ry)}" fill="${fill}" stroke="${w ? c : 'none'}" stroke-width="${n(w)}"/>`;
const box = (x, y, w, h, fill, r = 14, sw = 7, c = INK) => `<rect x="${n(x)}" y="${n(y)}" width="${n(Math.max(0, w))}" height="${n(Math.max(0, h))}" rx="${r}" fill="${fill}" stroke="${sw ? c : 'none'}" stroke-width="${n(sw)}"/>`;
const bend = (a, b, c, w = 7, col = INK) => `<path d="M${P([a])} Q${P([b])} ${P([c])}" fill="none" stroke="${col}" stroke-width="${n(w)}" stroke-linecap="round"/>`;
const text = (x, y, s, size = 48, c = INK, anchor = 'middle') => `<text x="${n(x)}" y="${n(y)}" font-family="'FS Headline',Arial,sans-serif" font-weight="700" font-size="${n(size)}" fill="${c}" text-anchor="${anchor}">${s}</text>`;
const grp = (inner, tf = '', o = 1) => o <= 0 ? '' : `<g${tf ? ` transform="${tf}"` : ''}${o < 1 ? ` opacity="${o.toFixed(3)}"` : ''}>${inner}</g>`;
/** Place a drawing made around 0,0. */
const put = (x, y, inner, k = 1, deg = 0, o = 1) => k <= .001 ? '' : grp(inner, `translate(${n(x)} ${n(y)}) rotate(${n(deg)}) scale(${k.toFixed(4)})`, o);
/** Camera: zoom in on x,y. */
const cam = (z, x, y, inner) => grp(inner, `translate(960 465) scale(${z.toFixed(4)}) translate(${n(-x)} ${n(-y)})`);

// ---------- characters ----------
function limb(a, b, l, side) {
  let dx = b[0] - a[0], dy = b[1] - a[1]; const d = Math.hypot(dx, dy) || 1, r = Math.min(d, l * 1.99); dx /= d; dy /= d;
  const h = Math.sqrt(Math.max(0, l * l - r * r / 4)) * side;
  return [a, [a[0] + dx * r / 2 - dy * h, a[1] + dy * r / 2 + dx * h], [a[0] + dx * r, a[1] + dy * r]];
}
const CAST = {
  maya: { h: 430, shirt: '#ef7d63', hair: 'bun' },
  bit: { h: 390, shirt: '#58b8c9', robot: true },
  guard: { h: 500, shirt: '#3f5f9e', hair: 'cap' },
  sneak: { h: 460, shirt: '#6b4f8a', hair: 'hat', coat: true },
  dev: { h: 440, shirt: '#8fb369', hair: 'curls' },
};
/* o: x, y (ground), k (scale), f (facing 1/-1), go (distance walked), w (walk weight), lean (degrees), up (jump),
 * A / B: back and front hand as [forward, down] from the shoulder in body heights, or { at: [x, y] }.
 * face: { look, brow (-1 sad..1 angry), smile (-1..1), open (0..1), shut }. Returns { svg, hand, head }. */
function fig(who, o) {
  const c = CAST[who], H = c.h * (o.k || 1), f = o.f || 1, w = o.w || 0, y = o.y ?? GROUND, x = o.x, st = .13 * H, go = o.go || 0;
  const a = (o.lean || 0) * f * Math.PI / 180, u = [Math.sin(a), -Math.cos(a)], v = [Math.cos(a), Math.sin(a)];
  const from = (p, du, dv) => [p[0] + (u[0] * du + v[0] * dv) * H, p[1] + (u[1] * du + v[1] * dv) * H];
  const lift = o.up || 0, hip = [x, y - lift - H * (o.hip ?? .405) - Math.abs(Math.sin(go / st * Math.PI / 2)) * .012 * H * w];
  const neck = from(hip, .27, 0), sh = from(hip, .24, 0), F = o.face || {}, look = (F.look ?? 1) * f, lw = H * .028, sw = H * .015;
  const legs = [0, .5].map((off, i) => {
    const p = (((go / (4 * st) + off) % 1) + 1) % 1;
    const gx = p < .5 ? st - 4 * st * p : -st + 4 * st * (p - .5), gy = p < .5 ? 0 : Math.sin((p - .5) * 2 * Math.PI) * .07 * H;
    const s = o.feet ? o.feet[i] : [i ? .06 : -.06, 0];
    return limb(hip, [x + mix(s[0] * H, gx, w) * f, y - lift - mix(s[1] * H, gy, w)], .208 * H, -f);
  });
  const arm = h => limb(sh, Array.isArray(h) ? [sh[0] + h[0] * H * f, sh[1] + h[1] * H] : h.at, .175 * H, f);
  const A = arm(o.A || [-.11, .315]), B = arm(o.B || [.12, .315]);
  const foot = l => line(l, lw) + line([l[2], [l[2][0] + .045 * H * f, l[2][1]]], lw);
  let s = line(A, lw) + (o.inA ? o.inA(A[2]) : '') + legs.map(foot).join('');
  if (c.robot) s += line([hip, neck], lw) + poly([from(neck, -.01, -.1), from(neck, -.01, .1), from(hip, -.01, .085), from(hip, -.01, -.085)], c.shirt, sw) + circ(...from(hip, .13, .02 * f), H * .026, '#ffd166', sw * .7);
  else if (c.coat) s += poly([from(neck, 0, -.075), from(neck, 0, .075), from(hip, -.17, .15), from(hip, -.17, -.15)], c.shirt, sw) + line([from(neck, -.02, .01 * f), from(hip, -.16, .03 * f)], sw * .8);
  else s += poly([from(neck, 0, -.07), from(neck, 0, .07), from(hip, -.03, .075), from(hip, -.03, -.075)], c.shirt, sw);
  if (who === 'guard') s += circ(...from(neck, -.08, .035 * f), H * .018, '#ffd166', sw * .6) + line([from(hip, 0, -.075), from(hip, 0, .075)], sw * 1.6, '#23324f');
  const r = .112 * H, head = from(neck, c.robot ? .12 : .125, .01 * f), q = (dx, dy) => [head[0] + dx * r, head[1] + dy * r];
  let hd = line([neck, head], lw);
  if (c.robot) {
    hd += line([q(0, -.8), q(wave(o.t || 0, .8, .08), -1.75)], sw) + circ(...q(wave(o.t || 0, .8, .08), -1.85), r * .17, o.light || '#ffd166', sw * .7);
    hd += box(head[0] - r * 1.3, head[1] - r * .95, r * 2.6, r * 1.9, '#d7eef1', r * .4, sw) + box(head[0] - r * (1.02 - .1 * look), head[1] - r * .66, r * 2.04, r * 1.3, '#23324f', r * .28, 0);
    const col = o.eyes || '#7df3e1', blink = F.shut ? .12 : 1;
    for (const e of [-.42, .42]) hd += oval(...q(e + .16 * look, -.12), r * .17, r * .24 * blink, col, 0);
    const m = F.smile ?? .6; hd += F.open ? oval(...q(.16 * look, .38), r * .2, r * .16 * F.open, col, 0) : bend(q(-.25 + .16 * look, .36 - .06 * m), q(.16 * look, .36 + .2 * m), q(.25 + .16 * look, .36 - .06 * m), r * .09, col);
  } else {
    if (c.hair === 'bun') hd += circ(...q(-.75 * f, -.95), r * .42, '#5a3b2e', sw);
    if (c.hair === 'curls') for (const e of [-.85, -.45, 0, .45, .85]) hd += circ(...q(e, -.55 - .42 * Math.cos(e * 1.4)), r * .36, '#c98b3c', sw);
    hd += circ(head[0], head[1], r, PAPER, sw * 1.25);
    if (c.hair === 'bun') hd += `<path d="M${P([q(-.98, .1)])} Q${P([q(-1.05, -1.1)])} ${P([q(0, -1.04)])} Q${P([q(1.05, -1.05)])} ${P([q(.97, -.12)])} Q${P([q(.4 * f, -.72)])} ${P([q(-.98, .1)])}Z" fill="#5a3b2e" stroke="${INK}" stroke-width="${n(sw)}"/>`;
    if (c.hair === 'cap') hd += `<path d="M${P([q(-1.02, -.3)])} Q${P([q(-1.2, -1.45)])} ${P([q(0, -1.4)])} Q${P([q(1.2, -1.45)])} ${P([q(1.02, -.3)])}Z" fill="#2f4877" stroke="${INK}" stroke-width="${n(sw)}"/>` + line([q(-1 * f, -.3), q(1.6 * f, -.26)], r * .2) + circ(...q(.25 * f, -.85), r * .17, '#ffd166', sw * .6);
    if (c.hair === 'hat') hd += poly([q(-.82, -.6), q(-.62, -1.75), q(.62, -1.75), q(.82, -.6)], '#3b2d50', sw) + line([q(-.8, -.78), q(.8, -.78)], r * .17, '#c94f4f') + line([q(-1.7, -.5), q(1.7, -.5)], r * .2) + poly([q(-.95, -.32), q(.95, -.32), q(.97, .18), q(-.97, .18)], '#3b2d50', 0);
    const ec = c.hair === 'hat' ? PAPER : INK;
    for (const e of [-.3, .34]) {
      const p = q(e + .27 * look, -.05);
      hd += F.shut ? bend([p[0] - r * .15, p[1]], [p[0], p[1] + r * .16], [p[0] + r * .15, p[1]], sw * .8, ec) : circ(p[0], p[1], r * .105, ec, 0);
      if (F.brow !== undefined && c.hair !== 'hat') { const d = (e < 0 ? 1 : -1) * F.brow * .13; hd += line([[p[0] - r * .2, p[1] - r * (.36 + d)], [p[0] + r * .2, p[1] - r * (.36 - d)]], sw * .85); }
    }
    if (who === 'guard') hd += bend(q(-.28 + .3 * look, .4), q(.3 * look, .16), q(.28 + .3 * look, .4), r * .2);
    const m = F.smile ?? .4, my = who === 'guard' ? .6 : .46;
    hd += F.open ? oval(...q(.29 * look, my), r * .16, r * .22 * F.open, '#7a3b3b', sw * .6) : bend(q(-.27 + .29 * look, my - .06 * m), q(.29 * look, my + .26 * m), q(.27 + .29 * look, my - .06 * m), sw * .9);
  }
  s += grp(hd, o.nod ? `rotate(${n(o.nod)} ${n(neck[0])} ${n(neck[1])})` : '') + (o.inB ? o.inB(B[2]) : '') + line(B, lw);
  return { svg: s, hand: B[2], handA: A[2], head };
}
const shadow = (x, w = 90, y = GROUND) => oval(x, y + 6, w, 13, 'rgba(43,42,51,.13)', 0);
/** A character with a ground shadow. */
const who = (name, o) => shadow(o.x, 80 * (o.k || 1), o.y ?? GROUND) + fig(name, o).svg;
/** Walk from x0 to x1 between view seconds a and b: spread the result into fig options. */
const walk = (t, a, b, x0, x1) => { const p = clamp((t - a) / (b - a)); return { x: mix(x0, x1, p), go: Math.abs(x1 - x0) * p, w: Math.min(smooth(p * 8), smooth((1 - p) * 8)) }; };

// ---------- props, drawn around 0,0 ----------
const paper = (lines = 4, w = 120, h = 150, fill = PAPER) => box(-w / 2, -h / 2, w, h, fill, 8, 6) + Array.from({ length: lines }, (_, i) => line([[-w * .32, -h * .28 + i * h * .18], [w * (i % 2 ? .18 : .32), -h * .28 + i * h * .18]], 5, '#a9a7b3')).join('');
const note = (s1, s2 = '') => box(-150, -95, 300, 190, '#ffe9a8', 8, 7) + text(0, s2 ? -12 : 14, s1, 44, '#a23b3b') + (s2 ? text(0, 48, s2, 44, '#a23b3b') : '');
const folder = (c = '#f4c15d', w = 170) => poly([[-w / 2, -55], [-w * .12, -55], [-w * .02, -35], [w / 2, -35], [w / 2, 60], [-w / 2, 60]], c, 7);
const parcel = (label, c = '#e9c79b', w = 190, h = 110) => box(-w / 2, -h / 2, w, h, c, 10, 7) + text(0, 14, label, 38);
const tick = (r = 46, c = '#4f9d69') => circ(0, 0, r, c, 7) + line([[-r * .42, 0], [-r * .1, r * .34], [r * .45, -r * .34]], r * .2, PAPER);
const cross = (r = 46, c = '#cf5050') => circ(0, 0, r, c, 7) + line([[-r * .35, -r * .35], [r * .35, r * .35]], r * .2, PAPER) + line([[r * .35, -r * .35], [-r * .35, r * .35]], r * .2, PAPER);
const pause = (r = 46, c = '#e9a23b') => circ(0, 0, r, c, 7) + line([[-r * .22, -r * .34], [-r * .22, r * .34]], r * .22, PAPER) + line([[r * .22, -r * .34], [r * .22, r * .34]], r * .22, PAPER);
const lock = (c = '#ffd166') => `<path d="M-30 -10 V-42 A30 30 0 0 1 30 -42 V-10" fill="none" stroke="${INK}" stroke-width="12"/>` + box(-48, -12, 96, 78, c, 12, 7) + circ(0, 20, 9, INK, 0) + line([[0, 22], [0, 42]], 7);
const shield = (c = '#5b86cf') => `<path d="M0 -90 Q45 -62 82 -64 Q86 40 0 96 Q-86 40 -82 -64 Q-45 -62 0 -90Z" fill="${c}" stroke="${INK}" stroke-width="9" stroke-linejoin="round"/>`;
const glass = () => line([[34, 34], [82, 88]], 18) + circ(0, 0, 48, 'rgba(190,226,240,.55)', 10);
const browser = (w, h, inner = '', title = '', bar = '#dfe3ee') => box(-w / 2, -h / 2, w, h, PAPER, 18, 8) + `<path d="M${-w / 2} ${-h / 2 + 62} V${-h / 2 + 18} Q${-w / 2} ${-h / 2} ${-w / 2 + 18} ${-h / 2} H${w / 2 - 18} Q${w / 2} ${-h / 2} ${w / 2} ${-h / 2 + 18} V${-h / 2 + 62}Z" fill="${bar}" stroke="${INK}" stroke-width="8"/>`
  + ['#ef7d63', '#ffd166', '#8fb369'].map((c, i) => circ(-w / 2 + 36 + i * 34, -h / 2 + 32, 10, c, 4)).join('') + (title ? text(20, -h / 2 + 44, title, 32) : '') + inner;
const bubble = (w, h, inner, tail = -1) => poly([[tail * w * .2, h / 2 - 6], [tail * w * .38, h / 2 + 62], [tail * w * .02, h / 2 - 6]], PAPER, 7) + box(-w / 2, -h / 2, w, h, PAPER, 34, 7) + line([[tail * w * .185, h / 2], [tail * w * .035, h / 2]], 12, PAPER) + inner;
const desk = (w = 520) => box(-w / 2, -24, w, 26, '#c99b6d', 8, 7) + line([[-w * .42, 4], [-w * .42, 190]], 13) + line([[w * .42, 4], [w * .42, 190]], 13);
const laptop = (glow = '#bfe6ee') => poly([[-95, 0], [95, 0], [118, 22], [-118, 22]], '#c9ccd8', 7) + box(-92, -128, 184, 128, '#454b63', 10, 7) + box(-78, -114, 156, 100, glow, 5, 0);
const plant = () => [-34, -12, 14, 36].map((x, i) => bend([0, -40], [x * .4, -120], [x * 1.5, -150 - (i % 2) * 34], 12, '#5f9467')).join('') + poly([[-42, -46], [42, -46], [30, 40], [-30, 40]], '#d98a5f', 7);
const gear = (r, deg, c = '#aab2c8') => put(0, 0, Array.from({ length: 8 }, (_, i) => put(0, 0, box(-r * .2, -r * 1.28, r * .4, r * .5, c, 4, 6), 1, i * 45)).join('') + circ(0, 0, r, c, 7) + circ(0, 0, r * .36, PAPER, 7), 1, deg);

// ---------- places ----------
const wall = (c, floor, y = GROUND - 30) => box(-900, -600, 3800, y + 600, c, 0, 0) + box(-900, y, 3800, 900, floor, 0, 0) + line([[-900, y], [2900, y]], 6);
const office = () => wall('#dcebe7', '#c7b299') + box(1180, 130, 420, 330, '#bfe0f2', 12, 9) + line([[1390, 130], [1390, 460]], 8) + line([[1180, 295], [1600, 295]], 8) + put(1740, 740, plant(), 1.3) + box(240, 190, 250, 22, '#b98a62', 4, 6) + [0, 1, 2, 3].map(i => box(262 + i * 46, 100 + (i % 2) * 14, 36, 88 - (i % 2) * 14, ['#ef7d63', '#58b8c9', '#ffd166', '#8fb369'][i], 4, 6)).join('');
const den = () => wall('#655b86', '#8d82a9') + [[300, 200], [1500, 160]].map(p => box(p[0], p[1], 220, 160, '#7a709c', 8, 6)).join('') + poly([[960, -40], [700, 770], [1220, 770]], 'rgba(255,225,150,.10)', 0);
const web = (c = '#d9e4f5') => box(-900, -600, 3800, 2600, c, 0, 0) + Array.from({ length: 21 }, (_, i) => line([[-900 + i * 180, -600], [-900 + i * 180, 2000]], 3, 'rgba(70,90,140,.13)')).join('') + Array.from({ length: 13 }, (_, i) => line([[-900, -500 + i * 180], [2900, -500 + i * 180]], 3, 'rgba(70,90,140,.13)')).join('');
/** Checkpoint: the guard's booth and a barrier whose arm rises with open 0..1. */
const gate = (open = 0, x = 1120) => wall('#e8e4f1', '#bdb7cc') + box(x + 40, 300, 330, 470, '#8fa6d6', 10, 8) + box(x + 84, 400, 242, 180, '#d7eef1', 8, 7) + poly([[x, 300], [x + 205, 200], [x + 410, 300]], '#5570a8', 8) + barrier(x - 90, open);
const barrier = (x, open) => put(x, 610, Array.from({ length: 6 }, (_, i) => box(-70 * (i + 1), -15, 70, 30, i % 2 ? PAPER : '#cf5050', 3, 6)).join(''), 1, open * 78) + box(x - 24, 580, 48, 216, '#6d7390', 8, 7) + circ(x, 610, 15, '#ffd166', 6);

// ---------- views ----------
const VIEWS = [], FAILED = [], CUES = STICK.timeline.cues;
const plain = s => s.toLowerCase().replace(/[^\p{L}\p{N}]/gu, '');
// Recorded word times when the voice provides them, otherwise an estimate from word lengths.
const WORDS = CUES.flatMap(c => { if (c.words && c.words.length) return c.words.flatMap(w => w.text.split(/\s+/).map(p => ({ w: plain(p), t: w.start_ms, cue: c.id }))).filter(w => w.w); const l = c.text.split(/\s+/), total = l.reduce((a, w) => a + w.length + 1, 0); let k = 0; return l.map(w => { const t = c.start_ms + (c.end_ms - c.start_ms) * .92 * k / total; k += w.length + 1; return { w: plain(w), t, cue: c.id }; }); });
function spoken(phrase, from, to) {
  const want = phrase.split(/\s+/).map(plain);
  const i = WORDS.findIndex((w, k) => w.t >= from - 1 && w.t < to && want.every((p, j) => WORDS[k + j] && WORDS[k + j].w === p));
  if (i < 0) throw new Error(`"${phrase}" is not spoken in this view.`);
  return WORDS[i].t;
}
/** Start a view at 'line_id' or 'line_id@phrase'. draw(v) returns SVG; v.on('phrase', seconds) eases 0..1 from that word. */
function view(at, draw, sounds = {}) {
  const [id, phrase] = at.split('@'), cue = CUES.find(c => c.id === id);
  try {
    if (!cue) throw new Error(`there is no spoken line ${id}.`);
    VIEWS.push({ at, draw, sounds, start: phrase ? spoken(phrase, cue.start_ms, cue.end_ms) - 40 : VIEWS.length ? cue.start_ms - 120 : 0 });
  } catch (problem) { FAILED.push(`${at}: ${problem.message}`); }
}
function finish() {
  const total = STICK.timeline.video.duration_ms;
  if (TALL && !STICK.native) FAILED.push(...unframed());
  VIEWS.forEach((v, i) => { v.end = VIEWS[i + 1] ? VIEWS[i + 1].start : total; if (v.end <= v.start) FAILED.push(`${v.at}: is out of order; views must follow the narration.`); });
  if (FAILED.length || !VIEWS.length) throw new Error(FAILED.join('\n') || 'There are no views.');
  document.body.insertAdjacentHTML('afterbegin', `<svg id="stage" viewBox="0 0 ${ART_W} ${PAGE_H}" width="${ART_W}" height="${PAGE_H}"><defs><filter id="boil" x="0" y="0" width="${ART_W}" height="${ART_H}" filterUnits="userSpaceOnUse"><feTurbulence id="grain" type="fractalNoise" baseFrequency=".013" numOctaves="1" seed="1"/><feDisplacementMap in="SourceGraphic" scale="7" xChannelSelector="R" yChannelSelector="G"/></filter><clipPath id="frame"><rect width="${ART_W}" height="${ART_H}"/></clipPath></defs><g clip-path="url(#frame)"><g id="art" filter="url(#boil)"></g></g><rect y="${ART_H}" width="${ART_W}" height="${PAGE_H - ART_H}" fill="${PAPER}"/><line x1="0" x2="${ART_W}" y1="${ART_H}" y2="${ART_H}" stroke="${INK}" stroke-width="7"/>${TALL ? '<g id="heading"></g>' : ''}</svg>`);
  const art = document.getElementById('art'), grain = document.getElementById('grain');
  const drawAt = ms => {
    const v = [...VIEWS].reverse().find(x => x.start <= ms + .5) || VIEWS[0], t = (ms - v.start) / 1000, d = (v.end - v.start) / 1000;
    const at = phrase => (spoken(phrase, v.start, v.end) - v.start) / 1000;
    const ctx = { t, d, at, on: (phrase, s = .4, wait = 0) => smooth((t - at(phrase) - wait) / s), pop: (phrase, wait = 0) => t < at(phrase) + wait ? 0 : back((t - at(phrase) - wait) / .35), after: (a, s = .4) => smooth((t - a) / s) };
    const z = STICK.check ? 1 : 1 + .022 * t / d + .02 * (1 - smooth(t / .28));
    return TALL ? framed(v, z, v.draw(ctx)) : cam(z, 960, ART_H / 2, v.draw(ctx));
  };
  window.animation = {
    durationMs: total,
    renderAt(ms) { grain.setAttribute('seed', String(1 + Math.floor(ms / 170) % 4)); art.innerHTML = drawAt(ms); if (TALL) document.getElementById('heading').innerHTML = heading(ms); },
    soundEvents: () => [{ kind: 'music', mood: STICK.music }, ...VIEWS.flatMap(v => [
      ...(v.sounds.scene ? [{ kind: 'scene', t: v.start }, { kind: 'whoosh', t: Math.max(0, v.start - 250), ms: 600, strength: .35 }] : []),
      ...(v.sounds.pops || []).map(p => ({ kind: 'pop', t: spoken(p, v.start, v.end), strength: .5 }))])],
    /** Views as {at, start, end, still, from, clipped, error}: the longest hold in ms, ignoring idle motion, and labels that leave the picture. */
    inspect() {
      const clipped = ms => {
        art.innerHTML = drawAt(ms);
        return [...art.querySelectorAll('text')].filter(e => { const r = e.getBoundingClientRect(); return r.width > 8 && (r.left < -8 || r.right > ART_W + 8 || r.top < (TALL ? HEADING_END : -8) || r.bottom > ART_H + 8); }).map(e => e.textContent);
      };
      STICK.check = true;
      const report = VIEWS.map(v => {
        let last = '', since = v.start, still = 0, from = v.start, error = '', off = [];
        try {
          (v.sounds.pops || []).forEach(p => spoken(p, v.start, v.end));
          for (let ms = v.start; ms < v.end; ms += 100) {
            const now = drawAt(ms);
            if (/NaN|undefined/.test(now)) throw new Error(`draws an undefined value at ${ms - v.start} ms.`);
            if (now !== last) { last = now; since = ms; } else if (ms - since > still) { still = ms - since; from = since; }
          }
          const late = clipped(mix(v.start, v.end, .95));  // a label that is only sliding past is fine
          off = [...new Set(clipped(mix(v.start, v.end, .5)).filter(label => late.includes(label)))];
        } catch (problem) { error = problem.message; }
        return { error, at: v.at, start: v.start, end: v.end, still, from: from - v.start, clipped: off };
      });
      STICK.check = false;
      return report;
    },
  };
}
