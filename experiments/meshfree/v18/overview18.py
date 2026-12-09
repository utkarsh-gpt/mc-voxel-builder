"""round 18 pictures:  python overview18.py <model: sonnet|haiku> [subjects...]  -> v18/renders/<subject>_<model>.png
(drawings | N16 | F18 | M18, front-right and back-left). Uses the repo's textured renderer (pipeline/mc_render.py), which
draws slabs as slabs."""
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
F = _font(16); FS = _font(13)
def fitb(im, w, h): k = min(w / im.width, h / im.height); return im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
R = json.load(open(f"{HERE}/run18.json")); os.makedirs(f"{HERE}/renders", exist_ok=True)
model = sys.argv[1]; subs = sys.argv[2:] or sorted({k.split(f"_{model}_", 1)[1] for k in R if f"_{model}_" in k})
for s in subs:
    cols = [(v, R[k]) for v, k in (("N16", f"N16_{s}"), ("F18", f"F18_{model}_{s}"), ("M18", f"M18_{model}_{s}")) if k in R]; cw, ch = 470, 430
    pd = f"{E}/v17/cache/panels/{s}"; pans = [p for p in ("front", "right") if os.path.exists(f"{pd}/{p}.png")]
    im = Image.new("RGB", (cw * (len(cols) + 1) + 10, 2 * ch + 70), "white"); d = ImageDraw.Draw(im)
    d.text((10, 6), f"{s}: drawings ({model} list)", fill=(20, 20, 90), font=F)
    for k, v in enumerate(pans[:2]):
        im.paste(fitb(Image.open(f"{pd}/{v}.png").convert("RGB"), cw - 20, ch - 20), (10, 50 + k * ch)); d.text((10, 30 + k * ch), v, fill=(60, 60, 60), font=FS)
    for j, (v, r) in enumerate(cols):
        x = 10 + (j + 1) * cw; d.text((x, 6), v, fill=(20, 20, 90), font=F)
        d.text((x, 28), f"masses built {r.get('masses_built', 0)}/{r.get('masses_listed', 0)}  slabs {r.get('slabs', 0)}  landed {r['landed']}  missed {r['missed']}  pieces {r.get('pieces')}",
               fill=(60, 60, 60), font=FS)
        for k, az in enumerate((35, 215)):
            pic, _ = MR.render(f"{E}/{r['model']}", azim=az, elev=22, size=ch - 10); im.paste(fitb(pic, cw - 10, ch - 10), (x, 50 + k * ch))
    im.save(f"{HERE}/renders/{s}_{model}.png"); print(s, im.size)
