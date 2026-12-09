"""round 17 pictures:  python overview17.py [subjects...]  -> v17/renders/<subject>.png  (drawing | N16 | F17 | F17r, front-right and back-left)"""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")) and _os.path.dirname(MFROOT) != MFROOT: MFROOT = _os.path.dirname(MFROOT)
import sys, os, json
E = MFROOT; HERE = f"{E}/v17"
sys.path.insert(0, f"{E}/scripts"); sys.path.insert(0, f"{E}/v17")
from compare import load, render
import feat17
from PIL import Image, ImageDraw
F = feat17._font(16); FS = feat17._font(13)
def fitb(im, w, h): k = min(w / im.width, h / im.height); return im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
R = json.load(open(f"{HERE}/run17.json")); os.makedirs(f"{HERE}/renders", exist_ok=True)
subs = sys.argv[1:] or sorted({k.split("_", 1)[1] for k in R})
for s in subs:
    cols = [(v, R[f"{v}_{s}"]) for v in ("N16", "F17", "F17r") if f"{v}_{s}" in R]; cw, ch = 430, 400
    a = json.load(open(f"{HERE}/cache/features_{s}.json")) if os.path.exists(f"{HERE}/cache/features_{s}.json") else {"panels": {}}
    im = Image.new("RGB", (cw * (len(cols) + 1) + 10, 2 * ch + 70), "white"); d = ImageDraw.Draw(im)
    d.text((10, 6), f"{s}: drawings", fill=(20, 20, 90), font=F)
    for k, (v, p) in enumerate(list(a["panels"].items())[:2]):
        im.paste(fitb(Image.open(f"{E}/{p}").convert("RGB"), cw - 20, ch - 20), (10, 50 + k * ch)); d.text((10, 30 + k * ch), v, fill=(60, 60, 60), font=FS)
    for j, (v, r) in enumerate(cols):
        x = 10 + (j + 1) * cw; o, c, _, _ = load(f"{E}/{r['model']}")
        d.text((x, 6), v, fill=(20, 20, 90), font=F)
        d.text((x, 28), f"listed {r['listed']}  landed {r["landed"]}  kept {r.get("kept", 0)}  flat {r["flat"]}  mass {r.get("mass", 0)}  missed {r['missed']}  block types {r['palette']}", fill=(60, 60, 60), font=FS)
        for k in range(2): im.paste(fitb(render(o, c, s=10, back=bool(k)), cw - 10, ch - 10), (x, 50 + k * ch))
    im.save(f"{HERE}/renders/{s}.png"); print(s, im.size)
