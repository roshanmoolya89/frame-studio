# Repository Guidelines

## Project Structure

Use `examples/` for reference scenes and their assets. Generated videos, the SQLite job database, and speech caches belong in `outputs/`.

## Plan Tracking

For planned work, start with the [plan index](plans/README.md). Update its handoff when the milestone, blocker, or next action changes. Archive the plan with verification evidence when its final milestone passes.

## Build and Run

- On first setup, run `cp .env.example .env`. Set `GEMINI_API_KEY` there for AI authoring. Manual HTML and cue input works offline.
- Run `docker compose up --build` from the repository root and open `http://127.0.0.1:8765`. Rebuild after source edits because the image contains the application code.
- Run `docker compose down` to stop the service and retain the named volume containing saved videos.

## Coding Conventions

Use four-space indentation and `snake_case` for Python functions and variables. Follow the browser runtime’s two-space indentation and `camelCase` function names. Match the surrounding file when editing embedded scripts. The repository has no configured formatter or linter.

Keep `window.animation.renderAt(timeMs, timeline)` deterministic. Seeking directly to a timestamp must produce the same frame as playing through it. Consult `pipeline/runtime/API.md` when changing a renderer.

## Video Framing

Every video, including hand-written scenes and one-off styles such as stick figure, follows the rules in `pipeline/framing.py`. Give each narrated event its own view, show only the characters that line needs, and cut to a clearly different view when the event changes. Never stage a second event as small figures in the background of an existing view. Show a visible action or result for every line, change something meaningful every 3-4 seconds, and give each character a distinct outline. Before delivering a video, check frames from each section against these rules. Change the shared rules there rather than in individual prompts. The app's Gemini prompts and the `create-video` skill both read them from that file, so keep it the only copy. When adding a check, make it apply to both routes.

## Testing

Run `python -m unittest discover -s tests` from the root in a Python environment with `requirements.txt` installed. Browser and media tests also need Playwright Chromium and FFmpeg. For a focused run, use `python -m unittest discover -s tests -p 'test_timeline.py'`.

Name modules `test_<area>.py` and methods `test_<behavior>`. Mock Gemini calls in automated tests. Cover the changed behavior with assertions. No numerical coverage threshold is configured.

## Commits and Pull Requests

Use a short imperative subject such as `Fix caption timing after seeking`. In a pull request, describe the user-visible change, list the tests run, and link any related issue. Include a screenshot for layout changes or a short rendered clip for motion changes.
