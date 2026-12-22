---
name: continue-plan
description: Resume the approved Frame Studio plan when the user asks to continue implementation. Reconcile the live plan index with verified work, execute the next unfinished step, and update the handoff.
---

# Continue Plan

## Read the handoff

Use the user's Frame Studio checkout. Open `plans/README.md`, follow **Current plan** and **Next step**, and read the milestone's acceptance criteria. Read the index again on each invocation. Keep all live status in the index and its linked plan.

## Verify the starting point

Check the current working tree, including uncommitted work. For each milestone recorded as complete and any partial work at the handoff, compare the acceptance criteria with the implementation and its tests or saved artifacts. Run focused checks that exercise the claimed behavior. For example, a stable-ID requirement calls for saving and reopening the same draft and comparing IDs and order. Finding an ID field alone verifies only part of that requirement.

Reconcile discrepancies in both the plan and the index. If an unchecked milestone already passes, record the evidence and credit it. If a checked milestone fails, reopen it and repair the earliest unmet prerequisite before advancing. Derive progress from verified milestones divided by total milestones. Describe partial work under **Current position**.

## Execute and hand off

Take the next approved action identified by the reconciled handoff. Implement it through the normal application entry point and run the milestone's acceptance checks. Follow any narrower scope the user set for this run.

As work advances, update the milestone checkbox and evidence in the plan alongside the index's status, verified count and percentage, current position, linked next action, implementation entry points, blockers, and date. Make the next action specific enough for a fresh session to pick up. If an acceptance check is blocked, record what passed and the exact missing dependency, attempt available in-scope recovery, and keep the milestone open.

When the final milestone passes, record completion evidence and date, move the plan to `plans/archive/`, and update its index links. Continue into a successor when the index or user has selected and approved it. If only proposals or deferred items remain, point the handoff to the pending decision.

Report what was verified and implemented, the resulting milestone count, and the next step or blocker. Link the current handoff.
