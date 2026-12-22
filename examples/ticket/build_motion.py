"""Bake pose transitions from the painted figures. Requires Pillow, NumPy and opencv-python-headless."""
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
# Corresponding landmarks in half-size artwork coordinates, from head to toes.
LANDMARKS = {
    "wait": [(60,5),(82,25),(61,37),(42,46),(33,77),(48,102),(54,99),(54,102),
             (23,109),(64,111),(12,177),(85,178),(36,201),(77,201),
             (35,222),(85,218),(54,233),(117,230)],
    "catch": [(126,9),(146,36),(119,38),(101,39),(106,87),(115,141),(117,162),(77,79),
              (26,59),(81,75),(11,119),(92,126),(48,143),(91,143),
              (47,161),(99,160),(69,173),(123,171)],
    "offer": [(28,6),(55,24),(40,39),(44,55),(75,76),(119,69),(135,68),(43,98),
              (22,104),(63,105),(13,181),(76,181),(35,200),(47,200),
              (34,221),(42,223),(56,234),(57,234)],
    "reach": [(107,7),(92,35),(107,49),(99,55),(65,87),(30,79),(9,74),(130,118),
                      (87,113),(130,119),(78,146),(130,146),(97,188),(121,188),
                      (102,239),(121,241),(79,250),(94,257)],
    "inspect": [(47,9),(32,39),(52,48),(66,60),(53,88),(26,79),(10,74),(20,75),
                (36,110),(76,111),(31,143),(74,141),(39,186),(63,185),
                (40,242),(66,242),(19,251),(44,257)]
}
# Conductor landmarks above use the painted center of mass. His drawings have
# different left margins because the first one includes the outstretched hand.
# Isolate the reaching limb, especially where the lowered fingertips meet a boot.
ARMS = {
    "catch": [(99,39),(116,40),(121,58),(125,119),(128,157),(118,165),
              (111,157),(102,126),(97,102),(92,65)],
    "offer": [(36,49),(48,51),(68,64),(139,54),(141,74),(104,81),
              (69,84),(43,76),(32,65)],
    "wait": [(35,52),(47,54),(54,70),(47,80),(61,98),(50,112),
             (34,105),(22,86),(24,66)],
    "reach": [(94,51),(105,58),(94,82),(69,94),(3,85),(0,62),
              (31,65),(67,72)],
    "inspect": [(59,52),(72,55),(69,78),(52,96),(6,83),(0,61),
                (27,64),(48,70)]
}
FOOT = {"wait":(36,236),"catch":(50,174),"offer":(34,236),"reach":(109,258),"inspect":(49,257)}
W,H = 456,528
ORIGIN = np.array([216,520])
COUNT,COLUMNS = 17,5


def warp(img, src, dst):
    # Forward-map painted pixels so a boot beside a fingertip cannot get sampled
    # a second time in the space vacated by the rising arm.
    step = 4
    xs = np.arange(0,img.width+step,step)
    ys = np.arange(0,img.height+step,step)
    grid = np.stack(np.meshgrid(xs,ys),axis=-1)
    weights = 1 / (1 + np.sum((grid[:,:,None] - src)**2,axis=-1))**1.4
    weights /= weights.sum(axis=-1,keepdims=True)
    p, q = weights @ src, weights @ dst
    local = src-p[:,:,None]
    target = dst-q[:,:,None]
    denom = (weights*(local*local).sum(axis=-1)).sum(axis=-1)
    a = (weights*(local*target).sum(axis=-1)).sum(axis=-1)/denom
    b = (weights*(local[...,0]*target[...,1]-local[...,1]*target[...,0])).sum(axis=-1)/denom
    vx,vy = (grid-p).transpose(2,0,1)
    mapped = q + np.stack((a*vx-b*vy,b*vx+a*vy),axis=-1)
    rgba = np.asarray(img)
    sy,sx = np.nonzero(rgba[...,3])
    pixels = rgba[sy,sx]
    ix,iy = sx//step,sy//step
    fx,fy = (sx%step/step)[:,None],(sy%step/step)[:,None]
    xy = ((1-fy)*((1-fx)*mapped[iy,ix]+fx*mapped[iy,ix+1]) +
          fy*((1-fx)*mapped[iy+1,ix]+fx*mapped[iy+1,ix+1]))
    x,y = xy.T
    ix,iy = np.floor(x).astype(int),np.floor(y).astype(int)
    fx,fy = x-ix,y-iy
    buffers = np.zeros((5,H*W))
    for dx,dy,w in [(0,0,(1-fx)*(1-fy)),(1,0,fx*(1-fy)),(0,1,(1-fx)*fy),(1,1,fx*fy)]:
        index = np.clip(iy+dy,0,H-1)*W+np.clip(ix+dx,0,W-1)
        for channel in range(4):
            buffers[channel] += np.bincount(index,w*pixels[:,channel],minlength=H*W)
        buffers[4] += np.bincount(index,w,minlength=H*W)
    result = buffers[:4]/np.maximum(.4,buffers[4])
    return Image.frombytes("RGBa",(W,H),np.clip(result.T,0,255).astype("uint8").tobytes())


def align_paint(first, second, u):
    """Align fine outlines (hat brim, scarf and boots) after landmark movement."""
    if u == 0 or u == 1:
        return first if u == 0 else second
    pixels = [np.asarray(img) for img in (first,second)]
    gray = []
    for rgba in pixels:
        matte = rgba[:,:,:3] + (186 * (1-rgba[:,:,3:4]/255))
        gray.append(cv2.cvtColor(matte.astype("uint8"),cv2.COLOR_RGB2GRAY))
    flow = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    grid = np.dstack(np.meshgrid(np.arange(W),np.arange(H))).astype("float32")
    aligned = []
    for i,amount in enumerate((u,1-u)):
        offset = flow.calc(gray[i],gray[1-i],None)
        aligned.append(cv2.remap(pixels[i],(grid-amount*offset).astype("float32"),None,cv2.INTER_LINEAR))
    weight = u*u*(3-2*u)
    blend = cv2.addWeighted(aligned[0],1-weight,aligned[1],weight,0)
    image = Image.frombytes("RGBa",(W,H),blend.tobytes()).convert("RGBA")
    rgba = np.array(image)
    alpha = rgba[:,:,3]/255
    # Restore tiny enclosed gaps left by the forward projection inside cloth.
    holes = (alpha < .72).astype("uint8")
    count, labels, stats, _ = cv2.connectedComponentsWithStats(holes)
    interior = np.zeros_like(holes)
    for label in range(1,count):
        x,y,width,height,area = stats[label]
        if 0 < x and 0 < y and x+width < W and y+height < H and area < 1300:
            interior[labels == label] = 255
    rgba[:,:,:3] = cv2.inpaint(rgba[:,:,:3],interior,3,cv2.INPAINT_TELEA)
    alpha[interior > 0] = 1
    rgba[:,:,3] = np.rint(255*alpha**2*(3-2*alpha)).astype("uint8")
    return Image.fromarray(rgba).convert("RGBa")


def bake(name, first, last):
    layers = []
    for key in (first,last):
        img = Image.open(HERE/f"{key}.webp").convert("RGBA")
        mask = Image.new("L",img.size)
        ImageDraw.Draw(mask).polygon([(2*x,2*y) for x,y in ARMS[key]],fill=255)
        empty = Image.new("RGBA",img.size)
        body = Image.composite(empty,img,mask)
        # Repaint coat fabric beneath the moving sleeve to avoid exposing a hole.
        pts = np.array(LANDMARKS[key],dtype=np.int32)*2
        core = np.zeros((img.height,img.width),dtype="uint8")
        cv2.fillConvexPoly(core,cv2.convexHull(pts[[2,3,8,9,10,11]]),255)
        hole = core & np.asarray(mask) & np.asarray(img.getchannel("A"))
        cloth = cv2.inpaint(np.asarray(img)[:,:,:3],np.asarray(mask),4,cv2.INPAINT_TELEA)
        fabric = Image.fromarray(cloth).convert("RGBA")
        fabric.putalpha(Image.fromarray(hole))
        body.alpha_composite(fabric)
        arm = Image.composite(img,empty,mask)
        layers.append((body.convert("RGBa"),arm.convert("RGBa")))
    source = [np.array(LANDMARKS[key], dtype=float)*2 for key in (first,last)]
    stage = [pts - np.array(FOOT[key])*2 + ORIGIN for pts,key in zip(source,(first,last))]
    sheet = Image.new("RGBA",(W*COLUMNS,H*((COUNT+COLUMNS-1)//COLUMNS)))
    for k,u in enumerate(np.linspace(0,1,COUNT)):
        dest = stage[0]*(1-u) + stage[1]*u
        drawings = []
        for (body,arm),points in zip(layers,source):
            body_indices = [0,1,2,3,7,8,9,10,11,12,13,14,15,16,17]
            arm_indices = [3,4,5,6]
            trunk = warp(body,points[body_indices],dest[body_indices]).convert("RGBA")
            sleeve = warp(arm,points[arm_indices],dest[arm_indices]).convert("RGBA")
            trunk.alpha_composite(sleeve)
            drawings.append(trunk.convert("RGBa"))
        a,b = drawings
        frame = align_paint(a,b,u).convert("RGBA")
        sheet.paste(frame,(k%COLUMNS*W,k//COLUMNS*H))
    sheet.save(HERE/f"{name}.webp",quality=87,method=4)


if __name__ == "__main__":
    for args in [("bend","wait","catch"),("lift","catch","offer"),
                 ("check","reach","inspect"),("rest","offer","wait")]:
        bake(*args)
