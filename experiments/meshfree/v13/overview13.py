import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
#!/usr/bin/env python3
import sys, os, json
E = f"{MFROOT}"; HERE = f"{E}/v13"
sys.path.insert(0, f"{E}/scripts"); sys.path.insert(0, f"{E}/v2")
from compare import load, render
import lib; sys.path.append(f"{E}/v8"); import extras
from PIL import Image, ImageDraw, ImageFont
F = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 16)
def fitb(im, w, h): k = min(w / im.width, h / im.height); return im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
M = {r["input"]: r for r in json.load(open(f"{HERE}/run13_metrics.json"))}; B = json.load(open(f"{HERE}/baseline13.json"))
SUBJ = ["pagoda", "santorini_chapel", "onion_church", "panda"]; W, H = 280, 280
def rend(p, back=False): o, c, _, _ = load(p); return render(o, c, s=7, back=back)
def builds(s, back=False):
    b = B[s]; c = [("Tripo ref", lib.SUBJECTS[s]["base"]), (f"v8 m{b['match']} I{b['iou']}", f"{E}/v8/results/{s}__V8/model.json")]
    for n in ("S13", "P13", "P13n", "P13c"):
        r = M.get(f"{n}_{s}")
        if r and "model" in r: c.append((f"{n} m{r['match_orig4']} I{r['iou_tripo']} e{r['aspect_err_pct']}", r["model"]))
    return [(t, rend(p, back)) for t, p in c]
def inputs(s):
    c = [("user front", f"{HERE}/inputs/{s}_front_1024.png"), ("NB2 sheet", f"{HERE}/raw/o5_{s}.png"), ("Qwen side", f"{HERE}/raw/o1_{s}_right.png")]
    return [(t, Image.open(p).convert("RGB")) for t, p in c]
rows = []
for s in SUBJ: rows.append((s, inputs(s))); rows.append((s, builds(s)))
NC = 6; img = Image.new("RGB", (NC * (W + 8) + 10, len(rows) * (H + 30) + 10), "white"); d = ImageDraw.Draw(img)
for i, (s, cells) in enumerate(rows):
    y = 10 + i * (H + 30)
    for j, (t, im) in enumerate(cells):
        x = 10 + j * (W + 8); d.text((x, y), (s + ": " if j == 0 else "") + t, fill=(20, 20, 90), font=F); img.paste(fitb(im, W, H - 8), (x, y + 24))
img.save(f"{HERE}/overview.png"); print(img.size)
for s in SUBJ:
    fr, bl = builds(s), builds(s, True); im = Image.new("RGB", (len(fr) * 400, 2 * 410 + 10), "white"); d = ImageDraw.Draw(im)
    for k, row in enumerate((fr, bl)):
        for j, (t, r) in enumerate(row): d.text((10 + j * 400, 5 + k * 410), t + (" (back)" if k else ""), fill=(20, 20, 90), font=F); im.paste(fitb(r, 390, 370), (10 + j * 400, 30 + k * 410))
    im.save(f"{HERE}/renders/{s}_variants.png")
