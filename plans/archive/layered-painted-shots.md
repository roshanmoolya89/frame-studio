# Layered painted shots

Completed 2026-12-06.

- [x] Preserve the approved composition while animating sand and light on the saved desert narration.

The painted-shot editor can hold the first pose, position falling sand, and bring up light on a selected word. The storyboard, revision comparison and export call the same deterministic canvas renderer. Accepting and reopening the draft restores the selected layer settings. The editor also supports returning to the pose sheet.

The final shot begins at 38.300 s. The sand starts at the raised hand, at 73.5% of the image width and 29.4% of its height. The light starts on “reborn” at 38.600 s and reaches full strength 600 ms later. The comparison shows the original pose animation above the layered revision at 38.350, 38.600, 39.200 and 41.900 s. The held hand retains its outline throughout. The dunes and the space behind the hand stay covered. [Same-time frame comparison](../evidence/desert-layer-comparison.jpg) · [Export with the saved narration](../evidence/desert-layered.mp4)

The browser test measures changed pixels within the sand region before the light starts, unchanged pixels outside it, increasing light after the cue, and matching pixels after seeking back. The isolated four-shot export ran offline and preserved the narration file’s SHA-256. The two automated browser revisions took 0.13 s and 0.15 s from requesting a candidate through acceptance. Both used the saved sheet and made zero artwork requests. [Browser checks](../../tests/test_storyboard.py)
