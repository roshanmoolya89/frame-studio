/* The view engine shared by the stick figure and cartoon kits: views timed to spoken words, and the checks on them.
 * A kit is loaded first. It provides clamp, mix, smooth and back, and STAGE: markup() with a #art group, frame() to compose
 * a drawing, tick() for the rest of the page, bounds of the picture, step, and missing() for problems found before drawing.
 * window.STICK = { timeline, music, ... } holds the narration. STICK.check removes idle motion so held views can be measured. */
let NOW = 0;  // seconds, for idle motion; 0 while checking
const VIEWS = [], FAILED = [], CUES = STICK.timeline.cues;
const plain = s => s.toLowerCase().replace(/[^\p{L}\p{N}]/gu, '');
// Recorded word times when the voice provides them, otherwise an estimate from word lengths.
const WORDS = CUES.flatMap(c => { if (c.words && c.words.length) return c.words.flatMap(w => w.text.split(/\s+/).map(p => ({ w: plain(p), raw: p, t: w.start_ms, cue: c.id }))).filter(w => w.w); const l = c.text.split(/\s+/), total = l.reduce((a, w) => a + w.length + 1, 0); let k = 0; return l.map(w => { const t = c.start_ms + (c.end_ms - c.start_ms) * .92 * k / total; k += w.length + 1; return { w: plain(w), raw: w, t, cue: c.id }; }); });
function spoken(phrase, from, to) {
  const want = phrase.split(/\s+/).map(plain);
  const i = WORDS.findIndex((w, k) => w.t >= from - 1 && w.t < to && want.every((p, j) => WORDS[k + j] && WORDS[k + j].w === p));
  if (i < 0) throw new Error(`"${phrase}" is not spoken in this view.`);
  return WORDS[i].t;
}
/** The word before a cut that lands inside a phrase, or ''. A cut belongs after a sentence or a comma. */
function severed(cue, phrase) {
  const want = phrase.split(/\s+/).map(plain), words = WORDS.filter(w => w.cue === cue.id);
  const i = words.findIndex((w, k) => want.every((p, j) => words[k + j] && words[k + j].w === p));
  return i > 0 && !/[.,!?;:\u2026\u2014][^\p{L}\p{N}]*$/u.test(words[i - 1].raw) ? words[i - 1].raw : '';
}
/** Start a view at 'line_id' or 'line_id@phrase'. draw(v) returns SVG; v.on('phrase', seconds) eases 0..1 from that word. */
function view(at, draw, sounds = {}) {
  const [id, phrase] = at.split('@'), cue = CUES.find(c => c.id === id);
  try {
    if (!cue) throw new Error(`there is no spoken line ${id}.`);
    VIEWS.push({ at, draw, sounds, mid: phrase ? severed(cue, phrase) : '', start: phrase ? spoken(phrase, cue.start_ms, cue.end_ms) - 40 : VIEWS.length ? cue.start_ms - 120 : 0 });
  } catch (problem) { FAILED.push(`${at}: ${problem.message}`); }
}
function finish() {
  const total = STICK.timeline.video.duration_ms;
  FAILED.push(...STAGE.missing());
  VIEWS.forEach((v, i) => { v.end = VIEWS[i + 1] ? VIEWS[i + 1].start : total; if (v.end <= v.start) FAILED.push(`${v.at}: is out of order; views must follow the narration.`); });
  if (FAILED.length || !VIEWS.length) throw new Error(FAILED.join('\n') || 'There are no views.');
  document.body.insertAdjacentHTML('afterbegin', STAGE.markup());
  const art = document.getElementById('art');
  const drawAt = ms => {
    const v = [...VIEWS].reverse().find(x => x.start <= ms + .5) || VIEWS[0], live = (ms - v.start) / 1000, d = (v.end - v.start) / 1000;
    // A stage may hold each pose for STAGE.step seconds, like drawings shot on twos. Its camera still moves on every frame.
    const t = STAGE.step ? Math.floor((live + .001) / STAGE.step) * STAGE.step : live;
    NOW = STICK.check ? 0 : v.start / 1000 + t;
    const at = phrase => (spoken(phrase, v.start, v.end) - v.start) / 1000;
    const ctx = { t, d, at, on: (phrase, s = .4, wait = 0) => smooth((t - at(phrase) - wait) / s), pop: (phrase, wait = 0) => t < at(phrase) + wait ? 0 : back((t - at(phrase) - wait) / .35), after: (a, s = .4) => smooth((t - a) / s) };
    return STAGE.frame(v, live, d, v.draw(ctx));
  };
  window.animation = {
    durationMs: total,
    renderAt(ms) { art.innerHTML = drawAt(ms); STAGE.tick(ms); },
    soundEvents: () => [{ kind: 'music', mood: STICK.music }, ...VIEWS.flatMap(v => [
      ...(v.sounds.scene ? [{ kind: 'scene', t: v.start }, { kind: 'whoosh', t: Math.max(0, v.start - 250), ms: 600, strength: .35 }] : []),
      ...(v.sounds.pops || []).map(p => ({ kind: 'pop', t: spoken(p, v.start, v.end), strength: .5 }))])],
    /** Views as {at, start, end, still, from, clipped, cut, mid, unseen, covered, missed, error}: the longest hold in ms, ignoring idle motion, the labels and faces that leave the picture, the word a cut
     * lands on mid-phrase, things that are drawn but never seen, faces under a mark or bubble, and characters whose hand cannot reach its target. A kit names these with data-item, data-mark and data-missed. */
    inspect() {
      const [left, top, right, bottom] = STAGE.bounds;
      const lost = (ms, selector, room) => {
        art.innerHTML = drawAt(ms);
        return [...art.querySelectorAll(selector)].filter(e => { const r = e.getBoundingClientRect(), [x, y] = room(r); return r.width > 8 && (r.left < left - x || r.right > right + x || r.top < top - y || r.bottom > bottom + y); }).map(e => e.dataset.name || e.textContent);
      };
      // Something that is only passing the edge is fine, so it must be outside in the middle and again near the end.
      const stays = (v, selector, room) => { const late = lost(mix(v.start, v.end, .95), selector, room); return [...new Set(lost(mix(v.start, v.end, .5), selector, room).filter(name => late.includes(name)))]; };
      const inPicture = r => r.width > 8 && r.height > 8, spots = Array.from({ length: 49 }, (_, i) => [(i % 7 + .5) / 7, (Math.floor(i / 7) + .5) / 7]);
      const shown = e => { for (let p = e; p !== art; p = p.parentNode) if (+(p.getAttribute('opacity') ?? 1) < .2) return false; return true; };
      /** Whether enough of something shows: of the spots it paints, how many it is the front thing at. */
      const visible = e => {
        const r = e.getBoundingClientRect(); let painted = 0, front = 0;
        for (const [a, b] of spots) { const hits = document.elementsFromPoint(r.left + r.width * a, r.top + r.height * b); if (hits.some(h => e.contains(h))) { painted++; if (e.contains(hits[0])) front++; } }
        return painted > 0 && front / painted > .1;
      };
      const staged = v => {
        const seen = new Map(), covered = [], missed = [];
        for (const part of [.1, .3, .5, .7, .95]) {
          art.innerHTML = drawAt(mix(v.start, v.end, part));
          for (const e of art.querySelectorAll('[data-item]')) if (shown(e) && inPicture(e.getBoundingClientRect())) { const s = seen.get(e.dataset.item) || { times: 0, ok: false }; s.times++; s.ok = s.ok || visible(e); seen.set(e.dataset.item, s); }
          const faces = [...art.querySelectorAll('.face')].map(e => [e.dataset.name, e.getBoundingClientRect()]);
          for (const e of art.querySelectorAll('[data-mark]')) if (shown(e)) { const m = e.getBoundingClientRect(); for (const [name, f] of faces) { const w = Math.min(m.right, f.right) - Math.max(m.left, f.left), h = Math.min(m.bottom, f.bottom) - Math.max(m.top, f.top); if (inPicture(m) && w > 0 && h > 0 && w * h > .3 * Math.min(m.width * m.height, f.width * f.height)) covered.push(`${e.dataset.mark}|${name}`); } }
          missed.push(...[...art.querySelectorAll('[data-missed]')].map(e => e.dataset.item));
        }
        const often = list => [...new Set(list)].filter(x => list.filter(y => y === x).length > 1);  // passing by for a moment is fine
        return { unseen: [...seen].filter(([, s]) => s.times > 1 && !s.ok).map(([name]) => name), covered: often(covered).map(x => x.split('|')), missed: often(missed) };
      };
      STICK.check = true;
      const report = VIEWS.map(v => {
        let last = '', since = v.start, still = 0, from = v.start, error = '', off = [], cut = [], things = { unseen: [], covered: [], missed: [] };
        try {
          (v.sounds.pops || []).forEach(p => spoken(p, v.start, v.end));
          for (let ms = v.start; ms < v.end; ms += 100) {
            const now = drawAt(ms);
            if (/NaN|undefined/.test(now)) throw new Error(`draws an undefined value at ${ms - v.start} ms.`);
            if (now !== last) { last = now; since = ms; } else if (ms - since > still) { still = ms - since; from = since; }
          }
          off = stays(v, 'text', () => [8, 8]);
          cut = stays(v, '.face', r => [r.width * .3, r.height * .3]);
          things = staged(v);
        } catch (problem) { error = problem.message; }
        return { error, at: v.at, start: v.start, end: v.end, still, from: from - v.start, clipped: off, cut, mid: v.mid, ...things };
      });
      STICK.check = false;
      return report;
    },
  };
}
