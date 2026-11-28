"""Create a portrait-first Ship of Theseus reel from the measured narration.

Requires Pillow and FFmpeg. Run from the folder containing timings.json and voice.wav,
or supply their directory as the first argument.
"""
import json
import math
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

SOURCE = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent
DEST = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else Path(__file__).resolve().parent / 'theseus_9x16.mp4'
data = json.loads((SOURCE / 'timings.json').read_text())
B, D, SEGMENTS = data['boundaries'], data['duration'], data['segments']
W, H, FPS = 1080, 1920, 30
P = ['#0b1726','#183650','#f3dec0','#e6ab63','#735b42','#332c29']
ORDER = [3,0,5,1,6,2,7,4]
def choose_font(names):
    for name in names:
        if Path(name).is_file():return name
    return names[-1]
FONT = choose_font(['/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
                    '/System/Library/Fonts/Supplemental/Arial.ttf',
                    'C:/Windows/Fonts/arial.ttf','DejaVuSans.ttf'])
BOLD = choose_font(['/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
                    '/System/Library/Fonts/Supplemental/Arial Bold.ttf',
                    'C:/Windows/Fonts/arialbd.ttf','DejaVuSans-Bold.ttf'])
fonts = {n: ImageFont.truetype(BOLD if n>=56 else FONT,n) for n in [22,32,34,38,44,48,54,56,62,68,72,76]}

def clamp(v): return max(0,min(1,v))
def ease(v):
    v=clamp(v)
    return 4*v*v*v if v<.5 else 1-(-2*v+2)**3/2
def lerp(a,b,t): return a+(b-a)*t
def seg(i,t): return clamp((t-B[i])/(B[i+1]-B[i]))
def rgba(hexcode,alpha=255): return (*bytes.fromhex(hexcode.lstrip('#')),int(clamp(alpha/255)*255))

# Fixed decoration: upper title area, moon, subtle stars, and a bottom subtitle card.
base=Image.new('RGB',(W,H))
draw=ImageDraw.Draw(base)
for y in range(H):
    k=y/H
    draw.line((0,y,W,y),fill=(round(8+10*k),round(18+30*k),round(32+42*k)))
stars=[(72,530,2),(174,670,2),(336,555,1),(470,700,2),(746,515,1),
       (943,740,2),(1000,495,1),(90,845,1),(886,877,1),(612,572,1)]
for x,y,r in stars: draw.ellipse((x-r,y-r,x+r,y+r),fill='#b7bec8')
for r,a in [(115,12),(98,18),(82,25)]:
    glow=Image.new('RGBA',(W,H));g=ImageDraw.Draw(glow)
    g.ellipse((860-r,650-r,860+r,650+r),fill=(238,209,151,a))
    base=Image.alpha_composite(base.convert('RGBA'),glow).convert('RGB')
draw=ImageDraw.Draw(base)
draw.ellipse((815,605,905,695),fill='#f0dfb6')
draw.ellipse((828,615,843,630),fill='#e9d4a6')
draw.ellipse((868,658,881,671),fill='#e9d4a6')

def text_lines(draw,text,font,maxwidth):
    out=[];line=''
    for word in text.split():
        test=(line+' '+word).strip()
        if line and draw.textlength(test,font=font)>maxwidth:
            out.append(line);line=word
        else:line=test
    if line:out.append(line)
    return out

def label(image,text,y,size,color='#f3dec0',alpha=255,maxwidth=940,spacing=1.24):
    if not text or alpha<=0:return
    layer=Image.new('RGBA',(W,H));d=ImageDraw.Draw(layer)
    f=fonts[size];lines=text_lines(d,text,f,maxwidth)
    for i,line in enumerate(lines):
        width=d.textlength(line,font=f)
        x=(W-width)/2; yy=y+i*size*spacing
        d.text((x+2,yy+3),line,font=f,fill=(0,0,0,int(alpha*.55)))
        d.text((x,yy),line,font=f,fill=rgba(color,alpha))
    image.paste(layer,(0,0),layer)

def hull_plank(d,x,y,i,scale,color,edge,offset=0,tilt=0):
    pts=[(50*i,0),(50*(i+1),0),(60+35*(i+1),90),(60+35*i,90)]
    center=(50*i+25,45)
    ca,sa=math.cos(math.radians(tilt)),math.sin(math.radians(tilt))
    poly=[(x+(center[0]+(px-center[0])*ca-(py-center[1])*sa)*scale,
           y+offset+(center[1]+(px-center[0])*sa+(py-center[1])*ca)*scale) for px,py in pts]
    d.polygon(poly,fill=color)
    d.line(poly+[poly[0]],fill=edge,width=max(2,round(2*scale)),joint='curve')
    # A small brass peg makes the changing hull easier to read on a phone.
    if abs(tilt)<5 and abs(offset)<20:
        cx=x+(i*43+70)*scale;cy=y+32*scale
        d.ellipse((cx-2,cy-2,cx+2,cy+2),fill='#f3c47c')

def rig(d,x,y,scale,old=False,opacity=1):
    if opacity<.03:return
    mast=x+200*scale
    d.line((mast,y-260*scale,mast,y),fill='#291f1b',width=max(5,round(8*scale)))
    d.polygon([(mast,y-244*scale),(x+320*scale,y-70*scale),
               (x+297*scale,y-40*scale),(mast,y-40*scale)],
              fill='#d2c0a4' if old else '#f3e3c6')
    d.line((mast-12*scale,y-254*scale,mast+32*scale,y-255*scale),fill='#e6ab63',width=3)

def boat(d,x,y,scale,t,progress,rebuilt=False):
    y+=math.sin(t*1.9+(1 if rebuilt else 0))*6
    rig(d,x,y,scale,old=rebuilt)
    for i in range(8):
        k=ORDER.index(i)
        u=clamp(progress*8-k)
        if rebuilt:
            f=ease(u)
            if f>.01:
                hull_plank(d,x,y,i,scale,'#80664c','#44372d',offset=(1-f)*(200+(i%3)*18),tilt=(1-f)*(15 if i%2 else -18))
        else:
            if u<.5:
                hull_plank(d,x,y,i,scale,'#80664c','#44372d',offset=u*2*80,tilt=u*2*20*(1 if i%2 else -1))
            else:
                f=ease((u-.5)*2)
                hull_plank(d,x,y,i,scale,'#e6ab63','#9b6433',offset=(1-f)*-32)

def wave(d,y,t,amplitude,fill,phase):
    points=[(0,H),(0,y)]
    points += [(xx,y+math.sin(xx/95+phase+t*1.5)*amplitude) for xx in range(0,W+20,20)]
    points.append((W,H))
    d.polygon(points,fill=fill)

HEADINGS=[
    'THE SHIP OF THESEUS','ONE PLANK AT A TIME','NOT ONE ORIGINAL PIECE',
    'IS IT THE SAME SHIP?','TWO SHIPS. WHICH IS REAL?','ARE YOU STILL YOU?'
]
KICKERS=['A QUESTION OF IDENTITY','ANCIENT ATHENS','YEARS PASS','THE QUESTION',
         'A PLOT TWIST','BACK TO YOU']

def caption_chunks(sentence):
    words=sentence.split();chunks=[];i=0
    while i<len(words):
        n=7 if len(words)>18 else 6
        j=min(i+n,len(words))
        if len(words)-j<3 and len(words)-j>0:j=len(words)
        chunks.append(' '.join(words[i:j]));i=j
    return chunks
CHUNKS=[caption_chunks(s) for s in SEGMENTS]

def render(t):
    scene=min(5,next((i-1 for i in range(1,len(B)) if t<B[i]),5))
    u=seg(scene,t)
    im=base.copy();d=ImageDraw.Draw(im)
    # The title and captions occupy fixed portrait-safe bands.
    label(im,KICKERS[scene],126,32,'#e6ab63',maxwidth=930)
    heading=HEADINGS[scene]
    size=62 if len(heading)>21 else 72
    label(im,heading,214,size,maxwidth=940)
    d=ImageDraw.Draw(im)
    for j in range(6):
        d.rounded_rectangle((376+j*57,475,411+j*57,480),radius=3,
                            fill='#e6ab63' if j==scene else '#456078')

    wave(d,1125,t,11,'#193d56',0)
    # Scene 0 sails in. Four planks change in scene 1; four more in scene 2.
    repaired=0 if scene==0 else (seg(1,t)*.5 if scene==1 else .5+seg(2,t)*.5 if scene==2 else 1)
    if scene<4:
        x=lerp(-570,240,ease(u*.9+.1)) if scene==0 else 240
        boat(d,x,1000,1.5,t,repaired)
        if scene in (1,2):
            # Warm glints follow the plank replacement from left to right.
            glint=(seg(scene,t)*4)%1
            k=min(7,4*(scene-1)+int(seg(scene,t)*4))
            px=x+(50*ORDER[k]+58)*1.5
            py=1000+44*1.5
            r=12*(1-glint)+3
            d.line((px-r,py,px+r,py),fill='#f6cb78',width=3)
            d.line((px,py-r,px,py+r),fill='#f6cb78',width=3)
    else:
        # The rebuilt ship grows plank by plank alongside its repaired twin.
        boat(d,52,1000,1.08,t,1)
        boat(d,592,1000,1.08,t,ease(seg(4,t)),rebuilt=True)
        # Labels are placed over the appropriate hull in the lower visual band.
        d=ImageDraw.Draw(im)
        d.text((130,1290),'REPAIRED',font=fonts[32],fill='#e6ab63')
        d.text((677,1290),'REBUILT',font=fonts[32],fill='#e6ab63')

    d=ImageDraw.Draw(im)
    wave(d,1135,t,15,'#12334a',1.9)
    # Subtle sea foam makes movement visible even while the voice pauses.
    for x in range(50,1100,170):
        yy=1130+math.sin(x/95+1.9+t*1.5)*15
        d.arc((x,yy-5,x+72,yy+5),0,180,fill='#45677a',width=2)

    # Subtitle card stays below the visual action and above platform UI controls.
    d.rounded_rectangle((55,1450,1025,1738),radius=28,fill='#0a1829',outline='#2c495e',width=2)
    d.rounded_rectangle((86,1490,94,1698),radius=4,fill='#e6ab63')
    chunks=CHUNKS[scene]
    word_counts=[len(c.split()) for c in chunks]
    spoken=sum(word_counts)
    position=max(0,min(spoken-1,u*spoken))
    threshold=0;idx=0
    for j,n in enumerate(word_counts):
        threshold+=n
        if position<threshold:idx=j;break
    subtitle=chunks[idx]
    f=fonts[48]
    lines=text_lines(d,subtitle,f,840)
    y=1540 if len(lines)==1 else 1515 if len(lines)==2 else 1495
    label(im,subtitle,y,48,'#f7f1e8',maxwidth=840,spacing=1.42)
    d=ImageDraw.Draw(im)
    d.rounded_rectangle((90,1780,990,1786),radius=3,fill='#375066')
    d.rounded_rectangle((90,1780,90+900*clamp(t/D),1786),radius=3,fill='#e6ab63')
    return im

command=['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pixel_format','rgb24',
         '-video_size',f'{W}x{H}','-framerate',str(FPS),'-i','pipe:0',
         '-i',str(SOURCE/'voice.wav'),'-c:v','libx264','-preset','veryfast',
         '-crf','20','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k',
         '-shortest','-movflags','+faststart',str(DEST)]
process=subprocess.Popen(command,stdin=subprocess.PIPE)
try:
    for i in range(math.ceil(D*FPS)):
        process.stdin.write(render(i/FPS).tobytes())
        if i%150==0:print(f'Portrait frame {i}/{math.ceil(D*FPS)}',flush=True)
finally:process.stdin.close()
if process.wait():raise RuntimeError('FFmpeg failed to encode portrait video')
print(f'Saved {DEST}')
