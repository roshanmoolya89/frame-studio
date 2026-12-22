// Shared by the storyboard canvas and the standalone export.
function drawPaintFrame(canvas, sheet, fraction, layers, localMs) {
  const ctx = canvas.getContext('2d');
  const t = Math.max(0, Math.min(1, fraction));
  const frame = layers ? 0 : 12 * t * t * (3 - 2 * t);
  const first = Math.floor(frame);
  const w = sheet.naturalWidth / 4, h = sheet.naturalHeight / 4;
  function pose(k) {
    ctx.drawImage(sheet, (k % 4) * w, Math.floor(k / 4) * h, w, h,
      0, 0, canvas.width, canvas.height);
  }
  ctx.save();
  pose(first);
  if (frame > first) {
    ctx.globalAlpha = frame - first;
    pose(first + 1);
  }
  if (layers) {
    ctx.scale(canvas.width / 1080, canvas.height / 1920);
    const x = layers.x * 1080, y = layers.y * 1920;
    for (let i = 0; i < 72; i++) {
      const age = (t * 4 + i * .618034) % 1;
      const drift = Math.sin(i * 9.3) * (7 + 25 * age);
      ctx.globalAlpha = .85 * (1 - age);
      ctx.fillStyle = i % 2 ? '#e9bb75' : '#aa783d';
      ctx.fillRect(x + drift, y + 310 * age * age, 3, 4 + age * 4);
    }
    const light = Math.max(0, Math.min(1, (localMs - layers.light_ms) / 600));
    const glow = ctx.createRadialGradient(x, y, 0, x, y, 760);
    glow.addColorStop(0, 'rgba(255,213,134,.32)');
    glow.addColorStop(1, 'rgba(255,213,134,0)');
    ctx.globalAlpha = light;
    ctx.fillStyle = glow;
    ctx.fillRect(0, 0, 1080, 1920);
  }
  ctx.restore();
}
