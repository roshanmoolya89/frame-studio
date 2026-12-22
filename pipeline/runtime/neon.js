/* Original contour drawings, in local coordinates. Keep all detail on the moving group. */
window.Neon = (() => {
  const subjects = {
    // Outer ear, 100 x 140. The opening faces left.
    ear: [
      'M18 78 C9 64 6 48 10 32 C14 12 33 4 54 5 C81 6 95 28 92 54 C90 75 77 89 67 103 C59 114 59 130 45 134 C34 138 24 130 24 118 C24 103 36 99 34 89 C32 82 25 85 18 78 Z',
      'M18 56 C12 32 26 16 46 15 C67 12 83 25 84 44 C85 60 78 71 70 81 M29 64 C39 65 45 70 43 80 C42 90 33 94 31 105 M36 54 C49 57 57 53 61 43 C64 35 61 29 57 25 M48 59 C59 65 61 76 53 87',
      'M27 39 C31 31 38 26 46 25 M71 37 Q76 48 70 58 M38 116 Q41 123 48 121'
    ],
    // Side view pointing right, 100 x 60. The pad touches at (100, 29).
    fingertip: [
      'M2 19 C13 18 24 19 34 17 C43 14 50 14 58 15 L76 14 C87 13 97 17 99 23 C102 30 98 35 91 38 C84 41 72 42 61 43 C52 44 47 48 40 49 L3 53',
      'M72 16 C77 16 83 16 88 17 Q94 18 96 23 C90 26 80 26 74 25 Q70 22 72 16 Z M36 19 Q32 24 33 29 M42 18 Q38 22 39 25',
      'M88 32 Q93 31 96 28 M86 35 Q92 34 95 31 M29 43 Q34 41 38 42'
    ]
  };

  function contours(scene, parent, paths, transform, color) {
    const group = scene.svgEl('g', {
      transform, stroke: color, fill: 'none', 'stroke-linejoin': 'round', 'stroke-linecap': 'round'
    }, parent);
    const widths = [2.8, 1.8, 1.1];
    const opacities = [1, .87, .65];
    paths.forEach((d, i) => {
      const level = Math.min(i, widths.length - 1);
      scene.svgEl('path', { d, 'stroke-width': widths[level], opacity: opacities[level] }, group);
    });
    return group;
  }
  function subject(scene, parent, name, transform, color) {
    return contours(scene, parent, subjects[name], transform, color);
  }

  return { contours, subject };
})();
