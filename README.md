# Frame Studio

Frame Studio creates portrait videos, and wide stick figure videos for YouTube, from deterministic HTML animations and timed cue scripts. It can also ask Google Gemini to draft both inputs, then runs the same local validation, offline narration, rendering, and export pipeline. The existing aspect-ratio converter remains available from the creation page.

See the [plan index](plans/README.md) for the active milestone, next step, proposals, and completed work.

## Run with Docker

Docker is the recommended setup; no Python, FFmpeg, browser, or speech packages need to be installed on macOS.

```sh
cp -n .env.example .env
# Add your Gemini API key to GEMINI_API_KEY in .env, if you want LLM authoring.
docker compose up --build
```

Open **http://127.0.0.1:8765**. The **Create video** page opens with Gemini enabled: enter a topic, review the generated animation and cue script, then render the MP4. Turn Gemini off in the same form to provide HTML and cues yourself. Both paths use the same review, validation, and render steps. **Library** lists completed animation renders and converted videos saved in the Docker volume; use **Delete** on a video card to remove that MP4 after confirming. Pipeline videos also offer HTML animation and cue timeline download/copy controls.

The container includes FFmpeg, Chromium, and offline eSpeak NG. Manual creation works without a Gemini key. The Compose service loads `GEMINI_MODEL`, `GEMINI_HTML_MODEL`, `GEMINI_TTS_MODEL`, and `GEMINI_API_KEY` from `.env`; `.env` is ignored by Git and excluded from the Docker build context. AI authoring uses the server-side key only; the browser form asks for a topic and chooses an initial 60–105 second planning window based on its length. With a Gemini key, AI drafts use one continuous Gemini TTS narration and transcribe its word times to align captions and animation. In **Adapt my idea**, the final duration follows the recording with a 45-second minimum and two-minute cap. Choose **Use my words** for a poem or finished script. It preserves the source, wraps long lines into caption phrases, and uses the actual reading length up to two minutes. An uncertain word match is flagged on the video page and the affected phrase is displayed without word highlighting. Continuous Gemini recordings are cached by source, voice, delivery instructions and model; repeated alignment attempts reuse the audio. Without a key, manual videos use an available local speech engine. Set `TTS_ENGINE=espeak-ng` to force offline narration.

Gemini creates the cue timeline first and the HTML against that exact timeline. Generated inputs are drafts: review the wording and visual output before rendering. Generation may incur Google API charges. Each draft session is limited to three generation attempts.

Docker gives Frame Studio a default budget of one logical CPU, shared by Chromium, FFmpeg, and the worker. A lower budget can lengthen exports. Adjust `FRAME_STUDIO_CPUS` in `.env` (for example, `0.75` or `1.5`) and run `docker compose up -d` when the worker is idle to apply it.

Rendered and converted videos persist in the Docker-managed `outputs` volume after `docker compose down`. To copy its contents into this folder:

```sh
docker compose cp frame-studio:/app/outputs ./outputs
```

Use `docker compose down -v` only if you also want to delete saved videos and speech caches.

### Art style

On Create Video, choose **Detailed painting** for original gouache illustrations with gentle pose changes, **Paper Cut** for layered paper silhouettes and broad, narrated story beats, **Informative** for diagram-based explainers, **Neon linework** for word-timed line drawings on charcoal, **Cartoon on painted places** for a short, funny vertical story in thick-outline 2D animation, or **Stick Figure** for longer explainers: wide 1920x1080 for YouTube (about two to four minutes) or vertical 1080x1920 for Shorts and Reels (about one to two and a half minutes). Neon uses generated SVG animation on the bundled runtime so each topic can have its own objects and movements. Close-ups use an outer silhouette and lighter interior contours. The preset includes layered ear and fingertip drawings that move as a unit. **Auto** keeps the existing topic-based choice. An explicit art style selects its renderer even when the server default is freeform.

Stick Figure writes and records the script first, then asks `GEMINI_HTML_MODEL` to draw every view with the kit in `pipeline/runtime/stick.js`. The app checks each view on your machine: code errors, phrases that are not spoken, long still moments, and labels that leave the picture. Only the views that fail go back to Gemini, at most twice. With `VISION_REVIEW=1` the finished frames then get the same review as Paper Cut, up to two more calls. Gemini does not search the web here, so paste the facts for a news topic into the topic box. **Use my words** accepts a finished script; leave a blank line between sections.

Cartoon works the same way, with three additions. The script also names a title, the places in the story, and short silent pauses for jokes. `GEMINI_IMAGE_MODEL` then paints each place once: up to four for a one-minute video, five for a minute and a half, and six for two minutes. These image requests are paid. Paintings are kept in a cache, so a retry reuses any whose description is unchanged. Gemini sees the paintings when it draws the views, so characters stand on the real floor. The characters, props and effects are in `pipeline/runtime/cartoon.js`; `pipeline/cartoon.py` holds the prompts and limits.

**Video shape** sets the frame before Gemini draws, so both shapes cost about the same for the same length. Vertical drawings get their own layout, shorter captions and a section heading, and leave the bottom of the frame free for the app's buttons. To get both shapes of one topic, generate it twice; each is a separate script, recording and set of drawings.

Detailed painting requests one four-pose illustration sheet per narrated section using the configured Gemini key and `GEMINI_IMAGE_MODEL` (default `gemini-3.1-flash-image`). Each sheet shows a small action from its start through two intermediate poses to its finish. The previous illustration provides a continuity reference. Frame Studio interpolates the poses and embeds the artwork so preview and export work offline. Selecting this option makes additional image-generation requests when you generate the draft.

On a saved painted draft, open a shot’s editor to hold the opening pose, place falling sand on the preview, and choose the spoken word that starts the light change. Compare the candidate with the approved shot on the saved narration, then accept or discard it. You can restore pose animation in the same editor. These edits reuse the existing artwork. Exporting a revised painted draft reuses completed cuts when their artwork, timing, captions, and rendering settings still match.


## Background jobs

Generate and Render open a dedicated video page at `/videos/<id>`. It shows the current stage, queue position, progress, review and validation reports, draft editor, and finished MP4 as they become available. Refresh or reopen it from Library while the SQLite worker continues in the background. A generated video's page follows its latest linked render. Failed and cancelled jobs can be retried there.

- **Order:** jobs run one at a time in the order they were submitted. Set `WORKER_CONCURRENCY=2` to run two at once if the machine has the memory for two Chromium renders.
- **Cancelling:** a queued job is cancelled immediately. A running job stops at its next checkpoint: between generation steps, or between rendered frames.
- **Restarts:** if the app or container restarts mid-job, the job is requeued automatically and runs again once. If it's interrupted a second time, it's marked failed.
- **Auto-render:** tick "Render automatically when the draft is ready" to queue the render as soon as the draft passes validation, skipping the review step.
- **API keys:** a Gemini key typed into a request is kept in memory only and never written to the job database.
- **Endpoints:** `POST /api/jobs/generate`, `POST /api/jobs/render`, `GET /api/jobs`, `GET /api/jobs/<id>`, `POST /api/jobs/<id>/cancel`, and `POST /api/jobs/<id>/retry`. The older `/pipeline/generate` and `/pipeline/render` routes queue jobs the same way.

## Animation runtime

Animations are built on a bundled runtime in `pipeline/runtime/` (anime.js v4, MIT, plus Inter, Space Grotesk, and Fraunces under the SIL OFL). The pipeline copies it into each job folder as `runtime/`, so rendering stays offline. The browser preview gets the same files from `/runtime/bundle.json`.

- **One continuous world.** Each section is a scene board placed in a shared world. A camera glides, zooms, or dives between scenes, and can dive into a detail nested inside its parent. Transitions overlap the narration instead of cutting.
- **Depth for free.** Parallax background layers, film grain, vignette, motion blur during camera moves, and depth-of-field on scenes that are out of focus.
- **Word-synced beats.** Gemini narration keeps per-word timestamps in the timeline (`words` on bottom cues). Scenes can trigger animations on a spoken word (`s.reveal(el, 'oxygen')`), and captions highlight each word as it is spoken.
- **Deterministic.** anime.js timelines are seeked, never played, so every frame depends only on its time.

### Scene plans and templates

By default (`GENERATION_MODE=plan`), Gemini doesn't write animation code. It writes a short **scene plan**: for each section it picks a template, fills in its data (labels, icons, numbers, and the spoken words that trigger each beat), and says where the scene sits relative to the previous one (`right`, `below`, `left`, `above`, or `inside` for a close-up). `pipeline/plan.py` validates the plan; problems are fed back to Gemini, which gets up to three attempts in total. The plan is then embedded in a short HTML page that calls `FR.fromPlan()`. To change a generated video, edit the plan JSON in the review step.

Templates (`pipeline/runtime/templates.js`): `hero`, `process`, `compare`, `stat`, `bars`, `timeline`, `cycle`, `hub`, `list`, `chain`, `quote`, `sizes`, and `custom` (bespoke code using the scene API, for sections no template fits). Icons are a curated set of 229 [Lucide](https://lucide.dev) icons (ISC); regenerate them with `tools/build_icons.py`. Set `GENERATION_MODE=freeform` to have Gemini write the whole animation as code instead.

`pipeline/runtime/API.md` is the authoring reference; the HTML generation prompt includes it verbatim. `examples/ship.html` is a complete example. Animations that don't use the runtime still work, as long as they define `window.animation`.

### Story mode

Explainer templates suit videos that present information one idea at a time. Stories (koans, parables, myths, fables, folk tales) are acted out by characters instead. Use **Abstract animation** for this story renderer and **Informative** for explainer templates.

In story mode, Gemini writes a **shot list** instead of a template plan:

- **Cast:** each character's build (adult, child, elder, tall, strong), skin tone, outfit colour, garment (robe, tunic, dress, armor), hair or headwear (bald, long, bun, hood, straw hat, crown, helmet, veil…), beard, and prop (staff, sword, lantern, bowl…).
- **Locations:** weeds, field, forest, village, temple, mountain, river, sea, desert, cave, palace, road, or garden, each with a time of day (dawn, day, dusk, night) and weather (clear, rain, snow, fog, wind). Locations sit side by side in one continuous landscape with layered depth, so the camera travels between them.
- **Shots:** one per section, with framing (wide, medium, close), who is on screen and where, their pose, facing, and expression, and beats that walk, run, change pose, turn, or change expression on a spoken word. A `fade` transition marks a time skip.

`pipeline/runtime/story.js` acts the plan out:

- **Movement:** characters walk and run with a real gait cycle and blend smoothly between 21 poses (meditate, bow, kneel, point, pray, think, arms raised, lie down…). Sit, reach, and push beats anticipate a spoken word and make contact on it. Reach targets a ground object. Push follows an attached object across the terrain. Characters breathe and blink, and the camera follows a walking character.
- **Looks:** **storybook** (warm colour), **ink** (sumi-e brush on paper, for koans), or **silhouette** (dark figures against glowing skies, for myths).
- **Captions:** story videos switch captions to the Fraunces serif.

`pipeline/story_plan.py` validates the shot list, and the vision review checks the keyframes for missing or hidden characters, poses that don't match the narration, and wrong framing. The generated HTML holds the plan as editable JSON (`FR.story(PLAN, durationMs)`).

### Sound design

Rendered videos get a full soundtrack:

- **Music:** generated from scratch with FFmpeg, so there are no audio files to license. The plan picks a mood (`calm`, `curious`, `uplifting`, or `tense`), and the chords change at every scene, so the music moves with the camera. The music ducks under the narration automatically.
- **Sound effects:** whooshes play on camera moves and soft pops on icon reveals, timed from the animation's own sound events (`window.animation.soundEvents()`).
- **Loudness:** the final mix is normalized to −16 LUFS with a −1.5 dBTP true-peak limit.

You can choose **Background music** (auto, a fixed mood, or off) and turn **sound effects** on or off in the creation form. Animations that don't use the runtime still get music, with a chord change every 8 seconds, but no effects.

### Vision review

In story mode the script identifies essential object IDs per section. The shot planner must draw them and can attach their silhouettes to a hand, push them along the ground, or move them independently on a spoken cue. Locations can slope in either direction. A failed coverage check triggers a staging repair using the same narration. Story review samples three frames around an action per shot and checks flagged shots again after repairs. Outstanding visual issues leave an editable draft for review, including when automatic rendering was selected.

In explainer plan mode, Frame Studio renders one keyframe per scene and sends a contact sheet to Gemini, which checks for empty or cluttered frames, clipped or colliding text, and visuals that don't match the narration. It returns fixes for up to four scenes. A fix is applied only if it passes plan validation; otherwise the original scene is kept. The results are stored as `vision_review` in the generation metadata. Set `VISION_REVIEW=0` to skip this step.

A Paper Cut video is code rather than a plan, so its review happens after the draft passes validation. Gemini sees two frames per spoken line and returns small code edits. The repaired version must render and pass validation, then Gemini compares it with the original. If the repair fails or looks worse, the original is kept. This adds one paid call, or two when a repair is made. Remaining issues leave the draft open for visual review instead of rendering automatically.

### Render quality

Set `MOTION_BLUR_SAMPLES` to 2–4 to blend that many sub-frames into each output frame, which gives a 180° shutter and true motion blur on everything that moves. Render time grows proportionally: 2 samples takes about 2× as long.

## Manual creation

Upload or paste an HTML animation that defines `window.animation.durationMs` and deterministic `renderAt(timeMs, timeline)` (either by hand or with the runtime above), along with a JSON or Inline tagged cue script. Top cues are silent titles; bottom cues are spoken verbatim using the selected offline Docker voice. Validation checks the animation contract, text safe areas, timeline, and actual speech duration. If a cue does not fit, export is blocked with a cue-specific message; the pipeline never cuts speech, overlaps cues, or speeds up a voice.

The finished video targets 1080 × 1920, 30 fps, H.264 video, and AAC audio. Each job keeps its source inputs, canonical timeline, generation metadata when applicable, and validation report alongside the MP4 in the Docker volume. Completed jobs are added to the library.

## Create a video with Claude

In Claude Code, run `/create-video <topic>` to have Claude write the script and scenes in place of Gemini. It uses the same generate and render jobs, runs on your machine without Docker, and needs FFmpeg plus a `.venv` with `requirements.txt` and Playwright Chromium installed. You can also run the steps yourself on a folder like `examples/noise-cancelling/`:

```sh
.venv/bin/python tools/claude_video.py preview examples/noise-cancelling  # free keyframe sheets
.venv/bin/python tools/claude_video.py draft examples/noise-cancelling    # prints a draft ID
.venv/bin/python tools/claude_video.py render <draft-id>                  # exports the MP4
```

Narration uses Gemini by default, which may incur charges; repeat drafts with the same script and voice reuse the recording. Add `--engine say` to `draft` for the free macOS voice. Videos are saved in `outputs/` and appear in the Library when you run `.venv/bin/python app.py`. Docker keeps its own separate library.

For a wide (1920x1080) stick figure video with the free macOS voice and no AI calls, use `tools/stick_video.py`. It checks that no view holds still too long, writes keyframe sheets, and exports the MP4 to `outputs/`:

```sh
.venv/bin/python tools/stick_video.py preview examples/ai-guard
.venv/bin/python tools/stick_video.py render examples/ai-guard
```

Add `--engine gemini` to either command for the natural Gemini voice (`--voice Kore`, `Puck`, `Aoede`, `Charon` or `Zephyr`). This is paid: one reading and one word-timing request for each new script or voice. Unchanged scripts reuse the recording, and the video is saved as `outputs/ai-guard-gemini.mp4`.

Add `--vertical` to either command for a 1080x1920 version for Shorts and Reels. It reuses the same recording, splits the captions into shorter ones, and adds `-vertical` to the file name. The folder also needs a `views-tall.js` that reframes each view; `examples/ai-guard/views-tall.js` is the model.

The same tool makes cartoons. A folder with `places` in `script.json` and a picture for each in `places/<id>.jpg` is drawn with the cartoon kit, always at 1080x1920:

```sh
.venv/bin/python tools/stick_video.py preview examples/icarus-cartoon
.venv/bin/python tools/stick_video.py render examples/icarus-cartoon
```

`paint <folder>` paints any missing places with your Gemini key. It is paid: one image request for each.

## Example files

- `examples/noise-cancelling/` — script, scene plan, and custom scene code for `tools/claude_video.py`.
- `examples/ai-guard/` — script, wide views and vertical reframing for `tools/stick_video.py`. The app also shows them to Gemini as the example for Stick Figure.
- `examples/icarus-cartoon/` — script, painted places and views for a cartoon. The app shows its script and views to Gemini as the example for Cartoon, and uses one painting as the style reference.
- `examples/ship.html` — runtime-based animation (camera journey, dive, word-synced beats).
- `examples/ship-script.json` — JSON cue script.
- `examples/ship-script.txt` — equivalent Inline cue script.

The existing `sample.mp4` is a separate portrait video used by the legacy converter; it is not an HTML animation input.
