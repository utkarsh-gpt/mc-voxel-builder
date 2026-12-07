import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys
E = f"{MFROOT}"; sys.path.insert(0, f"{E}/scripts"); sys.path.insert(0, f"{E}/v2")
from compare import load, render
from PIL import Image, ImageDraw, ImageFont
F = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 15)
out = sys.argv[1]; paths = sys.argv[2:]
ims = []
for p in paths:
    o, c, _, _ = load(p); ims.append([render(o, c, s=7, back=b) for b in (False, True)])
w = max(i.width for r in ims for i in r); h = max(i.height for r in ims for i in r)
im = Image.new("RGB", (len(ims) * (w + 10), 2 * h + 40), "white"); d = ImageDraw.Draw(im)
for j, (r, p) in enumerate(zip(ims, paths)):
    d.text((j * (w + 10), 2), p.split("/")[-2][:30], fill=(0, 0, 90), font=F)
    for k, x in enumerate(r): im.paste(x, (j * (w + 10), 25 + k * h))
im.save(out); print(im.size)
