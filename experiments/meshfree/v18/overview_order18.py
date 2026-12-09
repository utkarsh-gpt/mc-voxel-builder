"""round 18b pictures:  python overview_order18.py [subjects...]  -> v18/renders/order_<subject>.png
one column per variant of order18.py, seen from above front-right and back-left, with the residue counts."""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")) and _os.path.dirname(MFROOT) != MFROOT: MFROOT = _os.path.dirname(MFROOT)
import sys, os, json
E = MFROOT; HERE = f"{E}/v18"
sys.path.insert(0, os.path.abspath(f"{E}/../../pipeline"))
import mc_render as MR
from PIL import Image, ImageDraw, ImageFont
def _font(n):
    for f in ("arial.ttf", "DejaVuSans.ttf"):
        try: return ImageFont.truetype(f, n)
        except Exception: pass
    return ImageFont.load_default()
F = _font(17); FS = _font(13)
R = json.load(open(f"{HERE}/order18.json")); os.makedirs(f"{HERE}/renders", exist_ok=True)
VS = [v for v in os.environ.get("O18_VARIANTS", "late,mid,early,first,explain").split(",")]
NAME = {"late": "late: masses after colour", "mid": "mid: after cleanup, before colour", "early": "early: before thin fill / rescue",
        "first": "first: outlines out before carving", "explain": "mid + cleanup (18b)", "final": "final"}
subs = sys.argv[1:] or sorted({k.split("_", 1)[1] for k in R})
n = int(os.environ.get("O18_SIZE", "430"))
for s in subs:
    cols = [(v, R[f"{v}_{s}"]) for v in VS if f"{v}_{s}" in R]
    im = Image.new("RGB", (n * len(cols) + 10, 2 * n + 80), "white"); d = ImageDraw.Draw(im)
    for j, (v, r) in enumerate(cols):
        x = 5 + j * n; q = r.get("residue") or {}
        d.text((x, 6), NAME.get(v, v), fill=(20, 20, 90), font=F)
        d.text((x, 30), f"ghost {q.get('ghost', '-')}  bleed {q.get('bleed', '-')}  uncovered {q.get('uncovered', '-')}", fill=(60, 60, 60), font=FS)
        d.text((x, 48), f"blocks {r['blocks']}  pieces {r['pieces']}  masses {r['masses_built']}  missed {r['missed']}", fill=(60, 60, 60), font=FS)
        for k, az in enumerate((35, 215)):
            pic, _ = MR.render(f"{E}/{r['model']}", azim=az, elev=42, size=n - 6); im.paste(pic.resize((n - 6, n - 6)), (x, 72 + k * n))
    im.save(f"{HERE}/renders/order_{s}.png"); print(s, im.size)
