# The Runaway Ticket

The background and pose sheet were generated with the built-in ImageGen tool. The figures and ticket were cropped from the transparent sheet. The scene draws a single ticket throughout the catch, pickup and handoff.

## Shared direction

Hand-painted 1930s railway travel storybook illustration in opaque gouache, deep bottle green, indigo, ochre and coral, visible painterly brushwork, warm lamplight at blue hour.

## Platform prompt

Vertical 9:16 environmental background only. Side view of empty rural railway platform, an old green passenger train in middle distance facing across frame. Large empty uncluttered platform and horizontal platform floor extending across entire lower 50% of painting, central space for staged figures. Roof beams, dusk sky, distant golden lit windows. No people, luggage, signs, lettering, tickets or logos.

## Pose sheet prompt

A strictly aligned 3 columns by 2 rows transparent character sprite sheet, six isolated images with generous transparent gutters, ALL figures full body on same baseline in each cell, no floor or shadows. Top row the SAME young woman in ochre coat, dark ankle boots, dark bob hair and scarlet scarf, always side view facing RIGHT: first cell standing looking down with right boot forward pinning something, second cell stooping with fingertips reaching down to her front boot, third upright offering an invisible ticket with extended right hand at chest height. Bottom row first cell a full-body railway conductor in navy uniform and peaked cap with brass buttons facing LEFT with left palm extended to receive ticket. Bottom middle cell SAME conductor facing LEFT inspecting an invisible ticket near his chest. Bottom right cell one horizontal rectangular light cream paper rail ticket, scarlet stripe, punched hole, small dark decorative engraving. Do not draw tickets in hands. No text, colored boxes, frames, dividers or labels. Landscape 3:2 sprite atlas.

## Character movement

The bend, lift, handoff and return to rest use intermediate drawings registered to each character’s rear boot. The ticket follows the same hand coordinates as the drawings. A small weight shift eases into each gesture.

The four WebP sheets are bundled with the example. To rebuild them after changing a pose or landmark, run `python3 examples/ticket/build_motion.py` in an environment with Pillow, NumPy and opencv-python-headless installed. Playback and export use Canvas and the bundled sheets.
