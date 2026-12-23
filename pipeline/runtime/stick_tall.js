/* Vertical (1080x1920) reframing of wide stick figure views, loaded after stick.js for Shorts and Reels.
 * The picture is 1080 wide and 1380 high with a section heading on top and captions below; the bottom 320 px stay
 * empty for the app's own buttons. tall('view', [x0, x1, middle]) shows that slice of the wide drawing.
 * tall('view', draw) redraws the view on x 0..1080 with the ground still at y=800; keep things within y -70..1030.
 * When STICK.native is set the views were drawn for this frame in the first place, and need no tall() lines. */
const HEADING_END = 236;
/** Move a wide drawing sideways, e.g. shift(-640, office()). */
const shift = (dx, inner) => grp(inner, `translate(${n(dx)} 0)`);
function tall(at, draw, slice = [0, 1080]) {
  const v = VIEWS.find(x => x.at === at);
  if (!v) { FAILED.push(`${at}: there is no such view to reframe.`); return; }
  if (Array.isArray(draw)) v.slice = draw; else { v.draw = draw; v.slice = slice; }
}
const unframed = () => VIEWS.filter(v => !v.slice).map(v => `${v.at}: is not framed for vertical.`);
function framed(v, z, inner) {
  const [x0, x1, middle = 460] = v.slice || [0, 1080];
  return grp(inner, `translate(540 790) scale(${(z * 1080 / (x1 - x0)).toFixed(4)}) translate(${n(-(x0 + x1) / 2)} ${n(-middle)})`);
}
/** The section's name on a paper tab that drops in when the section starts. */
function heading(ms) {
  const v = [...VIEWS].reverse().find(x => x.start <= ms + .5) || VIEWS[0], section = v.at.split('@')[0].replace(/_\d+$/, '');
  const start = VIEWS.find(x => x.at.startsWith(section + '_')).start, words = STICK.headings[section] || '', w = words.length * 27 + 90;
  return !words ? '' : put(540, mix(20, 172, start === 0 ? 1 : back((ms - start) / 350)), box(-w / 2, -44, w, 88, PAPER, 44, 7) + text(0, 16, words.replace(/&/g, '&amp;').replace(/</g, '&lt;'), 46), Math.min(1, 1000 / w));
}
