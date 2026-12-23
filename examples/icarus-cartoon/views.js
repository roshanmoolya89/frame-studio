CAST.icarus = { build: 'kid', outfit: 'tunic', color: '#e8b64a', hair: 'curls', wings: true };
CAST.dad = { build: 'elder', outfit: 'robe', color: '#e9dfc8', sash: '#3f7f86', hair: 'sides', beard: 'long', wings: true };
CAST.king = { build: 'big', outfit: 'robe', color: '#6c4a86', hat: 'crown', hairColor: '#3b2a33', beard: 'curly' };
CAST.guard = { outfit: 'armor', hat: 'helmet', color: '#8c3f3a' };
CAST.hero = { outfit: 'tunic', color: '#7fa06a', hair: 'spiky', hairColor: '#8a4326' };
CAST.beast = { kind: 'monster' };
CAST.gull = { kind: 'bird' };
const flap = (v, side) => [side * 104, -150 - Math.sin(v.t * 15) * 46];  // pretending to fly

// Meet Icarus
view('hook_1', v => place('cliff', { zoom: 1.3, x: 640, y: 440 },
  act('icarus', { ...walk(v, 0, .7, 860, 640), y: 810, k: 1.5, wings: false, mood: 'joy', ...(v.t > .7 ? { look: 'us' } : {}), L: 'hip', R: reach('down', 'wave', v.after(.6, .25)), RH: 'open' })), { scene: true });
view('hook_1@In about', v => place('cliff', { zoom: 1.75, x: 690, y: 400 },
  prop('sun', 900, mix(420, 235, v.on('sun', .5)), { k: .9 }),
  act('icarus', { x: 610, y: 800, k: 1.5, wings: false, hop: Math.abs(Math.sin(v.t * 7)) * 26, r: 5, mood: v.on('close') ? 'joy' : 'happy', look: [.8, -.6], L: flap(v, -1), R: flap(v, 1), LH: 'open', RH: 'open' })));
view('hook_2', v => place('cliff', { zoom: 1.5, x: 420, y: 400 },
  act('dad', { x: 470, y: 1010, k: 1.6, wings: false, mood: v.on('started') ? 'pained' : 'scared', look: mixP([1, 0], [-.6, .3], v.on('dad')), r: -4 * v.on('started'), L: reach('down', 'head', v.on('started', .3)), LH: 'open', R: 'chest', mark: v.on('started') > 0 ? { show: 'sweat', side: 'right' } : '' })));

// The Maze
view('maze_1', v => place('palace', { zoom: 1.15, x: 480, y: 440 },
  act('dad', { x: 480, y: 815, k: 1.25, wings: false, mood: v.on('brilliant') ? 'proud' : 'happy', look: 'us', L: 'hip', R: reach('front', 'high', v.on('brilliant')), inR: { prop: 'scroll', open: v.on('inventor', .3) }, hop: 18 * Math.sin(Math.PI * v.on('inventor', .4)) }),
  shine(v.on('inventor'), 480, 330, 1)), { scene: true, pops: ['inventor'] });
view('maze_1@So the king', v => place('palace', { zoom: 1.35, x: 640, y: 420 },
  prop('throne', 700, 745, { k: 1.25 }),
  act('king', { x: 700, y: 800, k: 1.15, mood: v.on('maze') ? 'smug' : 'angry', look: 'left', r: -5 * v.on('asked'), L: reach('hip', 'out', v.on('asked')), LH: 'point', R: 'hip' }),
  bubble(430, 330, 'A maze.', 1).repeat(v.on('maze') > 0)));
view('maze_2', v => place('maze', { zoom: 1.5, x: 540, y: 470, tint: `rgba(30,15,40,${.55 * (1 - v.on('monster', .5))})` },
  act('beast', { x: 540, y: 850, k: 1.25, mood: v.on('monster') ? 'happy' : 'calm', look: v.t < v.at('monster') + .9 ? 'us' : 'down', L: 'chest', R: reach('down', 'front', v.on('monster')), inR: { prop: 'flower', k: 1.7 }, tilt: 7 * v.on('monster') }),
  prop('heart', 800, 330 - 40 * v.after(v.at('monster') + .8, 1), { k: v.pop('monster', .8), r: 10 })), { pops: ['monster'] });
view('maze_3', v => place('maze', { zoom: 1.5, x: 590, y: 480 },
  act('beast', { x: 740, y: 810, k: 1, mood: 'calm', look: v.after(v.at('lost') + .7) ? 'right' : 'left', L: 'down', R: reach('down', 'high', v.after(v.at('lost') + .7, .3)), RH: 'point' }),
  act('dad', { ...walk(v, 0, v.at('good'), 60, 400), y: 830, k: 1.1, wings: false, mood: v.on('even') ? 'scared' : 'proud', look: v.on('lost') ? 'down' : v.on('nearly') ? 'left' : 'right', L: reach('down', 'head', v.on('even')), LH: 'open', R: 'front', inR: { prop: 'plan', r: 180 * v.on('nearly', .5) } }),
  prop('question', 400, 290, { k: v.pop('lost') * .9 })), { pops: ['lost'] });

// Locked Up
view('tower_1', v => place('maze', { zoom: 1.7, x: 330, y: 470 },
  act('hero', { x: 230, y: 860, k: 1.15, mood: v.on('way') ? 'joy' : 'calm', look: 'right', L: 'down', R: 'chest' }),
  act('dad', { x: 480, y: 860, k: 1.12, wings: false, talk: v.on('told') > 0, mood: 'smug', look: 'left', r: -7 * v.on('told'), L: reach('down', 'chin', v.on('told')), LH: 'open', R: reach('down', 'out', v.on('way')), RH: 'point' })), { scene: true });
view('tower_1@The king', v => place('palace', { zoom: 1.9, x: 540, y: 400, shake: v.on('badly') * (1 - v.after(v.at('badly') + .5)) },
  act('king', { x: 540, y: 950, k: 1.6, mood: 'angry', look: 'us', talk: v.on('badly') > 0, squash: 1 + .1 * v.on('badly', .15), L: reach('down', 'up', v.on('badly', .2)), R: reach('down', 'up', v.on('badly', .2)) })));
view('tower_2', v => place('tower', { zoom: 1.4, x: 330, y: 500 },
  act('guard', { x: mix(-120, 270, v.on('Guards', .5, -.1)), y: 830, k: 1.2, mood: 'angry', look: 'right', L: 'hip', R: 'front', inR: 'spear', squash: 1 - .12 * v.on('doors', .12) * (1 - v.after(v.at('doors') + .12, .2)) }),
  dust(v.on('doors', .7), 270, 830)), { pops: ['doors'] });
view('tower_2@Guards on the ships', v => place('beach', { zoom: 1.2, x: 420, y: 520 },
  put(mix(-150, 300, v.on('Guards', 1)), 700 + bob(.5, 8),
    act('guard', { x: -120, y: -20, k: .85, mood: v.on('ships') ? 'sleepy' : 'angry', look: 'right', L: 'hip', R: 'front', inR: 'spear', shadow: false, r: 4 * v.on('ships') }) + prop('boat', 0, 0, { k: 1.25 }))));
view('tower_3', v => place('tower', { zoom: 1.25, x: 620, y: 430 },
  act('gull', { x: mix(460, 1000, clamp((v.t - .3) / 2)), y: 330, k: .5, fly: true, mood: 'happy' }).repeat(v.t < v.at('sky') + .1),
  act('dad', { x: 400, y: 850, k: 1.2, wings: false, mood: v.on('sky') ? 'smug' : 'sad', look: [.9, -.5], L: 'hip', R: reach('down', 'chin', v.on('guarding')) }),
  prop('bulb', 400, 235, { k: v.pop('sky', .2) }), shine(v.on('sky', .3, .4), 400, 340, .8)), { pops: ['sky'] });

// The Wings
view('wings_1', v => place('tower', { zoom: 2.1, x: 640, y: 440 },
  act('gull', { x: 640, y: 545, k: 1.35, bare: true, mood: v.on('feathers') ? 'angry' : 'sad', look: 'us', tilt: 8 * v.on('feathers'), r: bob(9, 1.2) }),
  prop('feather', 760, mix(180, 520, v.after(.1, 1.6)), { r: 60 + 30 * Math.sin(v.t * 3), k: .8 })), { scene: true, pops: ['feathers'] });
view('wings_1@and made', v => place('tower', { zoom: 1.45, x: 600, y: 520 },
  act('dad', { x: 560, y: 800, k: 1.15, mood: v.on('wings') ? 'proud' : 'happy', look: v.on('wings') ? 'us' : 'down', wings: { open: v.on('wings', .3), flap: true }, L: 'hip', R: reach('front', 'high', v.on('wings')), inR: 'hammer' })), { pops: ['wings'] });
view('wings_2', v => place('tower', { zoom: 1.5, x: 560, y: 520 },
  act('icarus', { x: 730, y: 820, k: 1.3, mood: 'joy', look: 'left', wings: { open: v.on('wax', .4), flap: true }, L: 'down', R: 'wave', RH: 'open' }),
  act('dad', { x: 350, y: 850, k: 1.12, wings: false, mood: v.on('wax') ? 'proud' : 'calm', look: 'right', L: 'hip', R: 'front', inR: { prop: 'candle', k: .8 } })));
view('wings_2@A great', v => place('tower', { zoom: 2.3, x: 560, y: 560, tint: 'rgba(60,20,30,.25)' },
  prop('candle', 430, 720, { k: 2.4 }),
  act('icarus', { x: 690, y: 840, k: 1.1, mood: v.on('warm') ? 'scared' : 'happy', look: 'left', wings: false, R: 'down', L: reach('down', 'front', v.on('gets')), inL: { prop: 'feather', r: 90 + 85 * v.on('warm', .6), k: 1.2 } }),
  tube(`M462 556L462 ${n(560 + 90 * v.on('warm', .8))}`, 9, '#f6d77c').repeat(v.on('warm') > 0)));

// Two Rules
view('rules_1', v => place('cliff', { zoom: 1.35, x: 560, y: 470 },
  act('dad', { x: 400, y: 830, k: 1.1, mood: 'calm', look: 'right', talk: v.on('two') > 0, L: 'hip', R: reach('down', 'high', v.on('two')), RH: 'two' }),
  act('icarus', { x: 740, y: 820, k: 1.2, mood: 'bored', look: v.on('rules') ? 'up' : 'left', L: 'down', R: 'down', tilt: 8 * v.on('rules') })), { scene: true, pops: ['two'] });
view('rules_1@Too low', v => place('sky', { zoom: 1.5, x: 540, y: 560 },
  splash(v.on('soaks', .9), 590, 760, 2),
  act('icarus', { x: mix(260, 590, clamp(v.t / 2)), y: 700 + 60 * v.on('sea'), k: .95, r: 14, fly: true, mood: v.on('soaks') ? 'shocked' : 'happy', look: 'right', wings: { open: 1, flap: true }, L: 'out', R: 'out' })), { pops: ['soaks'] });
view('rules_2', v => place('cliff', { zoom: 1.8, x: 480, y: 380 },
  act('dad', { x: 470, k: 1.45, mood: v.on('melts') ? 'scared' : 'angry', look: v.on('high') ? 'up' : 'us', y: 930, talk: true, L: 'hip', R: reach('front', 'high', v.on('high')), RH: 'point' })));
view('rules_3', v => place('cliff', { zoom: 1.55, x: 650, y: 480 },
  act('icarus', { x: 650, y: 830, k: 1.5, mood: v.on('Got') ? 'joy' : 'calm', talk: v.on('Got') > 0 && v.t < v.at('it') + .3, look: v.after(v.at('it') + .7) ? 'right' : 'us', L: reach('down', 'front', v.on('Got', .2)), LH: 'thumb',
    R: reach('low', 'front', v.after(v.at('it') + .6, .35)), inR: v.after(v.at('it') + .6, .35) > 0 ? 'marshmallow' : '' })), { pops: ['Got'] });

// The Flight
view('flight_1', v => place('sky', { zoom: 1.05, x: 540, y: 400 },
  act('dad', { x: mix(-220, 330, v.after(.5, 1.6)), y: 700, k: .8, fly: true, r: 6, mood: 'happy', look: 'right', wings: { open: 1, flap: true }, L: 'out', R: 'out' }),
  act('icarus', { x: mix(-120, 770, v.after(0, 1.5)), y: 400 - 50 * v.on('perfect', .7), k: .9, fly: true, r: 6 - 14 * v.on('perfect'), mood: 'joy', look: 'right', wings: { open: 1, flap: true }, L: 'out', R: 'up' })), { scene: true });
view('flight_2', v => place('sky', { zoom: 1.7, x: 540, y: 330, tint: `rgba(255,170,60,${.3 * v.on('up', .8)})` },
  act('icarus', { x: 540, y: 640 - 420 * v.after(v.at('up') + 1.3, .8), k: 1.35, fly: true, mood: v.on('up') ? 'joy' : 'happy', look: mixP([0, .3], [.4, -1], v.on('looked')), tilt: -6 * v.on('looked'), wings: { open: 1, flap: true }, L: 'out',
    R: reach('out', 'up', v.after(v.at('up') + .5, .3)), inR: v.after(v.at('up') + .5, .3) > 0 ? 'marshmallow' : '' })), { pops: ['up'] });

// Too High
view('sun_1', v => place('sun', { zoom: 1.15, x: 600, y: 435 },
  act('icarus', { x: mix(-140, 430, v.after(0, .7)), y: 660, k: 1.25, fly: true, mood: 'joy', look: 'right', wings: { open: 1, flap: true }, L: 'out', R: 'front', inR: { prop: 'marshmallow', r: 55, k: 1.2, toast: v.after(.8, 1.8) }, mark: { show: 'sweat', side: 'right' } })), { scene: true });
view('sun_2', v => place('sun', { zoom: 1.6, x: 420, y: 400 },
  act('icarus', { x: 420, y: 660, k: 1.35, fly: true, mood: v.on('wax') ? 'scared' : 'joy', look: v.on('feathers') ? 'left' : 'right', wings: { open: 1, flap: true, bare: v.on('feathers', 1) }, L: 'out', R: 'front', inR: { prop: 'marshmallow', r: 50, toast: 1 } }),
  feathers(v.on('feathers', 1.8), 420, 420, 1.2)), { pops: ['feathers'] });
view('sun_2@Then the smile', v => place('sun', { zoom: 2.1, x: 420, y: 420 },
  act('icarus', { x: 420, y: 790 + 900 * v.after(v.at('smile') + 2.3, .35), k: 1.7, mood: v.on('smile') ? 'shocked' : 'joy', look: v.after(v.at('smile') + .8) ? 'down' : 'us', shadow: false, wings: { open: 1, bare: 1 }, L: reach('out', 'wave', v.after(v.at('smile') + 1.5, .2)), LH: 'open', R: 'front', inR: { prop: 'marshmallow', r: 25, toast: 1 } }),
  rush(420, 470, 1, 90).repeat(v.t > v.at('smile') + 2.35 && v.t < v.at('smile') + 2.9), feathers(v.after(v.at('smile') + 2.3, 1.6), 420, 330, .9)));

// The End
view('end_1', v => place('sky', { zoom: 1.2, x: 540, y: 520 },
  act('icarus', { x: 540, y: mix(-80, 900, clamp(v.t / .5)), k: .8, r: 160, shadow: false, mood: 'shocked', wings: { open: 1, bare: 1 }, L: 'up', R: 'up' }).repeat(v.t < .4),
  splash(v.after(.4, 1.1), 540, 680, 2), feathers(clamp((v.t - .3) / 2.6), 540, 330, .8)), { scene: true });
view("end_1@It's still", v => place('sky', { zoom: 1.6, x: 540, y: 600 },
  put(540, mix(980, 760, v.on('called', .4)), prop('sign', 0, 0, { text: 'ICARIAN SEA', k: 1.3, r: 4 })),
  P('M300 740Q360 716 420 740T540 740T660 740T780 740', 'none', 8, '#d5e8e2'),
  splash(v.on('called', .9), 540, 740, 1.2)), { pops: ['called'] });
view('end_2', v => place('beach', { zoom: 1.35, x: 620, y: 560 },
  prop('marshmallow', 700, 790, { k: 1.5, toast: 1, r: 8 }),
  act('gull', { ...walk(v, .1, v.at('marshmallow') + .3, 60, 500), y: 810, k: 1.15, bare: true, mood: v.on('marshmallow') ? 'shocked' : 'sad' })), { scene: true });
view('end_3', v => place('beach', { zoom: 2, x: 620, y: 600 },
  prop('marshmallow', 790, 800, { k: 1.6, toast: 1, r: 8, bite: v.t > .25 }),
  act('gull', { x: 590, y: 800, k: 1.6, bare: true, mood: v.on('Perfect') ? 'happy' : 'calm', r: 9 * v.after(0, .2) * (1 - v.after(.3, .2)), hop: 14 * Math.abs(Math.sin(v.t * 9)) * v.on('Perfect') }),
  prop('heart', 480, 520 - 40 * v.after(.6, 1), { k: v.pop('Perfect', .5) * .7 })), { pops: ['Perfect'] });
