// Vertical framing of views.js: a slice of the wide view where it still reads, otherwise the same event restaged for x 0..1080.
tall('hook_1', [130, 1330]);
tall('hook_2', [380, 1250, 500]);
tall('hook_3', v => web('#dcebe7') + spot(540, 210, 440) + who('bit', { x: 540, y: 1200, k: 1.65, A: [-.24, -.2], B: [.24, -.2], t: v.t, eyes: v.on('passwords') > .5 ? '#ffd166' : undefined, face: { look: 0, smile: -.2, open: v.on('passwords') } })
  + put(540, 200, note(v.on('send') > .3 ? 'SEND ME THE' : '...', v.on('passwords') > .2 ? 'PASSWORDS' : ''), 2.25 + .15 * v.on('passwords'), -3));
tall('hook_4', [400, 1420]);

tall('problem_1', v => {
  const cut = v.at('An agent') - .1, legs = v.after(cut + .1, .35);
  if (v.t < cut) return web('#e4ecd9') + put(540, 620, browser(760, 520, [0, 1, 2].map(i => circ(-75 + i * 75, 30 - Math.max(0, wave(v.t + i * .15, 1.4, 26)), 21, INK, 0)).join('') + text(0, 180, 'chatbot', 64))) + put(540, 130, bubble(480, 190, text(0, 22, v.t < .55 ? 'Hello!' : 'I can explain!', 58), -1));
  return web('#e4ecd9') + who('bit', { x: 540, y: 900, k: 1.75, up: (1 - legs) * 60, A: mixP([-.05, .2], [-.33, -.2], v.on('hands')), B: mixP([.07, .2], [.36, -.2], v.on('hands')), t: v.t, face: { smile: 1, open: v.on('hands') * .7 } })
    + put(190, 330, gear(66, v.t * 60), v.pop('hands')) + put(890, 330, folder(), 1.2 * v.pop('hands'));
});
tall('problem_2', v => {
  const at = ['commands', 'files', 'web'].map(w => v.pop(w)), last = at[2] > .1 ? 2 : at[1] > .1 ? 1 : 0;
  return web() + who('bit', { x: 540, y: 1000, k: 1.3, f: last === 1 ? -1 : 1, A: [-.2, .1], B: at[0] ? [[.32, -.14], [.32, -.14], [.3, -.2]][last] : [.1, .3], t: v.t, face: { smile: .9 } })
    + put(825, 330, browser(440, 290, text(0, 60, '&gt; run tests', 44), 'commands', '#aab2d6'), at[0]) + put(230, 330, folder('#f4c15d', 310), at[1] * 1.1) + put(230, 470, text(0, 0, 'files', 52), at[1]) + put(540, 60, browser(430, 230, circ(0, 34, 52, '#9cc3e6', 7) + line([[-52, 34], [52, 34]], 6) + oval(0, 34, 22, 52, 'none', 6), 'web'), at[2]);
});
tall('problem_3', [500, 1420]);
tall('problem_4', [440, 1590]);
tall('problem_5', v => {
  const hide = v.on('hide', .9);
  return web('#d8d0ea') + put(540, 240, browser(940, 600, [0, 1, 2, 3, 4].map(i => line([[-390, -150 + i * 88], [[350, 260, 380, 210, 320][i], -150 + i * 88]], 14, '#c3c7d6')).join(''), 'Free recipes'))
    + put(mix(420, 640, hide), mix(720, 330, hide), note('SECRET', 'ORDER'), 1 - .3 * hide, -10 + 10 * hide) + who('sneak', { x: 230, y: 1030, k: 1.2, lean: 10 * hide, A: [-.06, .28], B: mixP([.24, -.02], [.3, -.18], hide), face: { smile: 1 } });
});
tall('problem_5@and wait', v => {
  const go = walk(v.t, 0, 1.15, 60, 400), hit = v.on('read', .35);
  return web('#d8d0ea') + put(540, 240, browser(940, 600, [0, 1, 3, 4].map(i => line([[-390, -150 + i * 88], [[330, 250, 360, 300, 300][i], -150 + i * 88]], 14, '#c3c7d6')).join('') + put(100, 50, note('SECRET', 'ORDER'), .7 + .35 * hit, -3), 'Free recipes'))
    + who('bit', { ...go, k: 1.3, y: 1030, A: [-.05, .28], B: mixP([.1, .28], [.24, -.24], v.after(1.1, .3)), t: v.t, eyes: hit > .5 ? RED : undefined, face: { smile: mix(.8, -.4, hit) } });
});
tall('problem_6', v => {
  const a = v.on('prompt', .4);
  return web('#f1d7d3') + who('bit', { x: 640, y: 1330, k: 2.35, A: [-.1, .3], B: [.12, .3], t: v.t, eyes: RED, face: { smile: -.5 }, nod: wave(v.t, 1.5, 2) }) + put(mix(-80, 325, a), 590, poly([[-150, -34], [70, -34], [70, 34], [-150, 34]], '#ffe9a8', 8) + line([[70, 0], [185, 0]], 9) + line([[-150, 0], [-220, 0]], 10) + line([[-220, -38], [-220, 38]], 12) + text(-40, 14, 'ORDER', 40, RED)) + put(540, 90, text(0, 0, 'prompt', 120) + text(0, 125, 'injection', 120, RED), v.pop('prompt'));
});
tall('problem_7', v => {
  const toss = v.on('deleting', .7), oops = v.on('wrong', .35), arc = Math.sin(toss * Math.PI) * 260;
  return shift(-640, office()) + put(820, 800, poly([[-115, -140], [115, -140], [88, 130], [-88, 130]], '#aab2c8', 8) + [-48, 0, 48].map(x => line([[x, -100], [x * .8, 95]], 7)).join('')) + (toss < 1 ? put(mix(500, 820, toss), mix(620, 720, toss) - arc, folder('#9cc3e6', 200) + text(0, 26, 'thesis', 42), 1, toss * 120, 1) : '')
    + who('bit', { x: 330, y: 930, k: 1.55, A: mixP([.2, 0], [-.24, -.24], oops), B: mixP(mixP([.27, -.05], [.34, -.2], toss), [.26, -.24], oops), t: v.t, face: { smile: mix(.8, -1, oops), open: oops } });
});

tall('tries_1', v => web('#e6e9da') + who('maya', { x: 230, k: 1.35, y: 1010, A: mixP([.02, .28], [-.05, .3], v.on('Idea')), B: mixP([.12, -.1], [.33, -.14], v.on('Idea')), face: { brow: -.4, smile: mix(-.4, .7, v.on('Idea')), look: 1 } })
  + put(300, 330, text(0, 0, '?', 220), v.pop('how') * (1 - v.on('Idea'))) + put(730, 400, rules(v, 0), 1.1 * v.pop('Idea')) + put(230, 150, circ(0, 0, 90, '#ffd166', 8) + text(0, 34, '1', 98), v.pop('one')));
tall('tries_2', v => {
  const x = mix(-60, 540, v.after(0, .7)), hit = v.on('block', .22);
  return wall('#e6e9da', '#c9c3ad') + put(540, 200, rules(v, v.on('list') > .3 ? 1 : 0), .8) + box(700, 470, 74, 330, '#8d93a8', 10, 8) + put(737, 560, cross(80), v.pop('block')) + put(x - 40 * hit, 680, parcel('delete all', '#f0b9a8', 270, 150), 1, -6 * hit) + line([[-20, 760], [700, 760]], 10);
});
tall('tries_3', v => {
  const items = ['fix bug', 'new tool?', 'odd link', 'rename', 'copy data', 'weird file', 'update', '???'];
  return wall('#e6e9da', '#c9c3ad', 850) + put(540, 190, rules(v, 0), .78, 5 * v.on('no list')) + items.map((s, i) => { const t = clamp((v.t - i * .24) / .4), p = t * t, top = i > 4; return t <= 0 ? '' : put(top ? 215 + (i - 5) * 215 : i > 2 ? 230 + (i - 3) * 240 : 120 + i * 222, mix(-400, top ? 520 : i > 2 ? 663 : 806, p), parcel(s, ['#e9c79b', '#bcd6ea', '#cfe0b4', '#f0b9a8'][i % 4], 210, 130), 1, (i % 3 - 1) * 4); }).join('')
    + who('maya', { x: 890, y: 930, k: 1.1, f: -1, A: mixP([.05, .28], [-.22, -.25], v.on('covers')), B: mixP([.1, .28], [.24, -.25], v.on('covers')), face: { brow: -.8, smile: -.9, open: v.on('covers') * .6 } });
});
tall('tries_4', [390, 1500]);
tall('tries_5', v => {
  const read = v.on('tricks', .35), fool = v.on('fooled', .4);
  return shift(-420, den()) + watcher(430, 200, { t: v.t, k: 1.3, look: mix(0, 1, read) * (1 - fool), dizzy: fool > .5 }) + who('sneak', { x: 910, y: 980, k: 1.1, f: -1, A: [-.05, .28], B: mixP([.1, .28], [.28, -.2], v.on('reads')), face: { smile: 1 } }) + put(mix(860, 640, v.on('reads', .5)), 500, note("I'M SAFE,", 'TRUST ME'), .95 * v.on('reads', .3), -5)
    + who('bit', { ...walk(v.t, v.at('fooled') - .2, v.at('fooled') + 1.2, 560, 310), y: 1020, k: 1.05, f: -1, A: [.12, .14], B: [.3, .1], t: v.t, eyes: RED, inB: h => put(h[0] - 66, h[1] - 30, parcel('passwords', '#ffe9a8', 200, 88)), face: { smile: .3 } });
});

tall('guard_1', v => {
  const up = v.on('third', .4), done = v.on('shared');
  return wall('#dbe7f3', '#b9c4d6', 900) + put(540, 240, box(-490, -290, 980, 580, PAPER, 18, 10) + text(0, -160, 'Google DeepMind', 80) + text(0, -80, '21 December 2026', 50, '#777585') + put(-300, 100, text(0, 26, '1', 90, '#b9b7c2')) + put(-300, 100, cross(50), done) + put(0, 100, text(0, 26, '2', 90, '#b9b7c2')) + put(0, 100, cross(50), v.on('shared', .3, .25)) + put(300, 100, circ(0, 0, 100, '#ffd166', 9) + text(0, 38, '3', 112), up))
    + who('dev', { ...walk(v.t, 0, 1, 60, 480), A: [-.05, .3], B: mixP([.08, .3], [.26, -.24], v.on('Google')), y: 1020, k: 1.2, face: { smile: .7 } });
});
tall('guard_2', [420, 1500]);
tall('guard_3', [330, 1500]);

tall('checks_1', v => {
  const scan = v.after(.5, 1.3);
  return web('#dbe7f3') + shift(20, step(1, 'Plain code first')) + line([[-20, 850], [1100, 850]], 16) + [0, 1, 2, 3, 4].map(i => circ(90 + i * 225, 884, 28, '#aab2c8', 7)).join('') + put(mix(90, 910, scan), 765, parcel('run tests', '#e9c79b', 270, 150)) + box(350, 300, 380, 600, '#5b86cf', 20, 9) + box(400, 370, 280, 170, '#23324f', 10, 7) + text(540, 476, 'if / else', 58, '#7df3e1')
    + [0, 1, 2].map(i => circ(460 + i * 80, 640, 25, v.t > .5 + i * .35 ? '#8fe388' : '#4a5a80', 6)).join('') + put(910, 590, tick(64), v.pop('code'));
});
tall('checks_2', v => web('#dbe7f3') + who('sneak', { x: 250, k: 1.3, y: 990, lean: 5, A: mixP([.1, .2], [.26, -.12], v.on('fall')), B: mixP([.2, .1], [.33, -.06], v.on('fall')), face: { smile: mix(1, -1, v.on('story')) } }) + put(400, 90, bubble(680, 190, text(0, 20, 'My grandma needs it!', 56)), v.pop('Code'))
  + shift(-545, box(1120, 290, 420, 700, '#5b86cf', 24, 9) + box(1180, 370, 300, 190, '#23324f', 12, 7) + text(1330, 488, v.on('clever') > .5 ? 'NO.' : '...', 84, v.on('clever') > .5 ? '#ff9b8a' : '#7df3e1') + [0, 1, 2].map(i => circ(1250 + i * 80, 680, 26, v.on('clever') > .5 ? RED : '#4a5a80', 7)).join('')));
tall('checks_3', v => {
  const ask = v.on('asks', .45), one = v.on('one', .4);
  return web('#e2dcef') + put(-20, -60, step(2, 'AI only when needed')) + guard({ x: 220, y: 1000, k: 1.2, A: [-.1, .28], B: mixP(mixP([.1, .28], [.13, -.1], v.on('judgment')), [.34, -.02], ask), face: { brow: -.2, look: 1 } }) + put(420, 420, text(0, 0, '?', 180), v.pop('judgment') * (1 - ask)) + watcher(800, 400, { t: v.t, look: mix(0, -1, ask), k: 1.15 })
    + put(mix(480, 760, ask), 790, parcel('odd link', '#f0b9a8', 250, 145), ask) + put(760, 790, circ(0, 0, 160 * one, 'rgba(255,255,255,0)', 12, '#e9a23b'));
});
tall('checks_4', v => {
  const look = v.on('known', .5), stop = v.on('before', .3);
  return web('#dbe7f3') + put(610, 240, browser(800, 600, ['tool-a', 'free-gift', 'chart-kit'].map((s, i) => box(-350, -190 + i * 145, 700, 112, i === 1 && look > .5 ? '#f3c0b8' : '#eceaf2', 12, 6) + text(-315, -116 + i * 145, s, 56, INK, 'start') + (i === 1 ? put(280, -134 + i * 145, cross(38), look) : put(280, -134 + i * 145, tick(38), look))).join(''), 'code check', '#f4c15d'))
    + guard({ x: 230, y: 1040, k: 1.05, A: [-.08, .28], B: mixP([.14, .1], [.3, -.1], look), inB: h => put(h[0] + 20, h[1] - 20, glass(), 1.3), face: { look: 1, brow: .5 * stop } }) + put(740, 700, bubble(400, 160, text(0, 20, 'Found it.', 64)), v.pop('before'));
});
tall('checks_5', v => {
  const trail = v.on('track', 1.6);
  return web('#e6e9da') + put(0, -60, step(3, 'Remember the trail')) + dash([[190, 560], [mix(190, 890, trail), 560]], 12, '#777585', 24) + put(200, 290, browser(320, 220, text(0, 44, 'web', 56))) + put(mix(190, 890, trail), 480, paper(4, 120, 150) + put(48, -64, circ(0, 0, 30, RED, 6) + text(0, 13, 'W', 36, PAPER))) + put(880, 270, folder('#9cc3e6', 280), v.on('files', .5))
    + guard({ x: 480, y: 1030, k: .9, A: [-.1, .28], B: [.2, .02], inB: h => put(h[0] + 14, h[1], glass(), 1), face: { look: trail > .5 ? 1 : -1 } });
});
tall('checks_6', v => {
  const p = [[250, 90], [770, 390], [330, 720]], a = v.pop("stranger's"), b = v.on('secret', .7), c = v.on('odd', .7), plan = v.on('one plan', .4);
  return wall('#cdb08a', '#8f7355', 960) + box(30, -70, 1020, 980, '#d9b98e', 14, 14, '#7c5c3f') + (b > 0 ? line([p[0], mixP(p[0], p[1], b)], 10, RED) : '') + (c > 0 ? line([p[1], mixP(p[1], p[2], c)], 10, RED) : '')
    + put(...p[0], note('stranger’s', 'note'), 1.15 * a, -4) + put(...p[1], folder('#f4c15d', 300) + text(0, 26, 'secret', 52), b > .6 ? 1.15 * back((b - .6) / .4) : 0) + put(...p[2], browser(400, 250, text(0, 54, 'odd-site', 54)), c > .6 ? 1.1 * back((c - .6) / .4) : 0)
    + (plan > 0 ? put(540, 415, `<rect x="-478" y="-455" width="956" height="910" rx="150" fill="none" stroke="${RED}" stroke-width="16" stroke-dasharray="${n(plan * 3500)} 9999"/>`) : '');
});

tall('verdict_1', v => web('#efe6d2') + guard({ x: 540, y: 1010, k: 1.2, f: 1, A: mixP([-.08, .28], [-.28, -.2], v.on('allow')), B: mixP([.1, .28], [.28, -.2], v.on('deny')), face: { look: v.on('deny') > .5 ? 1 : v.on('allow') > .5 && v.on('ask') < .5 ? -1 : 0, brow: .2 } })
  + [['allow', 190, tick(120), GREEN], ['ask', 540, pause(120), '#b9741b'], ['deny', 890, cross(120), RED]].map(([w, x, icon, c]) => put(x, 100, icon + text(0, 205, w.toUpperCase(), 76, c), v.pop(w))).join(''));
tall('verdict_2', [760, 1800]);
tall('verdict_3', [200, 1300]);
tall('verdict_3@can pause', [550, 1500]);
tall('verdict_4', [280, 1460]);

tall('results_1', v => wall('#dbe7f3', '#b9c4d6', 900) + who('dev', { x: 330, k: 1.3, y: 1010, A: [-.06, .29], B: mixP([.1, .28], [.26, -.24], v.on('Google\'s')), face: { smile: mix(0, 1, v.on('promising')), brow: -.2 } })
  + ['4×', '~3×', '~99%'].map((s, i) => { const p = v.on('early', .4, i * .35), shown = p > .5; return put(195 + i * 345, 170, grp(box(-155, -200, 310, 400, shown ? PAPER : '#8a78b8', 24, 10) + text(0, 38, shown ? s : '?', shown ? 92 : 160, shown ? GREEN : PAPER), `scale(${Math.max(.03, Math.abs(1 - 2 * p)).toFixed(3)} 1)`)); }).join(''));
tall('results_2', v => {
  const bug = (c, t) => oval(0, 0, 62, 42, c, 7) + circ(60, 0, 24, INK, 0) + [-30, 0, 30].map(x => line([[x, -40], [x + wave(t, 2, 8), -62]], 7) + line([[x, 40], [x - wave(t, 2, 8), 62]], 7)).join('');
  const row = (y, count, label, p) => text(60, y - 145, label, 66, INK, 'start') + box(50, y - 105, 980, 210, PAPER, 16, 8) + Array.from({ length: count }, (_, i) => put(mix(-60, 160 + i * 240, clamp(p * 1.6 - i * .15)), y, bug('#dd7f5a', v.t + i), 1.25 * clamp(p * 4))).join('');
  return web('#efe6d2') + row(230, 4, 'AI-only monitor', v.on('got through', 1.1)) + row(720, 1, 'Google’s guard', v.on('than', .8)) + put(660, 720, text(0, 26, '4× less often', 84, GREEN), v.pop('monitor'));
});
tall('results_3', v => {
  const cut = v.at('Added') - .1;
  if (v.t < cut) return wall('#e8e4f1', '#bdb7cc', 900) + who('dev', { x: 230, y: 1010, k: 1.35, A: [.12, .05], B: mixP([.2, .06], [.3, -.05], v.on('tested')), inB: h => put(h[0] + 24, h[1] - 8, glass(), 1.2), face: { brow: .2, look: 1 } }) + put(750, 430, shield(), 3) + [0, 1, 2].map(i => put(750 + (i - 1) * 125, 420, line([[-24, -24], [24, 24]], 11) + line([[24, -24], [-24, 24]], 11), v.on('tested', .3, i * .12))).join('') + text(540, 40, 'outside test', 90);
  const bar = v.on('cut', .7), base = 790, up = v.after(cut + .1, .5), add = v.on('safeguards');
  return web('#efe6d2') + text(540, 30, 'Successful prompt injections', 66) + line([[60, base], [1020, base]], 10) + box(130, base - 640 * up, 300, 640 * up, '#dd7f5a', 8, 9) + text(280, 855, 'existing', 50) + text(280, 910, 'safeguards', 50) + (add > 0 ? box(650, base - mix(640, 224, bar) * add, 300, mix(640, 224, bar) * add, GREEN, 8, 9) + text(800, 855, 'plus the guard', 50) : '')
    + put(790, 410, text(0, 0, 'nearly', 84, GREEN) + text(0, 90, '3× fewer', 84, GREEN), v.pop('nearly')) + text(540, 995, 'Gray Swan AI, agent on Gemini 3.8 Flash', 38, '#777585');
});
tall('results_4', v => {
  const p = v.on('nearly', 1.7);
  return web('#e6e9da') + Array.from({ length: 100 }, (_, i) => { const on = clamp(p * 110 - i), x = 126 + (i % 10) * 92, y = 140 + Math.floor(i / 10) * 61; return i === 99 ? put(x, y, circ(0, 0, 25, '#e9a23b', 6) + line([[-6, -9], [-6, 9]], 6, PAPER) + line([[6, -9], [6, 9]], 6, PAPER), 1 + .5 * v.on('interruption')) : circ(x, y, 25, on > .5 ? '#8fb369' : '#dcdad3', 5); }).join('')
    + put(540, 50, text(0, 0, 'nearly 99% pass', 100), v.pop('99')) + who('bit', { ...walk(v.t, 0, v.d, 60, 960), y: 1030, k: .66, B: [.22, -.2], A: [-.1, .25], t: v.t, face: { smile: 1 } });
});

tall('limits_1', v => {
  const st = v.on('early', .25);
  return wall('#efe6d2', '#c7b299', 900) + put(540, 260, box(-450, -320, 900, 640, PAPER, 16, 10) + text(0, -205, 'RESULTS', 84) + ['4× less often', 'nearly 3× fewer', 'nearly 99% pass'].map((s, i) => text(-350, -100 + i * 95, s, 60, '#777585', 'start')).join('') + text(0, 255, 'published by Google', 58, '#a23b3b') + (v.on('published') > 0 ? line([[-290, 280], [mix(-290, 290, v.on('published', .6)), 280]], 9, RED) : ''))
    + (st > 0 ? put(560, 240, box(-400, -90, 800, 180, 'rgba(255,253,246,.88)', 14, 12, RED) + text(0, 28, 'EARLY ASSESSMENT', 76, RED), mix(1.9, 1, st), -9, st) : '') + who('maya', { x: 330, y: 1060, k: 1.05, A: [-.05, .29], B: mixP([.24, .02], [.12, -.1], st), inB: h => st > .5 ? '' : put(h[0] + 24, h[1] - 14, glass(), 1.05), face: { brow: -.3, smile: 0, look: 1 } });
});
tall('limits_2', [430, 1560]);
tall('limits_3', v => web('#dbe7f3') + put(320, 130, browser(560, 420, text(0, 10, 'Antigravity', 72) + box(-150, 60, 300, 90, v.on('Auto') > .5 ? GREEN : '#c3c7d6', 45, 8) + circ(mix(-104, 104, v.on('Auto')), 105, 34, PAPER, 7), 'Auto mode'), v.pop('The')) + put(850, 470, box(-190, -330, 380, 660, '#454b63', 44, 10) + box(-160, -285, 320, 570, PAPER, 18, 6) + text(0, -190, 'Gemini app', 54) + ['&gt; run code', '...', 'done'].map((s, i) => v.on('code', .3, i * .3) > .5 ? text(-130, -60 + i * 80, s, 48, '#5b86cf', 'start') : '').join('') + put(0, 200, shield(), .75 * v.pop('app')), 1.08 * v.pop('The', .25))
  + put(110, 480, shield(), 1.05 * v.pop('Auto')) + who('bit', { ...walk(v.t, .4, 2.0, 200, 360), y: 990, k: 1.1, t: v.t, B: [.2, -.22], face: { smile: 1 } }));

tall('end_1', [440, 1440]);
tall('end_2', v => shift(-640, office()) + who('maya', { x: 440, y: 1430, k: 2.6, A: [-.05, .3], B: mixP([.1, .3], [.2, -.16], v.on('one')), face: { brow: -.4, smile: .3, look: mix(.2, 1, v.on('question')) } }) + put(780, 160, circ(0, 0, 180, '#ffd166', 10) + text(0, 94, '?', 270), v.pop('question')));
tall('end_3', v => {
  const tip = v.on('door', .4), in_ = walk(v.t, .1, 1.5, 200, 560);
  return gate(0, 1160) + guard({ x: 930, y: 885, k: 1.15, f: -1, A: [-.12, .24], B: mixP([.1, .28], [.14, -.21], tip), face: { smile: mix(0, 1, tip), brow: .2 } }) + who('bit', { ...in_, y: 885, k: 1.05, A: [-.06, .29], B: mixP([.08, .3], [.22, -.26], v.after(1.6, .4)), t: v.t, face: { smile: 1 } }) + put(870, 20, text(0, 0, 'Source: Google DeepMind blog', 50, '#5d5b69') + text(0, 64, '21 December 2026', 50, '#5d5b69'), v.after(1.7, .4));
}, [350, 1480]);
