import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, json
sys.path.insert(0, f"{MFROOT}/scripts")
import numpy as np
from scipy import ndimage
from compare import load, render
from PIL import Image, ImageDraw, ImageFont
E = f"{MFROOT}"; F = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 18)
def fitb(im, w, h): k = min(w / im.width, h / im.height); return im.resize((int(im.width * k), int(im.height * k)), Image.LANCZOS)
def sbs(s, a=("v6", f"{E}/v6/results/{{s}}__V6"), b=("v8", f"{E}/v8/results/{{s}}__V8"), out=None):
    A, Ac, _, _ = load(a[1].format(s=s) + "/model.json"); B, Bc, _, _ = load(b[1].format(s=s) + "/model.json")
    As, Bs = ndimage.binary_fill_holes(A), ndimage.binary_fill_holes(B)
    diff = np.zeros(B.shape + (3,), np.uint8); diff[...] = 200; add = Bs & ~As; rem = As & ~Bs; diff[add] = (40, 180, 70); diff[rem] = (220, 50, 50)
    D = As | Bs
    panels = [(f"{a[0]} front-right", render(A, Ac, s=9)), (f"{b[0]} front-right", render(B, Bc, s=9)),
              (f"{a[0]} back-left", render(A, Ac, s=9, back=True)), (f"{b[0]} back-left", render(B, Bc, s=9, back=True)),
              (f"solid diff (green +{int(add.sum())} / red -{int(rem.sum())})", render(D, diff, s=9))]
    W, H = 420, 420; img = Image.new("RGB", (W * 5 + 60, H + 50), "white"); d = ImageDraw.Draw(img)
    for i, (t, im) in enumerate(panels):
        f = fitb(im, W - 10, H - 10); img.paste(f, (10 + i * (W + 10), 40)); d.text((10 + i * (W + 10), 10), t, fill=(20, 20, 90), font=F)
    p = out or f"{E}/v8/compare/{s}_v6_vs_v8.png"; img.save(p); return p
if __name__ == "__main__":
    for s in sys.argv[1:]: print(sbs(s))
