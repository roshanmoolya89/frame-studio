# Frame Studio

Frame Studio creates portrait videos from deterministic HTML animations and timed cue scripts. It can also ask Google Gemini to draft both inputs, then runs the same local validation, offline narration, rendering, and export pipeline. The existing aspect-ratio converter remains available from the creation page.

## Run with Docker

Docker is the recommended setup; no Python, FFmpeg, browser, or speech packages need to be installed on macOS.

```sh
cp -n .env.example .env
# Add your Gemini API key to GEMINI_API_KEY in .env, if you want LLM authoring.
docker compose up --build
```

Open **http://127.0.0.1:8765**. The **Create video** page opens with Gemini enabled: enter a topic, review the generated animation and cue script, then render the MP4. Turn Gemini off in the same form to provide HTML and cues yourself. Both paths use the same review, validation, and render steps. **Library** lists completed animation renders and converted videos saved in the Docker volume; use **Delete** on a video card to remove that MP4 after confirming. Pipeline videos also offer HTML animation and cue timeline download/copy controls.

The container includes FFmpeg, Chromium, and offline eSpeak NG. Manual creation works without a Gemini key. The Compose service loads `GEMINI_MODEL`, `GEMINI_HTML_MODEL`, `GEMINI_TTS_MODEL`, and `GEMINI_API_KEY` from `.env`; `.env` is ignored by Git and excluded from the Docker build context. AI authoring uses the server-side key only; the browser form asks for a topic and chooses an initial 60–105 second planning window based on its length. With a Gemini key, AI drafts use one continuous Gemini TTS narration and transcribe its word times to align captions and animation. The final duration follows the recording, with a 45-second minimum and two-minute cap. Without a key, manual videos use an available local speech engine. Set `TTS_ENGINE=espeak-ng` to force offline narration.

Gemini creates the cue timeline first and the HTML against that exact timeline. Generated inputs are drafts: review the wording and visual output before rendering. Generation may incur Google API charges. Each draft session is limited to three generation attempts.

Rendered and converted videos persist in the Docker-managed `outputs` volume after `docker compose down`. To copy its contents into this folder:

```sh
docker compose cp frame-studio:/app/outputs ./outputs
```

Use `docker compose down -v` only if you also want to delete saved videos and speech caches.

## Background jobs

Generation and rendering run as **jobs** in a persistent queue: a SQLite database in the outputs volume (`outputs/jobs.db`) and a background worker inside the app. When you click Generate or Render, the job is queued and the page follows its progress. Refreshing or closing the page doesn't stop the job; when you come back, the page picks up the job you were following. A **Jobs** panel lists recent jobs with their stage, progress, and queue position, and lets you follow, cancel, retry, open finished drafts, or watch finished videos.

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

Explainer templates suit videos that present information one idea at a time. Stories (koans, parables, myths, fables, folk tales) are acted out by characters instead. Choose **Visual style** in the creation form: **Auto** lets Gemini decide from the topic, or force **Explainer** or **Story**.

In story mode, Gemini writes a **shot list** instead of a template plan:

- **Cast:** each character's build (adult, child, elder, tall, strong), skin tone, outfit colour, garment (robe, tunic, dress, armor), hair or headwear (bald, long, bun, hood, straw hat, crown, helmet, veil…), beard, and prop (staff, sword, lantern, bowl…).
- **Locations:** weeds, field, forest, village, temple, mountain, river, sea, desert, cave, palace, road, or garden, each with a time of day (dawn, day, dusk, night) and weather (clear, rain, snow, fog, wind). Locations sit side by side in one continuous landscape with layered depth, so the camera travels between them.
- **Shots:** one per section, with framing (wide, medium, close), who is on screen and where, their pose, facing, and expression, and beats that walk, run, change pose, turn, or change expression on a spoken word. A `fade` transition marks a time skip.

`pipeline/runtime/story.js` acts the plan out:

- **Movement:** characters walk and run with a real gait cycle and blend smoothly between 21 poses (meditate, bow, kneel, point, pray, think, arms raised, lie down…). They breathe and blink, and the camera follows a walking character.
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

In plan mode, Frame Studio renders one keyframe per scene and sends a contact sheet to Gemini, which checks for empty or cluttered frames, clipped or colliding text, and visuals that don't match the narration. It returns fixes for up to four scenes. A fix is applied only if it passes plan validation; otherwise the original scene is kept. The results are stored as `vision_review` in the generation metadata. Set `VISION_REVIEW=0` to skip this step.

### Render quality

Set `MOTION_BLUR_SAMPLES` to 2–4 to blend that many sub-frames into each output frame, which gives a 180° shutter and true motion blur on everything that moves. Render time grows proportionally: 2 samples takes about 2× as long.

## Manual creation

Upload or paste an HTML animation that defines `window.animation.durationMs` and deterministic `renderAt(timeMs, timeline)` (either by hand or with the runtime above), along with a JSON or Inline tagged cue script. Top cues are silent titles; bottom cues are spoken verbatim using the selected offline Docker voice. Validation checks the animation contract, text safe areas, timeline, and actual speech duration. If a cue does not fit, export is blocked with a cue-specific message; the pipeline never cuts speech, overlaps cues, or speeds up a voice.

The finished video targets 1080 × 1920, 30 fps, H.264 video, and AAC audio. Each job keeps its source inputs, canonical timeline, generation metadata when applicable, and validation report alongside the MP4 in the Docker volume. Completed jobs are added to the library.

## Example files

- `examples/ship.html` — runtime-based animation (camera journey, dive, word-synced beats).
- `examples/ship-script.json` — JSON cue script.
- `examples/ship-script.txt` — equivalent Inline cue script.

The existing `sample.mp4` is a separate portrait video used by the legacy converter; it is not an HTML animation input.
