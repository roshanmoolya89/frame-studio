/* Pipeline caption overlay: headline (top) and word-timed narration captions (bottom).
 * Deterministic: render(timeMs, timeline) depends only on its arguments. */
(function (global) {
  'use strict';
  const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
  const outCubic = p => 1 - Math.pow(1 - p, 3);
  const outExpo = p => p === 1 ? 1 : 1 - Math.pow(2, -10 * p);
  let root = null, last = { top: null, bottom: null };

  function mount() {
    if (root) return root;
    root = document.createElement('div');
    root.id = 'pipeline-overlay-root';
    root.innerHTML = '<div class="scrim scrim-top"></div><div class="scrim scrim-bottom"></div>' +
      '<div id="pipeline-top" class="pipeline-band"></div><div id="pipeline-bottom" class="pipeline-band"></div>';
    document.body.appendChild(root);
    return root;
  }

  async function ready() {
    mount();
    if (!document.fonts) return;
    // Fraunces is declared by the runtime stylesheet; story looks use it for captions.
    await Promise.all(['700 56px "FS Headline"', '750 44px "FS Caption"', '600 44px "Fraunces"'].map(f => document.fonts.load(f, 'Aa').catch(() => null)));
    await document.fonts.ready;
  }

  function estimateWords(cue) {
    const tokens = cue.text.split(/\s+/).filter(Boolean);
    const total = tokens.reduce((n, w) => n + w.length + 1, 0);
    const span = (cue.end_ms - cue.start_ms) * .92;
    let acc = 0;
    return tokens.map(text => {
      const start = cue.start_ms + span * acc / total; acc += text.length + 1;
      return { text, start_ms: start, end_ms: cue.start_ms + span * acc / total };
    });
  }

  function fill(track, cue) {
    const band = document.getElementById(`pipeline-${track}`);
    band.textContent = '';
    if (!cue) return band;
    if (track === 'top') {
      const kicker = document.createElement('span'); kicker.className = 'kicker'; band.appendChild(kicker);
    }
    const text = document.createElement('span'); text.className = 'text'; band.appendChild(text);
    const words = track === 'bottom' ? (cue.words && cue.words.length ? cue.words : estimateWords(cue)) : cue.text.split(/\s+/).filter(Boolean).map(t => ({ text: t }));
    words.forEach((word, i) => {
      const w = document.createElement('span'); w.className = 'w'; w.textContent = word.text;
      if (track === 'top') { const m = document.createElement('span'); m.className = 'm'; m.appendChild(w); text.appendChild(m); }
      else text.appendChild(w);
      if (i < words.length - 1) text.appendChild(document.createTextNode(' '));
      w._timing = word;
    });
    return band;
  }

  function lineCount(band) {
    const tops = new Set();
    band.querySelectorAll('.w').forEach(w => tops.add(Math.round(w.getBoundingClientRect().top)));
    return tops.size;
  }

  function measure(track, text) {
    mount();
    const band = fill(track, { text, start_ms: 0, end_ms: 1000 });
    band.style.opacity = '1'; band.style.transform = 'none';
    const result = { lines: lineCount(band), height: band.scrollHeight, box: band.clientHeight };
    band.textContent = ''; last[track] = null;
    return result;
  }

  function activeCue(timeline, track, t) {
    return timeline.cues.find(c => c.track === track && c.start_ms <= t && t < c.end_ms) || null;
  }

  function render(timeMs, timeline) {
    mount();
    for (const track of ['top', 'bottom']) {
      const cue = activeCue(timeline, track, timeMs);
      const band = document.getElementById(`pipeline-${track}`);
      if ((cue && cue.id) !== last[track]) { fill(track, cue); last[track] = cue && cue.id; }
      if (!cue) { band.style.opacity = '0'; continue; }
      const local = timeMs - cue.start_ms;
      const next = timeline.cues.find(c => c.track === track && c.start_ms >= cue.end_ms && c.start_ms - cue.end_ms < 150);
      const exit = next ? 1 : clamp((cue.end_ms - timeMs) / 220);
      if (track === 'top') {
        band.style.opacity = String(exit);
        band.style.transform = 'none';
        const kicker = band.querySelector('.kicker');
        if (kicker) kicker.style.width = `${(72 * outExpo(clamp(local / 700))).toFixed(1)}px`;
        band.querySelectorAll('.m > .w').forEach((w, i) => {
          const p = outExpo(clamp((local - 80 - i * 70) / 650));
          w.style.transform = `translateY(${((1 - p) * 105).toFixed(1)}%)`;
        });
      } else {
        const p = outCubic(clamp(local / 240));
        band.style.opacity = String(Math.min(p, exit));
        band.style.transform = `translateY(${((1 - p) * 22).toFixed(1)}px)`;
        band.querySelectorAll('.w').forEach(w => {
          const timing = w._timing;
          const state = cue.phrase_only ? 'said' : timeMs < timing.start_ms ? 'next' : timeMs < timing.end_ms ? 'now' : 'said';
          if (w.className !== `w ${state}`) w.className = `w ${state}`;
        });
      }
    }
  }

  global.FrameCaptions = { mount, ready, measure, render };
})(window);
