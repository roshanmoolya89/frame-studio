# Selective export and render caching

Completed 2026-12-06.

- [x] Compare export paths, exercise an interrupted revision and select the production renderer.

Saved painted drafts now cache independent encoded cuts and concatenate them through FFmpeg. Each cut uses the normal Chromium renderer at absolute timeline times, including the shared caption overlay. The cache checks artwork, shot settings, timeline, caption assets, fonts and renderer signature. The ordinary full-render path handles custom HTML, multi-sample motion blur and other scenes outside the independent-cut contract.

## One-CPU comparison

The sample contains 156 frames at 1080 × 1920 and 30 fps. It starts one second before the last desert cut and includes the entire final shot. The revision moves the sand origin from 73.5% to 74.6% of image width. Times include encoding and joining. CPU seconds come from the container’s cgroup. Cache size excludes the final output.

| Method | Cold elapsed / CPU s | Revised elapsed / CPU s | Cold / revised cache bytes | Cold / revised output bytes |
| --- | ---: | ---: | ---: | ---: |
| Continuous Chromium capture | 20.86 / 20.88 | 20.83 / 20.85 | 0 / 0 | 602,803 / 590,839 |
| Cached Chromium cuts | 20.93 / 20.92 | 16.51 / 16.51 | 586,505 / 578,583 | 585,721 / 577,799 |
| FFmpeg plate with transparent browser effects and captions | 26.71 / 26.66 | 18.39 / 18.31 | 589,155 / 585,165 | 588,371 / 584,381 |

All three outputs contain the same 156 frames. Comparison of decoded frames, including captions, against continuous capture gave cached cuts a worst-frame PSNR of 51.08 dB. The last frame before the cut and the first frame after it scored 65.36 and 51.58 dB on the cold run. The separate compositor’s worst frame scored 49.24 dB. Captions retained their placement through the cut. The independent H.264 encodes produce small pixel differences. The cached browser cuts had the shortest revision time, so production uses that path.

## Full export and interruption

The normal saved-draft editor accepted a layer revision, reopened it and submitted a four-shot export. The worker took 184.06 s for the cold job and 30.80 s for the one-shot revision, reusing three cuts. The full video contains 1,275 H.264 frames over 42.500 s and 42.480 s of AAC audio. [Final cut with narration](../evidence/desert-layered.mp4)

The interruption test stops a changed cut during frame capture, checks the previous MP4 and cache entries, retries with one hit and one miss, then exports again with both cuts reused. The cut boundary falls between output frames, and the assembled output contains all 15 expected frames. [Regression test](../../tests/test_shot_cache.py)
