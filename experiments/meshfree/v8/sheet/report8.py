import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, json, os
sys.path.insert(0, f"{MFROOT}/scripts"); sys.path.insert(0, f"{MFROOT}/v2")
from compare import load, render
from PIL import Image, ImageDraw, ImageFont
import lib
E = f"{MFROOT}"; HERE = f"{E}/v8/sheet"; R = json.load(open(f"{HERE}/sheet8_metrics.json")); M = json.load(open(f"{E}/v8/compare/metrics.json"))
R7 = json.load(open(f"{E}/v7/sheet/sheet_metrics.json"))
F = lambda n, b=False: ImageFont.truetype(f"/usr/share/fonts/truetype/dejavu/DejaVuSans{'-Bold' if b else ''}.ttf", n)
def fitb(im, w, h): k = min(w / im.width, h / im.height); return im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))))
SUB = ["fox", "panda", "castle", "tavern", "clock_tower", "bus", "cottage"]
cols = ["Tripo", "v8 on original 4 drawings", "v8 on sheet try1", "v8 on sheet try2"]; cw, ch = 380, 240
out = Image.new("RGB", (130 + cw * 4, 40 + (ch + 40) * 7), "white"); d = ImageDraw.Draw(out)
for j, c in enumerate(cols): d.text((130 + j * cw + 8, 10), c, fill=(20, 20, 90), font=F(18, True))
for i, s in enumerate(SUB):
    y = 40 + i * (ch + 40); d.text((6, y + ch // 2), s, fill="black", font=F(17, True))
    for j, (p, lab) in enumerate([(lib.SUBJECTS[s]["base"], "tripo"), (f"{E}/v8/results/{s}__V8/model.json", "V8")]):
        B, Bc, _, _ = load(p); out.paste(fitb(render(B, Bc, s=6), cw - 10, ch), (130 + j * cw, y))
        m = M[s][lab]; d.text((130 + j * cw + 4, y + ch + 4), f"match {m['drawing_match']} thin {m['thin_recall']}" + (f" IoU-T {m['iou_vs_tripo']}" if lab == "V8" else ""), fill=(60, 60, 60), font=F(12))
    for r in [r for r in R if r["subject"] == s and "(no top)" not in r["input"] and "model" in r]:
        j = 1 + int(r["input"][-1]); B, Bc, _, _ = load(r["model"]); out.paste(fitb(render(B, Bc, s=6), cw - 10, ch), (130 + j * cw, y))
        d.text((130 + j * cw + 4, y + ch + 4), f"[{r['views_used']}] match {r['match_orig4']} thin {r['thin_orig4']} IoU-T {r['iou_tripo']} cl {r['clean']}", fill=(60, 60, 60), font=F(12))
out.save(f"{HERE}/sheet8_overview.png")
md = ["# v8 sheet parsing on the 11 existing sheets (no fal)", "", "| Sheet | Views kept (v8) | v7 views kept | Route | LLM | Ghost % (with top / no top) | Match orig4 | Thin orig4 | IoU Tripo | Fullness | Clean | v7 sheet IoU Tripo / match |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
for r in R:
    if "(no top)" in r["input"] or "model" not in r: continue
    nt = next((q for q in R if q["input"] == r["input"] + " (no top)" and "ghost_pct" in q), None)
    v7 = next((q for q in R7 if q["input"] == r["input"]), {})
    md.append(f"| {r['input']} | {r['views_used']} | {v7.get('views_used', '')} | {r['route']} | {'yes' if r['llm'] else 'no'} | {r['ghost_pct']} / {nt['ghost_pct'] if nt else 'n/a'} | {r['match_orig4']} | {r['thin_orig4']} | {r['iou_tripo']} | {r['fullness']} | {r['clean']} | {v7.get('iou_tripo', '')} / {v7.get('match_orig4', '')} |")
md += ["", "v8 on the original 4 drawings (reference): " + ", ".join(f"{s} IoU-T {M[s]['V8']['iou_vs_tripo']} match {M[s]['V8']['drawing_match']}" for s in SUB)]
SP = json.load(open(f"{HERE}/split8_report.json"))
md += ["", "## Panel decisions", "", "| Sheet | Cells | Kept | Dropped / notes |", "|---|---|---|---|"]
for t, v in SP.items():
    md.append(f"| {t} | {v['checks']['cells']} | {', '.join(v['views'])} | " + "; ".join(f"{k}: {w}" for k, w in v["checks"]["dropped"].items()) + " |")
open(f"{HERE}/sheet8_metrics.md", "w").write("\n".join(md) + "\n"); print("\n".join(md))
