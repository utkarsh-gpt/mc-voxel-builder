import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
#!/usr/bin/env python3
import sys, os, json
E = f"{MFROOT}"; HERE = f"{E}/v11"
sys.path.insert(0, f"{E}/scripts"); sys.path.insert(0, f"{E}/v2")
from compare import load, render
import lib
from PIL import Image, ImageDraw, ImageFont
F = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 16)
def fitb(im, w, h): k = min(w / im.width, h / im.height); return im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
M9 = {r["input"]: r for r in json.load(open(f"{E}/v9/run9_metrics.json"))}; M10 = {r["input"]: r for r in json.load(open(f"{E}/v10/run10_metrics.json"))}; M11 = {r["input"]: r for r in json.load(open(f"{HERE}/run11_metrics.json"))}
SUBJ = ["castle", "tavern", "fox", "bus"]; W, H = 300, 280
def rend(p, back=False): o, c, _, _ = load(p); return render(o, c, s=7, back=back)
def lab(n, r): return f"{n} m{r['match_orig4']} I{r['iou_tripo']} e{r.get('aspect_err_pct','')}"
def builds(s, back=False):
    c = [("Tripo ref", lib.SUBJECTS[s]["base"]), ("v8 orig drawings", f"{E}/v8/results/{s}__V8/model.json")]
    for n, M, k in (("r9 o4", M9, f"o4_{s}"), ("r10 H2", M10, f"H2_{s}"), ("S11", M11, f"S11_{s}"), ("H11", M11, f"H11_{s}"), ("H11r", M11, f"H11r_{s}"), ("H11nl", M11, f"H11nl_{s}")):
        if k in M and "model" in M[k]: c.append((lab(n, M[k]), M[k]["model"]))
    return [(t, rend(p, back)) for t, p in c]
def inputs(s):
    c = [("user front (pasted)", lib.SUBJECTS[s]["views"]["front"]), ("NB2 sheet (1 call)", f"{HERE}/raw/o5_{s}.png")]
    for f in ("top", "right"):
        p = f"{HERE}/raw/o5re_{s}_{f}.png"
        if os.path.exists(p): c.append((f"re-ask {f}", p))
    return [(t, Image.open(p).convert("RGB")) for t, p in c]
rows = []
for s in SUBJ: rows.append((s, inputs(s))); rows.append((s, builds(s)))
NC = 9; img = Image.new("RGB", (NC * (W + 8) + 10, len(rows) * (H + 30) + 10), "white"); d = ImageDraw.Draw(img)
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
