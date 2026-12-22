# Reusable character actions

Completed 2026-12-06.

- [x] Author and verify reusable sit, reach and push beats with a spoken contact frame.

The authoring schema accepts the actor, spoken cue and target prop. The SVG rig computes intermediate poses as a function of the playhead. Sitting bends the knees over planted feet. Reaching targets the near outline of a stationary prop. Pushing brings the hands to the object and moves it with the actor over the terrain.

The phone-size preview shows the monk sitting, Sisyphus pushing uphill, a traveler reaching, and a village potter reusing the monk’s sit beat with “waits” as its contact word. Each panel is 270 × 480. Geometry checks sample the approach, intermediate pose, contact and follow-through. They check knee motion, planted feet, hand proximity to the stone, uphill displacement and direct seeking. [Motion comparison](../evidence/character-actions.mp4) · [Fixture and assertions](../../tests/test_character_actions.py)

In a timed scripted authoring run, constructing and validating the first monk scene and displaying its contact frame took 44 ms. Reusing the action in the potter story took 39 ms. Each story specifies one beat and supplies zero intermediate poses. These timings measure fixture creation and preview on a running browser. Human authoring time was unmeasured.
