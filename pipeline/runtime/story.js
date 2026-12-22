/*
 * Frame Studio story mode: characters acting in one continuous landscape.
 *
 * FR.story(plan, durationMs) builds a cast of posable SVG characters, a world
 * made of locations laid side by side (weeds, temple, river, ...), sky and
 * weather that follow the time of day, and a camera that frames each shot
 * (wide / medium / close) and follows walking characters. Deterministic like
 * the rest of the runtime: every frame is computed from the time alone.
 */
(function (global) {
  'use strict';
  const FR = global.FR;
  if (!FR) throw new Error('story.js needs frame-runtime.js loaded first.');
  const svg = FR.svg, el = FR.el, clamp = FR.clamp, lerp = FR.lerp;
  const LOC_W = 2600, G = 1260, BASE_H = 470;
  const rad = d => d * Math.PI / 180;
  const easeIO = p => p < .5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2;

  // ---------- palettes ----------
  const hex = h => { const n = parseInt(h.slice(1), 16); return [n >> 16 & 255, n >> 8 & 255, n & 255]; };
  const mixHex = (a, b, p) => { const x = hex(a), y = hex(b); return `rgb(${x.map((v, i) => Math.round(lerp(v, y[i], p))).join(',')})`; };
  const TIMES = {
    storybook: {
      dawn: { sky1: '#e9a99a', sky2: '#fbe3c4', far: '#c7a2ae', mid: '#9c8a9e', ground: '#8a8a5c', sun: '#fff0c2', sunY: 980, tint: 'rgba(255,170,130,0.10)', night: 0 },
      day: { sky1: '#79b4dd', sky2: '#d9eef5', far: '#a3bccb', mid: '#7f9f86', ground: '#8ea45d', sun: '#fff7dc', sunY: 560, tint: 'rgba(255,255,255,0)', night: 0 },
      dusk: { sky1: '#3c3a70', sky2: '#ee9466', far: '#6e5179', mid: '#4c3b5c', ground: '#4c4252', sun: '#ffc27a', sunY: 1050, tint: 'rgba(120,70,140,0.22)', night: .25 },
      night: { sky1: '#070d26', sky2: '#25305e', far: '#1d2850', mid: '#161f3e', ground: '#1a2138', sun: '#f2ecd2', sunY: 600, tint: 'rgba(20,30,100,0.42)', night: 1 },
    },
    ink: {
      dawn: { sky1: '#efe1cf', sky2: '#f7efe2', far: '#d2c6b4', mid: '#b4a996', ground: '#e8dfcd', sun: '#d9473a', sunY: 1000, tint: 'rgba(0,0,0,0)', night: 0 },
      day: { sky1: '#ece5d5', sky2: '#f7f2e6', far: '#cfc7b6', mid: '#aea595', ground: '#e9e1cf', sun: '#c8392f', sunY: 600, tint: 'rgba(0,0,0,0)', night: 0 },
      dusk: { sky1: '#e2d2bd', sky2: '#f1e5d1', far: '#bfb19c', mid: '#9d907d', ground: '#ddd2bc', sun: '#b8322a', sunY: 1040, tint: 'rgba(60,40,20,0.06)', night: .2 },
      night: { sky1: '#cfc6b4', sky2: '#e2dac9', far: '#a89f8d', mid: '#8b826f', ground: '#d4cab6', sun: '#f6f1e5', sunY: 620, tint: 'rgba(20,20,40,0.10)', night: .5 },
    },
    silhouette: {
      dawn: { sky1: '#3b2a5e', sky2: '#ffb37a', far: '#5a3d63', mid: '#2e2036', ground: '#140e18', sun: '#ffe4a8', sunY: 1020, tint: 'rgba(0,0,0,0)', night: 0 },
      day: { sky1: '#2c6fa8', sky2: '#f7d7a0', far: '#4d6a86', mid: '#22303e', ground: '#101418', sun: '#fff3cf', sunY: 760, tint: 'rgba(0,0,0,0)', night: 0 },
      dusk: { sky1: '#2a1846', sky2: '#ff8a4c', far: '#5b2f4f', mid: '#2a1626', ground: '#120b12', sun: '#ffd27a', sunY: 1070, tint: 'rgba(0,0,0,0)', night: .2 },
      night: { sky1: '#03061a', sky2: '#1f2f63', far: '#18224a', mid: '#0d1230', ground: '#05070f', sun: '#f6f0d8', sunY: 620, tint: 'rgba(0,0,0,0)', night: 1 },
    },
  };
  const MATERIALS = {
    storybook: { wood: '#8a5a3b', roof: '#7a2e2a', wall: '#ecdfc4', stone: '#9b958a', leaf: '#4f7a3e', leaf2: '#6f9a4a', trunk: '#5b3e2b', water: '#4f88b0', sand: '#d9c28c', weed: '#7c8a39', weed2: '#a3ac4c', gold: '#d6a540', red: '#b23a33', stroke: 'none', sw: 0 },
    ink: { wood: '#ddd3c0', roof: '#2a2622', wall: '#f2ebdd', stone: '#cdc3b0', leaf: '#5a554c', leaf2: '#7b7569', trunk: '#2a2622', water: '#dbd4c4', sand: '#ebe2cf', weed: '#46423b', weed2: '#6a645a', gold: '#bba071', red: '#b8322a', stroke: '#26221d', sw: 4 },
    silhouette: { wood: 'var(--st-ink)', roof: 'var(--st-ink)', wall: 'var(--st-ink)', stone: 'var(--st-ink)', leaf: 'var(--st-ink)', leaf2: 'var(--st-ink)', trunk: 'var(--st-ink)', water: 'var(--st-mid)', sand: 'var(--st-ink)', weed: 'var(--st-ink)', weed2: 'var(--st-ink)', gold: 'var(--st-ink)', red: 'var(--st-ink)', stroke: 'none', sw: 0 },
  };
  const GROUNDS = { weeds: '#7a7f45', field: '#86a256', forest: '#4f6b3b', garden: '#cdbf98', village: '#9c8662', temple: '#a89b86', mountain: '#8d8578', river: '#7f9a5a', sea: '#d6c18e', desert: '#d8b87a', cave: '#5d554c', palace: '#b9a98c', road: '#a08a68' };
  const SKIN = { light: '#f1d3b8', medium: '#d9a77e', tan: '#b9825a', dark: '#7c5238', deep: '#4f3324' };
  const OUTFIT = { saffron: '#d98b2b', crimson: '#a8323a', indigo: '#3b4f8a', jade: '#3f8a6b', white: '#ece6da', brown: '#7a5a3c', black: '#2c2828', gold: '#c9a23a', sky: '#6aa7d8', grey: '#8a8f98', purple: '#6b4a8a', green: '#5a7f3a' };
  const HAIR_COLOR = { black: '#1d1a1a', brown: '#5a3a26', grey: '#9a9a9a', white: '#e8e4dc', red: '#9c4524', blonde: '#d8b46a' };
  const BUILDS = { adult: { h: 1, head: 1, sh: 1 }, child: { h: .62, head: 1.3, sh: .9 }, elder: { h: .95, head: 1, sh: .95, lean: 9 }, tall: { h: 1.1, head: .95, sh: 1.05 }, strong: { h: 1.04, head: .95, sh: 1.3 } };

  // ---------- poses (degrees; 0 = limb hanging straight down, positive = forward) ----------
  const BASE = { lean: 0, head: 0, saF: 8, seF: 10, saB: -8, seB: 10, haF: 3, kF: 2, haB: -3, kB: 2, sit: 0, lie: 0 };
  const POSES = {
    stand: {}, idle: {},
    point: { saF: 88, seF: 0, head: 4 },
    wave: { saF: 150, seF: 25, head: -4 },
    think: { saF: 25, seF: 145, head: 12, lean: 4 },
    arms_up: { saF: 165, seF: 10, saB: -165, seB: 10, head: -18, lean: -6 },
    reach: { saF: 100, seF: -8, lean: 14, haB: -18 },
    bow: { lean: 58, head: 12, saF: -30, seF: 20, saB: -40, seB: 20 },
    pray: { saF: 35, seF: 112, saB: 35, seB: 112, head: 6 },
    kneel: { haF: 88, kF: 88, haB: 0, kB: 92, saF: 15, seF: 30, lean: 4 },
    sit: { haF: 79, kF: 45, haB: 98, kB: 85, lean: -4, saF: 25, seF: 30, saB: -10, sit: 1 },
    meditate: { haF: 78, kF: 157, haB: -64, kB: -143, saF: 22, seF: 62, saB: 22, seB: 62, sit: 1, head: 4 },
    crouch: { haF: 75, kF: 125, haB: 55, kB: 120, lean: 32, saF: 45, seF: 40, saB: 30, seB: 40 },
    look_up: { head: -32, lean: -8, saF: 4, saB: -4 },
    sad: { head: 30, lean: 14, saF: -2, seF: 4, saB: 2, seB: 4 },
    carry: { saF: 72, seF: 62, saB: 62, seB: 62, lean: -3 },
    laugh: { head: -18, lean: -7, saF: 40, seF: 95, saB: -30, seB: 40 },
    strike: { saF: 150, seF: -20, haF: 30, kF: 18, haB: -25, kB: 4, lean: 12 },
    defend: { saF: 70, seF: 80, saB: 60, seB: 90, lean: -10, haF: 12, haB: -18 },
    lie: { lie: 1, saF: 10, saB: -10 },
    listen: { head: 10, lean: 6, saF: 15, seF: 20 },
    beckon: { saF: 70, seF: 70, head: 4 },
  };
  const POSE_KEYS = Object.keys(BASE);
  const poseOf = name => Object.assign({}, BASE, POSES[name] || {});
  const blendPose = (a, b, p) => { const o = {}; for (const k of POSE_KEYS) o[k] = lerp(a[k], b[k], p); return o; };

  // ---------- characters ----------
  function makeActor(parent, spec, look) {
    const b = BUILDS[spec.build] || BUILDS.adult;
    const H = BASE_H * b.h;
    const ink = look === 'silhouette', paper = look === 'ink';
    const inkCol = 'var(--st-ink)';
    const skin = ink ? inkCol : paper ? '#f4ede0' : (SKIN[spec.skin] || SKIN.medium);
    const cloth = ink ? inkCol : paper ? (spec.outfit === 'black' ? '#3a3630' : '#e4dccb') : (OUTFIT[spec.outfit] || OUTFIT.saffron);
    const clothDark = ink ? inkCol : paper ? '#cfc5b2' : mixHex(OUTFIT[spec.outfit] || OUTFIT.saffron, '#000000', .3);
    const hairCol = ink ? inkCol : paper ? '#26221d' : (HAIR_COLOR[spec.hair_color] || HAIR_COLOR.black);
    const stroke = paper ? '#26221d' : 'none', sw = paper ? 4 : 0;
    const L = { torso: H * .33, neck: H * .045, upper: H * .19, fore: H * .17, thigh: H * .245, shin: H * .235, headR: H * .085 * b.head, shW: H * .17 * b.sh, hipW: H * .15 };
    const limbW = { arm: H * .058, leg: H * .072 };
    const g = svg('g', { 'data-actor': spec.id }, parent);
    const shadow = svg('ellipse', { cx: 0, cy: 6, rx: H * .17, ry: H * .025, fill: 'rgba(0,0,0,0.22)' }, g);
    const body = svg('g', {}, g);
    const line = (color, width) => svg('line', { stroke: color, 'stroke-width': width, 'stroke-linecap': 'round' }, body);
    const outlined = (tag, attrs) => svg(tag, Object.assign({ stroke, 'stroke-width': sw, 'stroke-linejoin': 'round' }, attrs), body);
    const longSleeve = spec.garment !== 'tunic' && spec.garment !== 'armor';
    // draw order: back arm, legs, torso, head, front arm, prop
    const armB = { u: line(paper ? '#26221d' : clothDark, limbW.arm + sw), f: line(paper ? '#26221d' : (longSleeve ? clothDark : skin), limbW.arm * .9 + sw), h: outlined('circle', { r: H * .032, fill: skin }) };
    if (paper) { armB.u2 = line(cloth, limbW.arm - sw); armB.f2 = line(cloth, limbW.arm * .9 - sw); }
    const legColor = ink ? inkCol : spec.garment === 'tunic' || spec.garment === 'armor' ? clothDark : (paper ? '#26221d' : mixHex(SKIN[spec.skin] || SKIN.medium, '#000000', .15));
    const footFill = ink ? inkCol : paper ? '#f4ede0' : '#3a2a20';
    const makeLeg = () => {
      const leg = { t: line(legColor, limbW.leg + sw), s: line(legColor, limbW.leg * .9 + sw), foot: outlined('ellipse', { rx: H * .05, ry: H * .022, fill: footFill }) };
      if (paper) { leg.t2 = line(skin, limbW.leg - sw); leg.s2 = line(skin, limbW.leg * .9 - sw); }
      return leg;
    };
    const legB = makeLeg(), legF = makeLeg();
    const torso = outlined('path', { fill: cloth });
    const sash = spec.garment === 'robe' && !ink ? svg('path', { fill: 'none', stroke: paper ? '#26221d' : clothDark, 'stroke-width': H * .02, opacity: .8 }, body) : null;
    const head = svg('g', {}, body);
    const backHair = svg('path', { fill: hairCol, stroke, 'stroke-width': sw }, head);
    const face = svg('circle', { r: L.headR, fill: skin, stroke, 'stroke-width': sw }, head);
    const hair = svg('path', { fill: hairCol, stroke, 'stroke-width': sw }, head);
    const hat = svg('path', { fill: ink ? inkCol : spec.hair === 'crown' ? '#d6a540' : spec.hair === 'helmet' ? '#8a8f98' : paper ? '#e4dccb' : '#c9a86a', stroke, 'stroke-width': sw }, head);
    const beard = spec.beard ? svg('path', { fill: ink ? inkCol : spec.hair_color === 'grey' || spec.build === 'elder' ? '#e8e4dc' : hairCol, stroke, 'stroke-width': sw }, head) : null;
    const eye = svg('ellipse', { rx: L.headR * .11, ry: L.headR * .13, fill: ink ? 'none' : '#1d1a1a' }, head);
    const brow = svg('path', { fill: 'none', stroke: ink ? 'none' : '#1d1a1a', 'stroke-width': L.headR * .07, 'stroke-linecap': 'round' }, head);
    const mouth = svg('path', { fill: 'none', stroke: ink ? 'none' : '#5a2a22', 'stroke-width': L.headR * .07, 'stroke-linecap': 'round' }, head);
    const cheek = !ink && !paper ? svg('circle', { r: L.headR * .16, fill: '#e07a6a', opacity: .25 }, head) : null;
    const armF = { u: line(paper ? '#26221d' : cloth, limbW.arm + sw), f: line(paper ? '#26221d' : (longSleeve ? cloth : skin), limbW.arm * .9 + sw), h: outlined('circle', { r: H * .032, fill: skin }) };
    if (paper) { armF.u2 = line(cloth, limbW.arm - sw); armF.f2 = line(cloth, limbW.arm * .9 - sw); }
    armF.h.setAttribute('data-joint', 'hand');
    legF.t.setAttribute('data-joint', 'thigh');
    legF.foot.setAttribute('data-joint', 'foot');
    const prop = makeProp(body, spec.prop, H, look);

    const setLine = (n, a, c) => { n.setAttribute('x1', a.x.toFixed(1)); n.setAttribute('y1', a.y.toFixed(1)); n.setAttribute('x2', c.x.toFixed(1)); n.setAttribute('y2', c.y.toFixed(1)); };
    const vec = (o, a, len) => ({ x: o.x + Math.sin(rad(a)) * len, y: o.y + Math.cos(rad(a)) * len });

    let handPosition;
    function update(st) {
      const p = st.pose;
      const lean = p.lean + (b.lean || 0) * (1 - p.sit);
      const hip = { x: 0, y: 0 };
      const up = { x: Math.sin(rad(lean)), y: -Math.cos(rad(lean)) };
      const sh = { x: hip.x + up.x * L.torso, y: hip.y + up.y * L.torso + st.breath };
      const frontHip = { x: H * .035, y: 0 }, backHip = { x: -H * .035, y: 0 };
      const kneeF = vec(frontHip, p.haF, L.thigh), ankF = vec(kneeF, p.haF - p.kF, L.shin);
      const kneeB = vec(backHip, p.haB, L.thigh), ankB = vec(kneeB, p.haB - p.kB, L.shin);
      const lowest = Math.max(ankF.y, ankB.y, kneeF.y, kneeB.y, hip.y) + H * .022;
      const dy = -lowest;
      const T = q => ({ x: q.x, y: q.y + dy });
      const H2 = T(hip), S2 = T(sh), KF = T(kneeF), AF = T(ankF), KB = T(kneeB), AB = T(ankB);
      // legs and feet
      for (const [leg, origin, K, Ak] of [[legF, T(frontHip), KF, AF], [legB, T(backHip), KB, AB]]) { setLine(leg.t, origin, K); setLine(leg.s, K, Ak); if (leg.t2) { setLine(leg.t2, origin, K); setLine(leg.s2, K, Ak); } }
      for (const [leg, a] of [[legF, AF], [legB, AB]]) { leg.foot.setAttribute('cx', (a.x + H * .03).toFixed(1)); leg.foot.setAttribute('cy', a.y.toFixed(1)); }
      // torso / garment
      const perp = { x: Math.cos(rad(lean)), y: Math.sin(rad(lean)) };
      const sf = { x: S2.x + perp.x * L.shW / 2, y: S2.y + perp.y * L.shW / 2 }, sb = { x: S2.x - perp.x * L.shW / 2, y: S2.y - perp.y * L.shW / 2 };
      const hf = { x: H2.x + L.hipW / 2, y: H2.y }, hb = { x: H2.x - L.hipW / 2, y: H2.y };
      let d;
      if (spec.garment === 'robe' || spec.garment === 'dress') {
        const xs = [KF.x, KB.x, AF.x, AB.x, hf.x, hb.x];
        const hemY = spec.garment === 'robe' ? Math.max(AF.y, AB.y) - H * .06 : Math.max(KF.y, KB.y) + H * .06;
        const hemYsit = Math.max(KF.y, KB.y, H2.y) + H * .02;
        const hy = lerp(hemY, hemYsit, p.sit);
        const flare = spec.garment === 'dress' ? H * .07 : H * .03;
        const x0 = Math.min(...xs) - flare, x1 = Math.max(...xs) + flare;
        d = `M${sb.x.toFixed(1)} ${sb.y.toFixed(1)} Q${S2.x.toFixed(1)} ${(S2.y - H * .03).toFixed(1)} ${sf.x.toFixed(1)} ${sf.y.toFixed(1)} L${(hf.x + H * .01).toFixed(1)} ${hf.y.toFixed(1)} L${x1.toFixed(1)} ${hy.toFixed(1)} Q${((x0 + x1) / 2).toFixed(1)} ${(hy + H * .02).toFixed(1)} ${x0.toFixed(1)} ${hy.toFixed(1)} L${(hb.x - H * .01).toFixed(1)} ${hb.y.toFixed(1)} Z`;
        if (sash) sash.setAttribute('d', `M${(hb.x).toFixed(1)} ${(H2.y - H * .05).toFixed(1)} L${(hf.x).toFixed(1)} ${(H2.y - H * .06).toFixed(1)}`);
      } else {
        const hemY = H2.y + H * .07;
        d = `M${sb.x.toFixed(1)} ${sb.y.toFixed(1)} Q${S2.x.toFixed(1)} ${(S2.y - H * .03).toFixed(1)} ${sf.x.toFixed(1)} ${sf.y.toFixed(1)} L${(hf.x + H * .02).toFixed(1)} ${hemY.toFixed(1)} L${(hb.x - H * .02).toFixed(1)} ${hemY.toFixed(1)} Z`;
        if (spec.garment === 'armor' && !ink) d += ` M${(sf.x - H * .05).toFixed(1)} ${(sf.y - H * .02).toFixed(1)} a${(H * .06).toFixed(1)} ${(H * .05).toFixed(1)} 0 1 1 ${(H * .1).toFixed(1)} 0 Z`;
      }
      torso.setAttribute('d', d);
      // head
      const neckTop = { x: S2.x + up.x * L.neck, y: S2.y + up.y * L.neck };
      const ha = lean * .5 + p.head;
      const hc = { x: neckTop.x + Math.sin(rad(ha)) * L.headR * .2, y: neckTop.y - L.headR * .95 };
      head.setAttribute('transform', `translate(${hc.x.toFixed(1)} ${hc.y.toFixed(1)}) rotate(${(ha * .6).toFixed(1)})`);
      // arms (relative to torso)
      for (const [arm, sa, se] of [[armB, p.saB, p.seB], [armF, p.saF, p.seF]]) {
        const shoulder = { x: S2.x + perp.x * (arm === armF ? L.shW * .15 : -L.shW * .15), y: S2.y + H * .02 };
        let elbow = vec(shoulder, lean + sa, L.upper), hand = vec(elbow, lean + sa + se, L.fore);
        if (st.contact && Math.abs(st.facing) > .1) {
          // Two-link arm aimed at the near surface, with a small bend left in the elbow.
          const scale = 1 - st.lane * .12;
          const weight = st.contact.weight ?? 1;
          const goalX = (st.contact.x - st.x) / (st.facing * scale) - shoulder.x;
          const goalY = (st.contact.y - st.ground + st.lane * 46) / scale - shoulder.y;
          const dx = lerp(hand.x - shoulder.x, goalX, weight);
          const dy = lerp(hand.y - shoulder.y, goalY, weight);
          const distance = clamp(Math.hypot(dx, dy), Math.abs(L.upper - L.fore) + 1, L.upper + L.fore - .1);
          const direction = Math.atan2(dy, dx);
          const bend = Math.acos(clamp((L.upper ** 2 + distance ** 2 - L.fore ** 2) / (2 * L.upper * distance), -1, 1));
          elbow = { x: shoulder.x + L.upper * Math.cos(direction + bend), y: shoulder.y + L.upper * Math.sin(direction + bend) };
          hand = { x: shoulder.x + distance * Math.cos(direction), y: shoulder.y + distance * Math.sin(direction) };
        }
        setLine(arm.u, shoulder, elbow); setLine(arm.f, elbow, hand);
        if (arm.u2) { setLine(arm.u2, shoulder, elbow); setLine(arm.f2, elbow, hand); }
        arm.h.setAttribute('cx', hand.x.toFixed(1)); arm.h.setAttribute('cy', hand.y.toFixed(1));
        if (arm === armF) {
          const scale = 1 - st.lane * .12;
          handPosition = { x: st.x + hand.x * st.facing * scale, y: (st.ground ?? G) - st.lane * 46 + hand.y * scale };
        }
        if (arm === armF && prop) prop.place(hand, lean + sa + se, H2.y);
      }
      // whole body: facing (turns squash through 0), lying down
      const lie = p.lie;
      body.setAttribute('transform', `scale(${st.facing.toFixed(3)} 1)` + (lie > 0 ? ` translate(${(-H * .45 * lie).toFixed(1)} 0) rotate(${(-90 * lie).toFixed(1)} 0 ${(-H * .03).toFixed(1)}) translate(0 ${(H * .05 * lie).toFixed(1)})` : ''));
      shadow.setAttribute('rx', (H * (.17 + .35 * lie)).toFixed(1));
      g.setAttribute('transform', `translate(${st.x.toFixed(1)} ${((st.ground ?? G) + st.lane * -46).toFixed(1)}) scale(${(1 - st.lane * .12).toFixed(3)})`);
      g.style.opacity = st.visible ? '1' : '0';
    }

    function setFace(expr, blink, talk) {
      const r = L.headR;
      const ex = r * .42, ey = -r * .08;
      eye.setAttribute('cx', ex.toFixed(1)); eye.setAttribute('cy', ey.toFixed(1));
      const closed = blink || expr === 'eyes_closed' || expr === 'peaceful';
      eye.setAttribute('ry', (closed ? r * .025 : expr === 'surprised' ? r * .17 : r * .13).toFixed(2));
      const browTilt = { angry: .18, sad: -.16, surprised: -.1, worried: -.12 }[expr] || 0;
      brow.setAttribute('d', `M${(ex - r * .18).toFixed(1)} ${(ey - r * .28 + browTilt * -r).toFixed(1)} L${(ex + r * .14).toFixed(1)} ${(ey - r * .3 + browTilt * r).toFixed(1)}`);
      const mx = r * .5, my = r * .42;
      const curve = { happy: .22, laughing: .3, peaceful: .1, sad: -.18, angry: -.1, worried: -.08 }[expr] || 0;
      const open = expr === 'surprised' || expr === 'laughing' ? r * .12 : 0;
      mouth.setAttribute('d', open ? `M${(mx - r * .14).toFixed(1)} ${my.toFixed(1)} a${(r * .1).toFixed(1)} ${(open + talk).toFixed(1)} 0 1 0 ${(r * .2).toFixed(1)} 0` : `M${(mx - r * .2).toFixed(1)} ${my.toFixed(1)} Q${mx.toFixed(1)} ${(my + curve * r + talk).toFixed(1)} ${(mx + r * .12).toFixed(1)} ${(my - r * .02).toFixed(1)}`);
      if (cheek) { cheek.setAttribute('cx', (r * .38).toFixed(1)); cheek.setAttribute('cy', (r * .28).toFixed(1)); }
    }

    // hair / headwear (static)
    (function drawHead() {
      const r = L.headR;
      const style = spec.hair || 'short';
      const caps = {
        short: `M${-r * 1.02} ${r * .1} A${r * 1.04} ${r * 1.04} 0 0 1 ${r * .95} ${-r * .3} Q${r * .2} ${-r * .55} ${-r * .3} ${-r * .1} Q${-r * .7} ${r * .25} ${-r * .8} ${r * .55} Z`,
        long: `M${-r * 1.02} ${r * .1} A${r * 1.04} ${r * 1.04} 0 0 1 ${r * .95} ${-r * .3} Q${r * .2} ${-r * .55} ${-r * .3} ${-r * .1} Q${-r * .7} ${r * .25} ${-r * .8} ${r * .55} Z`,
        bun: `M${-r * 1.02} ${r * .1} A${r * 1.04} ${r * 1.04} 0 0 1 ${r * .95} ${-r * .3} Q${r * .2} ${-r * .55} ${-r * .3} ${-r * .1} Q${-r * .7} ${r * .25} ${-r * .8} ${r * .55} Z M${-r * .55} ${-r * 1.05} a${r * .38} ${r * .34} 0 1 1 ${r * .01} 0 Z`,
        topknot: `M${-r * 1.02} ${r * .1} A${r * 1.04} ${r * 1.04} 0 0 1 ${r * .95} ${-r * .3} Q${r * .2} ${-r * .55} ${-r * .3} ${-r * .1} Q${-r * .7} ${r * .25} ${-r * .8} ${r * .55} Z M${-r * .15} ${-r * 1.25} a${r * .22} ${r * .26} 0 1 1 ${r * .01} 0 Z`,
        bald: '', hood: '', hat: '', crown: `M${-r * 1.02} ${r * .1} A${r * 1.04} ${r * 1.04} 0 0 1 ${r * .95} ${-r * .3} Q${r * .2} ${-r * .55} ${-r * .3} ${-r * .1} Q${-r * .7} ${r * .25} ${-r * .8} ${r * .55} Z`, helmet: '', veil: '',
      };
      hair.setAttribute('d', caps[style] ?? caps.short);
      if (style === 'long' || style === 'veil') backHair.setAttribute('d', `M${-r * .95} ${-r * .2} Q${-r * 1.25} ${r * 1.6} ${-r * .6} ${r * 2.6} L${r * .1} ${r * 2.2} Q${-r * .2} ${r * 1.2} ${r * .2} ${r * .4} Z`);
      if (style === 'veil') { backHair.setAttribute('fill', cloth); hair.setAttribute('d', `M${-r * 1.15} ${r * .6} Q${-r * 1.2} ${-r * 1.3} ${r * .2} ${-r * 1.15} Q${r * 1.1} ${-r * .9} ${r * .9} ${-r * .25} Q${r * .2} ${-r * .55} ${-r * .3} ${-r * .05} Z`); hair.setAttribute('fill', cloth); }
      if (style === 'hood') hat.setAttribute('d', `M${-r * 1.25} ${r * 1.05} Q${-r * 1.4} ${-r * 1.4} ${r * .2} ${-r * 1.3} Q${r * 1.2} ${-r * 1.1} ${r * 1.0} ${-r * .1} Q${r * .4} ${-r * .55} ${-r * .3} ${-r * .05} Q${-r * .6} ${r * .5} ${-r * .7} ${r * 1.1} Z`), hat.setAttribute('fill', cloth);
      if (style === 'hat') hat.setAttribute('d', `M${-r * 2.1} ${-r * .35} L${r * .05} ${-r * 1.75} L${r * 2.1} ${-r * .35} Q${0} ${-r * .15} ${-r * 2.1} ${-r * .35} Z`);
      if (style === 'crown') hat.setAttribute('d', `M${-r * .75} ${-r * .75} L${-r * .8} ${-r * 1.45} L${-r * .4} ${-r * 1.1} L${0} ${-r * 1.6} L${r * .4} ${-r * 1.1} L${r * .8} ${-r * 1.45} L${r * .75} ${-r * .75} Z`);
      if (style === 'helmet') hat.setAttribute('d', `M${-r * 1.1} ${r * .05} A${r * 1.12} ${r * 1.15} 0 0 1 ${r * 1.1} ${-r * .05} L${r * .6} ${-r * .05} L${r * .6} ${r * .2} L${-r * 1.1} ${r * .3} Z M${-r * .1} ${-r * 1.1} q${r * .5} ${-r * .8} ${r * 1.3} ${-r * .4} q${-r * .6} ${r * .1} ${-r * 1.0} ${r * .5} Z`);
      if (beard) beard.setAttribute('d', `M${-r * .1} ${r * .35} Q${r * .3} ${r * 1.6} ${r * .95} ${r * .5} Q${r * .7} ${r * .7} ${r * .3} ${r * .55} Z`);
    })();

    return { g, update, setFace, H, spec, get hand() { return handPosition; } };
  }

  function makeProp(parent, kind, H, look) {
    if (!kind || kind === 'none') return null;
    const ink = look === 'silhouette', paper = look === 'ink';
    const c = (storybook, alt) => ink ? 'var(--st-ink)' : paper ? (alt || '#26221d') : storybook;
    const g = svg('g', {}, parent);
    const draw = {
      staff: () => svg('line', { x1: 0, y1: -H * .38, x2: 0, y2: H * .58, stroke: c('#7a5634'), 'stroke-width': H * .022, 'stroke-linecap': 'round' }, g),
      spear: () => { svg('line', { x1: 0, y1: -H * .55, x2: 0, y2: H * .5, stroke: c('#6a4a2e'), 'stroke-width': H * .02 }, g); svg('path', { d: `M${-H * .03} ${-H * .55} L0 ${-H * .7} L${H * .03} ${-H * .55} Z`, fill: c('#b9c0c8') }, g); },
      sword: () => { svg('line', { x1: 0, y1: 0, x2: 0, y2: -H * .4, stroke: c('#cfd6de', '#26221d'), 'stroke-width': H * .022, 'stroke-linecap': 'round' }, g); svg('line', { x1: -H * .05, y1: 0, x2: H * .05, y2: 0, stroke: c('#8a6a2e'), 'stroke-width': H * .018 }, g); },
      lantern: () => { svg('line', { x1: 0, y1: 0, x2: 0, y2: H * .08, stroke: c('#3a2a20'), 'stroke-width': 3 }, g); svg('circle', { cx: 0, cy: H * .13, r: H * .09, fill: ink ? 'rgba(255,200,120,0.35)' : 'rgba(255,200,120,0.3)' }, g); svg('rect', { x: -H * .04, y: H * .08, width: H * .08, height: H * .1, rx: H * .02, fill: c('#f2b35a', '#f4ede0'), stroke: c('#7a2e2a'), 'stroke-width': 3 }, g); },
      bowl: () => svg('path', { d: `M${-H * .06} 0 Q0 ${H * .08} ${H * .06} 0 Z`, fill: c('#a0602e', '#f4ede0'), stroke: paper ? '#26221d' : 'none', 'stroke-width': 3 }, g),
      book: () => svg('rect', { x: -H * .04, y: -H * .03, width: H * .1, height: H * .07, rx: 3, fill: c('#7a2e2a', '#f4ede0'), stroke: paper ? '#26221d' : 'none', 'stroke-width': 3 }, g),
      basket: () => svg('path', { d: `M${-H * .07} 0 L${H * .07} 0 L${H * .05} ${H * .08} L${-H * .05} ${H * .08} Z`, fill: c('#b08a4e', '#f4ede0'), stroke: paper ? '#26221d' : 'none', 'stroke-width': 3 }, g),
      flower: () => { svg('line', { x1: 0, y1: 0, x2: 0, y2: -H * .14, stroke: c('#4f7a3e'), 'stroke-width': 3 }, g); svg('circle', { cx: 0, cy: -H * .16, r: H * .025, fill: c('#e0607a', '#b8322a') }, g); },
    };
    (draw[kind] || draw.staff)();
    const upright = kind === 'staff' || kind === 'spear' || kind === 'flower';
    return { place(hand, angle) { g.setAttribute('transform', `translate(${hand.x.toFixed(1)} ${hand.y.toFixed(1)})` + (upright ? '' : ` rotate(${(-angle).toFixed(1)})`)); } };
  }

  // ---------- scenery ----------
  function scenery(layers, loc, index, look, rng) {
    const M = MATERIALS[look] || MATERIALS.storybook;
    const x0 = index * LOC_W, x1 = x0 + LOC_W;
    const sw = { stroke: M.stroke, 'stroke-width': M.sw, 'stroke-linejoin': 'round' };
    const { back, front, mid, updaters, avoid = [] } = layers;
    const clearOfActors = x => avoid.every(a => Math.abs(a - x) > 260);
    const A = (o) => Object.assign({}, sw, o);
    const R = rng;
    const tree = (g, x, s = 1, pine = false) => {
      const t = svg('g', { transform: `translate(${x.toFixed(0)} ${G}) scale(${s.toFixed(2)})` }, g);
      svg('path', A({ d: 'M-14 0 L-8 -190 L8 -190 L14 0 Z', fill: M.trunk }), t);
      if (pine) [0, 1, 2].forEach(k => svg('path', A({ d: `M${-120 + k * 25} ${-120 - k * 95} L0 ${-300 - k * 95} L${120 - k * 25} ${-120 - k * 95} Z`, fill: k % 2 ? M.leaf2 : M.leaf }), t));
      else [[-70, -230, 95, M.leaf], [60, -250, 100, M.leaf], [0, -320, 115, M.leaf2], [-20, -210, 80, M.leaf2]].forEach(([cx, cy, r, f]) => svg('circle', A({ cx, cy, r, fill: f }), t));
      return t;
    };
    const rock = (g, x, s = 1) => svg('path', A({ d: `M${x - 90 * s} ${G + 6} Q${x - 80 * s} ${G - 70 * s} ${x - 10 * s} ${G - 85 * s} Q${x + 70 * s} ${G - 75 * s} ${x + 95 * s} ${G + 6} Z`, fill: M.stone }), g);
    const weedClump = (g, x, h, colorA, colorB) => {
      const c = svg('g', { transform: `translate(${x.toFixed(0)} ${G + 4})` }, g);
      const n = 5 + Math.floor(R() * 5);
      for (let k = 0; k < n; k++) {
        const bx = (k - n / 2) * 9, top = -h * (.6 + R() * .45), lean = (R() - .5) * 90;
        svg('path', { d: `M${bx} 0 Q${bx + lean * .3} ${top * .5} ${bx + lean} ${top}`, stroke: k % 2 ? colorA : colorB, 'stroke-width': 7 + R() * 5, fill: 'none', 'stroke-linecap': 'round' }, c);
        if (R() < .4) svg('ellipse', { cx: bx + lean, cy: top - 10, rx: 7, ry: 20, fill: colorB, transform: `rotate(${lean * .3} ${bx + lean} ${top - 10})` }, c);
      }
      const ph = R() * 6.28, amp = 2 + R() * 3;
      updaters.push((t, wind) => c.setAttribute('transform', `translate(${x.toFixed(0)} ${G + 4}) rotate(${(Math.sin(t / 900 + ph) * amp * wind).toFixed(2)})`));
      return c;
    };
    const house = (g, x, s = 1) => {
      const h = svg('g', { transform: `translate(${x} ${G}) scale(${s})` }, g);
      svg('rect', A({ x: -150, y: -230, width: 300, height: 230, fill: M.wall }), h);
      svg('path', A({ d: 'M-190 -225 L0 -370 L190 -225 Z', fill: M.roof }), h);
      svg('rect', A({ x: -40, y: -140, width: 80, height: 140, fill: M.wood }), h);
      svg('rect', A({ x: 70, y: -170, width: 55, height: 50, fill: M.wood }), h);
      return h;
    };
    const temple = (g, x) => {
      const t = svg('g', { transform: `translate(${x} ${G})` }, g);
      svg('rect', A({ x: -330, y: -40, width: 660, height: 40, fill: M.stone }), t);
      for (const px of [-230, -80, 80, 230]) svg('rect', A({ x: px - 16, y: -330, width: 32, height: 290, fill: M.red }), t);
      svg('rect', A({ x: -260, y: -360, width: 520, height: 40, fill: M.wood }), t);
      svg('path', A({ d: 'M-400 -350 Q-300 -390 -250 -440 L250 -440 Q300 -390 400 -350 Q300 -370 -400 -350 Z', fill: M.roof }), t);
      svg('rect', A({ x: -170, y: -520, width: 340, height: 80, fill: M.wall }), t);
      svg('path', A({ d: 'M-300 -510 Q-220 -540 -180 -590 L180 -590 Q220 -540 300 -510 Q220 -525 -300 -510 Z', fill: M.roof }), t);
      for (const lx of [-380, 380]) { svg('rect', A({ x: lx - 12, y: -150, width: 24, height: 150, fill: M.stone }), t); svg('rect', A({ x: lx - 26, y: -200, width: 52, height: 55, rx: 8, fill: M.gold }), t); }
      return t;
    };
    const torii = (g, x) => {
      const t = svg('g', { transform: `translate(${x} ${G})` }, g);
      for (const px of [-150, 150]) svg('rect', A({ x: px - 18, y: -430, width: 36, height: 430, fill: M.red }), t);
      svg('path', A({ d: 'M-240 -440 Q0 -470 240 -440 L230 -405 Q0 -430 -230 -405 Z', fill: M.roof }), t);
      svg('rect', A({ x: -190, y: -380, width: 380, height: 26, fill: M.red }), t);
    };
    const water = (g, from, to, y, depth) => {
      svg('rect', A({ x: from, y, width: to - from, height: depth, fill: M.water }), g);
      const lines = [];
      for (let k = 0; k < 14; k++) lines.push({ n: svg('line', { stroke: look === 'silhouette' ? 'var(--st-far)' : 'rgba(255,255,255,0.45)', 'stroke-width': 4, 'stroke-linecap': 'round' }, g), x: from + R() * (to - from), yy: y + 12 + R() * (depth - 24), w: 40 + R() * 80, sp: .02 + R() * .04 });
      updaters.push(t => lines.forEach(l => { const x = from + ((l.x - from + t * l.sp) % (to - from)); l.n.setAttribute('x1', x.toFixed(0)); l.n.setAttribute('x2', Math.min(to, x + l.w).toFixed(0)); l.n.setAttribute('y1', l.yy.toFixed(0)); l.n.setAttribute('y2', l.yy.toFixed(0)); }));
    };
    // mid-distance backdrops sit in the parallax layer at depth .55: placed at .55 * location x
    const midX = x => x * .55;
    const hill = (x, w, h, fill) => svg('path', { d: `M${midX(x) - w} ${G + 10} Q${midX(x) - w * .4} ${G - h} ${midX(x)} ${G - h} Q${midX(x) + w * .5} ${G - h * 1.05} ${midX(x) + w} ${G + 10} Z`, fill }, mid);
    const kind = loc.kind;
    const cx = x0 + LOC_W / 2;
    if (kind === 'mountain') { hill(cx, 1100, 760, 'var(--st-mid)'); svg('path', { d: `M${midX(cx) - 140} ${G - 600} L${midX(cx)} ${G - 760} L${midX(cx) + 160} ${G - 590} Q${midX(cx)} ${G - 640} ${midX(cx) - 140} ${G - 600} Z`, fill: look === 'silhouette' ? 'var(--st-far)' : '#f4f1ea', opacity: .85 }, mid); }
    else hill(cx + (R() - .5) * 800, 900 + R() * 500, 160 + R() * 160, 'var(--st-mid)');

    if (kind === 'weeds' || kind === 'field') {
      const tall = kind === 'weeds';
      for (let x = x0 + 40; x < x1; x += tall ? 70 + R() * 40 : 140 + R() * 120) weedClump(back, x, tall ? 230 + R() * 160 : 60 + R() * 50, M.weed, M.weed2);
      if (tall) for (let x = x0 + 100; x < x1; x += 260 + R() * 220) if (clearOfActors(x)) weedClump(front, x, 150 + R() * 110, M.weed2, M.weed);
      if (!tall) { tree(back, x0 + 400 + R() * 400, .9); for (let k = 0; k < 6; k++) svg('circle', { cx: x0 + R() * LOC_W, cy: G + 8 - R() * 20, r: 8, fill: look === 'storybook' ? '#f2d14b' : M.weed2 }, back); }
    } else if (kind === 'forest') {
      for (let x = x0 + 80; x < x1; x += 260 + R() * 220) tree(back, x, .8 + R() * .5, R() < .4);
      for (let x = x0 + 300; x < x1; x += 700 + R() * 500) if (clearOfActors(x)) tree(front, x, 1.3 + R() * .3, R() < .3).setAttribute('opacity', '.95');
    } else if (kind === 'village') {
      house(back, x0 + 520, 1); house(back, x0 + 1150, .85); house(back, x0 + 2000, 1.05);
      tree(back, x0 + 1600, .9);
      for (let x = x0 + 150; x < x1 - 150; x += 60) svg('rect', A({ x, y: G - 70, width: 14, height: 70, fill: M.wood }), back);
    } else if (kind === 'temple') {
      temple(back, cx + 300); torii(back, x0 + 520); tree(back, x0 + 2350, 1.1, true);
      for (let k = 0; k < 5; k++) svg('rect', A({ x: cx - 60 + k * 30, y: G - 6 - k * 0, width: 0, height: 0, fill: M.stone }), back);
    } else if (kind === 'mountain' || kind === 'road') {
      for (let k = 0; k < 6; k++) rock(back, x0 + 200 + R() * (LOC_W - 400), .6 + R() * .9);
      if (kind === 'road') { svg('path', { d: `M${x0} ${G + 60} Q${cx} ${G + 20} ${x1} ${G + 60}`, stroke: M.sand, 'stroke-width': 60, fill: 'none', opacity: .7 }, back); tree(back, x0 + 900, 1); }
      else tree(back, x0 + 1900, 1.1, true);
    } else if (kind === 'river') {
      for (let x = x0 + 60; x < x1; x += 260 + R() * 200) weedClump(back, x, 120 + R() * 80, M.weed, M.weed2);
      water(front, x0, x1, G + 80, 260);
      const br = svg('g', {}, back); svg('path', A({ d: `M${cx - 360} ${G} Q${cx} ${G - 170} ${cx + 360} ${G}`, fill: 'none', stroke: M.wood, 'stroke-width': 26 }), br);
    } else if (kind === 'sea') {
      water(back, x0 - 200, x1 + 200, G - 160, 170);
      const boat = svg('g', {}, back);
      svg('path', A({ d: `M${cx + 300} ${G - 150} l260 0 l-40 50 l-180 0 Z`, fill: M.wood }), boat);
      svg('path', A({ d: `M${cx + 430} ${G - 150} L${cx + 430} ${G - 330} L${cx + 540} ${G - 160} Z`, fill: M.wall }), boat);
      updaters.push(t => boat.setAttribute('transform', `translate(0 ${(Math.sin(t / 700) * 8).toFixed(1)})`));
    } else if (kind === 'desert') {
      for (let k = 0; k < 4; k++) svg('path', { d: `M${x0 + k * 700 - 200} ${G + 10} Q${x0 + k * 700 + 300} ${G - 150 - R() * 80} ${x0 + k * 700 + 800} ${G + 10} Z`, fill: M.sand, opacity: .9 }, back);
      const pyr = svg('path', { d: `M${midX(cx) - 380} ${G} L${midX(cx)} ${G - 430} L${midX(cx) + 380} ${G} Z`, fill: 'var(--st-far)' }, mid);
      pyr.setAttribute('opacity', '.9');
    } else if (kind === 'cave') {
      svg('path', { d: `M${x0 - 100} ${G + 20} L${x0 - 100} ${G - 900} Q${cx} ${G - 1300} ${x1 + 100} ${G - 900} L${x1 + 100} ${G + 20} L${cx + 380} ${G + 20} Q${cx + 330} ${G - 560} ${cx} ${G - 600} Q${cx - 330} ${G - 560} ${cx - 380} ${G + 20} Z`, fill: look === 'storybook' ? '#4a423a' : M.stone, stroke: M.stroke, 'stroke-width': M.sw }, back);
      const fire = svg('g', {}, back);
      const flames = [0, 1, 2].map(k => svg('path', { fill: ['#f2b35a', '#e8742c', '#ffd98a'][k], opacity: .9 }, fire));
      updaters.push(t => flames.forEach((f, k) => { const h = 70 + 20 * Math.sin(t / (110 + k * 40) + k); f.setAttribute('d', `M${cx - 30 + k * 15} ${G} Q${cx - 40 + k * 20} ${G - h * .5} ${cx - 5 + k * 10} ${G - h} Q${cx + 20} ${G - h * .5} ${cx + 30 - k * 10} ${G} Z`); }));
    } else if (kind === 'palace') {
      for (let k = 0; k < 7; k++) { const px = x0 + 200 + k * 360; svg('rect', A({ x: px - 34, y: G - 640, width: 68, height: 640, fill: M.wall }), back); svg('rect', A({ x: px - 50, y: G - 660, width: 100, height: 30, fill: M.gold }), back); }
      svg('rect', A({ x: x0, y: G - 700, width: LOC_W, height: 50, fill: M.roof }), back);
      for (let k = 0; k < 4; k++) svg('rect', { x: x0 + 380 + k * 620, y: G - 620, width: 90, height: 260, fill: M.red, opacity: .85 }, back);
    } else if (kind === 'garden') {
      for (let k = 0; k < 9; k++) svg('path', { d: `M${x0 + 100} ${G + 30 + k * 16} L${x1 - 100} ${G + 30 + k * 16}`, stroke: look === 'silhouette' ? 'var(--st-mid)' : 'rgba(255,255,255,0.35)', 'stroke-width': 4 }, back);
      rock(back, cx - 500, 1.2); rock(back, cx + 400, .8); tree(back, x0 + 400, .9, true);
      water(back, cx + 700, cx + 1150, G - 30, 60);
    }
  }

  // ---------- the director ----------
  const FRAMING = { wide: { zoom: .62, ground: 1320 }, medium: { zoom: 1.22, ground: 1360 }, close: { zoom: 1.9, ground: 1560 } };
  const LOOK_THEME = { storybook: 'midnight', ink: 'paper', silhouette: 'ember' };

  function story(plan, durationMs) {
    const look = TIMES[plan.look] ? plan.look : 'storybook';
    const root = document.documentElement;
    // Caption typography is set now (before validation measures captions).
    root.style.setProperty('--fr-caption-font', '"Fraunces", Georgia, serif');
    root.style.setProperty('--fr-caption-weight', '600');
    root.style.setProperty('--fr-headline-font', '"Fraunces", Georgia, serif');
    root.style.setProperty('--fr-headline-case', 'none');
    if (look === 'ink') root.style.setProperty('--st-ink', '#26221d');
    const movie = FR.movie({ durationMs, theme: LOOK_THEME[look], orbs: false, particles: look !== 'ink', thread: false,
      depthOfField: false, seed: plan.seed || 11, music: plan.music || 'calm', drift: .004,
      palette: look === 'ink' ? { accent: '#b8322a' } : look === 'silhouette' ? { accent: '#ffb35a' } : { accent: '#ffd27a' } });
    const locations = (plan.locations || []).map((l, i) => Object.assign({ index: i }, l));
    const locById = Object.fromEntries(locations.map(l => [l.id, l]));
    const locX = (loc, fx) => loc.index * LOC_W + 260 + clamp(fx ?? .5) * (LOC_W - 520);
    const groundAt = (loc, x) => {
      const fraction = clamp(x / LOC_W - loc.index);
      const rise = loc.slope === 'up_right' ? fraction : loc.slope === 'up_left' ? 1 - fraction : 0;
      return G - rise * 540;
    };
    // Rotate the actual polygon and rest its lowest vertex against the local terrain.
    function groundObject(obj, points, loc, x, lane, angle) {
      const size = obj.size * BASE_H;
      const cos = Math.cos(rad(angle)), sin = Math.sin(rad(angle));
      const vertices = points.map(([px, py]) => ({
        x: x + (px * cos - py * sin) * size,
        y: (px * sin + py * cos) * size
      }));
      const y = Math.min(...vertices.map(v => groundAt(loc, v.x) - lane * 46 - v.y));
      return { x, y, angle, vertices };
    }
    function contactPoint(placement, facing, preferredY) {
      const { vertices, y } = placement;
      const ys = vertices.map(v => v.y);
      const height = clamp(preferredY - y, Math.min(...ys) + .01, Math.max(...ys) - .01);
      const edges = [];
      vertices.forEach((a, k) => {
        const b = vertices[(k + 1) % vertices.length];
        if ((a.y <= height) !== (b.y <= height)) edges.push(lerp(a.x, b.x, (height - a.y) / (b.y - a.y)));
      });
      return { x: facing < 0 ? Math.max(...edges) : Math.min(...edges), y: y + height };
    }
    const shots = plan.shots || [];
    const cast = plan.cast || [];
    let ctxRef = null, timelineRef = null, compiled = null;

    // Camera targets: one invisible scene per shot.
    shots.forEach((shot, i) => {
      movie.scene({
        id: `shot${i + 1}`, cue: shot.cue, focus: false,
        get at() { return compiled ? compiled.cameras[i].at : { x: 0, y: 0 }; },
        get transition() {
          const type = shot.transition === 'fade' ? 'cut' : (shot.transition || 'glide');
          const travel = i && shots[i - 1].location !== shot.location;  // crossing the landscape takes longer
          return type === 'glide' && travel ? { type, ms: 2000 } : { type };
        },
        get shots() { return compiled ? compiled.cameras[i].follow : []; },
        build() {},
      });
    });

    function compile(timeline) {
      const secs = FR.sections(timeline);
      const startOf = i => { const cue = timeline.cues.find(c => c.id === shots[i].cue); return i === 0 ? 0 : cue ? cue.start_ms : secs[i]?.start ?? 0; };
      const endOf = i => i + 1 < shots.length ? startOf(i + 1) : durationMs;
      const findAt = (at, s0, s1) => { if (typeof at === 'number') return s0 + at; const w = at ? FR.findWord(timeline, at, { after: s0 - 1, before: s1 + 1 }) : null; return w ? w.start : null; };
      const events = Object.fromEntries(cast.map(c => [c.id, []]));
      shots.forEach((shot, i) => {
        const s0 = startOf(i), s1 = endOf(i), loc = locById[shot.location] || locations[0];
        (shot.actors || []).forEach(a => events[a.id] && events[a.id].push({ t: s0, type: 'place', loc: loc.id, x: locX(loc, a.x), pose: a.pose || 'stand', facing: a.facing === 'left' ? -1 : 1, expr: a.expression || 'calm', lane: a.lane || 0 }));
        (shot.beats || []).forEach((b, k) => {
          const t = findAt(b.at, s0, s1) ?? lerp(s0, s1, (k + 1) / ((shot.beats || []).length + 1));
          if (!events[b.actor]) return;
          const contact = ['sit', 'reach', 'push'].includes(b.action);
          events[b.actor].push({ t: clamp(t, s0, contact ? s1 - 1 : Math.max(s0, s1 - 200)),
            start: s0, end: s1, objectId: b.object_id, type: b.action, x: b.to_x !== undefined ? locX(loc, b.to_x) : undefined, pose: b.pose, facing: b.facing === 'left' ? -1 : b.facing === 'right' ? 1 : undefined, expr: b.expression });
        });
      });
      for (const list of Object.values(events)) list.sort((a, b) => a.t - b.t);
      // Replay each actor's events into a time-indexed track (positions, pose changes, facing changes).
      const tracks = {};
      for (const c of cast) {
        const tr = { actions: [], moves: [], poses: [{ at: -1, pose: 'stand' }], faces: [{ at: -1, f: 1 }], exprs: [{ at: -1, e: 'calm' }], lanes: [{ at: -1, l: 0 }], places: [], first: null };
        let x = null, loc = null, busyUntil = 0;
        const moveTo = (t, to, gait) => {
          const from = x; const speed = gait === 'run' ? 560 : 250;
          const dur = clamp(Math.abs(to - from) / speed * 1000, 400, 4000);
          tr.moves.push({ t0: t, t1: t + dur, from, to, gait });
          tr.faces.push({ at: t, f: to >= from ? 1 : -1 });
          x = to; busyUntil = t + dur; return t + dur;
        };
        for (const ev of events[c.id]) {
          if (ev.type === 'place') {
            if (tr.first === null) tr.first = ev.t;
            if (loc === ev.loc && x !== null && Math.abs(ev.x - x) > 60) { const done = moveTo(ev.t, ev.x, 'walk'); tr.poses.push({ at: done, pose: ev.pose }); tr.faces.push({ at: done, f: ev.facing }); }
            else { tr.places.push({ t: ev.t, x: ev.x }); x = ev.x; tr.poses.push({ at: ev.t, pose: ev.pose, snap: loc !== ev.loc }); tr.faces.push({ at: ev.t, f: ev.facing, snap: true }); }
            loc = ev.loc; tr.exprs.push({ at: ev.t, e: ev.expr }); tr.lanes.push({ at: ev.t, l: ev.lane });
          } else if (['sit', 'reach', 'push'].includes(ev.type)) {
            const contact = Math.max(ev.t, busyUntil);
            if (contact >= ev.end) continue;
            const start = Math.max(ev.start, busyUntil, contact - 680);
            tr.actions.push({ type: ev.type, start, contact, end: ev.end, objectId: ev.objectId });
            if (ev.type === 'push' && x !== null && ev.x !== undefined) {
              moveTo(contact, ev.x, 'walk');
            }
          } else if ((ev.type === 'walk' || ev.type === 'run') && ev.x !== undefined && x !== null) {
            const done = moveTo(Math.max(ev.t, busyUntil), ev.x, ev.type);
            tr.poses.push({ at: done, pose: ev.pose || 'stand' });
            if (ev.facing) tr.faces.push({ at: done, f: ev.facing });
          } else if (ev.type === 'pose' && ev.pose) tr.poses.push({ at: Math.max(ev.t, busyUntil), pose: ev.pose });
          else if (ev.type === 'turn' && ev.facing) tr.faces.push({ at: Math.max(ev.t, busyUntil), f: ev.facing });
          else if (ev.type === 'expression' && ev.expr) tr.exprs.push({ at: ev.t, e: ev.expr });
          if (ev.expr && ev.type !== 'place' && ev.type !== 'expression') tr.exprs.push({ at: ev.t, e: ev.expr });
        }
        for (const k of ['poses', 'faces', 'exprs', 'lanes']) tr[k].sort((a, b) => a.at - b.at);
        tracks[c.id] = tr;
      }
      const xAt = (tr, t) => {
        let x = null;
        const items = [...tr.places.map(p => ({ t: p.t, kind: 'p', p })), ...tr.moves.map(m => ({ t: m.t0, kind: 'm', m }))].sort((a, b) => a.t - b.t);
        for (const it of items) {
          if (it.t > t) break;
          if (it.kind === 'p') x = it.p.x;
          else x = t >= it.m.t1 ? it.m.to : lerp(it.m.from, it.m.to, easeIO(clamp((t - it.m.t0) / (it.m.t1 - it.m.t0))));
        }
        return x;
      };
      // Camera per shot: frame the focus (or the listed actors) at the shot's start positions.
      const cameras = shots.map((shot, i) => {
        const s0 = startOf(i), s1 = endOf(i), loc = locById[shot.location] || locations[0];
        const fr = FRAMING[shot.framing] || FRAMING.medium;
        const listed = (shot.actors || []).filter(a => tracks[a.id]);
        const focusId = shot.focus && tracks[shot.focus] ? shot.focus : listed[0]?.id;
        const xs = shot.framing === 'close' || !listed.length ? (focusId ? [locX(loc, (listed.find(a => a.id === focusId) || {}).x ?? .5)] : [locX(loc, .5)]) : listed.map(a => locX(loc, a.x));
        const objects = shot.objects || [];
        for (const obj of objects) {
          if (obj.anchor === 'ground') {
            xs.push(locX(loc, obj.x));
            if (obj.to_x !== undefined) xs.push(locX(loc, obj.to_x));
          } else {
            const owner = listed.find(a => a.id === obj.actor);
            if (owner) xs.push(locX(loc, owner.x) + (owner.facing === 'left' ? -1 : 1) * BASE_H * obj.size / 2);
          }
        }
        // Medium and wide shots widen to fit everyone on screen, including where they walk to.
        let zoom = fr.zoom;
        if ((shot.framing !== 'close' || objects.length) && xs.length) {
          for (const a of listed) for (const m of tracks[a.id].moves) if (m.t0 >= s0 - 1 && m.t0 < s1) xs.push(m.to);
          const span = Math.max(...xs) - Math.min(...xs) + BASE_H * Math.max(1, ...objects.map(o => o.size));
          zoom = Math.max(.42, Math.min(fr.zoom, 1080 * .9 / span));
        }
        const cx = clamp((Math.min(...xs) + Math.max(...xs)) / 2, loc.index * LOC_W + 300, (loc.index + 1) * LOC_W - 300);
        const focusH = focusId ? BASE_H * (BUILDS[(cast.find(c => c.id === focusId) || {}).build]?.h || 1) : BASE_H;
        const groundScreen = shot.framing === 'close' ? 960 + focusH * .55 * zoom : fr.ground;
        const cy = groundAt(loc, cx) - (groundScreen - 960) / zoom;
        const follow = [];
        if (focusId && shot.framing === 'close' && !objects.length) {
          for (const m of tracks[focusId].moves) if (m.t0 >= s0 - 1 && m.t0 < s1 && Math.abs(m.to - m.from) > 200) {
            follow.push({ at: m.t0 - s0, x: 540 + (m.to - cx) * zoom, y: 960, zoom: 1, ms: m.t1 - m.t0, ease: 'inOutSine' });
          }
        }
        const objectStarts = objects.map(o => findAt(o.at, s0, s1) ?? s0);
        return { at: { x: cx, y: cy, scale: 1 / zoom }, follow, s0, s1, loc, objectStarts };
      });
      return { tracks, cameras, xAt, startOf, endOf };
    }

    movie.build(ctx => {
      ctxRef = ctx; timelineRef = ctx.timeline;
      const M = MATERIALS[look];
      const R = FR.rng(plan.seed || 11);
      // backdrop: sky gradient, sun/moon, stars (screen space)
      const sky = ctx.backdrop;
      const stars = svg('svg', { width: 1080, height: 1920, style: 'position:absolute;inset:0' }, sky);
      for (let k = 0; k < 90; k++) svg('circle', { cx: R() * 1080, cy: R() * 1100, r: R() * 2.2 + .6, fill: '#ffffff', opacity: (.3 + R() * .7).toFixed(2) }, stars);
      // Sun/moon and its glow are one radial gradient: large blurred box-shadows rasterise inconsistently.
      const sun = el('div', { style: 'position:absolute;border-radius:50%;width:520px;height:520px;left:535px' }, sky);
      // world layers
      const worldSvg = svg('svg', { style: 'position:absolute;left:0;top:0;width:1px;height:1px;overflow:visible' });
      ctx.world.prepend(worldSvg);
      const far = svg('g', {}, worldSvg), mid = svg('g', {}, worldSvg), groundG = svg('g', {}, worldSvg), back = svg('g', {}, worldSvg),
        actorsG = svg('g', {}, worldSvg), front = svg('g', {}, worldSvg);
      const total = Math.max(1, locations.length) * LOC_W;
      // far ridge across the whole set (parallax .25)
      let d = `M-4000 ${G + 20}`;
      for (let x = -4000; x <= total * .25 + 4000; x += 160) d += ` L${x} ${(G - 330 - Math.sin(x / 420) * 90 - Math.sin(x / 170 + 2) * 40 - R() * 25).toFixed(0)}`;
      svg('path', { d: d + ` L${total * .25 + 4000} ${G + 20} Z`, fill: 'var(--st-far)' }, far);
      let d2 = `M-4000 ${G + 20}`;
      for (let x = -4000; x <= total * .55 + 4000; x += 120) d2 += ` L${x} ${(G - 120 - Math.sin(x / 300 + 1) * 60 - R() * 20).toFixed(0)}`;
      svg('path', { d: d2 + ` L${total * .55 + 4000} ${G + 20} Z`, fill: 'var(--st-mid)', opacity: .75 }, mid);
      // ground
      svg('rect', { x: -4000, y: G, width: total + 8000, height: 2400, fill: 'var(--st-ground)' }, groundG);
      locations.forEach(loc => {
        const gid = `st-g-${loc.index}`;
        const grad = svg('linearGradient', { id: gid }, svg('defs', {}, groundG));
        const col = look === 'storybook' ? (GROUNDS[loc.kind] || GROUNDS.field) : look === 'ink' ? '#e2d9c6' : 'var(--st-ink)';
        [[0, 0], [.12, 1], [.88, 1], [1, 0]].forEach(([o, a]) => svg('stop', { offset: o, 'stop-color': col, 'stop-opacity': a }, grad));
        svg('rect', { x: loc.index * LOC_W - 300, y: G, width: LOC_W + 600, height: 2400, fill: `url(#${gid})` }, groundG);
        if (loc.slope && loc.slope !== 'flat') {
          const left = loc.index * LOC_W, right = left + LOC_W;
          svg('path', { d: `M${left} ${G} L${left} ${groundAt(loc, left)} L${right} ${groundAt(loc, right)} L${right} ${G} Z`, fill: col, stroke: 'var(--st-mid)', 'stroke-width': 4 }, groundG);
        } else if (look === 'ink') svg('line', { x1: loc.index * LOC_W - 300, y1: G, x2: (loc.index + 1) * LOC_W + 300, y2: G, stroke: '#26221d', 'stroke-width': 4, opacity: .7 }, groundG);
      });
      const updaters = [];
      const avoidAt = id => shots.filter(sh => sh.location === id).flatMap(sh => [...(sh.actors || []).map(a => a.x), ...(sh.beats || []).filter(b => b.to_x !== undefined).map(b => b.to_x)]).map(fx => locX(locById[id], fx));
      locations.forEach(loc => {
        const left = loc.index * LOC_W;
        const gradient = (groundAt(loc, left + LOC_W) - groundAt(loc, left)) / LOC_W;
        const transform = `matrix(1 ${gradient} 0 1 0 ${groundAt(loc, left) - G - gradient * left})`;
        scenery({ back: svg('g', { transform }, back), front: svg('g', { transform }, front),
          mid, updaters, avoid: avoidAt(loc.id) }, loc, loc.index, look, FR.rng(`${plan.seed || 11}:${loc.id}`));
      });
      // cast
      const actors = cast.map(c => makeActor(actorsG, c, look));
      const objectLayers = shots.map(shot => {
        const layer = svg('g', {}, worldSvg);
        worldSvg.insertBefore(layer, actorsG);
        const nodes = (shot.objects || []).map(obj => {
          const group = svg('g', { 'data-object': obj.id }, layer);
          svg('polygon', { points: obj.outline, fill: look === 'ink' ? '#cfc5b2' : obj.color,
            stroke: look === 'silhouette' ? '#cfbfaa' : '#332e28', 'stroke-width': 2, 'stroke-linejoin': 'round' }, group);
          return group;
        });
        const outlines = (shot.objects || []).map(obj => obj.outline.split(' ').map(pair =>
          pair.split(',').map(value => Number(value) / 100 - .5)));
        return { layer, nodes, outlines };
      });
      // weather + light (screen space overlay)
      const tint = el('div', { style: 'position:absolute;inset:0;mix-blend-mode:multiply' }, ctx.overlay);
      const weather = svg('svg', { width: 1080, height: 1920, style: 'position:absolute;inset:0' }, ctx.overlay);
      const drops = Array.from({ length: 110 }, () => ({ n: svg('line', { stroke: look === 'ink' ? 'rgba(38,34,29,0.35)' : 'rgba(220,230,255,0.45)', 'stroke-width': 3, 'stroke-linecap': 'round' }, weather), x: R() * 1200, y: R() * 2000, s: .8 + R() * .5 }));
      const flakes = Array.from({ length: 80 }, () => ({ n: svg('circle', { r: 3 + R() * 4, fill: look === 'ink' ? 'rgba(38,34,29,0.3)' : 'rgba(255,255,255,0.85)' }, weather), x: R() * 1080, y: R() * 1920, s: .5 + R(), ph: R() * 6 }));
      const fogColor = look === 'silhouette' ? '160,140,190' : '240,240,240';
      const fog = [0, 1, 2].map(k => el('div', { style: `position:absolute;left:-400px;width:1900px;height:620px;top:${650 + k * 330}px;background:radial-gradient(closest-side, rgba(${fogColor},0.6), rgba(${fogColor},0))` }, ctx.overlay));
      const fade = el('div', { style: 'position:absolute;inset:0;background:#000;opacity:0' }, ctx.overlay);
      const leafCount = look === 'ink' ? 10 : 24;
      const leaves = Array.from({ length: leafCount }, () => ({ n: svg('ellipse', { rx: 9, ry: 4, fill: look === 'storybook' ? '#c9a24a' : look === 'ink' ? 'rgba(38,34,29,0.35)' : 'var(--st-ink)' }, weather), x: R() * 1080, y: 500 + R() * 1000, s: .8 + R() * .6, ph: R() * 6 }));

      ctx.every(t => {
        const c = compiled; if (!c) return;
        // which shot, and blend from the previous shot's palette across the transition
        let i = 0; while (i + 1 < shots.length && c.startOf(i + 1) <= t) i++;
        const blendIn = i > 0 ? clamp((t - c.startOf(i) + 700) / 1400) : 1;
        const curL = c.cameras[i].loc, prevL = i > 0 ? c.cameras[i - 1].loc : curL;
        const pal = TIMES[look][curL.time] || TIMES[look].day, prevPal = TIMES[look][prevL.time] || pal;
        const mixc = k => blendIn >= 1 ? pal[k] : mixHex(prevPal[k], pal[k], blendIn);
        const vars = { '--st-sky1': mixc('sky1'), '--st-sky2': mixc('sky2'), '--st-far': mixc('far'), '--st-mid': mixc('mid'), '--st-ground': mixc('ground') };
        if (look === 'silhouette') vars['--st-ink'] = mixc('ground');
        for (const [k, v] of Object.entries(vars)) root.style.setProperty(k, v);
        sky.style.background = `linear-gradient(180deg, var(--st-sky1) 0%, var(--st-sky2) 62%, var(--st-sky2) 100%)`;
        const night = lerp(prevPal.night, pal.night, blendIn);
        stars.style.opacity = (night * .9).toFixed(2);
        const sunY = lerp(prevPal.sunY, pal.sunY, blendIn);
        const isMoon = night > .5;
        sun.style.top = `${(sunY - 185).toFixed(0)}px`;
        const glow = look === 'ink' ? 'rgba(184,50,42,0.10)' : isMoon ? 'rgba(255,250,230,0.16)' : 'rgba(255,230,170,0.30)';
        sun.style.background = `radial-gradient(circle closest-side, ${mixc('sun')} 0%, ${mixc('sun')} ${isMoon ? 28 : 25}%, ${glow} ${isMoon ? 30 : 31}%, rgba(255,255,255,0) 100%)`;
        tint.style.background = blendIn >= 1 ? pal.tint : pal.tint;
        // parallax
        const cam = ctx.cameraAt(t);
        far.setAttribute('transform', `translate(${(cam.x * .75).toFixed(1)} ${((cam.y - G + 400) * .35).toFixed(1)})`);
        mid.setAttribute('transform', `translate(${(cam.x * .45).toFixed(1)} ${((cam.y - G + 400) * .15).toFixed(1)})`);
        // weather intensities
        const wOf = l => ({ rain: l.weather === 'rain' ? 1 : 0, snow: l.weather === 'snow' ? 1 : 0, fog: l.weather === 'fog' ? 1 : 0, wind: l.weather === 'wind' ? 1 : 0 });
        const wa = wOf(prevL), wb = wOf(curL);
        const W = k => lerp(wa[k], wb[k], blendIn);
        const rain = W('rain'), snow = W('snow'), fogA = W('fog'), wind = 1 + W('wind') * 3 + rain;
        drops.forEach(dp => { const y = (dp.y + t * 1.9 * dp.s) % 2000 - 80, x = (dp.x - t * .35 * dp.s) % 1200; dp.n.setAttribute('x1', x.toFixed(0)); dp.n.setAttribute('y1', y.toFixed(0)); dp.n.setAttribute('x2', (x - 14).toFixed(0)); dp.n.setAttribute('y2', (y + 50).toFixed(0)); dp.n.style.opacity = rain.toFixed(2); });
        flakes.forEach(f => { const y = (f.y + t * .12 * f.s) % 1960 - 20, x = f.x + Math.sin(t / 900 + f.ph) * 30; f.n.setAttribute('cx', x.toFixed(0)); f.n.setAttribute('cy', y.toFixed(0)); f.n.style.opacity = snow.toFixed(2); });
        fog.forEach((f, k) => { f.style.opacity = (fogA * (.38 + .14 * Math.sin(t / 2000 + k))).toFixed(2); f.style.transform = `translateX(${(Math.sin(t / 5000 + k * 2) * 160).toFixed(0)}px)`; });
        const windy = W('wind');
        leaves.forEach(l => { const x = (l.x + t * .5 * l.s) % 1200 - 60, y = l.y + Math.sin(t / 600 + l.ph) * 40; l.n.setAttribute('transform', `translate(${x.toFixed(0)} ${y.toFixed(0)}) rotate(${((t / 4) % 360).toFixed(0)})`); l.n.style.opacity = windy.toFixed(2); });
        // fades for time skips
        let f = 0;
        shots.forEach((shot, k) => { if (shot.transition === 'fade' && k > 0) { const s = c.startOf(k); f = Math.max(f, 1 - clamp(Math.abs(t - s) / 550)); } });
        fade.style.opacity = f.toFixed(3);
        for (const u of updaters) u(t, wind);
        // actors
        const placements = [];
        cast.forEach((spec, k) => {
          const tr = c.tracks[spec.id], actor = actors[k];
          if (tr.first === null || t < tr.first - 1) { actor.update({ x: -9999, pose: poseOf('stand'), facing: 1, breath: 0, lane: 0, visible: false }); return; }
          const x = c.xAt(tr, t);
          const mv = tr.moves.find(m => t >= m.t0 && t < m.t1);
          // pose: blend between the last two pose keys
          let pi = 0; while (pi + 1 < tr.poses.length && tr.poses[pi + 1].at <= t) pi++;
          const cur = tr.poses[pi], prev = tr.poses[Math.max(0, pi - 1)];
          const seatChange = poseOf(cur.pose).sit !== poseOf(prev.pose).sit;
          const pp = cur.snap ? 1 : easeIO(clamp((t - cur.at) / (seatChange ? 950 : 550)));
          const before = poseOf(prev.pose), after = poseOf(cur.pose);
          let pose = blendPose(before, after, pp);
          if (seatChange && !cur.snap) {
            const backProgress = easeIO(clamp((t - cur.at - 130) / 820));
            pose.haB = lerp(before.haB, after.haB, backProgress);
            pose.kB = lerp(before.kB, after.kB, backProgress);
          }
          const action = tr.actions.findLast(a => t >= a.start && t < a.end &&
            !(cur.at > a.contact || (mv && mv.t0 > a.contact)));
          const phase = !action ? 0 : t >= action.contact ? 1 :
            clamp((t - action.start) / (action.contact - action.start));
          if (action?.type === 'sit') {
            // Thigh and shin rotate in opposite directions around a planted ankle.
            const bend = 69 * easeIO(phase);
            const knee = bend + Math.asin(.245 / .235 * Math.sin(rad(bend))) * 180 / Math.PI;
            pose = { ...pose, haF: bend, haB: bend, kF: knee, kB: knee,
              sit: phase, lean: 18 * Math.sin(Math.PI * phase), saF: 32, saB: 24 };
          }
          if (action?.type === 'reach') pose = blendPose(pose, poseOf('reach'), easeIO(phase));
          if (mv) {
            const run = mv.gait === 'run', dist = Math.abs(x - mv.from);
            const ph = dist / (actor.H * (run ? .8 : .52)) * Math.PI;
            const ramp = Math.min(1, (t - mv.t0) / 220, (mv.t1 - t) / 220);
            const A = (run ? 42 : 26) * ramp;
            const gait = Object.assign(poseOf('stand'), { haF: A * Math.sin(ph), haB: -A * Math.sin(ph), kF: Math.max(0, (run ? 70 : 40) * Math.sin(ph + 1.4)) * ramp + 2, kB: Math.max(0, (run ? 70 : 40) * Math.sin(ph + 1.4 + Math.PI)) * ramp + 2, saF: -A * .9 * Math.sin(ph), saB: A * .9 * Math.sin(ph), seF: run ? 80 : 18, seB: run ? 80 : 18, lean: run ? 16 : 3, head: 0 });
            pose = blendPose(pose, gait, Math.min(1, (t - mv.t0) / 200, (mv.t1 - t) / 200 + .0001 > 1 ? 1 : (mv.t1 - t) / 200));
          }
          if (cur.pose === 'wave') pose.seF += 25 * Math.sin(t / 170);
          if (cur.pose === 'laugh') pose.head += 6 * Math.sin(t / 120);
          let fi = 0; while (fi + 1 < tr.faces.length && tr.faces[fi + 1].at <= t) fi++;
          const fc = tr.faces[fi], fp = tr.faces[Math.max(0, fi - 1)];
          const fprog = fc.snap ? 1 : clamp((t - fc.at) / 260);
          const facing = lerp(fp.f, fc.f, fprog) || .001;
          let ei = 0; while (ei + 1 < tr.exprs.length && tr.exprs[ei + 1].at <= t) ei++;
          let li = 0; while (li + 1 < tr.lanes.length && tr.lanes[li + 1].at <= t) li++;
          const breath = Math.sin(t / 900 + k) * 2.2;
          const blink = ((t + k * 1300) % 3900) < 130;
          const objects = shots[i].objects || [];
          const index = objects.findIndex(o => action?.objectId ? o.id === action.objectId :
            o.actor === spec.id && o.anchor !== 'ground');
          const contact = objects[index];
          const lane = tr.lanes[li].l;
          const loc = locations[clamp(Math.floor(x / LOC_W), 0, locations.length - 1)];
          const ground = groundAt(loc, x);
          let target;
          if (action?.type === 'reach' && contact) {
            const placement = groundObject(contact, objectLayers[i].outlines[index], loc,
              locX(curL, contact.x), 0, 0);
            target = contactPoint(placement, facing, ground - actor.H * .61);
            target.weight = easeIO(phase);
          } else if (contact) {
            const push = contact.anchor === 'push';
            Object.assign(pose, push ? { lean: 20, saF: 50, saB: 48, seF: 8, seB: 12 } :
              { saF: 24, seF: 55 });
            if (push) {
              const size = contact.size * BASE_H;
              const distance = x - locX(loc, shots[i].actors.find(a => a.id === spec.id).x);
              const angle = contact.roll ? distance / (size / 2) * 180 / Math.PI : 0;
              const center = x + facing * (actor.H * .29 * (1 - lane * .12) + size / 2);
              const placement = groundObject(contact, objectLayers[i].outlines[index], loc, center, lane, angle);
              placements[index] = placement;
              const low = clamp(1 - size / (actor.H * .72));
              pose.haF += low * 65;
              pose.kF += low * 110;
              pose.haB += low * 45;
              pose.kB += low * 100;
              target = contactPoint(placement, facing, ground - lane * 46 - actor.H * (.67 - low * .3));
              const planned = tr.actions.find(a => a.type === 'push' && a.objectId === contact.id &&
                a.end === c.cameras[i].s1);
              if (planned && t < planned.contact) {
                target.weight = action === planned ? easeIO(phase) : 0;
                pose = blendPose(poseOf('stand'), pose, target.weight);
              }
            }
          }
          actor.update({ x, pose, facing, breath, ground, lane, contact: target, visible: true });
          actor.setFace(tr.exprs[ei].e, blink, 0);
        });
        objectLayers.forEach(({ layer }, index) => { layer.style.display = index === i ? '' : 'none'; });
        (shots[i].objects || []).forEach((obj, k) => {
          const size = obj.size * BASE_H, start = locX(curL, obj.x);
          const camera = c.cameras[i], at = camera.objectStarts[k];
          const progress = easeIO(clamp((t - at) / Math.max(1, camera.s1 - at - 100)));
          let x = lerp(start, locX(curL, obj.to_x ?? obj.x), progress);
          let placement = placements[k];
          if (obj.anchor === 'ground') {
            const angle = obj.roll ? (x - start) / (size / 2) * 180 / Math.PI : 0;
            placement = groundObject(obj, objectLayers[i].outlines[k], curL, x, 0, angle);
          } else if (obj.anchor === 'hand') {
            placement = { ...actors.find(a => a.spec.id === obj.actor).hand, angle: 0 };
          }
          if (!placement) return;
          const { y, angle } = placement;
          x = placement.x;
          objectLayers[i].nodes[k].setAttribute('transform', `translate(${x} ${y}) rotate(${angle}) scale(${size / 100}) translate(-50 -50)`);
        });
      });
    });

    const anim = movie.animation;
    const renderAt = anim.renderAt;
    return {
      animation: {
        durationMs: anim.durationMs,
        soundEvents: anim.soundEvents,
        renderAt(t, timeline) { if (!compiled) compiled = compile(timeline); return renderAt(t, timeline); },
      },
    };
  }

  FR.story = story;
  FR.storyPoses = Object.keys(POSES);
})(window);
