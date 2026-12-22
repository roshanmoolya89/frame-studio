"""Generate registered painted keyframes and bake a compact, seekable pose sheet."""
import base64
import json
import os
import subprocess
import tempfile
from pathlib import Path

from google import genai

from .framing import ACTION_RULE, CHARACTER_RULE, CONTACT_RULE, FRAMING_RULES
from .generation_metrics import count_request
from .timeline import Timeline

ROOT = Path(__file__).resolve().parent
STYLE_REFERENCE = ROOT.parent / "examples" / "styles" / "painting.jpg"


def painting_html(plan):
    runtime = ROOT / "runtime"
    template = (runtime / "painting.html").read_text()
    template = template.replace("/* PAINT_FRAME */", (runtime / "paint-frame.js").read_text())
    return template.replace("/* PAINTED_STORY */", json.dumps(plan).replace("</", "<\\/"))


def image_part(data, mime):
    return {"type": "image", "mime_type": mime, "data": base64.b64encode(data).decode("ascii")}


def pose_sheet(image, byte_budget):
    # Repeat each end pose to give the motion estimator a neighbour on both sides.
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "poses"
        source.write_bytes(image)
        for width, quality in ((504, 4), (396, 7), (288, 12)):
            height = width * 16 // 9
            filters = (f"crop=iw/2:ih/2:x='mod(clip(t-1,0,3),2)*iw/2':"
                       f"y='floor(clip(t-1,0,3)/2)*ih/2',scale={width}:{height},setsar=1,"
                       "minterpolate=fps=4:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:scd=none,"
                       "trim=start_frame=4:end_frame=17,tile=4x4")
            result = subprocess.run(["ffmpeg", "-v", "error", "-f", "image2", "-loop", "1", "-framerate", "1",
                                     "-i", str(source), "-vf", filters, "-frames:v", "1",
                                     "-c:v", "mjpeg", "-q:v", str(quality), "-f", "image2pipe", "-"],
                                    check=True, capture_output=True, timeout=90)
            if 0 < len(result.stdout) <= byte_budget:
                return result.stdout
    raise ValueError("Painted frames exceed the editor's artwork budget.")


def request_painting(client, model, reference, previous, topic, direction, heading, spoken, objects, staging):
    prompt = f"""Create one portrait page containing a precisely aligned 2-by-2 grid of four equal portrait paintings.
Divide at 50% in both directions, no gutters, borders, lettering or captions.
All FOUR panels show successive moments in the SAME shot: identical camera, scenery, lighting, props, faces and clothing.
Read across then down. Top left starts a gesture; top right and bottom left are two distinct intermediate poses;
bottom right completes the gesture. Move only the subject of the action and retain identical scenery across the four frames. Keep feet grounded and props in physical contact.
Choose one hand for each held prop and use that same hand in every panel. Start close to the final pose.
Animate one small part of the action, such as a slight lift, nod, or weight shift. Keep silhouette changes between adjacent panels small. Keep faces and story action in the middle 55% vertically.
Detailed hand-painted gouache, visible dry brush, expressive silhouettes, warm light and cool shadows.
The first reference supplies the painting technique. Use a setting and cast specific to THIS story.
A second reference, when supplied, shows the previous shot for character continuity.
Match its characters' faces, clothing and colors, and compose this shot as a new view with its own framing.
{FRAMING_RULES}
{ACTION_RULE}
{CONTACT_RULE}
{CHARACTER_RULE}
Story brief: {topic}
Additional visual direction: {direction}
Current shot: {heading}
Narration: {spoken}
Essential visible objects: {json.dumps(objects)}
Required physical staging: {json.dumps(staging)}"""
    parts = [reference]
    if previous:
        parts.append(previous)
    count_request("image_calls")
    response = client.interactions.create(model=model, input=[*parts, {"type":"text","text":prompt}],
        response_format={"type":"image","mime_type":"image/jpeg","aspect_ratio":"9:16","image_size":"1K"})
    picture = response.output_image
    if not picture or not picture.data:
        raise ValueError("Gemini returned no painting for this shot.")
    raw = base64.b64decode(picture.data, validate=True)

    return raw, picture.mime_type or "image/jpeg"


def paint_story(timeline: Timeline, topic, direction, requirements, staging, api_key, stage):
    model = os.environ.get("GEMINI_IMAGE_MODEL") or "gemini-3.1-flash-image"
    headings = [cue for cue in timeline.cues if cue.track == "top"]
    if not headings:
        raise ValueError("A painted story needs a section heading.")
    shots, artwork = [], []
    reference = image_part(STYLE_REFERENCE.read_bytes(), "image/jpeg")
    previous = None
    with genai.Client(api_key=api_key, http_options={"timeout": 240_000}) as client:
        for i, cue in enumerate(headings):
            stage(f"Painting scene {i+1} of {len(headings)}", 45 + 40*i/len(headings))
            end = headings[i+1].start_ms if i+1 < len(headings) else timeline.duration_ms
            spoken = " ".join(c.text for c in timeline.cues if c.track == "bottom" and cue.start_ms <= c.start_ms < end)
            raw, mime = request_painting(client, model, reference, previous, topic, direction,
                                         cue.text, spoken, requirements.get(cue.id, []), staging.get(cue.id, {}))
            sheet = pose_sheet(raw, 6_000_000 // len(headings))
            previous = image_part(raw, mime)
            shots.append({"cue": cue.id, "start": cue.start_ms, "end": end})
            artwork.append("data:image/jpeg;base64,"+base64.b64encode(sheet).decode("ascii"))
    html = painting_html({"shots": shots, "artwork": artwork, "duration": timeline.duration_ms})
    return {"style":"painting","image_model":model,"shots":shots,"staging":staging}, html
