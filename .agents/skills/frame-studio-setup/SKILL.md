---
name: frame-studio-setup
description: Set up or start a local Frame Studio checkout with Docker Compose and verify that the app and rendering worker are ready. Use for first-time setup or bringing an existing installation back online.
---

# Frame Studio setup

Run `bash .agents/skills/frame-studio-setup/scripts/setup.sh` from the Frame Studio repository root. From another directory, pass the checkout path as the first argument. Use the checkout named by the user or the current project.

The helper creates a private `.env` from the project template on first run. Docker supplies Python, FFmpeg, Chromium and eSpeak NG. A running installation is checked in place so an active render can finish.

If Docker or Compose is missing, help install Docker Desktop on macOS or Docker Engine and the Compose plugin on Linux using the user's existing package manager where available. Surface any host permissions or interactive installation steps that require the user. After installation, rerun the helper.

Report the local URL and worker status. Manual input works immediately. If AI authoring is requested and the helper reports that Gemini is unconfigured, direct the user to set `GEMINI_API_KEY` in the project's private `.env`. Apply changed environment settings with `docker compose up -d` after active jobs finish.
