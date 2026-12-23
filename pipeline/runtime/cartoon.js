/* REFERENCE
PICTURE. x 0 to 1080, y 0 to 870, with y pointing down. Characters stand with their feet at y 740 to 840.
A standing adult is about 440 tall, a kid 330, both at k 1. So at k 1 and y 790 an adult's head is near y 400.

view('<line id>', v => place('<place id>', { zoom: 1.2, x: 600, y: 450 }, drawing, drawing), { scene: true, pops: ['<phrase>'] });
v.t is seconds since the view started and v.d is its length. v.on('phrase', seconds, wait) goes 0 to 1 from the moment a phrase is spoken.
v.pop('phrase', wait) is the same with a bounce. v.after(second, seconds) goes 0 to 1 from a time in the view. v.at('phrase') is the second it is spoken.

place(id, camera, ...drawings)  Every view is one place() with everything drawn inside it. camera: { zoom 1 to 2.4, x, y: the point to centre on, shake 0 to 1, tint: 'rgba(...)' }.
  Later drawings cover earlier ones. Painted places have empty floor or sky for the characters; look at the supplied pictures to see where the floor, doors and windows are.

CHARACTERS. Add them to CAST in helpers, then draw them with act('<name>', options).
CAST.name = { kind, build, skin, outfit, color, trim, sash, pants, hair, hairColor, hat, hatColor, beard, beardColor, glasses, wings }
  kind: 'person' (default), 'robot', 'bird', 'monster' (a big shy beast like a bull; horns: true), 'animal' (ears: 'pointy', 'floppy' or 'round'; mane: true)
     or 'shadow' (a floating dark spirit about 270 tall with glowing eyes, for ghosts, curses, plagues and evil; horns: true; color, trim is the glow)
  build: 'kid', 'adult', 'elder', 'big'      outfit: 'tunic', 'robe', 'shirt', 'suit', 'dress', 'armor', 'coat'
  hair: 'short', 'curls', 'long', 'bun', 'spiky', 'sides', 'none'      hat: 'crown', 'helmet', 'cap', 'wizard', 'band', 'tophat', 'hood'      beard: 'short', 'long', 'curly', 'mustache'
act(name, {
  x, y, k: size, flip: true to mirror (then L is on the right), r: lean in degrees, squash: 1 (0.8 flat, 1.1 stretched), hop: pixels off the ground,
  mood: 'happy', 'joy', 'sad', 'angry', 'scared', 'shocked', 'smug', 'bored', 'proud', 'pained', 'sleepy' or 'calm',
  look: 'left', 'right', 'up', 'down', 'us' or [x, y] from -1 to 1,   talk: true while the character speaks,   tilt: head tilt in degrees,
  L, R: the hands on the left and right of the picture. A pose name or [x, y] in pixels from the feet, before k is applied, or { at: [x, y] } to touch a point in the picture.
     poses: 'down', 'hip', 'out', 'up', 'wave', 'front', 'chest', 'chin', 'nose', 'head', 'low', 'high'.   reach('down', 'up', v.on('phrase')) moves from one pose to another.
  LH, RH: 'fist', 'open', 'point', 'thumb', 'two'
  inL, inR: what a hand holds: a prop name, or { prop: 'name', k, r, ...prop options }
  mark: 'sweat', 'question', 'heart', 'alert', 'bulb', 'zzz', 'note' or 'star', or { show: 'question', k: v.pop('phrase'), side: 'left' or 'right' }  a sign beside the head that follows it. Never place one of these near a head by hand.
  into: 'gold', 'stone' or 'ice' with turned: 0 to 1 changes the whole character into that material,
  wings: { open: 0 to 1, flap: true, bare: 0 to 1 loses the feathers }  for a person whose cast entry has wings: true
  fly: true for birds and winged people in the air })
...walk(v, from second, to second, x0, x1) gives x and steps, for example act('mia', { ...walk(v, .2, 1.4, -120, 500), y: 800 }).
A bird, monster or animal uses x, y, k, flip, r, hop, squash, mood, look, talk, fly and the walk options. bare: true plucks a bird. A monster also has L, R, inL and inR.

PROPS. prop('<name>', x, y, { k, r, ...options }). Every prop also takes into: 'gold', 'stone' or 'ice' with turned: 0 to 1, for example
  inR: { prop: 'chicken', into: 'gold', turned: v.on('metal') }. Show such a change on the thing itself, never with a star or rays alone.
  on: what stands on top of it, in the right place whatever the sizes. A name, { prop: 'name', x: sideways, k, lift: pixels above, ...options }, { draw: yourDrawing, k, lift }, or a list. It can carry more:
  prop('table', 540, 820, { k: 1.2, on: { prop: 'chest', open: .2, on: { prop: 'cactus', k: .9, lift: 150 * (1 - v.on('on top')) } } }). Sizes are never multiplied. What stands on a chest tilts with its lid.
  topOf('chest', x, y, k) is the point in the middle of its top. Use it for a hand: L: { at: topOf('chest', 540, 800, 1.2) }. The character must stand close enough to reach it, beside the thing and not in front of it.
  If the line names a thing that is not listed, draw that thing from SHAPES. Never stand in a different object for it.
  Standing, with x, y at the foot: 'throne', 'table', 'chest' (open 0 to 1), 'boat', 'tree', 'rock', 'fire', 'sign' (text), 'door' (open 0 to 1), 'candle' (out 0 to 1), 'column', 'grave' (text), 'cage', 'ladder', 'barrel', 'cannon', 'desk', 'laptop', 'house'
  Held or floating, with x, y at the middle or grip: 'scroll' (open 0 to 1), 'plan', 'book', 'letter', 'spear', 'sword', 'staff', 'torch', 'hammer', 'cup' (color), 'chicken', 'bread', 'fish', 'branch', 'cactus', 'bag', 'case', 'coin', 'key', 'crown', 'ball', 'flag', 'flower', 'phone', 'lens', 'marshmallow' (toast 0 to 1, bite), 'apple', 'feather', 'heart', 'star', 'bulb', 'question', 'alert', 'zzz', 'note', 'gear', 'lock' (open 0 to 1), 'cloud', 'sun', 'moon', 'bolt', 'box' (text)
bubble(x, y, 'one to four words', tail: -1 or 1)      label(x, y, 'words', size)

EFFECTS, driven by p from 0 to 1, nothing at 0 or 1: dust(p, x, y, k), splash(p, x, y, k), shine(p, x, y, k) stays while p is 1 and is always behind everything else, hit(p, x, y, k), feathers(p, x, y, k), rush(x, y, k, degrees) speed lines behind something moving right; turn them by 90 for a fall.
MOTION: mix(a, b, p), mixP([x, y], [x, y], p), arc(p, [x, y], [x, y], height) a thrown or falling path, bob(speed, size) a small idle movement, clamp(v, 0, 1).
SHAPES for your own props: P('svg path', fill, line width, line color), C(x, y, radius, fill), E(x, y, rx, ry, fill), put(x, y, drawing, k, degrees, opacity). Outlines are drawn for you.
END */
const INK = '#2b1820', LW = 8;
const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
const mix = (a, b, p) => a + (b - a) * p;
const mixP = (a, b, p) => a.map((v, i) => mix(v, b[i], p));
const smooth = p => { p = clamp(p); return p * p * (3 - 2 * p); };
const back = p => { p = clamp(p) - 1; return 1 + 2.7 * p ** 3 + 1.7 * p * p; };
const rand = i => { const x = Math.sin(i * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
const bob = (speed = 1, size = 8) => STICK.check ? 0 : Math.sin(NOW * speed * Math.PI * 2) * size;
const arc = (p, a, b, height = 200) => [mix(a[0], b[0], p), mix(a[1], b[1], p) - 4 * height * p * (1 - p)];
const n = v => { if (!Number.isFinite(+v)) throw new Error('a position or size is missing or is not a number.'); return Math.round(v * 100) / 100; };
const xml = s => String(s).replace(/&(?!\w+;)/g, '&amp;').replace(/</g, '&lt;');

// ---------- shapes ----------
const put = (x, y, inner, k = 1, r = 0, o = 1) => o <= 0 || !k ? '' : `<g transform="translate(${n(x)} ${n(y)}) rotate(${n(r)}) scale(${n(k)})"${o < 1 ? ` opacity="${n(o)}"` : ''}>${inner}</g>`;
const G = (x, y, inner, { r = 0, k = 1, sx = k, sy = k, o = 1 } = {}) => `<g transform="translate(${n(x)} ${n(y)}) rotate(${n(r)}) scale(${n(sx)} ${n(sy)})"${o < 1 ? ` opacity="${n(o)}"` : ''}>${inner}</g>`;
const P = (d, fill = 'none', w = LW, stroke = INK) => `<path d="${d}" fill="${fill}" stroke="${stroke}" stroke-width="${n(w)}" stroke-linejoin="round" stroke-linecap="round"/>`;
const C = (x, y, r, fill = 'none', w = LW, stroke = INK) => `<circle cx="${n(x)}" cy="${n(y)}" r="${n(Math.max(0, r))}" fill="${fill}" stroke="${stroke}" stroke-width="${n(w)}"/>`;
const E = (x, y, rx, ry, fill = 'none', w = LW, stroke = INK) => `<ellipse cx="${n(x)}" cy="${n(y)}" rx="${n(rx)}" ry="${n(ry)}" fill="${fill}" stroke="${stroke}" stroke-width="${n(w)}"/>`;
const shade = (d, o = .17) => `<path d="${d}" fill="#5a2340" opacity="${o}"/>`;
const label = (x, y, words, size = 52, color = INK) => `<text x="${n(x)}" y="${n(y)}" text-anchor="middle" font-family="'FS Headline',Arial,sans-serif" font-weight="700" font-size="${n(size)}" fill="${color}">${xml(words)}</text>`;
const tube = (d, w, color) => P(d, 'none', w + LW * 1.9) + P(d, 'none', w, color);
/** One outline around many overlapping circles: hair, beards, dust, clouds. */
const blob = (list, color, line = '') => list.map(c => C(c[0], c[1], c[2], INK, LW * 1.9)).join('') + list.map(c => C(c[0], c[1], c[2], color, 0)).join('')
  + (line ? list.map(([x, y, r]) => P(`M${n(x - r * .45)} ${n(y + r * .1)}A${n(r * .5)} ${n(r * .5)} 0 0 1 ${n(x + r * .4)} ${n(y - r * .2)}`, 'none', 4, line)).join('') : '');
const shadowAt = (x, y, rx) => `<ellipse cx="${n(x)}" cy="${n(y + 4)}" rx="${n(rx)}" ry="${n(rx * .17)}" fill="#4a2338" opacity=".28"/>`;

// ---------- faces ----------
const LOOKS = { left: [-1, 0], right: [1, 0], up: [.2, -1], down: [.1, 1], us: [0, 0] };
const MOODS = {  // eyes, brow angle (-1 worried to 1 angry), brow height, mouth
  happy: ['dot', 0, 0, 'smile'], joy: ['happy', -.4, -7, 'grin'], sad: ['dot', -1, -2, 'frown'], angry: ['dot', 1.1, 3, 'flat'], scared: ['wide', -.8, -13, 'oh'], shocked: ['wide', 0, -14, 'oh'],
  smug: ['dot', .5, 0, 'grin'], bored: ['dot', .2, 5, 'flat'], proud: ['happy', -.2, -5, 'smile'], pained: ['shut', -.8, 0, 'frown'], sleepy: ['shut', 0, 0, 'flat'], calm: ['dot', 0, 0, 'flat'] };
const seed = name => [...name].reduce((a, c) => a + c.charCodeAt(0), 0);
function face(name, o) {
  if (o.mood && !MOODS[o.mood]) throw new Error(`there is no mood '${o.mood}'; use ${Object.keys(MOODS).join(', ')}.`);
  const [e, brow, lift, m] = MOODS[o.mood || 'calm'], look = typeof o.look === 'string' ? LOOKS[o.look] : o.look || [0, 0];
  if (!look) throw new Error(`there is no look '${o.look}'; use ${Object.keys(LOOKS).join(', ')} or [x, y].`);
  const blink = !STICK.check && e === 'dot' && (NOW + seed(name) * .37) % 3.4 < .13;
  return { eyes: blink ? 'shut' : o.eyes || e, brow: o.brow ?? brow, lift, mouth: o.talk && (STICK.check || Math.floor(NOW * 6) % 2) ? 'talk' : o.mouth || m, look: [clamp(look[0], -1, 1), clamp(look[1], -1, 1)] };
}
function eyes(kind, x, y, gap, look, k = 1) {
  const both = f => f(x - gap, y) + f(x + gap, y);
  if (kind === 'wide') return both((a, b) => C(a, b, 19 * k, '#fffaf0', 6) + C(a + look[0] * 9 * k, b + look[1] * 9 * k, 6.5 * k, INK, 0));
  if (kind === 'happy') return both((a, b) => P(`M${n(a - 12 * k)} ${n(b + 4)}Q${n(a)} ${n(b - 13 * k)} ${n(a + 12 * k)} ${n(b + 4)}`, 'none', 7));
  if (kind === 'shut') return both((a, b) => P(`M${n(a - 12 * k)} ${n(b - 2)}Q${n(a)} ${n(b + 9 * k)} ${n(a + 12 * k)} ${n(b - 2)}`, 'none', 7));
  if (kind === 'wink') return P(`M${n(x - gap - 13)} ${n(y - 7)}L${n(x - gap + 9)} ${n(y)}L${n(x - gap - 13)} ${n(y + 7)}`, 'none', 7) + E(x + gap, y, 8 * k, 10 * k, INK, 0);
  return both((a, b) => E(a + look[0] * 4, b + look[1] * 4, 8 * k, 10 * k, INK, 0));
}
function mouth(kind, x, y) {
  const at = d => put(x, y, d);
  if (kind === 'smile') return at(P('M-18 -4Q0 13 18 -4', 'none', 6));
  if (kind === 'frown') return at(P('M-17 7Q0 -9 17 7', 'none', 6));
  if (kind === 'grin') return at(P('M-28 -9Q0 -3 28 -9Q22 23 0 23Q-22 23 -28 -9Z', '#fffaf0', 6) + P('M-23 6Q0 12 23 6', 'none', 4));
  if (kind === 'talk') return at(P('M-17 -5Q0 -11 17 -5Q13 20 0 20Q-13 20 -17 -5Z', '#7c2434', 6) + E(0, 13, 8, 5, '#e07a74', 0));
  if (kind === 'oh') return at(E(0, 4, 9, 12, '#7c2434', 6));
  if (kind === 'chew') return at(P('M-13 3Q-4 -6 3 3T15 1', 'none', 6));
  return at(P('M-15 0L15 1', 'none', 6));
}
const brows = (x, y, gap, turn, w, color) => P(`M${n(x - gap - 14)} ${n(y + turn * -8)}L${n(x - gap + 14)} ${n(y + turn * 8)}M${n(x + gap + 14)} ${n(y + turn * -8)}L${n(x + gap - 14)} ${n(y + turn * 8)}`, 'none', w, color);

// ---------- people ----------
const CAST = {};
const BUILDS = { kid: { leg: 62, bh: 100, w: 35, bw: 50, head: 1.08, arm: 13 }, adult: { leg: 92, bh: 178, w: 50, bw: 58, head: 1, arm: 16 }, elder: { leg: 84, bh: 184, w: 50, bw: 60, head: 1, arm: 16 }, big: { leg: 72, bh: 206, w: 68, bw: 92, head: 1.05, arm: 20 } };
// Hands as [outwards, down] from the shoulder, in arm lengths.
const POSES = { down: [.22, .92], hip: [.36, .56], out: [.98, -.02], up: [.4, -.94], wave: [.62, -.72], front: [.62, .3], chest: [-.2, .42], chin: [-.28, .04], nose: [-.16, -.2], head: [.36, -.84], low: [.6, .82], high: [.72, -.86] };
const reach = (a, b, p) => ({ a, b, p });
let MISSED = false;  // a hand was sent to a point its arm cannot reach
function handAt(pose, side, shoulder, len, o) {
  if (pose && pose.a !== undefined) {
    const before = MISSED, from = handAt(pose.a, side, shoulder, len, o); if (pose.p > 0) MISSED = before;
    const kept = MISSED, to = handAt(pose.b, side, shoulder, len, o); if (pose.p < 1) MISSED = kept;
    return mixP(from, to, pose.p);
  }
  if (Array.isArray(pose)) return pose;
  if (typeof pose === 'object' && pose && pose.at) {  // a point in the picture; an arm never stretches far past its length
    const k = o.k || 1, a = -(o.r || 0) * Math.PI / 180, dx = (pose.at[0] - o.x) / k, dy = (pose.at[1] - o.y + (o.hop || 0)) / k;
    const p = [(dx * Math.cos(a) - dy * Math.sin(a)) * (o.flip ? -1 : 1), dx * Math.sin(a) + dy * Math.cos(a)], far = Math.hypot(p[0] - shoulder[0], p[1] - shoulder[1]), max = len * 1.45;
    if (far > max * 1.12) MISSED = true;
    return far > max ? mixP(shoulder, p, max / far) : p;
  }
  const q = POSES[pose || 'down']; if (!q) throw new Error(`there is no pose '${pose}'; use ${Object.keys(POSES).join(', ')}.`);
  const past = o.wide && q[1] < -.5 ? 1.4 : 1;  // a kid's raised hand clears the big head
  return [shoulder[0] + side * q[0] * len * past, shoulder[1] + q[1] * len];
}
function limb(a, b, bendBy, w, color) {
  const dx = b[0] - a[0], dy = b[1] - a[1], d = Math.hypot(dx, dy) || 1;
  return tube(`M${n(a[0])} ${n(a[1])}Q${n((a[0] + b[0]) / 2 - dy / d * bendBy)} ${n((a[1] + b[1]) / 2 + dx / d * bendBy)} ${n(b[0])} ${n(b[1])}`, w, color);
}
function hand(p, kind, skin, angle, k) {
  const finger = (a, len, w = 11) => limb([0, 0], [Math.sin(a) * len, -Math.cos(a) * len], 0, w, skin), palm = C(0, 0, 16, skin), turn = angle * 180 / Math.PI + 90;
  if (kind === 'point') return G(p[0], p[1], finger(0, 44, 12) + palm + P('M-4 3L6 3', 'none', 4), { r: turn, k });
  if (kind === 'open') return G(p[0], p[1], finger(-.75, 31) + finger(-.2, 36) + finger(.3, 35) + finger(1.3, 27) + C(0, 0, 16, skin, LW, skin), { r: clamp(((turn + 540) % 360) - 180, -100, 100) * .8, k });
  if (kind === 'thumb') return G(p[0], p[1], finger(-.1, 36, 14) + `<rect x="-17" y="-13" width="36" height="31" rx="12" fill="${skin}" stroke="${INK}" stroke-width="${LW}"/>` + P('M4 -4L17 -4M4 5L16 5', 'none', 4), { k });
  if (kind === 'two') return G(p[0], p[1], finger(-.3, 46, 12) + finger(.3, 46, 12) + palm + P('M-4 3L6 3', 'none', 4), { k });
  return G(p[0], p[1], palm + P('M-5 -6L-5 5M4 -6L4 5', 'none', 4), { k });
}
const holds = (item, p) => !item ? '' : typeof item === 'string' ? prop(item, p[0], p[1]) : prop(item.prop, p[0], p[1], item);

const FEATHER = 'M0 0C24 26 26 84 5 122C2 128 -4 128 -7 122C-26 84 -22 26 0 0Z';
function wing(side, y, { open = 1, flap = false, bare = 0 }, k) {
  const spine = q => [245 * Math.sin(q * 1.25), -120 * Math.sin(q * 2.5)], beat = flap ? bob(1.6, 14) - 4 : 0;
  let out = '';
  for (let i = 8; i >= 0; i--) { const q = .1 + i / 8 * .9, [a, b] = spine(q); if (i / 8 < 1.05 - bare * 1.15) out += G(a, b, P(FEATHER, i % 2 ? '#fff8e8' : '#f2e4cd', 7) + P('M0 12L-1 96', 'none', 4, '#b9a78f'), { r: mix(8, -62, q), k: mix(.72, 1.12, q) }); }
  const l = 'M' + Array.from({ length: 9 }, (_, i) => spine(i / 8).map(n).join(' ')).join('L');
  out += P(l, 'none', 24) + P(l, 'none', 10, '#c08a4e');
  if (bare > .4) for (let i = 0; i < 5; i++) { const [a, b] = spine(.25 + i * .17), len = 44 * clamp(bare * 1.8 - .7 - i * .12); if (len) out += tube(`M${n(a)} ${n(b + 4)}L${n(a)} ${n(b + 6 + len)}`, 7, '#f6d77c'); }
  return G(side * 16, y, out, { r: side * mix(62, beat, open), sx: side * mix(.45, 1, open) * k, sy: mix(.75, 1, open) * k });
}
const HAIR = {
  short: c => P('M-70 2C-88 -106 88 -106 70 2Q62 -30 44 -36Q0 -24 -48 -40Q-64 -28 -70 2Z', c),
  curls: c => blob([[-66, -30, 23], [-52, -58, 28], [-20, -76, 31], [16, -80, 32], [50, -62, 28], [67, -32, 22], [-8, -52, 20], [24, -52, 19]], c, 'rgba(255,220,180,.35)'),
  long: c => P('M-70 6C-90 -110 90 -110 70 6Q58 -34 34 -46Q-10 -18 -56 -28Q-68 -16 -70 6Z', c), bun: c => HAIR.long(c),
  spiky: c => P('M-72 4Q-100 -14 -98 -34L-76 -34Q-96 -64 -82 -82L-56 -70Q-60 -100 -38 -114L-18 -86Q2 -112 30 -112L28 -84Q58 -98 78 -80L62 -60Q90 -54 94 -30L72 -28L70 4Q54 -34 20 -34Q-30 -26 -50 -36Q-66 -22 -72 0Z', c),
  sides: c => blob([[-68, -28, 17], [-74, -8, 14], [68, -28, 17], [74, -8, 14]], c), none: () => '' };
const HATS = {
  crown: () => P('M-62 -40L-74 -112L-36 -78L0 -124L36 -78L74 -112L62 -40Q0 -58 -62 -40Z', '#f0bd48') + C(0, -72, 8, '#c4473c', 5) + C(-40, -64, 6, '#3f7f86', 5) + C(40, -64, 6, '#3f7f86', 5),
  helmet: c => P('M-60 -78Q-40 -138 18 -136Q74 -128 82 -74L48 -44Q10 -70 -36 -50Z', c || '#c4473c') + P('M-72 26C-86 -110 86 -110 72 26L54 28Q58 -18 46 -34Q0 -52 -46 -34Q-58 -18 -54 28Z', '#c9924a') + P('M-58 -52Q0 -76 58 -52', 'none', 5, '#8a5a2a'),
  cap: c => P('M-70 -26C-84 -112 84 -112 70 -26Q0 -50 -70 -26Z', c || '#3f7f86') + P('M-8 -40Q54 -56 104 -30Q60 -18 -8 -26Z', c || '#3f7f86'),
  wizard: c => P('M-98 -30Q-50 -56 -44 -70L10 -190L46 -66Q56 -52 98 -30Q0 -4 -98 -30Z', c || '#4b4a8c') + P('M-46 -62Q0 -44 46 -64', 'none', 10, '#f0bd48'),
  band: c => P('M-68 -38Q0 -56 68 -38L68 -22Q0 -40 -68 -22Z', c || '#b5473a', 7), tophat: c => P('M-54 -44L-60 -150Q0 -166 60 -150L54 -44Z', c || '#33272f') + P('M-94 -40Q0 -64 94 -40Q0 -14 -94 -40Z', c || '#33272f') + P('M-55 -66Q0 -80 55 -66', 'none', 12, '#c4473c'),
  hood: c => P('M-84 70C-110 -130 110 -130 84 70L58 60Q74 -40 40 -56Q0 -72 -40 -56Q-74 -40 -58 60Z', c || '#4a5a4c') };
const BEARDS = {
  short: c => P('M-66 0C-70 52 -40 84 0 84C40 84 70 52 66 0C52 24 28 20 0 24C-28 20 -52 24 -66 0Z', c), curly: c => blob([[-52, 34, 22], [-34, 58, 24], [0, 70, 26], [34, 58, 24], [52, 34, 22], [-20, 82, 18], [20, 82, 18]], c, 'rgba(255,220,220,.25)'),
  long: c => P('M-66 6C-74 60 -58 118 -34 142Q-26 128 -20 146Q-8 176 2 178Q12 172 20 146Q28 128 36 142C60 118 74 60 66 6C52 34 28 22 0 24C-28 22 -52 34 -66 6Z', c) + P('M-22 88Q-16 108 -20 124M20 86Q16 104 20 122M0 98Q4 122 1 146', 'none', 5, 'rgba(43,24,32,.35)'), mustache: () => '' };
const pick = (table, key, what) => { if (key && !table[key]) throw new Error(`there is no ${what} '${key}'; use ${Object.keys(table).join(', ')}.`); return table[key]; };

function person(name, c, o) {
  const B = pick(BUILDS, c.build || 'adult', 'build'), f = face(name, o), skin = c.skin || '#e9a878', color = c.color || '#4f86a8', trim = c.trim || '#f3e6c8', hc = c.hairColor || (c.build === 'elder' ? '#c9c3bd' : '#5b3a2a'), outfit = c.outfit || 'shirt';
  if (!['tunic', 'robe', 'shirt', 'suit', 'dress', 'armor', 'coat'].includes(outfit)) throw new Error(`there is no outfit '${outfit}'.`);
  const sh = -B.leg - B.bh, len = B.bh * (c.build === 'kid' ? .86 : .74), long = outfit === 'robe' ? 20 : outfit === 'dress' ? 46 : outfit === 'coat' ? 52 : B.leg, bw = B.bw * (outfit === 'robe' ? 1.32 : outfit === 'dress' ? 1.4 : 1), w = B.w;
  const pants = c.pants || (outfit === 'suit' ? color : '#4a4658'), bare = ['tunic', 'dress', 'armor'].includes(outfit), step = o.step || 0, sleeve = ['tunic', 'dress'].includes(outfit) ? skin : outfit === 'armor' ? trim : color, sash = c.sash || '';
  const foot = side => { const x = side * Math.min(bw, B.bw) * .44, up = Math.max(0, side * step) * 16 + (o.fly ? 6 + side * 5 : 0); return (outfit === 'robe' ? '' : limb([x, -B.leg - 4], [x, -8 - up], side * 3, bare ? 14 : 22, bare ? skin : pants)) + put(x, -up, P('M-18 0Q-19 -21 0 -21Q24 -19 26 0Z', '#6b3d2c')); };
  const body = `M${-w} ${sh}Q0 ${sh - 15} ${w} ${sh}Q${n(bw * 1.04)} ${n(mix(sh, -long, .55))} ${n(bw)} ${-long}Q0 ${-long + 16} ${n(-bw)} ${-long}Q${n(-bw * 1.04)} ${n(mix(sh, -long, .55))} ${-w} ${sh}Z`, mid = mix(sh, -long, .62);
  const front = {
    tunic: () => P(`M${n(-bw + 2)} ${-long - 14}Q0 ${-long + 2} ${n(bw - 2)} ${-long - 14}`, 'none', 11, trim) + P(`M${n(-w * 1.15)} ${n(mid)}Q0 ${n(mid + 12)} ${n(w * 1.15)} ${n(mid)}`, 'none', 10, '#8a5130'), dress: () => front.tunic(),
    robe: () => (sash ? P(`M${w} ${sh}Q${n(w * .55)} ${sh - 10} ${n(w * .2)} ${sh - 9}Q-10 ${n(sh + 96)} ${n(-w * 1.24)} ${n(sh + 176)}L${n(-w * 1.3)} ${n(sh + 232)}Q20 ${n(sh + 160)} ${n(w * 1.18)} ${n(sh + 118)}Z`, sash) + P(`M${n(w * .6)} ${sh + 6}Q14 ${sh + 96} -56 ${sh + 192}`, 'none', 5, 'rgba(43,24,32,.4)') : P(`M${n(-w * 1.15)} ${n(mid - 14)}Q0 ${n(mid)} ${n(w * 1.15)} ${n(mid - 14)}`, 'none', 11, trim)) + P('M22 -22L24 -92M-14 -20L-16 -74M48 -28L44 -84', 'none', 5, 'rgba(43,24,32,.25)'),
    shirt: () => P(`M-16 ${sh - 6}Q0 ${sh + 16} 16 ${sh - 6}`, trim, 6), suit: () => P(`M-20 ${sh - 7}L0 ${n(sh + B.bh * .55)}L20 ${sh - 7}Z`, '#fffaf0', 6) + P(`M-7 ${sh + 4}L7 ${sh + 4}L9 ${n(sh + B.bh * .42)}L0 ${n(sh + B.bh * .52)}L-9 ${n(sh + B.bh * .42)}Z`, trim, 5),
    armor: () => P(`M${-w + 4} ${sh + 4}Q0 ${sh + 22} ${w - 4} ${sh + 4}L${w - 8} ${n(mid)}Q0 ${n(mid + 16)} ${-w + 8} ${n(mid)}Z`, '#c9924a') + P(`M0 ${sh + 16}L0 ${n(mid)}M-32 ${sh + 48}Q-16 ${sh + 60} 0 ${sh + 48}Q16 ${sh + 60} 32 ${sh + 48}`, 'none', 5, '#8a5a2a') + P(`M${n(-bw + 2)} ${-long - 12}Q0 ${-long + 4} ${n(bw - 2)} ${-long - 12}`, 'none', 11, '#e8b64a'),
    coat: () => P(`M-18 ${sh - 7}L0 ${sh + 44}L18 ${sh - 7}Z`, trim, 6) + P(`M0 ${sh + 44}L0 ${-long + 4}M16 ${n(mid)}L34 ${n(mid)}`, 'none', 5, 'rgba(43,24,32,.5)') };
  const [lx, ly] = [f.look[0] * 14, f.look[1] * 11], hat = pick(HATS, c.hat, 'hat'), hair = pick(HAIR, c.hair || 'short', 'hair'), beard = pick(BEARDS, c.beard, 'beard'), bc = c.beardColor || hc, cover = c.hat && !['band', 'crown'].includes(c.hat);
  const muzzle = c.beard && c.beard !== 'mustache' ? E(lx, 47 + ly, 26, 17, c.beard === 'curly' ? skin : bc, 0) : '';
  const stache = c.beard === 'mustache' ? P(`M${n(lx)} ${n(28 + ly)}q-20 -10 -40 10q24 8 40 -2q16 10 40 2q-20 -20 -40 -10Z`, bc, 5) : c.beard === 'long' ? P(`M${n(lx - 30)} ${n(42 + ly)}q20 -14 30 -5q12 -9 30 5`, 'none', 13, bc) + '' : '';
  const long2 = c.hair === 'long' ? P('M-72 -20C-92 40 -88 90 -70 104L70 104C88 90 92 40 72 -20Z', hc) : c.hair === 'bun' ? C(0, -92, 27, hc) : '';
  const cheeks = c.beard ? '' : E(lx - 41, 27 + ly, 13, 8, 'rgba(217,100,79,.42)', 0) + E(lx + 41, 27 + ly, 13, 8, 'rgba(217,100,79,.42)', 0);
  const head = C(-70 - lx * .25, 4, 14, skin) + C(70 - lx * .25, 4, 14, skin) + `<g class="face" data-name="${xml(name)}">${P('M-70 -10C-74 -78 74 -78 70 -10C72 50 38 73 0 73C-38 73 -72 50 -70 -10Z', skin)}</g>` + shade('M-66 -8C-70 46 -36 69 0 69C24 69 46 60 57 42C20 56 -34 42 -44 -30Z', .12) + cheeks
    + (beard && c.beard !== 'mustache' ? put(lx * .5, ly * .5, beard(bc)) : '') + eyes(f.eyes, lx, 2 + ly, 27, f.look) + brows(lx, -26 + ly + f.lift, 28, f.brow, c.build === 'elder' ? 13 : 9, c.build === 'elder' ? '#8f8886' : INK)
    + P(`M${n(lx * 1.5 - 3)} ${n(8 + ly)}Q${n(lx * 1.6 + 12)} ${n(19 + ly)} ${n(lx * 1.5 - 4)} ${n(22 + ly)}`, 'none', 6) + (c.glasses ? C(lx - 27, 2 + ly, 23, 'rgba(255,255,255,.25)', 6) + C(lx + 27, 2 + ly, 23, 'rgba(255,255,255,.25)', 6) + P(`M${n(lx - 4)} ${n(ly)}L${n(lx + 4)} ${n(ly)}`, 'none', 6) : '')
    + muzzle + stache + mouth(f.mouth, lx, 43 + ly + (c.beard === 'mustache' ? 8 : 0)) + (cover ? '' : hair(hc)) + (hat ? hat(c.hatColor) : '');
  const arm = (side, pose, kind, item) => {
    const s = [side * (w - 4), sh + 20], h = handAt(pose, side, s, len, { ...o, wide: c.build === 'kid' }), a = Math.atan2(h[1] - s[1], h[0] - s[0]), down = h[1] > s[1] ? 1 : -1;
    return holds(item, h) + limb(s, h, -side * down * (Math.hypot(h[0] - s[0], h[1] - s[1]) > len * .95 ? 3 : len * .17), B.arm, sleeve) + hand(h, kind || 'fist', skin, a, B.arm / 15);
  };
  const wings = c.wings && o.wings !== false ? { open: .1, ...o.wings } : null, wk = c.build === 'kid' ? 1 : 1.12;
  return (wings ? wing(-1, sh + 44, wings, wk) + wing(1, sh + 44, wings, wk) : '') + G(0, sh - 60 * B.head, long2, { r: o.tilt || 0, k: B.head }) + foot(-1) + foot(1) + P(body, color) + shade(`M${-w + 3} ${sh + 4}Q${n(-bw)} ${n(mix(sh, -long, .55))} ${n(-bw + 4)} ${-long - 2}Q${n(-bw * .6)} ${-long + 6} ${n(-bw * .3)} ${-long + 6}Q${n(-bw * .55)} ${n(mix(sh, -long, .5))} ${n(-w * .5)} ${sh - 4}Z`) + front[outfit]()
    + (wings ? P(`M${n(-w * .8)} ${sh - 2}L${n(w * .7)} ${n(sh + 58)}M${n(w * .8)} ${sh - 2}L${n(-w * .7)} ${n(sh + 58)}`, 'none', 7, '#8a5130') : '')
    + G(0, sh - 60 * B.head, head, { r: o.tilt || 0, k: B.head }) + arm(-1, o.L, o.LH, o.inL) + arm(1, o.R, o.RH, o.inR);
}

// ---------- everyone else ----------
function robot(name, c, o) {
  const f = face(name, o), color = c.color || '#58b8c9', step = o.step || 0, glow = c.trim || '#7df3e1', lx = f.look[0] * 9, ly = f.look[1] * 7, len = 122;
  const leg = side => { const up = Math.max(0, side * step) * 16; return limb([side * 30, -70], [side * 30, -12 - up], 0, 14, '#8d95a5') + put(side * 30, -up, P('M-26 0Q-26 -24 0 -24Q26 -24 26 0Z', color)); };
  const e = f.eyes === 'happy' || f.eyes === 'shut' ? x => P(`M${n(x - 11)} ${n(ly - 4)}q11 ${f.eyes === 'happy' ? -14 : 12} 22 0`, 'none', 7, glow) : x => E(x, ly - 6, f.eyes === 'wide' ? 14 : 10, f.eyes === 'wide' ? 17 : 13, glow, 0);
  const lip = f.mouth === 'talk' || f.mouth === 'oh' ? E(lx, ly + 24, 10, 8, glow, 0) : P(`M${n(lx - 15)} ${n(ly + 23)}q15 ${{ frown: -12, flat: 0 }[f.mouth] ?? 12} 30 0`, 'none', 6, glow);
  const head = P('M0 -64L0 -96', 'none', 9) + C(0, -102, 11, '#ffd166') + P('M-74 -56Q0 -74 74 -56Q86 0 74 50Q0 64 -74 50Q-86 0 -74 -56Z', color) + P('M-58 -38Q0 -50 58 -38Q66 0 58 36Q0 46 -58 36Q-66 0 -58 -38Z', '#23324f') + e(lx - 24) + e(lx + 24) + lip;
  const arm = (side, pose, kind, item) => { const s = [side * 62, -186], h = handAt(pose, side, s, len, o), a = Math.atan2(h[1] - s[1], h[0] - s[0]); return holds(item, h) + limb(s, h, -side * 14, 13, '#8d95a5') + hand(h, kind || 'fist', color, a, 1.05); };
  return leg(-1) + leg(1) + P('M-62 -206Q0 -220 62 -206Q72 -130 56 -70Q0 -56 -56 -70Q-72 -130 -62 -206Z', color) + shade('M-58 -200Q-68 -130 -52 -74Q-34 -66 -18 -66Q-38 -130 -30 -210Z') + C(0, -136, 19, '#ffd166') + G(0, -284, `<g class="face" data-name="${xml(name)}">${head}</g>`, { r: o.tilt || 0 }) + arm(-1, o.L, o.LH, o.inL) + arm(1, o.R, o.RH, o.inR);
}
function monster(name, c, o) {
  const f = face(name, o), fur = c.color || '#7b4a38', dark = c.trim || '#5b3329', step = o.step || 0, lx = f.look[0] * 10, ly = f.look[1] * 8;
  const leg = side => { const up = Math.max(0, side * step) * 16; return limb([side * 44, -80], [side * 46, -14 - up], side * 6, 40, fur) + put(side * 46, -up, P('M-27 0L-22 -24L22 -24L27 0Z', '#33212a')); };
  const horn = side => G(side * 62, -58, P('M0 14Q44 12 50 -52Q18 -30 -10 -22Z', '#f3e6c8'), { sx: side, sy: 1 }), ear = side => G(side * 82, -14, P('M0 -12Q46 -22 52 10Q24 26 -2 12Z', dark), { sx: side, sy: 1 });
  const head = (c.horns === false ? '' : horn(-1) + horn(1)) + ear(-1) + ear(1) + P('M-76 -34C-70 -96 70 -96 76 -34C80 20 60 40 50 62L-50 62C-60 40 -80 20 -76 -34Z', fur) + blob([[-26, -78, 18], [0, -86, 21], [26, -78, 18]], dark) + eyes(f.eyes, lx, -18 + ly, 32, f.look) + brows(lx, -48 + ly + f.lift * .6, 34, f.brow, 9, INK)
    + put(lx * 1.5, 44 + ly, P('M-52 -14Q0 -34 52 -14Q64 34 0 40Q-64 34 -52 -14Z', '#c98f78') + E(-22, -2, 7, 9, INK, 0) + E(22, -2, 7, 9, INK, 0) + mouth(f.mouth, 0, 19));
  const arm = (side, pose, kind, item) => { const s = [side * 80, -252], h = handAt(pose, side, s, 150, o); return holds(item, h) + limb(s, h, -side * 20, 34, fur) + hand(h, kind || 'fist', dark, Math.atan2(h[1] - s[1], h[0] - s[0]), 1.5); };
  return leg(-1) + leg(1) + P('M-84 -276Q0 -306 84 -276Q110 -170 78 -74Q0 -50 -78 -74Q-110 -170 -84 -276Z', fur) + shade('M-80 -270Q-104 -170 -74 -76Q-50 -64 -24 -64Q-56 -170 -40 -284Z') + P('M-88 -128Q0 -104 88 -128L80 -62Q30 -34 0 -46Q-30 -34 -80 -62Z', '#d8b98a') + G(0, -330, `<g class="face" data-name="${xml(name)}">${head}</g>`, { r: o.tilt || 0 }) + arm(-1, o.L, o.LH, o.inL) + arm(1, o.R, o.RH, o.inR);
}
function bird(name, c, o) {  // drawn facing right
  const f = face(name, o), bare = o.bare, skin = bare ? '#eeb59d' : c.color || '#fffaf0', flap = o.fly ? bob(3.2, .5) + .5 : 0, open = f.mouth === 'talk' || f.mouth === 'oh', worried = f.eyes === 'wide';
  const lump = (w, col) => `<g fill="${col}" stroke="${col}" stroke-width="${w}" stroke-linejoin="round"><ellipse cx="0" cy="-66" rx="66" ry="46"/><path d="M20 -100L30 -140L78 -130L62 -50Z"/><path d="${bare ? 'M-50 -84L-84 -92L-78 -66L-50 -48Z' : 'M-44 -92L-112 -88L-104 -58L-44 -40Z'}"/></g>`;
  const arm = near => { const k = near ? 1 : .8; if (bare) return G(-4, -78, limb([0, 0], [-30, 22], 6, 17, skin) + limb([-30, 22], [-66, 6], -6, 13, skin), { r: o.wave && near ? 78 + bob(2.2, 26) : o.fly ? mix(5, 105, flap) : 0, k: k * 1.05 });
    return G(-2, -82, P(o.fly ? 'M8 -14Q-60 -40 -158 -18Q-140 14 -96 20Q-40 36 12 18Z' : 'M14 -12Q-40 -22 -92 26Q-40 44 10 26Z', c.trim || '#c9cdd0') + P(o.fly ? 'M-154 -16Q-138 8 -104 14' : 'M-88 26Q-66 30 -48 28', 'none', 9, '#4a4550'), { r: o.fly ? mix(-10, 68, flap) : 0, k }); };
  const leg = dx => tube(`M${dx} -26L${dx + 2} -4M${dx - 10} 0L${dx + 18} 0`, 6, '#e98a3a');
  const bumps = bare ? [[-30, -70], [-8, -48], [20, -62], [-44, -52], [4, -86]].map(([a, b]) => P(`M${a} ${b}q5 -7 10 0`, 'none', 4, '#c47f6c')).join('') + P('M36 -166Q30 -184 40 -192M48 -168Q52 -186 62 -188', 'none', 5) : '';
  const head = (open ? P('M26 4L62 22L22 18Z', '#d9702c', 7) : '') + P(`M28 -12Q62 -14 76 ${open ? -4 : 6}Q74 18 64 ${open ? 4 : 14}Q44 ${open ? 4 : 14} 26 10Z`, '#f0a03c', 7) + (o.beak ? put(76, 14, typeof o.beak === 'string' ? prop(o.beak, 0, 0, { k: .8 }) : prop(o.beak.prop, 0, 0, o.beak)) : '')
    + (worried ? C(10, -8, 15, '#fffaf0', 6) + C(13, -8, 5.5, INK, 0) : ['shut', 'happy'].includes(f.eyes) ? P('M0 -8Q9 0 19 -8', 'none', 6) : E(11, -7, 7, 8.5, INK, 0)) + (f.brow > .3 ? P('M-9 -29L27 -15', 'none', 8) : '');
  return arm(false) + (o.fly ? '' : leg(-8) + leg(20)) + lump(LW * 2.1, INK) + C(50, -132, 36, INK, LW * 1.9) + C(50, -132, 36, skin, 0) + lump(0, skin) + shade('M-60 -60Q-30 -24 20 -26Q50 -32 60 -50Q20 -44 -56 -72Z', .14) + bumps + `<g class="face" data-name="${xml(name)}">${put(50, -132, head, 1, o.tilt || 0)}</g>` + arm(true);
}
function animal(name, c, o) {  // drawn facing right
  const f = face(name, o), fur = c.color || '#c98b4e', light = c.trim || '#f3dfc0', step = o.step || 0, ears = c.ears || 'floppy';
  const leg = (x, s) => limb([x, -70], [x + s * step * 18, -10 - Math.max(0, s * step) * 10], 3, 22, fur) + E(x + 5 + s * step * 18, -8 - Math.max(0, s * step) * 10, 18, 10, fur);
  const ear = side => ({ pointy: P(`M${side * 48} -36L${side * 60} -98L${side * 14} -62Z`, fur), round: C(side * 50, -56, 20, fur), floppy: P(`M${side * 46} -44Q${side * 92} -46 ${side * 84} 20Q${side * 62} 26 ${side * 54} -8Z`, shadeOf(fur)) }[ears] || (() => { throw new Error(`there are no ears '${ears}'; use pointy, floppy or round.`); })());
  const lx = f.look[0] * 9 + 6, ly = f.look[1] * 7, mane = c.mane ? blob(Array.from({ length: 11 }, (_, i) => [Math.cos(i * .571) * 72, Math.sin(i * .571) * 68, 25]), shadeOf(fur)) : '';
  const head = mane + (ears === 'floppy' ? '' : ear(-1) + ear(1)) + P('M-64 -8C-66 -72 66 -72 64 -8C66 40 34 62 0 62C-34 62 -66 40 -64 -8Z', fur) + (ears === 'floppy' ? ear(-1) + ear(1) : '') + E(lx, 28 + ly, 34, 25, light, 0) + eyes(f.eyes, lx, -8 + ly, 26, f.look) + brows(lx, -34 + ly + f.lift * .6, 28, f.brow, 8, INK) + E(lx, 13 + ly, 12, 9, INK, 0) + mouth(f.mouth, lx, 34 + ly);
  return P(`M-96 -128Q-150 ${n(-150 + bob(1.6, 14))} -146 ${n(-206 + bob(1.6, 14))}`, 'none', 30) + P(`M-96 -128Q-150 ${n(-150 + bob(1.6, 14))} -146 ${n(-206 + bob(1.6, 14))}`, 'none', 15, fur) + leg(-62, 1) + leg(40, -1) + leg(-84, -1) + leg(64, 1) + P('M-104 -118Q-100 -170 -20 -164L60 -168Q104 -150 92 -90Q84 -52 20 -54L-60 -54Q-108 -60 -104 -118Z', fur) + shade('M-98 -96Q-80 -66 0 -72Q60 -72 88 -96Q84 -58 20 -58L-60 -58Q-94 -62 -98 -96Z') + G(92, -206, `<g class="face" data-name="${xml(name)}">${head}</g>`, { r: o.tilt || 0 });
}
const shadeOf = hex => '#' + [1, 3, 5].map(i => Math.round(parseInt(hex.slice(i, i + 2), 16) * .72).toString(16).padStart(2, '0')).join('');
function shadow(name, c, o) {  // floats; its tail ends at y 0
  const f = face(name, o), dark = c.color || '#4b3b69', glow = c.trim || '#ffdc73', lx = f.look[0] * 12, ly = f.look[1] * 8, a = bob(1.1, 12), b = bob(.8, 9), open = f.mouth === 'talk' || f.mouth === 'oh';
  const arm = side => G(side * 62, -128, P(`M0 -16Q48 -40 ${n(74 + b)} -86Q80 -62 92 -76Q90 -52 108 -56Q92 -18 34 16Q10 24 -6 14Z`, dark), { sx: side, sy: 1 });
  const horn = side => P(`M${side * 26} -248Q${side * 50} -262 ${side * 56} -306Q${side * 88} -262 ${side * 62} -222Z`, shadeOf(dark));
  const e = side => P(`M${n(side * 46 + lx)} ${n(-202 + ly)}Q${n(side * 26 + lx)} ${n(-196 + ly)} ${n(side * 12 + lx)} ${n(-178 + ly)}Q${n(side * 34 + lx)} ${n(-160 + ly)} ${n(side * 46 + lx)} ${n(-202 + ly)}Z`, glow, 5);
  const lip = open ? P('M-32 -146L-18 -136L-6 -148L6 -136L18 -148L32 -146Q26 -98 0 -98Q-26 -98 -32 -146Z', '#1d1426', 5) : P('M-30 -138L-18 -128L-6 -138L6 -128L18 -138L30 -130', 'none', 6, glow);
  return (c.horns ? horn(-1) + horn(1) : '') + arm(-1) + arm(1) + `<g class="face" data-name="${xml(name)}">${G(0, 0, P(`M0 -270C74 -270 88 -196 80 -128Q78 -62 ${n(48 + a)} -14Q${n(44 + a)} -44 24 -50Q${n(20 + a)} -20 ${n(-6 + a)} 0Q${n(-2 + a)} -32 -20 -48Q${n(-34 + a)} -34 ${n(-46 + a)} -24Q-78 -70 -80 -128C-88 -196 -74 -270 0 -270Z`, dark), { r: o.tilt || 0 })}</g>` + shade('M-76 -130C-82 -196 -68 -262 -14 -266C-56 -230 -52 -120 -36 -44Q-74 -80 -76 -130Z', .3) + e(-1) + e(1) + put(lx * .7, ly * .7, lip);
}
const KINDS = { person, robot, bird, monster, animal, shadow };
/** Head as [x, y, half width] before k, so that a mark can sit beside it. */
const headOf = c => { const B = BUILDS[c.build || 'adult']; return { robot: [0, -284, 80], monster: [0, -350, 104], bird: [50, -132, 44], animal: [92, -206, 72], shadow: [0, -196, 96] }[c.kind] || [0, -B.leg - B.bh - 60 * B.head, 78 * B.head]; };
const MARKS = ['sweat', 'question', 'heart', 'alert', 'bulb', 'zzz', 'note', 'star'];
function markBeside(c, q, k) {
  const m = typeof q.mark === 'string' ? { show: q.mark } : q.mark, size = m.k ?? 1, show = m.show;
  if (!MARKS.includes(show)) throw new Error(`there is no mark '${show}'; use ${MARKS.join(', ')}.`);
  if (size <= 0) return '';
  const raised = pose => { const p = pose && pose.a !== undefined ? (pose.p > 0 ? pose.b : pose.a) : pose; return ['up', 'wave', 'head', 'high'].includes(p) || Array.isArray(p) || !!(p && p.at); };
  const look = typeof q.look === 'string' ? LOOKS[q.look][0] : (q.look || [0])[0], turn = q.flip ? -1 : 1, up = { '-1': raised(turn < 0 ? q.R : q.L), 1: raised(turn < 0 ? q.L : q.R) };
  let side = look * turn > .3 ? -1 : 1; if (up[side] && !up[-side]) side = -side;
  if (m.side) side = m.side === 'left' ? -1 : 1;
  const [hx, hy, half] = headOf(c), a = (q.r || 0) * Math.PI / 180, x = hx * turn + side * (half + (show === 'sweat' ? 22 : 62)), y = hy - (show === 'sweat' ? 12 : 44);
  const drops = i => drop(side * i * 26, -i * 14 + ((NOW * 1.4 + i * .5) % 1) * 34, side * -12, 1.15 - i * .3);
  return put(q.x + k * (x * Math.cos(a) - y * Math.sin(a)), q.y - (q.hop || 0) + k * (x * Math.sin(a) + y * Math.cos(a)), `<g data-mark="${show}">${show === 'sweat' ? drops(0) + drops(1) : prop(show, 0, 0, { k: .95 })}</g>`, k * size);
}
function act(name, o) {
  const c = CAST[name]; if (!c) throw new Error(`'${name}' is not in CAST; add them in helpers.`);
  if (!Number.isFinite(o.x)) throw new Error(`${name} needs x.`);
  const q = { y: 790, fly: c.kind === 'shadow', ...o }, k = q.k ?? 1, squash = q.squash || 1, draw = pick(KINDS, c.kind || 'person', 'kind'), wide = c.kind === 'monster' ? 125 : c.kind === 'animal' ? 120 : c.kind === 'bird' ? 62 : c.kind === 'shadow' ? 76 : c.build === 'kid' ? 84 : 104;
  if (!k) return '';
  MISSED = false;
  const body = turned(draw(name, c, q), q), missed = MISSED ? ' data-missed="1"' : '';
  return (q.fly || q.shadow === false ? '' : shadowAt(q.x, q.y, wide * k * clamp(1 - (q.hop || 0) / 700, .3, 1))) + G(q.x, q.y - (q.hop || 0) - (q.fly ? bob(.7, 9) : 0), `<g data-item="${xml(name)}"${missed}>${body}</g>`, { r: q.r || 0, sx: (q.flip ? -k : k) * (2 - squash), sy: k * squash }) + (q.mark ? markBeside(c, q, k) : '');
}
const walk = (v, a, b, x0, x1) => { const p = clamp((v.t - a) / (b - a)), on = p > 0 && p < 1, beat = Math.sin(p * Math.abs(x1 - x0) / 38); return { x: mix(x0, x1, p), step: on ? beat : 0, hop: on ? Math.abs(beat) * 9 : 0, look: x1 > x0 ? 'right' : 'left' }; };

// ---------- props ----------
const WOOD = '#a8713f', GOLD = '#f0bd48', STONE = '#b9b0a4', PAGE = '#f3e3bd', bar = (x0, y0, x1, y1, w, c) => tube(`M${x0} ${y0}L${x1} ${y1}`, w, c);
const PROPS = {
  throne: () => P('M-110 0L-94 -430Q0 -500 94 -430L110 0Z', '#c79a4e') + P('M-74 -40L-62 -404Q0 -448 62 -404L74 -40Z', '#8c3f3a') + C(-94, -434, 17, GOLD) + C(94, -434, 17, GOLD) + P('M-132 -72L132 -72L146 0L-146 0Z', '#c79a4e'),
  table: () => bar(-230, -4, -230, -168, 20, '#7f5533') + bar(230, -4, 230, -168, 20, '#7f5533') + P('M-280 -204L280 -204L280 -168L-280 -168Z', '#9a6a3f'), desk: () => P('M-220 0L-220 -160L-120 -160L-120 0Z', '#8a5f3a') + bar(200, -4, 200, -160, 20, '#8a5f3a') + P('M-250 -196L250 -196L250 -160L-250 -160Z', '#c0905a'),
  chest: ({ open = 0, lid = '' }) => (open > .1 ? P('M-90 -96L90 -96L80 -120L-80 -120Z', GOLD, 6) : '') + G(-96, -92, P('M0 0L0 -34Q0 -72 40 -72L152 -72Q192 -72 192 -34L192 0Z', '#8a5a35') + lid, { r: -58 * open }) + P('M-96 -92L96 -92L96 0L-96 0Z', '#a8713f') + P('M-14 -100L14 -100L14 -62L-14 -62Z', GOLD, 6),
  boat: () => bar(0, -40, 0, -300, 14, WOOD) + P('M10 -296Q130 -210 120 -96L10 -96Z', '#fff4dc') + P('M-210 -76Q0 -44 210 -76Q184 20 90 28L-90 28Q-184 20 -210 -76Z', WOOD) + P('M-192 -40Q0 -10 192 -40', 'none', 6, '#6b4224'),
  tree: () => tube('M0 0Q-14 -120 6 -210M0 -120Q50 -160 74 -210', 30, '#7f5533') + blob([[-70, -270, 62], [0, -320, 78], [76, -272, 66], [10, -238, 58]], '#6f8f5a', '#4f6b40'), rock: () => P('M-96 0Q-110 -70 -48 -104Q10 -132 66 -96Q112 -62 98 0Z', STONE) + P('M-30 -84L-10 -56L-26 -30M40 -78L52 -54', 'none', 5, '#857b72'),
  fire: () => bar(-54, -8, 44, -30, 14, '#7f5533') + bar(54, -8, -44, -30, 14, '#7f5533') + G(0, -26, P('M-46 0Q-66 -60 -24 -92Q-22 -58 -4 -66Q-14 -120 26 -152Q20 -98 50 -72Q66 -34 44 0Z', '#f07a35') + P('M-22 0Q-32 -36 0 -72Q30 -36 22 0Z', '#ffd166', 5), { sy: 1 + bob(2.4, .07), sx: 1 }),
  sign: ({ text = '' }) => bar(0, 0, 0, -190, 18, '#8a5a35') + P('M-150 -278L152 -284L148 -170L-146 -164Z', '#c99a5e') + label(0, -207, text, Math.min(54, 380 / Math.max(4, String(text).length))), grave: ({ text = '' }) => P('M-92 0L-92 -150Q-92 -232 0 -232Q92 -232 92 -150L92 0Z', STONE) + label(0, -120, text, Math.min(50, 240 / Math.max(3, String(text).length))),
  door: ({ open = 0 }) => P('M-100 0L-100 -300Q0 -376 100 -300L100 0Z', '#2b1820') + G(-96, 0, P('M0 0L0 -300Q96 -368 192 -300L192 0Z', '#8a5a35') + P('M8 -220L184 -220M8 -80L184 -80', 'none', 12, '#5a4a48') + C(160, -150, 9, GOLD, 5), { sx: mix(1, .22, open), sy: 1 }),
  candle: ({ out = 0 }) => P('M-26 0L-26 12L26 12L26 0Z', '#c79a4e', 7) + P('M-15 0L-15 -74Q0 -82 15 -74L15 0Z', '#f6e4ae') + P('M0 -78L0 -90', 'none', 6) + (out < 1 ? G(0, -90, P('M0 -52Q22 -18 0 0Q-22 -18 0 -52Z', '#ffb53c', 7), { k: (1 - out * .8) * (1 + bob(3, .06)), r: out > 0 ? 55 : 0 }) : P('M0 -100q-12 -14 0 -28t0 -28', 'none', 6, '#d9d2c4')),
  column: () => P('M-46 -30L-52 -470L52 -470L46 -30Z', '#b5593f') + P('M-74 0L-74 -34L74 -34L74 0ZM-76 -470L-62 -510L62 -510L76 -470Z', '#4a4048'), cage: () => P('M-120 0L-120 -20L120 -20L120 0ZM-120 -290Q0 -360 120 -290Z', '#6d6672') + [-104, -62, -20, 20, 62, 104].map(x => bar(x, -20, x, -300, 6, '#8d8794')).join(''),
  ladder: () => bar(-40, 0, -34, -330, 11, WOOD) + bar(40, 0, 34, -330, 11, WOOD) + [50, 110, 170, 230, 290].map(y => bar(-37, -y, 37, -y, 9, WOOD)).join(''), barrel: () => P('M-62 0Q-88 -84 -62 -168L62 -168Q88 -84 62 0Z', WOOD) + P('M-74 -42Q0 -26 74 -42M-74 -126Q0 -110 74 -126', 'none', 10, '#5a4a48'),
  cannon: () => G(0, -76, P('M-90 -36L110 -28L110 28L-90 36Q-124 0 -90 -36Z', '#4a4550'), { r: -14 }) + C(-24, -36, 38, WOOD) + C(-24, -36, 9, GOLD), laptop: () => P('M-104 0L-88 -14L88 -14L104 0Z', '#c9ccd8') + P('M-82 -16L-82 -128L82 -128L82 -16Z', '#454b63') + P('M-68 -28L-68 -114L68 -114L68 -28Z', '#bfe6ee', 0), house: () => P('M-130 0L-130 -170L130 -170L130 0Z', '#ecd9ae') + P('M-164 -164L0 -290L164 -164Z', '#b9553f') + P('M-28 0L-28 -92Q0 -112 28 -92L28 0Z', '#7f5533') + P('M58 -128L98 -128L98 -84L58 -84Z', '#bfe0e6', 6),
  scroll: ({ open = 1 }) => { const h = mix(20, 210, open); let marks = ''; for (let y = 34; y < h - 16; y += 32) marks += `M-22 ${y}L22 ${y}M${y % 64 < 32 ? -8 : 10} ${y}l0 16`; return P(`M-36 0L36 0L36 ${n(h)}L-36 ${n(h)}Z`, PAGE) + (marks ? P(marks, 'none', 5, '#4f8a90') : '') + bar(-38, 0, 38, 0, 10, '#e2cb97') + bar(-38, n(h), 38, n(h), 10, '#e2cb97'); },
  plan: () => P('M-66 -48L66 -48L66 48L-66 48Z', PAGE) + P('M-48 -30L30 -30L30 -8M-48 -30L-48 30L-10 30L-10 2L48 2M12 30L48 30L48 16', 'none', 6, '#4f8a90'), book: ({ color = '#8c3f3a' }) => P('M-62 -40Q-30 -54 0 -40Q30 -54 62 -40L62 44Q30 30 0 44Q-30 30 -62 44Z', color) + P('M-52 -40Q-28 -50 0 -36Q28 -50 52 -40L52 32Q28 22 0 34Q-28 22 -52 32Z', '#fff8e8', 6) + P('M0 -36L0 34', 'none', 6), letter: () => P('M-58 -38L58 -38L58 40L-58 40Z', '#fff4dc') + P('M-58 -38L0 8L58 -38', 'none', 7) + C(0, 10, 11, '#c4473c', 5),
  spear: () => bar(0, 130, 0, -200, 7, WOOD) + P('M-17 -200L0 -254L17 -200L0 -188Z', '#d9d5cc'), sword: () => P('M-11 -24L-9 -170L0 -194L9 -170L11 -24Z', '#dfe3e6') + bar(-32, -20, 32, -20, 9, GOLD) + bar(0, -14, 0, 24, 11, '#7f4a35') + C(0, 30, 9, GOLD), staff: () => bar(0, 170, 0, -170, 10, WOOD) + C(0, -178, 17, '#7fa9b8'), torch: () => bar(0, 60, 0, -50, 12, WOOD) + G(0, -52, P('M-24 0Q-34 -36 0 -82Q34 -36 24 0Z', '#f07a35') + P('M-10 0Q-14 -20 0 -42Q14 -20 10 0Z', '#ffd166', 4), { sy: 1 + bob(2.6, .08), sx: 1 }),
  hammer: () => bar(0, 20, 0, -92, 9, WOOD) + P('M-42 -132L42 -132L42 -86L-42 -86Z', '#7f5533'), cup: ({ color = '#b8c0c8' }) => P('M-26 -30L26 -30Q26 14 6 18L6 34L20 40L-20 40L-6 34L-6 18Q-26 14 -26 -30Z', color),
  cactus: ({ pot = '#c0683f' }) => P('M-24 -6L-24 -96Q-24 -124 0 -124Q24 -124 24 -96L24 -6Z', '#5d9150') + P('M-24 -44L-38 -44Q-58 -44 -58 -64L-58 -82Q-58 -92 -48 -92Q-38 -92 -38 -82L-38 -68L-24 -68M24 -30L38 -30Q58 -30 58 -50L58 -66Q58 -76 48 -76Q38 -76 38 -66L38 -54L24 -54', '#5d9150') + P('M-8 -100L-8 -86M8 -80L8 -66M-8 -58L-8 -44M8 -36L8 -24', 'none', 5, '#dcebc4') + C(0, -126, 11, '#e07a74', 6) + P('M-34 -8L34 -8L26 46L-26 46Z', pot) + P('M-40 -20L40 -20L40 0L-40 0Z', pot),
  branch: () => P('M0 40Q-8 -20 6 -90M0 -20Q26 -34 40 -62M-2 -44Q-24 -54 -34 -78', 'none', 20, INK) + P('M0 40Q-8 -20 6 -90M0 -20Q26 -34 40 -62M-2 -44Q-24 -54 -34 -78', 'none', 9, '#8a5a34') + [[6, -100], [46, -72], [-40, -86]].map(([x, y]) => E(x, y, 13, 20, '#6f9447', 6)).join(''),
  chicken: () => limb([34, 12], [74, -22], 0, 13, '#fff4dc') + C(78, -30, 9, '#fff4dc', 6) + C(70, -34, 9, '#fff4dc', 6) + P('M-58 8Q-60 -40 -6 -42Q34 -42 50 -10Q62 -14 58 6Q50 36 0 36Q-50 38 -58 8Z', '#c47a3a') + P('M4 -6Q34 -24 44 4Q34 26 10 18M-36 -20Q-26 -30 -12 -30', 'none', 6, '#7f4520'),
  bread: () => P('M-62 20Q-74 -30 -34 -34L36 -34Q74 -30 62 20Z', '#d49a55') + P('M-30 -30L-20 -6M0 -32L8 -6M28 -32L36 -8', 'none', 6, '#93602c'), fish: () => P('M46 0L84 -28L80 26Z', '#6fa0ae') + P('M-62 0Q-20 -42 50 0Q-20 42 -62 0Z', '#86b8c4') + C(-34, -6, 4, INK, 0) + P('M-14 -16Q-4 0 -14 16', 'none', 5), bag: ({ color = '#b98a55' }) => P('M-20 -44Q-58 0 -52 40Q0 62 52 40Q58 0 20 -44Z', color) + P('M-24 -50Q0 -38 24 -50', 'none', 9, '#7f4a35'),
  case: () => P('M-20 16Q-20 -4 0 -4Q20 -4 20 16', 'none', 9) + P('M-52 16L52 16L52 86L-52 86Z', '#b9854a') + P('M-28 16L-28 86M28 16L28 86', 'none', 7, '#7a4f2a'), coin: () => C(0, 0, 24, GOLD) + C(0, 0, 12, 'none', 5, '#a8762a'), key: () => C(0, -34, 20, GOLD) + C(0, -34, 7, '#fff4dc', 5) + tube('M0 -12L0 44M0 26L18 26M0 42L18 42', 7, GOLD), crown: () => put(0, 80, HATS.crown()), ball: ({ color = '#c4473c' }) => C(0, 0, 30, color) + P('M-14 -6Q0 -16 14 -4M-16 6Q0 -4 14 10', 'none', 4, 'rgba(43,24,32,.45)'),
  flag: ({ color = '#c4473c' }) => bar(0, 60, 0, -190, 8, WOOD) + P(`M4 -188Q50 ${n(-206 + bob(1.4, 10))} 118 -180L112 -112Q60 ${n(-130 + bob(1.4, 10))} 4 -112Z`, color), flower: ({ color = '#e07a74' }) => tube('M0 50Q6 10 0 -30', 6, '#6f8f5a') + [0, 1, 2, 3, 4].map(i => C(Math.cos(i * 1.257) * 17, -38 + Math.sin(i * 1.257) * 17, 13, color, 6)).join('') + C(0, -38, 10, GOLD, 5), phone: () => P('M-30 -56L30 -56L30 56L-30 56Z', '#33384a') + P('M-20 -42L20 -42L20 36L-20 36Z', '#bfe6ee', 0),
  lens: () => bar(22, 22, 58, 58, 13, WOOD) + C(0, 0, 36, 'rgba(200,232,240,.6)', 10), apple: () => P('M0 -20Q-40 -36 -38 6Q-30 40 0 32Q30 40 38 6Q40 -36 0 -20Z', '#c4473c') + P('M0 -20Q2 -38 12 -44', 'none', 6), feather: () => put(0, -50, P(FEATHER, '#fff8e8', 7) + P('M0 12L-1 96', 'none', 4, '#b9a78f'), .8), heart: () => P('M0 36C-62 -4 -40 -52 0 -22C40 -52 62 -4 0 36Z', '#d9524a'), star: () => P('M0 -46L13 -15L46 -12L21 10L29 43L0 25L-29 43L-21 10L-46 -12L-13 -15Z', GOLD),
  marshmallow: ({ toast = 0, bite = false }) => { const m = (a, b) => Math.round(mix(a, b, toast)); return bar(0, 14, 0, -130, 6, '#b98552') + P(bite ? 'M-24 -166Q-25 -150 -24 -128Q0 -118 25 -128L25 -146Q12 -142 11 -154Q-2 -152 -4 -166Q-14 -172 -24 -166Z' : 'M-25 -170Q0 -180 25 -170Q29 -150 25 -128Q0 -118 -25 -128Q-29 -150 -25 -170Z', `rgb(${m(255, 226)},${m(250, 158)},${m(240, 88)})`); },
  bulb: () => C(0, -20, 34, '#ffe08a') + P('M-15 16L15 16L12 40L-12 40Z', '#b9b0a4', 6) + P('M-12 -14L-4 -26L4 -14L12 -26', 'none', 5), question: () => tube('M-20 -26Q-18 -58 12 -54Q42 -42 14 -12Q0 2 0 18', 12, GOLD) + C(0, 44, 7, GOLD, 6), alert: () => tube('M0 -56L0 8', 14, '#d9524a') + C(0, 38, 8, '#d9524a', 6), zzz: () => tube('M-40 20L-14 20L-40 48L-14 48M-6 -20L24 -20L-6 12L24 12M34 -64L70 -64L34 -28L70 -28', 7, '#fff4dc'), note: () => tube('M-12 34L-12 -40L34 -50L34 22', 7, '#6c4a86') + E(-24, 36, 14, 10, '#6c4a86') + E(22, 24, 14, 10, '#6c4a86'),
  gear: ({ color = '#9aa2ad' }) => { let d = ''; for (let i = 0; i < 32; i++) { const a = i * Math.PI / 16, r = i % 4 < 2 ? 58 : 44; d += `${i ? 'L' : 'M'}${n(Math.cos(a) * r)} ${n(Math.sin(a) * r)}`; } return P(d + 'Z', color) + C(0, 0, 16, '#fff4dc'); }, lock: ({ open = 0 }) => P(`M-26 -6L-26 ${n(-38 - open * 20)}Q-26 ${n(-66 - open * 20)} 0 ${n(-66 - open * 20)}Q26 ${n(-66 - open * 20)} 26 ${n(-38 - open * 20)}L26 ${open > .5 ? n(-30 - open * 20) : -6}`, 'none', 12) + P('M-44 -8L44 -8L44 58L-44 58Z', GOLD) + C(0, 20, 9, INK, 0) + P('M0 22L0 40', 'none', 7),
  cloud: () => blob([[-90, 6, 34], [-50, -18, 44], [0, -30, 54], [52, -14, 44], [94, 8, 32], [0, 8, 46]], '#fbf6ea', '#c9cfc9'), sun: () => `<circle r="${n(190 + bob(.5, 8))}" fill="url(#heat)"/>` + C(0, 0, 58, '#ffc64f') + P('M-34 -10Q-26 -36 0 -38', 'none', 8, '#fff0b8'), moon: () => P('M20 -56Q-52 -48 -50 10Q-44 62 22 58Q-20 28 -16 -4Q-12 -38 20 -56Z', '#f6ecc4'), bolt: () => P('M14 -70L-34 10L-4 10L-18 70L36 -14L4 -14Z', '#ffd166'),
  box: ({ text = '', color = '#c99a5e' }) => P('M-90 -60L90 -60L90 60L-90 60Z', color) + P('M-90 -34L90 -34', 'none', 5, 'rgba(43,24,32,.35)') + label(0, 26, text, Math.min(46, 230 / Math.max(3, String(text).length))) };
/** Change a drawing into gold, stone or ice. */
function turned(drawing, { into, turned: p = 1 }) {
  if (!into || p <= 0) return drawing;
  if (!['gold', 'stone', 'ice'].includes(into)) throw new Error(`nothing can turn into '${into}'; use gold, stone or ice.`);
  return (p < 1 ? drawing : '') + `<g filter="url(#${into})"${p < 1 ? ` opacity="${n(p)}"` : ''}>${drawing}</g>`;
}
/** The top and bottom of a drawing. */
const SIZES = new Map();
function extent(drawing) {
  if (!SIZES.has(drawing)) {
    document.body.insertAdjacentHTML('beforeend', `<svg width="1" height="1" style="position:absolute;left:0;top:0;visibility:hidden"><g>${drawing}</g></svg>`);
    const svg = document.body.lastElementChild, box = svg.firstElementChild.getBBox(); svg.remove();
    SIZES.set(drawing, [box.y - LW / 2, box.y + box.height + LW / 2]);
  }
  return SIZES.get(drawing);
}
const TOPS = { table: 208, desk: 200, chest: 168, throne: 76 };  // the flat part; for anything else, its highest point
const propNamed = name => { if (!PROPS[name]) throw new Error(`there is no prop '${name}'; use one from the reference or draw it with P, C and E.`); return PROPS[name]; };
const heightOf = (name, o = {}) => TOPS[name] || -extent(propNamed(name)(o))[0];
const topOf = (name, x, y, k = 1) => [x, y - heightOf(name) * k];
/** Things standing at height y on something that is drawn at size base. */
const standing = (items, y, base) => [items].flat().filter(Boolean).map(item => {
  const o = typeof item !== 'string' ? item : item.startsWith('<') ? { draw: item } : { prop: item }, k = (o.k ?? 1) / base;
  if (!o.prop && !o.draw) throw new Error("'on' needs a prop name, { prop: 'name' } or { draw: drawing }.");
  const foot = extent(o.prop ? propNamed(o.prop)(o) : o.draw)[1], at = [(o.x || 0) / base, y - foot * k - (o.lift || 0) / base];
  return o.prop ? prop(o.prop, ...at, o, base) : put(...at, `<g data-item="thing on top">${o.draw}</g>`, k, o.r || 0);
}).join('');
function prop(name, x, y, o = {}, base = 1) {
  const draw = propNamed(name), k = o.k ?? 1;
  if (!k) return '';
  if (o.on && name === 'chest' && o.open > .5) throw new Error('something still stands on the open chest; take it off before the lid opens.');
  const lid = o.on && name === 'chest', drawing = turned(draw(lid ? { ...o, lid: G(96, 0, standing(o.on, -76, k)) } : o), o) + (o.on && !lid ? standing(o.on, -heightOf(name, o), k) : '');
  return put(x, y, `<g data-item="${name}"${MARKS.includes(name) ? ` data-mark="${name}"` : ''}>${drawing}</g>`, k / base, o.r || 0, o.opacity ?? 1);
}
const bubble = (x, y, words, tail = -1) => { const w = Math.max(150, String(words).length * 25 + 70); return put(x, y, '<g data-mark="speech bubble">' + P(`M${n(-w / 2)} -50Q${n(-w / 2)} -66 ${n(-w / 2 + 24)} -66L${n(w / 2 - 24)} -66Q${n(w / 2)} -66 ${n(w / 2)} -50L${n(w / 2)} 26Q${n(w / 2)} 42 ${n(w / 2 - 24)} 42L${n(tail * w * .1 + 24)} 42L${n(tail * w * .34)} 96L${n(tail * w * .1 - 18)} 42L${n(-w / 2 + 24)} 42Q${n(-w / 2)} 42 ${n(-w / 2)} 26Z`, '#fffaf0') + label(0, 4, words, 46) + '</g>'); };

// ---------- effects ----------
const during = (p, draw) => p <= 0 || p >= 1 ? '' : draw(1 - (1 - p) ** 3);
const dust = (p, x, y, k = 1, color = '#f4e3c4') => during(p, e => put(x, y, blob(Array.from({ length: 11 }, (_, i) => { const a = i / 5 - 1; return [a * 125 * e, -85 * e * (.35 + rand(i + 3)) * (1.1 - Math.abs(a) * .6), (24 + 22 * rand(i)) * (1 - p * p * .6)]; }), color, 'rgba(120,90,60,.35)'), k, 0, 1 - smooth((p - .45) / .5)));
const drop = (x, y, r = 0, k = 1) => put(x, y, P('M0 -15Q13 4 0 11Q-13 4 0 -15Z', '#c4e2dd', 5, '#3f7f86'), k, r);
const splash = (p, x, y, k = 1) => during(p, e => put(x, y, E(0, 0, 50 + 130 * e, 9 + 20 * e, 'none', 7 * (1 - p), '#eaf5f1') + Array.from({ length: 9 }, (_, i) => { const a = i / 4 - 1; return drop(a * 130 * p, -4 * p * (1 - p) * (190 - 90 * Math.abs(a)) * (.7 + .5 * rand(i)), a * 50, (1.1 + rand(i + 9) * .8) * (1 - p * .4)); }).join(''), k));
const BACK = '<g data-back="1">';
const shine = (p, x, y, k = 1) => p <= 0 ? '' : BACK + put(x, y, [-1.15, -.45, .45, 1.15].map(a => P(`M${n(Math.sin(a) * 135)} ${n(-Math.cos(a) * 130)}L${n(Math.sin(a) * (135 + 40 * p))} ${n(-Math.cos(a) * (130 + 40 * p))}`, 'none', 9, '#e9963c')).join(''), k) + '</g>';
const hit = (p, x, y, k = 1) => during(p, e => put(x, y, P(Array.from({ length: 16 }, (_, i) => { const a = i * Math.PI / 8, r = i % 2 ? 46 : 100 + 24 * rand(i); return `${i ? 'L' : 'M'}${n(Math.cos(a) * r)} ${n(Math.sin(a) * r)}`; }).join('') + 'Z', '#ffd166'), k * mix(.5, 1.1, e), 0, 1 - smooth((p - .6) / .4)));
const feathers = (p, x, y, k = 1) => during(p, e => Array.from({ length: 9 }, (_, i) => put(x + (((i * 4) % 9) / 8 - .5 + (rand(i) - .5) * .15) * 460 * k * e + Math.sin(p * 9 + i) * 20, y + (rand(i + 7) * 160 - 130) * k + p * 330 * k, PROPS.feather({}), .75 * k, Math.sin(p * 9 + i) * 55, 1 - smooth((p - .8) / .2))).join(''));
const sweat = (x, y) => '<g data-mark="sweat">' + drop(x, y + ((NOW * 1.4) % 1) * 34, 12, 1.1) + drop(x + 26, y - 14 + ((NOW * 1.4 + .5) % 1) * 34, 12, .8) + '</g>';
const rush = (x, y, k = 1, r = 0) => put(x, y, P(`M0 -60L${n(-130 + bob(5, 16))} -60M20 0L${n(-170 - bob(5, 16))} 0M0 60L${n(-120 + bob(4, 14))} 60`, 'none', 9, '#fffaf0'), k, r);

// ---------- places and stage, used by views.js ----------
function place(id, camera, ...layers) {
  if (typeof camera === 'string') { layers.unshift(camera); camera = {}; }
  if (!STICK.places[id]) throw new Error(`there is no place '${id}'; use ${Object.keys(STICK.places).join(', ')}.`);
  layers = layers.flat().filter(Boolean);
  const back = layers.filter(l => l.startsWith(BACK)), front = layers.filter(l => !l.startsWith(BACK));
  const { zoom = 1, x = 540, y = 435, shake = 0, tint = '' } = camera || {}, s = STICK.check ? 0 : clamp(shake) * 16, z = clamp(zoom, 1, 3) * (1 + s / 400), inside = (v, half) => clamp(v, half / z, 2 * half - half / z);
  return `<g transform="translate(${n(540 + Math.sin(NOW * 77) * s)} ${n(435 + Math.cos(NOW * 91) * s)}) scale(${n(z)}) translate(${n(-inside(x, 540 - s))} ${n(-inside(y, 435 - s))})"><use href="#place-${id}"${z > 1.6 ? ' filter="url(#soft)"' : ''}/>${tint ? `<rect width="1080" height="870" fill="${tint}"/>` : ''}<g filter="url(#boil)">${[...back, ...front].join('')}</g></g>`;
}
const STROKES = { A: 'M0 92L38 0L76 92M16 62L60 62', B: 'M0 0L0 92Q74 96 68 66Q64 46 4 46Q60 44 58 20Q54 -4 0 0', C: 'M74 10C40 -14 0 12 2 48C4 88 44 104 76 80', D: 'M0 0L0 92C96 96 96 -4 0 0', E: 'M66 0L0 0L0 92L68 92M0 46L54 46', F: 'M66 0L0 0L0 92M0 46L54 46', G: 'M74 12C40 -14 0 12 2 48C4 100 74 102 76 54L46 54', H: 'M0 0L0 92M72 0L72 92M0 46L72 46', I: 'M0 0L0 92', J: 'M50 0L50 62C50 102 2 100 0 66', K: 'M0 0L0 92M64 0L2 50L68 92', L: 'M0 0L0 92L62 92', M: 'M0 92L6 0L44 58L82 0L88 92', N: 'M0 92L0 0L70 92L70 0', O: 'M40 0C-14 0 -14 92 40 92C94 92 94 0 40 0Z', P: 'M0 92L0 2C76 -8 78 54 4 52', Q: 'M40 0C-14 0 -14 92 40 92C94 92 94 0 40 0ZM50 68L78 98', R: 'M0 92L0 2C76 -8 78 54 4 52M34 52L72 92', S: 'M66 12C38 -10 2 2 6 26C10 48 66 40 66 68C66 98 22 100 0 80', T: 'M0 0L72 0M36 0L36 92', U: 'M0 0L0 56C2 104 72 104 72 56L72 0', V: 'M0 0L36 92L72 0', W: 'M0 0L20 92L48 26L76 92L96 0', X: 'M0 0L66 92M66 0L0 92', Y: 'M0 0L34 46L68 0M34 46L34 92', Z: 'M0 0L66 0L0 92L68 92',
  0: 'M34 0C-10 0 -10 92 34 92C78 92 78 0 34 0Z', 1: 'M0 18L24 0L24 92', 2: 'M2 20C6 -8 62 -8 60 24C58 48 8 66 0 92L64 92', 3: 'M2 8C30 -10 62 4 56 26C52 44 26 44 22 44C54 44 66 60 60 76C50 100 14 96 0 80', 4: 'M50 92L50 0L0 62L66 62', 5: 'M58 0L10 0L6 40C40 26 66 44 60 68C54 98 16 96 0 80', 6: 'M54 4C10 8 -4 50 4 74C16 100 62 94 58 62C52 34 12 40 4 64', 7: 'M0 0L62 0L22 92', 8: 'M32 44C-6 36 0 0 32 0C64 0 70 36 32 44C-14 52 -8 92 32 92C72 92 78 52 32 44Z', 9: 'M56 30C50 58 6 58 4 28C4 -6 52 -10 56 24C60 60 44 88 14 92', "'": 'M6 0L0 22', '!': 'M0 0L0 58M0 88L0 92', '?': 'M0 18C4 -8 56 -8 54 22C52 44 26 40 26 62M26 88L26 92', '-': 'M0 48L36 48', '.': 'M0 90L0 92', ',': 'M4 88L0 104', ':': 'M0 34L0 36M0 82L0 84', '&': 'M70 92L14 22C14 -8 50 -6 48 18C46 36 0 44 2 72C6 102 58 96 68 54' };
const WIDTHS = { I: 0, J: 50, L: 62, M: 88, W: 96, E: 68, F: 66, 1: 24, "'": 6, '!': 0, '-': 36, '.': 0, ',': 4, ':': 0, O: 80, Q: 80 };
function lettering(words) {  // the title, hand-drawn on up to two lines
  const letters = [...words.toUpperCase()].filter(c => STROKES[c] || c === ' ').join('').trim().split(/\s+/), lines = [''];
  for (const w of letters) lines[lines.length - 1] && lines.length < 2 && (lines[0] + ' ' + w).length > 14 ? lines.push(w) : lines[lines.length - 1] += (lines[lines.length - 1] ? ' ' : '') + w;
  const set = lines.map(l => [...l].reduce((o, c) => { if (c === ' ') o.x += 44; else { o.s += put(o.x, 0, P(STROKES[c], 'none', 17, '#f4dcae')); o.x += (WIDTHS[c] ?? 72) + 40; } return o; }, { s: '', x: 0 }));
  const k = Math.min(1.05, ...set.map(l => 940 / l.x), lines.length > 1 ? .86 : 2), top = lines.length > 1 ? 186 : 268;
  return set.map((l, i) => put(540 - (l.x - 40) * k / 2, top + i * 126 * k + (lines.length > 1 ? 0 : (1 - k) * 46), l.s, k)).join('');
}
const EDGE = (() => { let up = '', down = ''; for (let i = 0; i <= 18; i++) { up += `${i * 60},${n(505 + rand(i) * 9)} `; down = `${i * 60},${n(1375 - rand(i + 40) * 9)} ` + down; } return up + down; })();
const STAGE = {
  step: 1 / 12,
  bounds: [0, 505, 1080, 1375],
  missing: () => [],
  markup: () => `<svg id="stage" viewBox="0 0 1080 1920" width="1080" height="1920"><defs>${Object.entries(STICK.places).map(([id, src]) => `<image id="place-${id}" href="${src}" width="1080" height="870" preserveAspectRatio="none"/>`).join('')}
<radialGradient id="heat"><stop offset="0" stop-color="#ffd873" stop-opacity=".85"/><stop offset="1" stop-color="#ff9a3c" stop-opacity="0"/></radialGradient><radialGradient id="vignette" cx=".5" cy=".5" r=".75"><stop offset=".6" stop-color="#2b1820" stop-opacity="0"/><stop offset="1" stop-color="#2b1820" stop-opacity=".38"/></radialGradient>
${Object.entries({ gold: [[.16, .72, .97, 1], [.08, .47, .76, .95], [.1, .08, .2, .62]], stone: [[.17, .5, .7, .86], [.12, .47, .67, .83], [.14, .46, .64, .8]], ice: [[.1, .4, .68, .95], [.16, .64, .86, 1], [.26, .78, .94, 1]] }).map(([id, t]) => `<filter id="${id}" color-interpolation-filters="sRGB"><feColorMatrix type="matrix" values="${".3 .55 .15 0 0 ".repeat(3)}0 0 0 1 0"/><feComponentTransfer>${t.map((v, i) => `<feFunc${"RGB"[i]} type="table" tableValues="${v.join(" ")}"/>`).join("")}</feComponentTransfer></filter>`).join("")}
<filter id="soft"><feGaussianBlur stdDeviation="2"/></filter><filter id="boil" x="0" y="0" width="1080" height="870" filterUnits="userSpaceOnUse"><feTurbulence class="grain" type="fractalNoise" baseFrequency=".022" numOctaves="2" seed="1"/><feDisplacementMap in="SourceGraphic" scale="6" xChannelSelector="R" yChannelSelector="G"/></filter>
<filter id="wobble" x="0" y="120" width="1080" height="340" filterUnits="userSpaceOnUse"><feTurbulence class="grain" type="fractalNoise" baseFrequency=".03" numOctaves="1" seed="1"/><feDisplacementMap in="SourceGraphic" scale="8" xChannelSelector="R" yChannelSelector="G"/></filter><clipPath id="strip"><polygon points="${EDGE}"/></clipPath></defs>
<rect width="1080" height="1920" fill="#0d090b"/><g filter="url(#wobble)">${lettering(STICK.title || '')}</g><text x="540" y="430" text-anchor="middle" font-family="Fraunces,Georgia,serif" font-style="italic" font-size="40" fill="#b9a27c">${xml(STICK.subtitle || '')}</text>
<g clip-path="url(#strip)"><g transform="translate(0 505)"><g id="art"></g><rect width="1080" height="870" fill="url(#vignette)" pointer-events="none"/></g></g></svg>`,
  frame(v, t, d, drawing) {
    if (!drawing.includes('href="#place-')) throw new Error('draw everything inside one place().');
    const z = STICK.check ? 1 : 1 + .035 * t / d;
    return `<g transform="translate(540 435) scale(${n(z)}) translate(-540 -435)">${drawing}</g>`;
  },
  tick(ms) { document.querySelectorAll('.grain').forEach(e => e.setAttribute('seed', String(1 + Math.floor((ms + 1) / 125) % 4))); },
};
