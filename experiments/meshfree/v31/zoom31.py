"""round 31: high-angle and close-up views of one build in two runs (A row, B row).
usage: python zoom31.py <A> <B> <model dir name> <out.png> [elev=60] [crop=x0,y0,x1,y1 as fractions of the full view]"""
import os, sys
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__)); MF = os.path.dirname(HERE); sys.path.insert(0, f"{MF}/v24")
import view24
a, b, n, out = sys.argv[1:5]; elev = float(sys.argv[5]) if len(sys.argv) > 5 else 60
crop = [float(v) for v in sys.argv[6].split(",")] if len(sys.argv) > 6 else None
S = 640; rows = []
for tag in (a, b):
    mp = f"{MF}/v29/runs/{tag}/models/{n}/model.json"; ims = []
    for az, el in ((35, elev), (-145, elev), (35, 89)):
        im = view24.render(mp, az, el, S if not crop else 1400).convert("RGB")
        if crop: w, h = im.size; im = im.crop((int(crop[0] * w), int(crop[1] * h), int(crop[2] * w), int(crop[3] * h))).resize((S, S))
        ims.append(im)
    rows.append((tag, ims))
W = 3 * S; img = Image.new("RGB", (W, 2 * (S + 30)), "white"); dr = ImageDraw.Draw(img)
for r, (tag, ims) in enumerate(rows):
    dr.text((8, r * (S + 30) + 8), f"{n}  {tag}  (azim 35 / -145 at elev {elev:g}, top-down)", fill=(120, 0, 0))
    for i, im in enumerate(ims): img.paste(im, (i * S, r * (S + 30) + 30))
img.save(out); print(out)
