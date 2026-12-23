// "Who guards the AI?" One view per event. Names: Maya (the user), Bit (her agent), the sneak, the guard.
const RED = '#cf5050', GREEN = '#4f9d69';
const folderWall = (x, y) => [0, 1, 2, 3, 4, 5].map(i => put(x + (i % 3) * 230, y + Math.floor(i / 3) * 190, folder(['#f4c15d', '#9cc3e6', '#a9cf8f'][i % 3]), 1)).join('');
const watcher = (x, y, o = {}) => put(x, y + wave(o.t || 0, .5, 8), `<path d="M-120 150 Q-150 -170 0 -170 Q150 -170 120 150Z" fill="#8a78b8" stroke="${INK}" stroke-width="9"/>` + circ(0, -50, 74, PAPER, 8) + circ(34 * (o.look ?? -1), -44, 32, o.dizzy ? RED : INK, 0)
  + (o.dizzy ? bend([-50, 80], [0, 50], [50, 80], 8) : line([[-34, 78], [34, 78]], 8)) + line([[-60, 150], [-60, 205]], 12) + line([[60, 150], [60, 205]], 12) + line([[-112, 40], [-175, 90]], 12) + line([[112, 40], [175, 90]], 12) + text(0, 135, 'AI', 40, PAPER), o.k || 1);
const guard = o => who('guard', o);
const spot = (x, y, r, c = 'rgba(255,240,180,.55)') => circ(x, y, r, c, 0);

// ---- hook
view('hook_1', v => {
  const go = walk(v.t, .9, 2.6, 1480, 1130), give = v.on('AI agent', .4);
  return office() + put(620, 610, desk(560)) + who('maya', { x: 330, A: [.1, .24], B: mixP([.2, .2], [.33, -.02], give), face: { smile: .8 } }) + put(640, 586, laptop())
    + who('bit', { ...go, f: -1, A: [.05, .3], B: mixP([.07, .3], [.2, -.24], v.after(2.6, .3)), t: v.t, face: { smile: 1 } }) + put(640, 250, bubble(500, 130, text(0, 16, 'Tidy my project, please', 40)), v.pop('AI agent'));
}, { scene: true, pops: ['AI agent'] });
view('hook_2', v => {
  const open = v.on('opens', .5), found = v.on('note', .45);
  return web('#dcebe7') + folderWall(1200, 200) + who('bit', { x: 640, k: 1.45, A: [.14, .14], B: mixP([.3, .02], [.36, -.06], found), t: v.t, face: { smile: mix(.6, 0, found), open: found * .8 } })
    + put(960, 640, folder('#f4c15d', 330), 1.25) + put(mix(960, 905, found), mix(650, 470, found), note('?'), .3 + .6 * found, -8 * found, clamp(found * 3)) + put(960, 700 - 0 * open, poly([[-206, -30], [206, -30], [mix(206, 250, open), 50], [mix(-206, -160, open), 50]], '#ffd98a', 8), 1);
}, { pops: ['note'] });
view('hook_3', v => web('#dcebe7') + spot(1060, 440, 420) + who('bit', { x: 420, y: 960, k: 1.9, A: [.16, .1], B: [.42, -.16], t: v.t, eyes: v.on('passwords') > .5 ? '#ffd166' : undefined, face: { smile: -.2, open: v.on('passwords') } })
  + put(1100, 430, note(v.on('send') > .3 ? 'SEND ME THE' : '...', v.on('passwords') > .2 ? 'PASSWORDS' : ''), 2 + .18 * v.on('passwords'), -4), { pops: ['passwords'] });
view('hook_4', v => {
  const p = v.after(.35, .9);
  return den() + who('bit', { ...walk(v.t, 0, .8, 440, 720), A: [.3, .02], B: [.34, .02], t: v.t, inB: h => put(h[0] + 60, h[1] - 48, parcel('passwords', '#ffe9a8', 220, 95)), face: { smile: .2 } })
    + who('sneak', { x: 1230, f: -1, lean: 6 * p, A: mixP([.05, .3], [.3, .06], p), B: mixP([.08, .3], [.36, 0], p), face: { smile: 1 } });
}, { pops: ['just'] });

// ---- problem
view('problem_1', v => {
  const cut = v.at('An agent') - .1, legs = v.after(cut + .1, .35);
  if (v.t < cut) return web('#e4ecd9') + put(960, 440, browser(620, 420, [0, 1, 2].map(i => circ(-60 + i * 60, 40 - Math.max(0, wave(v.t + i * .15, 1.4, 22)), 17, INK, 0)).join('') + text(0, 150, 'chatbot', 48)), 1) + put(1450, 250, bubble(330, 140, text(0, 18, v.t < .55 ? 'Hello!' : 'I can explain!', 42), -1), 1);
  return web('#e4ecd9') + who('bit', { x: 960, k: 1.55, up: (1 - legs) * 60, A: mixP([-.05, .2], [-.33, -.2], v.on('hands')), B: mixP([.07, .2], [.36, -.2], v.on('hands')), t: v.t, face: { smile: 1, open: v.on('hands') * .7 } })
    + put(650, 420, gear(56, v.t * 60), v.pop('hands')) + put(1290, 420, folder(), v.pop('hands'));
}, { scene: true, pops: ['hands'] });
view('problem_2', v => {
  const at = ['commands', 'files', 'web'].map(w => v.pop(w)), last = at[2] > .1 ? 2 : at[1] > .1 ? 1 : 0;
  return web() + who('bit', { x: 960, y: 850, k: 1.25, f: last === 1 ? -1 : 1, A: [-.2, .1], B: at[0] ? [[.36, -.12], [.36, -.12], [.18, -.33]][last] : [.1, .3], t: v.t, face: { smile: .9 } })
    + put(1480, 420, browser(480, 330, text(0, 60, '&gt; run tests', 44), 'commands', '#aab2d6'), at[0]) + put(430, 430, folder('#f4c15d', 330), at[1] * 1.15) + put(430, 560, text(0, 0, 'files', 48), at[1]) + put(960, 170, browser(430, 230, circ(0, 34, 52, '#9cc3e6', 7) + line([[-52, 34], [52, 34]], 6) + oval(0, 34, 22, 52, 'none', 6), 'web'), at[2]);
}, { pops: ['commands', 'files', 'web'] });
view('problem_3', v => {
  const aim = v.on('target', .5), zoom = 1 + .25 * aim;
  return cam(zoom, 960, 520, web('#f3dfd6') + put(960, 480, circ(0, 0, 330 * aim, RED, 9) + circ(0, 0, 250 * aim, PAPER, 9) + circ(0, 0, 165 * aim, RED, 9)) + who('bit', { x: 960, k: 1.2, A: [-.12, .26], B: mixP(v.on('useful') ? mixP([.1, .3], [.24, -.26], v.on('useful')) : [.1, .3], [.12, -.1], aim), t: v.t, face: { smile: mix(1, -.8, aim) }, eyes: aim > .5 ? '#ffd166' : undefined })
    + put(1210, 330, tick(60), v.pop('useful') * (1 - aim)));
}, { pops: ['useful', 'target'] });
view('problem_4', v => {
  const no = v.on('break', .4);
  return den() + box(1150, 170, 400, 600, '#6d7390', 12, 10) + circ(1230, 480, 26, '#ffd166', 8) + put(1350, 440, lock(), 1.7) + who('sneak', { ...walk(v.t, 0, .7, 520, 790), A: [-.1, .26], B: mixP([.3, .04], [.05, -.02], no), face: { smile: 1, look: mix(1, -1, no) }, inB: h => no > .8 ? '' : line([h, [h[0] + 110, h[1] - 60], [h[0] + 135, h[1] - 38]], 13, '#c94f4f') });
}, { pops: ['break'] });
view('problem_5', v => {
  const hide = v.on('hide', .9);
  return web('#d8d0ea') + put(1080, 440, browser(900, 640, [0, 1, 2, 3, 4].map(i => line([[-370, -160 + i * 90], [[330, 250, 360, 200, 300][i], -160 + i * 90]], 14, '#c3c7d6')).join(''), 'Free recipes'))
    + put(mix(620, 1130, hide), mix(560, 520, hide), note('SECRET', 'ORDER'), .72 - .25 * hide, -10 + 10 * hide) + who('sneak', { x: 470, k: 1.15, y: 850, lean: 10 * hide, A: [-.06, .28], B: mixP([.24, -.02], [.36, -.1], hide), face: { smile: 1 } });
}, { pops: ['hide'] });
view('problem_5@and wait', v => {
  const go = walk(v.t, 0, 1.15, 300, 640), hit = v.on('read', .35);
  return web('#d8d0ea') + put(1240, 430, browser(860, 620, [0, 1, 3, 4].map(i => line([[-350, -150 + i * 90], [[310, 230, 340, 280, 280][i], -150 + i * 90]], 14, '#c3c7d6')).join('') + put(-90, 40, note('SECRET', 'ORDER'), .55 + .35 * hit, -3), 'Free recipes'))
    + who('bit', { ...go, k: 1.25, y: 850, A: [-.05, .28], B: mixP([.1, .28], [.34, -.12], v.after(1.1, .3)), t: v.t, eyes: hit > .5 ? RED : undefined, face: { smile: mix(.8, -.4, hit) } });
}, { pops: ['read'] });
view('problem_6', v => {
  const a = v.on('prompt', .4);
  return web('#f1d7d3') + who('bit', { x: 960, y: 1130, k: 2.35, A: [-.1, .3], B: [.12, .3], t: v.t, eyes: RED, face: { smile: -.5 }, nod: wave(v.t, 1.5, 2) }) + put(mix(250, 645, a), 330, poly([[-150, -34], [70, -34], [70, 34], [-150, 34]], '#ffe9a8', 8) + line([[70, 0], [185, 0]], 9) + line([[-150, 0], [-220, 0]], 10) + line([[-220, -38], [-220, 38]], 12) + text(-40, 14, 'ORDER', 40, RED)) + put(1460, 230, text(0, 0, 'prompt', 84) + text(0, 92, 'injection', 84, RED), v.pop('prompt'));
}, { pops: ['prompt'] });
view('problem_7', v => {
  const toss = v.on('deleting', .7), oops = v.on('wrong', .35), arc = Math.sin(toss * Math.PI) * 190;
  return office() + put(1180, 690, poly([[-95, -120], [95, -120], [72, 110], [-72, 110]], '#aab2c8', 8) + [-40, 0, 40].map(x => line([[x, -85], [x * .8, 80]], 7)).join('')) + (toss < 1 ? put(mix(800, 1180, toss), mix(560, 620, toss) - arc, folder('#9cc3e6', 180) + text(0, 26, 'thesis', 38), 1, toss * 120, 1) : '')
    + who('bit', { x: 660, k: 1.2, A: mixP([.2, 0], [-.24, -.24], oops), B: mixP(mixP([.3, .02], [.34, -.2], toss), [.26, -.24], oops), t: v.t, face: { smile: mix(.8, -1, oops), open: oops } })
    + who('maya', { x: 1560, f: -1, A: mixP([.05, .3], [.12, -.18], oops), B: mixP([.08, .3], [.2, -.16], oops), face: { smile: -oops, open: oops, brow: -oops } });
}, { pops: ['mistakes', 'wrong'] });

// ---- two ideas
const rules = (v, marks = 0) => box(-210, -300, 420, 600, PAPER, 14, 9) + box(-90, -330, 180, 56, '#aab2c8', 10, 7) + text(0, -205, 'BLOCK LIST', 46) + ['delete all', 'bad-site.com', 'send keys'].map((s, i) => text(-165, -100 + i * 110, s, 40, INK, 'start') + (marks > i ? put(160, -114 + i * 110, cross(26)) : '')).join('');
view('tries_1', v => web('#e6e9da') + who('maya', { x: 520, k: 1.25, y: 850, A: mixP([.02, .28], [-.05, .3], v.on('Idea')), B: mixP([.12, -.1], [.36, -.14], v.on('Idea')), face: { brow: -.4, smile: mix(-.4, .7, v.on('Idea')), look: 1 } })
  + put(700, 200, text(0, 0, '?', 150), v.pop('how') * (1 - v.on('Idea'))) + put(1240, 480, rules(v, 0), v.pop('Idea')) + put(880, 210, circ(0, 0, 70, '#ffd166', 8) + text(0, 26, '1', 76), v.pop('one')), { scene: true, pops: ['Idea', 'strict'] });
view('tries_2', v => {
  const x = mix(260, 770, v.after(0, .7)), hit = v.on('block', .22);
  return wall('#e6e9da', '#c9c3ad') + put(1400, 440, rules(v, v.on('list') > .3 ? 1 : 0), 1) + box(930, 330, 64, 470 * 1, '#8d93a8', 10, 8) + put(962, 470, cross(70), v.pop('block')) + put(x - 40 * hit, 690, parcel('delete all', '#f0b9a8', 250, 130), 1, -6 * hit) + line([[120, 760], [930, 760]], 10);
}, { pops: ['block'] });
view('tries_3', v => {
  const items = ['fix bug', 'new tool?', 'odd link', 'rename', 'copy data', 'weird file', 'update', '???'];
  return wall('#e6e9da', '#c9c3ad') + put(1540, 450, rules(v, 0), .95, 5 * v.on('no list')) + items.map((s, i) => { const t = clamp((v.t - i * .24) / .4), p = t * t; return t <= 0 ? '' : put(290 + (i % 4) * 215 + (i > 3 ? 60 : 0), mix(-100, i > 3 ? 575 : 725, p), parcel(s, ['#e9c79b', '#bcd6ea', '#cfe0b4', '#f0b9a8'][i % 4], 205, 125), 1, (i % 3 - 1) * 5); }).join('')
    + who('maya', { x: 1170, f: -1, A: mixP([.05, .28], [-.22, -.25], v.on('covers')), B: mixP([.1, .28], [.24, -.25], v.on('covers')), face: { brow: -.8, smile: -.9, open: v.on('covers') * .6 } });
}, { pops: ['messy', 'covers'] });
view('tries_4', v => web('#e2dcef') + (v.on('watch') > 0 ? grp(poly([[640, 560], [1420, 330], [1420, 860]], 'rgba(255,225,120,.5)', 0), '', v.on('watch')) : '') + put(880, 210, circ(0, 0, 70, '#ffd166', 8) + text(0, 26, '2', 76), v.pop('two')) + who('bit', { x: 1240, k: 1.2, y: 850, A: mixP([-.05, .3], [.2, .05], v.on('first')), B: mixP([.07, .3], [.3, .02], v.on('first')), t: v.t, face: { look: v.on('watch') > .5 ? -1 : 1 } }) + (v.on('first') > 0 ? put(1395, 610, folder(), v.on('first')) : '')
  + watcher(mix(-250, 600, v.on('second', .6)), 610, { t: v.t, k: 1.1, look: 1 }), { pops: ['two', 'watch'] });
view('tries_5', v => {
  const read = v.on('tricks', .35), fool = v.on('fooled', .4);
  return den() + watcher(960, 520, { t: v.t, k: 1.35, look: mix(0, 1, read) * (1 - fool), dizzy: fool > .5 }) + who('sneak', { x: 1500, f: -1, A: [-.05, .28], B: mixP([.1, .28], [.4, -.1], v.on('reads')), face: { smile: 1 } }) + put(mix(1500, 1230, v.on('reads', .5)), 400, note("I'M SAFE,", 'TRUST ME'), .95 * v.on('reads', .3), -5)
    + who('bit', { ...walk(v.t, v.at('fooled') - .2, v.at('fooled') + 1.2, 600, 200), k: 1.05, f: -1, A: [.1, .1], B: [.26, .04], t: v.t, eyes: RED, inB: h => put(h[0] - 60, h[1] - 44, parcel('passwords', '#ffe9a8', 200, 88)), face: { smile: .3 } });
}, { pops: ['tricks', 'fooled'] });

// ---- the guard
view('guard_1', v => {
  const up = v.on('third', .4);
  return wall('#dbe7f3', '#b9c4d6') + put(960, 390, box(-520, -270, 1040, 540, PAPER, 18, 10) + text(0, -150, 'Google DeepMind', 60) + text(0, -80, '21 December 2026', 42, '#777585') + put(-300, 90, text(0, 26, '1', 90, '#b9b7c2')) + put(-300, 80, cross(40), 1 * v.on('shared')) + put(0, 90, text(0, 26, '2', 90, '#b9b7c2')) + put(0, 80, cross(40), 1 * v.on('shared', .3, .25)) + put(300, 80, circ(0, 0, 88, '#ffd166', 9) + text(0, 34, '3', 100), up))
    + who('dev', { ...walk(v.t, 0, 1, 60, 260), A: [-.05, .3], B: mixP([.08, .3], [.36, -.22], v.on('Google')), y: 880, k: 1.1, face: { smile: .7 } });
}, { scene: true, pops: ['third'] });
view('guard_2', v => {
  const cut = v.at('Think') - .1, sal = v.on('door', .4);
  if (v.t < cut) return web('#dbe7f3') + put(960, 440, shield(), 2.6 * v.pop('They')) + put(960, 470, text(0, 0, 'AI', 100, PAPER), v.pop('agent')) + put(960, 790, text(0, 0, 'security oversight agent', 76), v.pop('oversight'));
  return gate(0) + guard({ x: 850, y: 885, k: 1.15, f: -1, A: [-.12, .24], B: mixP([.1, .28], [.13, -.21], sal), face: { smile: .3, brow: .3 } });
}, { pops: ['door'] });
view('guard_3', v => {
  const stop = v.on('action', .4), p = walk(v.t, 0, v.at('action'), 60, 500);
  return gate(0) + who('bit', { ...p, y: 880, k: 1.05, A: [.3, .06], B: [.36, .04], t: v.t, inB: h => put(h[0] + 40, h[1] - 42, parcel('action', '#e9c79b', 170, 95)), face: { smile: .7 } }) + guard({ x: 930, y: 880, f: -1, A: [-.1, .28], B: mixP([.1, .3], [.35, -.05], stop), face: { brow: .5, smile: 0 } })
    + put(790, 260, bubble(270, 120, text(0, 16, 'Hold on.', 46), 1), v.pop('pass'));
}, { pops: ['action', 'pass'] });

// ---- checks
const step = (i, s) => put(150, 130, circ(0, 0, 62, '#ffd166', 8) + text(0, 24, String(i), 70)) + text(240, 152, s, 60, INK, 'start');
view('checks_1', v => {
  const scan = v.after(.5, 1.3);
  return web('#dbe7f3') + step(1, 'Plain code first') + line([[200, 720], [1720, 720]], 16) + [0, 1, 2, 3, 4, 5].map(i => circ(300 + i * 264, 752, 26, '#aab2c8', 7)).join('') + put(mix(330, 1330, scan), 645, parcel('run tests', '#e9c79b', 250, 140)) + box(800, 300, 320, 470, '#5b86cf', 20, 9) + box(850, 360, 220, 130, '#23324f', 10, 7) + text(960, 442, 'if / else', 46, '#7df3e1')
    + [0, 1, 2].map(i => circ(890 + i * 70, 560, 20, v.t > .5 + i * .35 ? '#8fe388' : '#4a5a80', 6)).join('') + put(1330, 510, tick(52), v.pop('code'));
}, { scene: true, pops: ['code'] });
view('checks_2', v => web('#dbe7f3') + who('sneak', { x: 480, k: 1.15, y: 850, lean: 5, A: mixP([.1, .2], [.26, -.12], v.on('fall')), B: mixP([.2, .1], [.36, -.06], v.on('fall')), face: { smile: mix(1, -1, v.on('story')) } }) + put(620, 170, bubble(560, 150, text(0, 18, 'My grandma needs it!', 46)), v.pop('Code') * 1)
  + box(1120, 230, 420, 620, '#5b86cf', 24, 9) + box(1180, 310, 300, 190, '#23324f', 12, 7) + text(1330, 428, v.on('clever') > .5 ? 'NO.' : '...', 84, v.on('clever') > .5 ? '#ff9b8a' : '#7df3e1') + [0, 1, 2].map(i => circ(1250 + i * 80, 600, 24, v.on('clever') > .5 ? RED : '#4a5a80', 7)).join(''), { pops: ['clever'] });
view('checks_3', v => {
  const ask = v.on('asks', .45), one = v.on('one', .4);
  return web('#e2dcef') + step(2, 'AI only when needed') + guard({ x: 520, y: 850, k: 1.15, A: [-.1, .28], B: mixP(mixP([.1, .28], [.13, -.1], v.on('judgment')), [.38, -.04], ask), face: { brow: -.2, look: 1 } }) + put(700, 380, text(0, 0, '?', 130), v.pop('judgment') * (1 - ask)) + watcher(1450, 590, { t: v.t, look: mix(0, -1, ask), k: 1.1 })
    + put(mix(720, 1080, ask), 520, parcel('odd link', '#f0b9a8', 230, 130), ask) + put(1080, 512, circ(0, 0, 152 * one, 'rgba(255,255,255,0)', 12, '#e9a23b'));
}, { pops: ['judgment', 'asks'] });
view('checks_4', v => {
  const look = v.on('known', .5), stop = v.on('before', .3);
  return web('#dbe7f3') + put(1330, 440, browser(740, 600, ['tool-a', 'free-gift', 'chart-kit'].map((s, i) => box(-300, -190 + i * 145, 600, 112, i === 1 && look > .5 ? '#f3c0b8' : '#eceaf2', 12, 6) + text(-265, -118 + i * 145, s, 46, INK, 'start') + (i === 1 ? put(230, -134 + i * 145, cross(36), look) : put(230, -134 + i * 145, tick(36), look))).join(''), 'code check', '#f4c15d'))
    + guard({ x: 480, y: 850, k: 1.15, A: [-.08, .28], B: mixP([.14, .1], [.36, -.08], look), inB: h => put(h[0] + 20, h[1] - 20, glass(), 1.2), face: { look: 1, brow: .5 * stop } }) + put(700, 180, bubble(280, 120, text(0, 16, 'Found it.', 46)), v.pop('before'));
}, { pops: ['known', 'before'] });
const pins = [[550, 340], [960, 590], [1370, 340]];
const board = (v, a, b, c) => wall('#cdb08a', '#8f7355', 870) + box(170, 70, 1580, 760, '#d9b98e', 14, 14, '#7c5c3f') + (b > 0 ? line([pins[0], mixP(pins[0], pins[1], b)], 9, RED) : '') + (c > 0 ? line([pins[1], mixP(pins[1], pins[2], c)], 9, RED) : '')
  + put(...pins[0], note('stranger’s', 'note'), a, -4) + put(...pins[1], folder('#f4c15d', 260) + text(0, 26, 'secret', 44), b > .6 ? back((b - .6) / .4) : 0) + put(...pins[2], browser(340, 230, text(0, 50, 'odd-site', 46)), c > .6 ? back((c - .6) / .4) : 0);
view('checks_5', v => {
  const drop = p => v.on(p, .5), trail = v.on('track', 1.6);
  return web('#e6e9da') + step(3, 'Remember the trail') + dash([[300, 690], [mix(300, 1500, trail), 690]], 12, '#777585', 24) + put(330, 520, browser(290, 200, text(0, 40, 'web', 48))) + put(mix(330, 1500, trail), 610, paper(4, 120, 150) + put(48, -64, circ(0, 0, 30, RED, 6) + text(0, 13, 'W', 36, PAPER))) + put(1500, 380, folder('#9cc3e6', 250), drop('files'))
    + guard({ x: 960, y: 900, k: .92, A: [-.1, .28], B: [.2, .02], inB: h => put(h[0] + 14, h[1], glass(), .8), face: { look: trail > .5 ? 1 : -1 } });
}, { pops: ['track'] });
view('checks_6', v => {
  const plan = v.on('one plan', .4);
  return board(v, v.pop('stranger\'s'), v.on('secret', .7), v.on('odd', .7)) + (plan > 0 ? put(960, 445, `<ellipse cx="0" cy="0" rx="735" ry="345" fill="none" stroke="${RED}" stroke-width="16" stroke-dasharray="${n(plan * 3600)} 9999"/>`) : '');
}, { pops: ['secret', 'odd', 'one plan'] });

// ---- verdict
view('verdict_1', v => web('#efe6d2') + guard({ x: 960, y: 900, k: 1.05, f: 1, A: mixP([-.08, .28], [-.3, -.2], v.on('allow')), B: mixP([.1, .28], [.32, -.2], v.on('deny')), face: { look: v.on('deny') > .5 ? 1 : v.on('allow') > .5 && v.on('ask') < .5 ? -1 : 0, brow: .2 } })
  + [['allow', 400, tick(110), GREEN], ['ask', 960, pause(110), '#b9741b'], ['deny', 1520, cross(110), RED]].map(([w, x, icon, c]) => put(x, x === 960 ? 190 : 330, icon + text(0, 185, w === 'ask' ? '' : w.toUpperCase(), 66, c), v.pop(w))).join('') + put(1165, 210, text(0, 0, 'ASK', 66, '#b9741b'), v.pop('ask')), { scene: true, pops: ['allow', 'ask', 'deny'] });
view('verdict_2', v => {
  const p = walk(v.t, 0, 2.05, 260, 1660);
  return gate(v.after(.05, .35), 1240) + guard({ x: 1370, y: 850, f: -1, A: [-.1, .28], B: mixP([.1, .28], [.27, -.22], v.on('goes', .3)), face: { smile: 1 } }) + who('bit', { ...p, y: 900, k: 1.05, A: [.3, .06], B: [.36, .04], t: v.t, inB: h => put(h[0] + 40, h[1] - 42, parcel('run tests', '#cfe0b4', 190, 95)), face: { smile: 1 } }) + put(960, 160, tick(64), v.pop('straight'));
}, { pops: ['straight'] });
view('verdict_3', v => {
  const stop = v.on('sending', .4);
  return gate(0, 1240) + who('bit', { ...walk(v.t, 0, 1.2, 180, 560), y: 880, k: 1.05, A: [.3, .06], B: [.36, .04], t: v.t, inB: h => put(h[0] + 44, h[1] - 42, parcel('send data', '#f0b9a8', 200, 95)), face: { smile: mix(.7, 0, stop), look: 1 } })
    + guard({ x: 1010, y: 880, f: -1, A: [-.1, .28], B: mixP([.1, .3], [.35, -.06], stop), face: { brow: .3, smile: 0 } }) + put(430, 200, browser(420, 200, text(0, 56, 'unfamiliar site', 46)), v.pop('unfamiliar')) + put(790, 200, pause(66), v.pop('sending'));
}, { pops: ['sending', 'unfamiliar'] });
view('verdict_3@can pause', v => {
  const press = v.on('approve', .35);
  return office() + put(1130, 430, box(-330, -260, 660, 520, PAPER, 30, 10) + put(0, -165, pause(50)) + text(0, -50, 'Send this data', 48) + text(0, 10, 'to a new site?', 48) + box(-270, 80, 250, 110, press > .6 ? GREEN : '#cfe0b4', 20, 8) + text(-145, 152, 'Allow', 48, press > .6 ? PAPER : INK) + box(20, 80, 250, 110, '#f0b9a8', 20, 8) + text(145, 152, 'Stop', 48))
    + who('maya', { x: 770, y: 900, k: 1.3, A: [-.04, .28], B: press > 0 ? { at: mixP([860, 540], [935, 585], press) } : mixP([.1, .28], [.12, -.1], v.after(.1, .3)), face: { brow: -.2, smile: .5 * press, look: 1 } });
}, { pops: ['approve'] });
view('verdict_4', v => {
  const slam = v.on('blocked', .22), rush = v.after(0, Math.max(.5, v.at('blocked')));
  return gate(1 - clamp(v.after(.2, .4)), 1120) + guard({ x: 1270, y: 870, f: -1, lean: 6 * slam, A: mixP([-.08, .28], [.24, -.02], slam), B: mixP([.1, .28], [.38, -.06], slam), face: { brow: 1, smile: -.3 }, inB: h => put(h[0] - 20, h[1], shield(), .95) })
    + who('sneak', { x: mix(140, 560, rush) - 130 * slam, y: 870, go: 420 * rush, w: 1 - slam, lean: mix(14, -22, slam), A: mixP([.2, 0], [-.1, -.3], slam), B: mixP([.34, .02], [.25, -.3], slam), up: 26 * Math.sin(slam * Math.PI), face: { smile: mix(1, -1, slam), open: slam } }) + put(800, 330, cross(100), v.pop('blocked'));
}, { pops: ['blocked'] });

// ---- results
view('results_1', v => wall('#dbe7f3', '#b9c4d6') + who('dev', { x: 330, k: 1.2, y: 870, A: [-.06, .29], B: mixP([.1, .28], [.36, -.16], v.on('Google\'s')), face: { smile: mix(0, 1, v.on('promising')), brow: -.2 } })
  + ['4×', '~3×', '~99%'].map((s, i) => { const p = v.on('early', .4, i * .35), shown = p > .5; return put(780 + i * 370, 400, grp(box(-155, -200, 310, 400, shown ? PAPER : '#8a78b8', 24, 10) + text(0, 36, shown ? s : '?', shown ? 104 : 150, shown ? GREEN : PAPER), `scale(${Math.max(.03, Math.abs(1 - 2 * p)).toFixed(3)} 1)`)); }).join(''), { scene: true, pops: ['early'] });
view('results_2', v => {
  const row = (y, count, label, c, p) => text(200, y - 105, label, 52, INK, 'start') + box(200, y - 75, 1520, 150, PAPER, 16, 8) + Array.from({ length: count }, (_, i) => put(mix(120, 330 + i * 350, clamp(p * 1.6 - i * .15)), y, bug(c, v.t + i), clamp(p * 4))).join('');
  const bug = (c, t) => oval(0, 0, 62, 42, c, 7) + circ(60, 0, 24, INK, 0) + [-30, 0, 30].map(x => line([[x, -40], [x + wave(t, 2, 8), -62]], 7) + line([[x, 40], [x - wave(t, 2, 8), 62]], 7)).join('');
  return web('#efe6d2') + row(330, 4, 'AI-only monitor', '#dd7f5a', v.on('got through', 1.1)) + row(670, 1, 'Google’s guard', '#dd7f5a', v.on('than', .8)) + put(1430, 670, text(0, 26, '4× less often', 76, GREEN), v.pop('monitor'));
}, { pops: ['got', 'four', 'monitor'] });
view('results_3', v => {
  const cut = v.at('Added') - .1;
  if (v.t < cut) return wall('#e8e4f1', '#bdb7cc') + who('dev', { x: 560, y: 860, k: 1.2, A: [.12, .05], B: mixP([.2, .06], [.34, -.05], v.on('tested')), inB: h => put(h[0] + 24, h[1] - 8, glass(), 1.1), face: { brow: .2, look: 1 } }) + put(1150, 430, shield(), 2.5) + [0, 1, 2].map(i => put(1150 + (i - 1) * 110, 420, line([[-20, -20], [20, 20]], 9) + line([[20, -20], [-20, 20]], 9), v.on('tested', .3, i * .12))).join('') + text(1150, 140, 'outside test', 60);
  const bar = v.on('cut', .7), base = 700;
  return web('#efe6d2') + text(960, 110, 'Successful prompt injections', 62) + line([[380, base], [1560, base]], 10) + box(500, base - 480 * v.after(cut + .1, .5), 260, 480 * v.after(cut + .1, .5), '#dd7f5a', 8, 9) + text(630, 770, 'existing safeguards', 44) + (v.on('safeguards') > 0 ? box(1130, base - mix(480, 168, bar) * v.on('safeguards'), 260, mix(480, 168, bar) * v.on('safeguards'), GREEN, 8, 9) + text(1260, 770, 'plus the guard', 44) : '')
    + put(1260, 420, text(0, 0, 'nearly 3× fewer', 66, GREEN), v.pop('nearly')) + text(960, 865, 'Gray Swan AI, agent on Gemini 3.8 Flash', 38, '#777585');
}, { pops: ['Swan', 'cut', 'nearly'] });
view('results_4', v => {
  const p = v.on('nearly', 1.7);
  return web('#e6e9da') + Array.from({ length: 100 }, (_, i) => { const on = clamp(p * 110 - i), x = 330 + (i % 20) * 66, y = 250 + Math.floor(i / 20) * 88; return i === 99 ? put(x, y, circ(0, 0, 25, '#e9a23b', 6) + line([[-6, -9], [-6, 9]], 6, PAPER) + line([[6, -9], [6, 9]], 6, PAPER), 1 + .5 * v.on('interruption')) : circ(x, y, 23, on > .5 ? '#8fb369' : '#dcdad3', 5); }).join('')
    + put(960, 140, text(0, 0, 'nearly 99% pass', 78), v.pop('99')) + who('bit', { ...walk(v.t, 0, v.d, 140, 1560), y: 905, k: .62, B: [.22, -.2], A: [-.1, .25], t: v.t, face: { smile: 1 } });
}, { pops: ['99'] });

// ---- limits
view('limits_1', v => {
  const st = v.on('early', .25);
  return wall('#efe6d2', '#c7b299') + put(1160, 440, box(-440, -320, 880, 640, PAPER, 16, 10) + text(0, -215, 'RESULTS', 74) + ['4× less often', 'nearly 3× fewer', 'nearly 99% pass'].map((s, i) => text(-330, -110 + i * 95, s, 52, '#777585', 'start')).join('') + text(0, 260, 'published by Google', 48, '#a23b3b') + (v.on('published') > 0 ? line([[-245, 282], [mix(-245, 245, v.on('published', .6)), 282]], 9, RED) : ''))
    + (st > 0 ? put(1220, 440, box(-330, -75, 660, 150, 'rgba(255,253,246,.85)', 14, 12, RED) + text(0, 26, 'EARLY ASSESSMENT', 62, RED), mix(1.9, 1, st), -9, st) : '') + who('maya', { x: 430, y: 870, k: 1.25, A: [-.05, .29], B: mixP([.18, .02], [.12, -.1], st), inB: h => st > .5 ? '' : put(h[0] + 24, h[1] - 14, glass(), 1.05), face: { brow: -.3, smile: 0, look: 1 } });
}, { scene: true, pops: ['early'] });
view('limits_2', v => {
  const fly = v.on('no single', 1.4), slip = v.on('every', .7);
  return den() + put(1010, 470, shield(), 2.7) + [0, 1, 2].map(i => { const p = clamp(fly * 1.5 - i * .25), y = 300 + i * 150, x = mix(180, 760, p) - (p === 1 ? 60 : 0); return put(x, y, line([[-90, 0], [40, 0]], 14, '#ffb4a6') + poly([[40, -26], [88, 0], [40, 26]], RED, 6)); }).join('')
    + put(mix(120, 1640, slip), 130 + 60 * Math.sin(slip * Math.PI), line([[-90, 0], [40, 0]], 14, '#ffb4a6') + poly([[40, -26], [88, 0], [40, 26]], RED, 6), slip > 0 ? 1 : 0) + guard({ x: 1400, y: 880, k: 1.05, f: slip > .6 ? 1 : -1, A: [-.05, .28], B: mixP([.3, .05], [.2, -.3], slip), face: { brow: -.8 * slip, open: slip, smile: -.5 } });
}, { pops: ['single', 'every'] });
view('limits_3', v => web('#dbe7f3') + put(520, 420, browser(680, 470, text(0, 0, 'Antigravity', 72) + box(-150, 60, 300, 90, mix(0, 1, v.on('Auto')) > .5 ? GREEN : '#c3c7d6', 45, 8) + circ(mix(-104, 104, v.on('Auto')), 105, 34, PAPER, 7), 'Auto mode'), v.pop('The')) + put(1400, 420, box(-190, -330, 380, 660, '#454b63', 44, 10) + box(-160, -285, 320, 570, PAPER, 18, 6) + text(0, -190, 'Gemini app', 50) + ['&gt; run code', '...', 'done'].map((s, i) => v.on('code', .3, i * .3) > .5 ? text(-120, -60 + i * 80, s, 44, '#5b86cf', 'start') : '').join('') + put(0, 200, shield(), .75 * v.pop('app')), v.pop('The', .25))
  + put(240, 610, shield(), .95 * v.pop('Auto')) + who('bit', { ...walk(v.t, .4, 2.0, 960, 1050), y: 900, k: .95, t: v.t, B: [.2, -.22], face: { smile: 1 } }), { pops: ['Auto', 'code'] });

// ---- end: back to Maya's office, now with a guard
view('end_1', v => {
  const give = v.on('hand', .4);
  return office() + who('maya', { x: 640, y: 850, k: 1.3, A: [-.05, .29], B: mixP([.16, .08], [.32, -.02], give), inB: h => put(h[0] + 26, h[1] + 26, circ(0, 0, 30, 'none', 11, '#d79a2b') + line([[0, 30], [0, 120], [30, 120]], 12, '#d79a2b') + line([[0, 90], [24, 90]], 12, '#d79a2b')), face: { smile: mix(.7, -.1, v.on('keys')), brow: -.5 * v.on('keys'), look: 1 } })
    + who('bit', { x: 1240, y: 850, k: 1.25, f: -1, A: [.1, .24], B: mixP([.08, .3], [.33, .02], give), t: v.t, face: { smile: 1 } });
}, { scene: true, pops: ['keys'] });
view('end_2', v => office() + who('maya', { x: 860, y: 1180, k: 2.6, A: [-.05, .3], B: mixP([.1, .3], [.2, -.16], v.on('one')), face: { brow: -.4, smile: .3, look: mix(.2, 1, v.on('question')) } }) + put(1390, 330, circ(0, 0, 170, '#ffd166', 10) + text(0, 88, '?', 250), v.pop('question')), { pops: ['question'] });
view('end_3', v => {
  const tip = v.on('door', .4), in_ = walk(v.t, .1, 1.5, 200, 560);
  return gate(.0, 1160) + guard({ x: 930, y: 885, k: 1.15, f: -1, A: [-.12, .24], B: mixP([.1, .28], [.14, -.21], tip), face: { smile: mix(0, 1, tip), brow: .2 } }) + who('bit', { ...in_, y: 885, k: 1.05, A: [-.06, .29], B: mixP([.08, .3], [.22, -.26], v.after(1.6, .4)), t: v.t, face: { smile: 1 } }) + put(480, 200, text(0, 0, 'Source: Google DeepMind blog, 21 Dec 2026', 34, '#777585'), v.after(1.7, .4));
}, { pops: ['door'] });
