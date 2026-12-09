"""flat face pictures:  python ortho17.py <subject> [variants...]  -> v17/renders/<subject>_faces.png
rows = variants, columns = front / right / back / left block faces as each view sees them, beside the drawing panels."""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")) and _os.path.dirname(MFROOT) != MFROOT: MFROOT = _os.path.dirname(MFROOT)
import sys, os, json
import numpy as np
E = MFROOT; HERE = f"{E}/v17"; sys.path.insert(0, f"{E}/scripts"); sys.path.insert(0, f"{E}/v17")
from compare import load
import feat17
from PIL import Image, ImageDraw
def face(o, c, v):
    ax = 2 if v in ("front", "back") else 0; n = o.shape[ax]; idx = np.arange(n).reshape([-1 if a == ax else 1 for a in range(3)])
    s = np.where(o, idx, -1).max(ax) if v in ("front", "right") else np.where(o, idx, n).min(ax); hit = o.any(ax); s = np.clip(s, 0, n - 1)
    if ax == 2: img = np.take_along_axis(c, s[:, :, None, None].repeat(3, 3), 2)[:, :, 0]; img = np.where(hit[..., None], img, 245).transpose(1, 0, 2)[::-1]
    else: img = np.take_along_axis(c, s[None, :, :, None].repeat(3, 3), 0)[0]; img = np.where(hit[..., None], img, 245)[::-1]
    if v in ("back", "right"): img = img[:, ::-1]
    return Image.fromarray(img.astype(np.uint8))
s = sys.argv[1]; vs = sys.argv[2:] or ["N16", "F17", "F17r"]; R = json.load(open(f"{HERE}/run17.json")); a = json.load(open(f"{HERE}/cache/features_{s}.json"))
VW = ("front", "right", "back", "left"); cw, ch = 330, 330; F = feat17._font(15)
im = Image.new("RGB", (60 + 4 * cw, 30 + (len(vs) + 1) * ch), "white"); d = ImageDraw.Draw(im)
fit = lambda p, m=Image.LANCZOS: p.resize((max(1, int(p.width * min((cw - 12) / p.width, (ch - 12) / p.height))), max(1, int(p.height * min((cw - 12) / p.width, (ch - 12) / p.height)))), m)
for j, v in enumerate(VW):
    d.text((60 + j * cw, 6), v, fill=(20, 20, 90), font=F)
    if v in a["panels"]: im.paste(fit(Image.open(f"{E}/{a['panels'][v]}").convert("RGB")), (60 + j * cw, 30))
d.text((4, 30), "drawn", fill=(60, 60, 60), font=F)
for i, var in enumerate(vs):
    o, c, _, _ = load(f"{E}/{R[f'{var}_{s}']['model']}"); d.text((4, 30 + (i + 1) * ch), var, fill=(60, 60, 60), font=F)
    for j, v in enumerate(VW): im.paste(fit(face(o, c, v), Image.NEAREST), (60 + j * cw, 30 + (i + 1) * ch))
os.makedirs(f"{HERE}/renders", exist_ok=True); im.save(f"{HERE}/renders/{s}_faces.png"); print(im.size)
