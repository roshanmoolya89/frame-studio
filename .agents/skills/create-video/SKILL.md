---
name: create-video
description: Write and export a narrated Frame Studio explainer video, with Claude authoring the script and animated scenes in place of Gemini. Use when the user asks to create, generate or make a video on a topic in this project without Gemini writing it.
---

# Create a video

You write the script and scene plan. `tools/claude_video.py` runs them through the app's own generate and render jobs on this machine. Run it with `.venv/bin/python` from the repository root.

If `.venv` is missing, create it, install `requirements.txt`, and run `playwright install chromium`. FFmpeg is also required.

## 1. Settle the brief

Ask for the topic if it is missing. Ask which voice to use unless the user has said:

- `--engine gemini` (default): natural voice with word-timed captions. It sends the narration to Google using the key in `.env` and may incur charges.
- `--engine say`: free, offline macOS voice. It sounds more robotic and captions have estimated word timing.

This tool makes explainers. For painted, paper cut or character stories, point the user to the app's Create Video page.

## 2. Write the files

Work in `outputs/drafts/<short-name>/`. Use `examples/noise-cancelling/` as the model.

- `script.json`: `title`, and `sections` with a `heading` (at most 34 characters) and spoken `lines` (at most 42 characters each). Write 130 to 180 words over 5 to 7 sections. Break lines at natural phrase boundaries. Open on something the viewer can picture and return to it at the end. State only facts you are confident in.
- `plan.json`: one scene per section, in order, with `cue` set to `title_1`, `title_2` and so on. Templates, limits, themes and placements are in `pipeline/plan.py`.
- For a `custom` scene, list JavaScript files in `code_files`. They are joined in order and run as `(s, data, FR) => {...}`, at most 12,000 characters. Read `pipeline/runtime/API.md` first.

Show the mechanism with custom scenes where movement explains the idea, and use templates for steps, lists and comparisons. Give each idea one color throughout. Tie changes to words spoken in that section. Prefer `chain` over `process`, which leaves placeholder bars behind its labels.

## 3. Preview for free

`.venv/bin/python tools/claude_video.py preview outputs/drafts/<short-name>`

Open every sheet it prints. Each row is one section over time. Fix overlaps, empty frames, text outside the frame, and anything that contradicts the narration.

## 4. Record and check the draft

`.venv/bin/python tools/claude_video.py draft outputs/drafts/<short-name>`

Then run `preview` with the printed draft ID and check the sheets again, because the real narration changes the timing. For visual fixes, edit the files and run `draft` again. An unchanged script and voice reuse the recording at no cost.

## 5. Render

`.venv/bin/python tools/claude_video.py render <draft-id>`

Run it in the background; a one-minute video takes about five minutes. Afterwards, look at frames from the MP4. Give the user the file path, length and voice, and mention that you cannot listen to the audio. The video appears in the Library when the app runs natively with `.venv/bin/python app.py`. Docker keeps a separate library.
