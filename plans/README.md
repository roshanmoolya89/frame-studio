# Frame Studio plan index

Run `$continue-plan` to verify recorded progress and resume the next approved step.

## Current handoff

| Field | Latest update |
| --- | --- |
| Current plan | All approved plans complete |
| Status | Completed |
| Progress | 3 of 3 remaining phases verified (100%) |
| Current position | The saved desert draft exports layered shots and reuses unchanged cuts. The character rig supports word-timed sit, reach and push actions. |
| Next step | No approved work remains. |
| Implementation entry points | [Painted frame](../pipeline/runtime/paint-frame.js), [character rig](../pipeline/runtime/story.js), [shot cache](../pipeline/shot_cache.py) |
| Verification | 78 tests passed in Docker. The cache recovery test also passed after normalizing default motion timing. |
| Blockers | None |
| Last updated | 2026-12-06 |

## Future plans

No proposals are pending.

## Completed plans

| Completed | Plan | Evidence |
| --- | --- | --- |
| 2026-12-06 | [Layered painted shots](archive/layered-painted-shots.md) | [Pose and layer comparison](evidence/desert-layer-comparison.jpg) and [narrated export](evidence/desert-layered.mp4). |
| 2026-12-06 | [Reusable character actions](archive/reusable-character-actions.md) | [Four phone-size action previews](evidence/character-actions.mp4) and deterministic geometry checks. |
| 2026-12-06 | [Selective export and render caching](archive/selective-export.md) | Four-shot export fell from 184.06 s to 30.80 s after one change. Interrupted revision recovered on retry. |
| 2026-12-06 | [Narrated storyboard and per-shot retry](archive/narrated-storyboard.md) | 74 tests passed. [Selected final shot](evidence/desert-selected-export.mp4) exported with a 20 ms audio/video duration difference. |
| 2026-12-05 | [Exact text and narration timing](archive/exact-text-and-narration.md) | Desert poem exported through Create Video. All ten lines preserved. |

## Maintaining this index

1. Put each new proposal in `future/` and link it above. Give it an outcome and a way to verify success.
2. When a plan is selected, move its file to `current/`. Update its links and the current handoff. Use **ready**, **in progress**, or **blocked** to distinguish approval from implementation.
3. When work advances or pauses, update the handoff in the same change. Count verified milestones for progress. Record partial work, the exact next action, any blocker, and the date.
4. As soon as the final milestone is verified, record the evidence and completion date, move the file to `archive/`, and retain its link under Completed plans. Point the handoff to the next approved plan. If none has been selected, say so and link the pending decision.
