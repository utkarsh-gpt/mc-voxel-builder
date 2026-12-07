#!/usr/bin/env python3
"""v9 overview: per subject, an inputs row (front drawing + each option's sheet) and a builds row (Tripo, v8 baseline, o1..o4, o4r), plus back-left renders per subject."""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, os, json
E = f"{MFROOT}"; HERE = f"{E}/v9"
sys.path.insert(0, f"{E}/scripts"); sys.path.insert(0, f"{E}/v2")
from compare import load, render
import lib
from PIL import Image, ImageDraw, ImageFont
F = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 17)
def fitb(im, w, h): k = min(w / im.width, h / im.height); return im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
M = {r["input"]: r for r in json.load(open(f"{HERE}/run9_metrics.json"))}
V8 = {r["subject"]: r for r in json.load(open(f"{E}/v8/metrics.json"))} if os.path.exists(f"{E}/v8/metrics.json") else {}
SUBJ = ["castle", "tavern", "fox", "bus"]; OPTS = ["o1", "o2", "o3", "o4", "o4r"]
W, H = 330, 300
def rend(p, back=False):
    o, c, _, _ = load(p); return render(o, c, s=7, back=back)
def build_row(s, back):
    cells = [("Tripo ref", lib.SUBJECTS[s]["base"]), ("v8 (orig drawings)", f"{E}/v8/results/{s}__V8/model.json")]
    for o in OPTS:
        r = M.get(f"{o}_{s}"); cells.append((o, r["model"] if r and "model" in r else None))
    out = []
    for t, p in cells:
        im = rend(p, back) if p else None
        if p and t.startswith("o"):
            r = M[f"{t}_{s}"]; t = f"{t} m{r['match_orig4']} IoU{r['iou_tripo']} gh{r['ghost_pct']}"
        out.append((t, im))
    return out
def input_row(s):
    cells = [("orig front", lib.SUBJECTS[s]["views"]["front"])] + [(o, f"{HERE}/sheets/{o}_{s}_sheet.png") for o in ("o1", "o2", "o3", "o4")] + [("o4r", f"{HERE}/sheets/o4r_{s}_sheet.png")]
    return [(t, Image.open(p).convert("RGB") if os.path.exists(p) else None) for t, p in cells]
rows = []
for s in SUBJECTS if False else SUBJ:
    rows.append((f"{s} inputs", [None] + input_row(s))); rows.append((f"{s} builds (front-right)", build_row(s, False)))
ncol = 7; img = Image.new("RGB", (ncol * (W + 8) + 10, len(rows) * (H + 34) + 10), "white"); d = ImageDraw.Draw(img)
for i, (lab, cells) in enumerate(rows):
    y = 10 + i * (H + 34)
    for j, c in enumerate(cells):
        x = 10 + j * (W + 8)
        if c is None:
            if j == 0: d.text((x, y + H // 2), lab, fill=(150, 20, 20), font=F)
            continue
        t, im = c; d.text((x, y), t, fill=(20, 20, 90), font=F)
        if im is not None: img.paste(fitb(im, W, H - 10), (x, y + 26))
        else: d.text((x, y + 60), "(not run)", fill=(120, 120, 120), font=F)
img.save(f"{HERE}/overview.png"); print(img.size)
for s in SUBJ:   # per-subject full-size front-right + back-left sheets for close inspection
    fr, bl = build_row(s, False), build_row(s, True); im = Image.new("RGB", (7 * 430, 2 * 430 + 20), "white"); d = ImageDraw.Draw(im)
    for k, row in enumerate((fr, bl)):
        for j, (t, r) in enumerate(row):
            d.text((10 + j * 430, 5 + k * 440), t + (" back" if k else ""), fill=(20, 20, 90), font=F)
            if r is not None: im.paste(fitb(r, 420, 400), (10 + j * 430, 30 + k * 440))
    im.save(f"{HERE}/renders/{s}_options.png")
