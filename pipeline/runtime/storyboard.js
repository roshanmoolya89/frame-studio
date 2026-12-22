// Shot preview and revision controls. Every frame and caption uses the saved recording's time.
async function showStoryboard(generation) {
  const panel = document.getElementById('storyboard');
  if (panel.dataset.draft === generation.id) return;
  panel.dataset.draft = generation.id;
  const shots = generation.storyboard.shots;
  const sheets = generation.artwork;
  if (!shots.length || !sheets?.length) return;
  const voice = document.getElementById('voice');
  const preview = document.getElementById('motion-frame');
  const loopButton = document.getElementById('motion-loop');
  const spoken = document.getElementById('spoken');
  const status = document.getElementById('preview-status');
  const cues = JSON.parse(generation.result.script).cues;
  const lines = cues.filter(cue => cue.track === 'bottom');
  const byId = new Map(cues.map(cue => [cue.id, cue]));
  let selected = -1, image, pendingTime = 0, loop, animation;
  let previousLine, previousWord;
  const buttons = [];
  const field = id => document.getElementById(id);
  const shotUrl = '/api/jobs/' + generation.id + '/shots';
  let candidateImage, pollTimer, displayToken = 0, editing = false;
  const audioTime = () => voice.readyState ? voice.currentTime * 1000 : pendingTime;

  async function loadImage(index, revisionId = shots[index].active_revision) {
    const shot = shots[index];
    const sheet = new Image();
    const revision = shot.revisions[revisionId];
    sheet.src = revision.artwork_job ? '/pipeline/jobs/' + revision.artwork_job + '/painting.jpg'
      : sheets[revision.artwork_index];
    await sheet.decode();
    return sheet;
  }

  function motionFraction(shot, revision, ms) {
    const start = revision.motion_start_ms ?? 0;
    const end = revision.motion_end_ms ?? (shot.end_ms - shot.start_ms);
    return (ms - shot.start_ms - start) / (end - start);
  }

  async function refreshThumbnails(index) {
    const changed = shots[index];
    for (const [i, shot] of shots.entries()) {
      if (i === index || shot.depends_on?.includes(changed.id)) {
        drawPaintFrame(buttons[i].querySelector('canvas'), await loadImage(i), 0, shot.revisions[shot.active_revision].layers, 0);
      }
    }
  }

  async function synchronize(index) {
    const board = await request(shotUrl);
    shots[index] = board.shots[index];
    if (index === selected) displayShot();
    await refreshThumbnails(index);
  }

  function displayShot() {
    const token = ++displayToken;
    clearTimeout(pollTimer);
    const index = selected, shot = shots[index];
    const active = shot.revisions[shot.active_revision];
    const candidate = shot.revisions[shot.candidate_revision];
    const pending = candidate?.pending_job;
    field('motion-start').value = active.motion_start_ms ?? 0;
    field('motion-end').value = active.motion_end_ms ?? shot.end_ms - shot.start_ms;
    field('sand-x').value = (active.layers?.x ?? .5) * 100;
    field('sand-y').value = (active.layers?.y ?? .5) * 100;
    const light = field('light-cue');
    light.replaceChildren(new Option('Shot start', 0));
    for (const id of shot.narration_cue_ids) {
      const line = byId.get(id);
      for (const cue of line?.words?.length ? line.words : line ? [line] : []) {
        const at = cue.start_ms - shot.start_ms;
        if (at >= 0 && cue.start_ms < shot.end_ms) light.add(new Option(cue.text, at));
      }
    }
    if (active.layers && !Array.from(light.options).some(option => Number(option.value) === active.layers.light_ms)) {
      light.add(new Option(active.layers.light_ms + ' ms', active.layers.light_ms));
    }
    light.value = active.layers?.light_ms ?? 0;
    field('try-poses').hidden = !active.layers;
    field('paint-direction').value = '';
    for (const id of ['try-poses', 'try-layers', 'sand-x', 'sand-y', 'light-cue', 'try-timing', 'retry-paint', 'motion-start', 'motion-end', 'paint-direction']) {
      field(id).disabled = !!candidate;
    }
    field('comparison').hidden = !candidate || !!pending;
    field('accept-shot').hidden = !candidate || !!pending;
    field('discard-shot').hidden = !candidate;
    field('discard-shot').textContent = pending ? 'Cancel retry' : 'Discard candidate';
    field('edit-status').textContent = pending ? 'Preparing candidate painting…' : '';
    if (candidate && !pending) {
      const start = candidate.motion_start_ms ?? 0;
      const end = candidate.motion_end_ms ?? shot.end_ms - shot.start_ms;
      field('edit-status').textContent = `Candidate motion runs from ${start} to ${end} ms within this shot.`;
    }
    image = candidateImage = null;
    for (const canvas of [preview, field('approved-frame'), field('candidate-frame')]) {
      canvas.getContext('2d').clearRect(0, 0, canvas.width, canvas.height);
    }
    async function loadFrames() {
      const approved = await loadImage(index);
      if (token !== displayToken) return;
      image = approved;
      update();
      if (candidate && !pending) {
        const next = await loadImage(index, shot.candidate_revision);
        if (token !== displayToken) return;
        candidateImage = next;
        update();
      }
    }
    loadFrames().catch(() => { if (token === displayToken) status.textContent = 'Unable to load the saved painting.'; });
    async function poll() {
      if (token !== displayToken) return;
      try {
        const job = await request('/api/jobs/' + pending);
        if (token !== displayToken) return;
        if (job.status === 'complete') return await synchronize(index);
        if (['failed', 'cancelled'].includes(job.status)) {
          field('edit-status').textContent = job.error || 'Painting retry cancelled.';
          field('discard-shot').textContent = 'Dismiss retry';
          return;
        }
        field('edit-status').textContent = job.stage || 'Painting queued';
      } catch (error) {
        if (token === displayToken) field('edit-status').textContent = error.message;
      }
      if (token === displayToken) pollTimer = setTimeout(poll, 1200);
    }
    if (pending) poll();
  }

  async function edit(action, values = {}) {
    if (editing) return;
    const index = selected, shot = shots[index];
    editing = field('shot-editor').disabled = true;
    voice.pause();
    stopLoop();
    try {
      const result = await request(shotUrl, {method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({action, shot_id: shot.id, version: shot.edit_version ?? 0, ...values})});
      shots[index] = result.shot;
      if (index === selected) displayShot();
      await refreshThumbnails(index);
    } catch (error) {
      if (error.status === 409) await synchronize(index);
      field('edit-status').textContent = error.message;
    } finally {
      editing = field('shot-editor').disabled = false;
    }
  }
  preview.onclick = event => {
    if (field('sand-x').disabled) return;
    const rect = preview.getBoundingClientRect();
    field('sand-x').value = (100 * (event.clientX - rect.left) / rect.width).toFixed(1);
    field('sand-y').value = (100 * (event.clientY - rect.top) / rect.height).toFixed(1);
  };
  field('try-poses').onclick = () => edit('poses');
  field('try-layers').onclick = () => edit('layers', {x: field('sand-x').valueAsNumber / 100,
    y: field('sand-y').valueAsNumber / 100, light_ms: Number(field('light-cue').value)});
  field('try-timing').onclick = () => edit('timing', {motion_start_ms: field('motion-start').valueAsNumber,
    motion_end_ms: field('motion-end').valueAsNumber});
  field('retry-paint').onclick = () => edit('paint', {direction: field('paint-direction').value});
  field('accept-shot').onclick = () => edit('accept');
  field('discard-shot').onclick = () => edit('discard');

  function caption(ms) {
    const line = lines.find(cue => cue.start_ms <= ms && ms < cue.end_ms);
    const words = line?.phrase_only ? null : line?.words;
    const word = words?.find(w => w.start_ms <= ms && ms < w.end_ms);
    if (line === previousLine && word === previousWord) return;
    previousLine = line;
    previousWord = word;
    spoken.textContent = line?.text || '';
    if (word) {
      // Locate this occurrence in the original line, retaining its punctuation and case.
      let start = 0;
      for (const entry of words) {
        const pos = line.text.toLowerCase().indexOf(entry.text.toLowerCase(), start);
        if (pos < 0) break;
        start = pos + entry.text.length;
        if (entry === word) {
          const mark = document.createElement('mark');
          mark.textContent = line.text.slice(pos, start);
          spoken.replaceChildren(line.text.slice(0, pos), mark, line.text.slice(start));
          break;
        }
      }
    }
  }

  function update() {
    const ms = audioTime();
    const index = Math.max(0, shots.findLastIndex(shot => shot.start_ms <= ms));
    const shot = shots[index];
    if (index !== selected) {
      if (selected >= 0) buttons[selected].setAttribute('aria-pressed', 'false');
      selected = index;
      buttons[index].setAttribute('aria-pressed', 'true');
      displayShot();
    }
    if (image) {
      const fraction = motionFraction(shot, shot.revisions[shot.active_revision], ms);
      drawPaintFrame(preview, image, fraction, shot.revisions[shot.active_revision].layers, ms - shot.start_ms);
      if (candidateImage) {
        drawPaintFrame(field('approved-frame'), image, fraction, shot.revisions[shot.active_revision].layers, ms - shot.start_ms);
        drawPaintFrame(field('candidate-frame'), candidateImage, motionFraction(shot, shot.revisions[shot.candidate_revision], ms),
          shot.revisions[shot.candidate_revision].layers, ms - shot.start_ms);
      }
    }
    caption(ms);
  }

  function seek(ms) {
    pendingTime = ms;
    if (voice.readyState) voice.currentTime = ms / 1000;
    update();
  }
  function stopLoop() {
    loop = null;
    loopButton.setAttribute('aria-pressed', 'false');
    loopButton.textContent = 'Loop motion';
  }
  function tick() {
    if (voice.paused) return;
    if (loop && audioTime() >= loop.end) seek(loop.start);
    update();
    animation = requestAnimationFrame(tick);
  }

  for (const [index, shot] of shots.entries()) {
    const button = document.createElement('button');
    button.className = 'shot';
    button.setAttribute('aria-pressed', 'false');
    const thumb = document.createElement('canvas');
    thumb.width = 72;
    thumb.height = 128;
    thumb.setAttribute('aria-hidden', 'true');
    const copy = document.createElement('div');
    const heading = document.createElement('strong');
    heading.textContent = byId.get(shot.id)?.text || shot.id;
    copy.append(heading);
    for (const id of shot.narration_cue_ids) {
      const line = document.createElement('span');
      line.textContent = byId.get(id)?.text || '';
      copy.append(line);
    }
    button.append(thumb, copy);
    button.onclick = () => { stopLoop(); seek(shot.start_ms); };
    buttons.push(button);
    document.getElementById('shot-list').append(button);
  }
  panel.hidden = false;
  loopButton.disabled = true;
  update();
  // Decode thumbnail sheets sequentially. Only the current full-size sheet is retained.
  for (const [index, button] of buttons.entries()) {
    const shot = shots[index];
    try { drawPaintFrame(button.querySelector('canvas'), await loadImage(index), 0, shot.revisions[shot.active_revision].layers, 0); }
    catch { status.textContent = 'A saved thumbnail is unavailable.'; }
  }
  voice.onloadedmetadata = () => { seek(pendingTime); loopButton.disabled = false; };
  voice.onseeked = update;
  voice.ontimeupdate = update;
  voice.onplay = () => {
    document.getElementById('player').pause();
    cancelAnimationFrame(animation);
    tick();
  };
  voice.onpause = () => { cancelAnimationFrame(animation); update(); };
  document.getElementById('player').addEventListener('play', () => { stopLoop(); voice.pause(); });
  voice.onseeking = () => {
    if (loop && (audioTime() < loop.start - 1 || audioTime() > loop.end + 1)) stopLoop();
    update();
  };
  voice.onended = () => {
    if (loop) { seek(loop.start); voice.play().catch(stopLoop); }
  };
  loopButton.onclick = async () => {
    if (loop) { stopLoop(); voice.pause(); return; }
    const shot = shots[selected];
    const end = Math.min(shot.end_ms, voice.duration * 1000);
    const length = Math.min(4000, end - shot.start_ms);
    if (length <= 0) return;
    const time = audioTime();
    const center = time <= shot.start_ms + 1 ? (shot.start_ms + end) / 2 : time;
    const start = Math.max(shot.start_ms, Math.min(center - length / 2, end - length));
    loop = {start, end: start + length};
    loopButton.setAttribute('aria-pressed', 'true');
    loopButton.textContent = 'Stop loop';
    seek(start);
    try { await voice.play(); }
    catch { stopLoop(); status.textContent = 'Unable to play the saved narration.'; }
  };
  try {
    if (!generation.narration_url) throw new Error();
    const response = await fetch(generation.narration_url);
    if (!response.ok) throw new Error();
    // Local blob playback supports seeking throughout the recording before first play.
    voice.src = URL.createObjectURL(await response.blob());
  } catch {
    voice.hidden = true;
    status.textContent = 'Saved narration is unavailable.';
  }
}
