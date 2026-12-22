# Narrated storyboard and per-shot retry

Let a creator inspect a narrated shot, change its motion or artwork, and export the chosen version. The existing recorded voice is the playback clock. The [plan index](../README.md) holds the current handoff.

## 1. Shot identity

- [x] Verify stable shot records across save, reload, and retry.

Give each shot an ID, cue range, visual inputs, dependencies, and active revision. Keep a candidate revision separate until accepted. First fixture: reopen the saved four-shot desert draft and compare shot IDs, cue boundaries, and order. Older videos should still play, and drafts without separable shot data should still open in the existing editor.

Verified 2026-12-05. All 68 tests passed in Docker. Reopened the [saved desert draft](http://127.0.0.1:8765/?draft=c78e8303fbff46b3a1d515756edbd165) twice in Chromium and compared both job responses with its persisted `storyboard.json` and the original painting boundaries.

| Shot ID | Start (ms) | End (ms) | Narrated cues |
| --- | ---: | ---: | ---: |
| shot_1 | 0 | 12900 | 3 |
| shot_4 | 12900 | 24900 | 3 |
| shot_7 | 24900 | 38300 | 3 |
| shot_10 | 38300 | 42480 | 1 |

The original 42.5-second MP4 played and an older tuning-fork draft opened in the editor. [Regression tests](../../tests/test_app.py) cover saving after a validation retry, retaining active and candidate selections across a render retry, and opening a draft without separable artwork. Legacy paintings retain their inline pose sheets. Staging instructions are available for newly generated paintings.

## 2. Read-only narrated storyboard

- [x] Verify the existing desert draft plays and seeks correctly without provider requests.

Add thumbnails and line text to the video detail page. Seek the saved voice recording when a thumbnail is selected. Load stills first and offer a short motion loop around actions such as a hand touching a boulder. Check the last “desert” against its saved word timestamp. Keep preview jobs inside the existing CPU budget and preserve automatic export.

Verified 2026-12-05 on the [desert video detail page](http://127.0.0.1:8765/videos/8107e3d6b99c4d898e8a2e7480ac167f) and its generation page in Chromium at desktop and mobile widths. The four thumbnails showed all ten lines and sought the saved WAV to 0, 12.9, 24.9 and 38.3 seconds. Seeking to 40.79 seconds highlighted “the” and seeking to 40.80 highlighted “desert”. Playback looped within the selected shot. The browser made only local reads, decoded the saved pose sheets and queued no preview jobs. The automatic generation-to-render handoff still passes its regression test. [Screenshot](../evidence/desert-storyboard.png)

The [Sisyphus playback test](../../tests/test_storyboard.py) uses a dedicated [pose sheet](../../tests/fixtures/sisyphus-poses.jpg) with an approach, hand contact and initial uphill push. It checks the hand and boulder positions on the preview canvas and verifies the loop wraps on the audio clock. The older silhouette export has no boulder object in its uphill shot. All 69 tests passed in Docker. [Three-second motion preview](../evidence/sisyphus-preview.mp4)

## 3. Per-shot edits

- [x] Verify timing edits, artwork retries, comparison, cancellation, and acceptance.

Start with Detailed painting. Keep approved artwork while a candidate is generated. A timing adjustment should make zero provider calls. A successful first-attempt replacement of the final desert painting should use one image request, reuse the narration, and preserve the first three paintings. Double-clicking retry must not enqueue duplicate paid work. Extend isolated retries to other renderers when the shot can be separated reliably.

All 73 tests passed in Docker. Verified 2026-12-06 through the video detail page using an isolated copy of the saved desert draft. Previewing a 500 ms motion delay queued no work. A queued painting retry was cancelled before the worker started. Two immediate retry clicks on the final shot then queued one job. The worker completed on its first attempt with one live image request. After comparison, acceptance and reload, the final shot used the new painting, the first three shot records matched exactly, and the saved narration WAV had the same SHA-256. [Approved and candidate paintings](../evidence/desert-painting-comparison.png)

[Revision tests](../../tests/test_shot_edits.py) cover simultaneous submissions, cancellation during the provider call, failed jobs, restart recovery and timing acceptance. The [browser test](../../tests/test_storyboard.py) compares both poses at the same narration time and checks the accepted timing after reload. Timing controls set motion start and end relative to the shot. Detailed painting supplies independent pose sheets for this workflow. Other renderers have no saved per-shot painting input.

## 4. Export selected revisions

- [x] Verify the exported MP4 matches the selected versions after reopening the draft.

Snapshot the revision selection and timeline when export begins. Use the full-video renderer for this release. Invalidate adjacent previews when transitions or continuity references depend on a change. Cancellation or a disk error should preserve the previous playable export. Verify audio and video durations agree within one frame. Record preview time, export time, provider calls, and retries per accepted shot.

Use Sisyphus as the motion-review fixture: the preview should show the approach, hand contact, and initial push with both the slope and boulder visible.

Verified 2026-12-06 through **Export approved shots** after reopening an isolated copy of the four-shot desert draft. The final shot used the opening desert pose sheet as a visibly distinct replacement, with motion starting at 2,000 ms and finishing at 3,800 ms. The image provider was mocked for this check. After queuing the export, a second timing edit was accepted before the worker started. The rendered manifest retained the queued revision IDs, the cue timeline matched the saved draft byte for byte, and the worker reused the continuous narration.

| Measurement | Result |
| --- | --- |
| Reopen to selected final-shot preview, including narration load | 0.71 s |
| Full 1,275-frame export on one CPU | 182.48 s |
| Provider calls during preview and export | 0 |
| Painting retries per accepted shot in the fixture | 0, 0, 0, 1 (mocked replacement on the final shot) |
| H.264 video / AAC audio | 42.500 s / 42.480 s, a 20 ms difference at 30 fps |

Decoded center crops at 3, 18 and 29 seconds matched the previous export pixel for pixel. Crops at 39, 41.2 and 42.2 seconds matched the replacement sheet's held, moving and final poses within one mean RGB level out of 255. [Final shot with narration](../evidence/desert-selected-export.mp4)

Chromium reopened and decoded the previous export after cancelling a queued render and after forcing the worker's free-space check to fail. Its SHA-256 stayed identical. The [API regression test](../../tests/test_app.py) also checks that retry keeps the queued selection after a later acceptance. Accepted edits refresh the changed thumbnail and thumbnails that reference it.

Completed 2026-12-06. All 74 tests passed in Docker, including the Sisyphus motion-review fixture.
