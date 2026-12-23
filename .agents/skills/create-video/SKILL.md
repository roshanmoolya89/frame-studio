---
name: create-video
description: Write and export a narrated Frame Studio explainer or character story, with Claude authoring the script and animated scenes in place of Gemini. Use when the user asks to create, generate or make a video on a topic in this project without Gemini writing it.
---

# Create a video

You write the script and scene plan. `tools/claude_video.py` runs them through the app's own generate and render jobs on this machine. Run it with `.venv/bin/python` from the repository root.

If `.venv` is missing, create it, install `requirements.txt`, and run `playwright install chromium`. FFmpeg is also required.

## 1. Settle the brief

Ask for the topic if it is missing. Ask which voice to use unless the user has said:

- `--engine gemini` (default): natural voice with word-timed captions. It sends the narration to Google using the key in `.env` and may incur charges.
- `--engine say`: free, offline macOS voice. It sounds more robotic and captions have estimated word timing.

This tool makes explainers and character stories in the `storybook`, `ink` or `silhouette` look. For painted or Paper Cut videos, point the user to the app's Create Video page. For a wide 2 to 4 minute stick figure video, such as one for YouTube, or a short vertical cartoon on painted places, use the sections at the end. For a look none of these offer, write a one-off scene that follows the same rules.

## 2. Write the files

First run `.venv/bin/python tools/claude_video.py rules` and follow what it prints. It is the direction the app gives Gemini, so both routes make videos the same way.

Work in `outputs/drafts/<short-name>/`. Use `examples/noise-cancelling/` as the model for an explainer and `examples/zeus-and-aegina/` for a story.

- `script.json`: `title`, and `sections` with a `heading` (at most 34 characters) and spoken `lines` (at most 42 characters each). Write 130 to 180 words over 5 to 7 sections. Break lines at natural phrase boundaries. Open on something the viewer can picture and return to it at the end. State only facts you are confident in.
- `plan.json`: one scene per section, in order, with `cue` set to `title_1`, `title_2` and so on. Templates, limits, themes and placements are in `pipeline/plan.py`.
- For a story, `plan.json` has `look`, `cast`, `locations` and one entry in `shots` per section. A section in `script.json` may also list `required_objects`, `incline` and `interactions`.
- For a `custom` scene, list JavaScript files in `code_files`. They are joined in order and run as `(s, data, FR) => {...}`, at most 12,000 characters. Read `pipeline/runtime/API.md` first.

Show the mechanism with custom scenes where movement explains the idea, and use templates for steps, lists and comparisons. Give each idea one color throughout. Tie changes to words spoken in that section. Prefer `chain` over `process`, which leaves placeholder bars behind its labels.

## 3. Preview for free

`.venv/bin/python tools/claude_video.py preview outputs/drafts/<short-name>`

Fix every `staging:` line it prints, or tell the user why one is intentional. These are the checks the app applies to Gemini's stories. Then open every sheet. Each row is one section over time. Fix every problem listed under "Problems to look for in the finished frames" in the `rules` output, which is also the list Gemini uses to review Paper Cut. Do the same for a one-off scene. Also fix overlaps, empty frames, text outside the frame, tiny background figures, consecutive views that look the same, and anything that contradicts the narration.

## 4. Record and check the draft

`.venv/bin/python tools/claude_video.py draft outputs/drafts/<short-name>`

Then run `preview` with the printed draft ID and check the sheets again, because the real narration changes the timing and may add `staging:` lines. For visual fixes, edit the files and run `draft` again. An unchanged script and voice reuse the recording at no cost.

## 5. Render

`.venv/bin/python tools/claude_video.py render <draft-id>`

Run it in the background; a one-minute video takes about five minutes. Afterwards, look at frames from the MP4. Give the user the file path, length and voice, and mention that you cannot listen to the audio. The video appears in the Library when the app runs natively with `.venv/bin/python app.py`. Docker keeps a separate library.

## Wide stick figure videos

`tools/stick_video.py` makes 1920x1080 videos with the free macOS voice and no AI calls by default. Use `examples/ai-guard/` as the model.

- `script.json`: `title`, `music`, `voice`, `rate`, and `sections` with an `id`, a `heading` (used for YouTube chapters) and spoken `lines` (at most 130 characters each). About 400 words run a little under two and a half minutes.
- `views.js`: one `view('<section>_<number>', v => ...)` per event, or `'<line>@<phrase>'` to cut partway through a line. Time actions with `v.on('phrase')` and `v.pop('phrase')`. The characters, props and places are in `pipeline/runtime/stick.js`; add reusable drawings there. The app's Stick Figure style sends the same kit and the `ai-guard` example to Gemini, and `pipeline/stick.py` holds the checks both routes share.
- For news or research, read the original source first, keep its caveats in the narration, and never draw a chart with invented values.

Follow the same `rules`. Run `.venv/bin/python tools/stick_video.py preview <folder>`, fix every `staging:` line (long holds, labels that leave the picture, and cuts in the middle of a phrase), and check every sheet against the frame problems in the `rules` output. Then run `render <folder>` in the background.

For a vertical version for Shorts or Reels, add `views-tall.js` and pass `--vertical` to both commands. The recording is reused. Give every view a `tall(...)` line: a slice of the wide view when the action still reads large, or a redrawn layout with the props above the character. See `pipeline/runtime/stick_tall.js` and `examples/ai-guard/views-tall.js`, and check every vertical sheet too.

`--engine gemini` on either command uses the natural Gemini voice, with real word timing. It is paid and sends the narration to Google, so ask first. Finish the script and pictures with the free voice, then run `preview` again with `--engine gemini`, because the timing changes. An unchanged script and voice reuse the recording at no cost, and the video is saved separately as `<folder>-gemini.mp4`.

## Cartoons on painted places

`tools/stick_video.py` also makes vertical 1080x1920 cartoons: thick-outlined characters acting out a short, deadpan story. Use `examples/icarus-cartoon/` as the model. The app's Cartoon style sends the same kit and example to Gemini, and `pipeline/cartoon.py` holds its prompts and limits.

- `script.json`: as above, plus `subtitle`, `places` (an `id` and a `description` of the empty setting) and `pauses` (silent seconds after a line id, up to 2.5, for a visual gag). Keep the title to about 20 characters.
- `places/<id>.jpg`: one painting per place, 1080x870. `tools/stick_video.py paint <folder>` makes the missing ones with Gemini. It is paid, one image request each, so say how many and ask first. Look at every painting before placing characters in it.
- `views.js`: each view is one `place('<id>', { zoom, x, y }, ...)`. The comment at the top of `pipeline/runtime/cartoon.js` lists the characters, poses, moods, props and effects; add reusable drawings there and to that comment.
- Change the camera on every cut, act with the whole body, use the pauses for reactions, and never show a punchline before it is spoken. Use original characters, not those of an existing cartoon.

Stand things on each other with `on`, send hands to a thing with `{ at: topOf(...) }`, and put sweat, hearts and question marks beside a head with `mark`; never guess these positions. Give each place one helper that draws its furniture.

Run `preview`, fix every `staging:` line (for cartoons these also name things that are never seen, marks over a face, and hands that miss), check every sheet against the `rules`, then `render`. `--engine gemini` works as above.
