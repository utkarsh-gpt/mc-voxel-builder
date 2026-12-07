import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, json, os
sys.path.insert(0, f"{MFROOT}/scripts")
from compare import load, render
from PIL import Image, ImageDraw, ImageFont
HERE = f"{MFROOT}/v7/sheet"; R = json.load(open(f"{HERE}/sheet_metrics.json"))
F = lambda n, b=False: ImageFont.truetype(f"/usr/share/fonts/truetype/dejavu/DejaVuSans{'-Bold' if b else ''}.ttf", n)
SUB = ["fox", "panda", "castle", "tavern", "clock_tower", "bus", "cottage"]
def fitb(im, w, h): k = min(w / im.width, h / im.height); return im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))))
cw, ch = 360, 230; cols = ["sheet try1", "sheet try2", "v7 on original 4 drawings", "v7 on sheet try1", "v7 on sheet try2"]
out = Image.new("RGB", (120 + cw * 5, 40 + (ch + 40) * 7), "white"); d = ImageDraw.Draw(out)
for j, c in enumerate(cols): d.text((120 + j * cw + 8, 10), c, fill=(20, 20, 90), font=F(18, True))
for i, s in enumerate(SUB):
    y = 40 + i * (ch + 40); d.text((6, y + ch // 2), s, fill="black", font=F(17, True))
    for t in (1, 2):
        p = f"{HERE}/{s}_try{t}_sheet.png"
        if os.path.exists(p): out.paste(fitb(Image.open(p).convert("RGB"), cw - 10, ch), (120 + (t - 1) * cw, y))
    for r in [r for r in R if r["subject"] == s]:
        j = 2 if r["input"] == "orig4" else 2 + int(r["input"][-1])
        B, Bc, _, _ = load(r["model"]); im = fitb(render(B, Bc, s=6), cw - 10, ch); out.paste(im, (120 + j * cw, y))
        d.text((120 + j * cw + 4, y + ch + 4), f"orig-match {r['match_orig4']} thin {r['thin_orig4']} IoU-T {r['iou_tripo']} full {r['fullness']} 3/4 {r['iso_iou']}", fill=(60, 60, 60), font=F(12))
out.save(f"{HERE}/sheet_overview.png")
L = json.load(open(f"{HERE}/split_report.json")) if os.path.exists(f"{HERE}/split_report.json") else {}
md = ["# Six-view single-sheet test (v7)", "", "fal: one fal-ai/nano-banana/edit call per sheet at $0.0398; ledger in fal_ledger.jsonl.", "",
      "Metrics: pair IoU front/back and right/left of the INPUT views; ghost-grid % of base; drawing match vs the sheet's own views and vs the ORIGINAL 4 drawings; thin recall vs original drawings; IoU vs Tripo; fullness vs Tripo; 3/4 = silhouette IoU of the model render vs the sheet's 3/4 panel (best of 4 yaws).", "",
      "| Subject | Input | Views used (after panel validation) | Route | LLM | Pair F/B | Pair R/L | Ghost % | Match own | Match orig4 | Thin orig4 | IoU Tripo | Fullness | 3/4 IoU |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
for r in R:
    md.append(f"| {r['subject']} | {r['input']} | {r['views_used']} | {r['route']} | {'yes' if r['llm'] else 'no'} | {r['pair_fb']} | {r['pair_rl'] if r['pair_rl'] is not None else 'n/a'} | {r['ghost_pct']} | {r['match_own']} | {r['match_orig4']} | {r['thin_orig4']} | {r['iou_tripo']} | {r['fullness']} | {r['iso_iou']} |")
md += ["", "## Panel validation per sheet", "", "| Sheet | Left kept? (IoU vs mirrored right / vs front / aspect) | Top kept? (IoU vs elevation / aspect) |", "|---|---|---|"]
for t, v in L.items():
    c = v["checks"]; l = c.get("left", {}); tp = c.get("top", {})
    md.append(f"| {t} | {l.get('kept')} ({l.get('iou_vs_mirrored_right')} / {l.get('iou_vs_front')} / {l.get('aspect_vs_right')}) | {tp.get('kept')} ({tp.get('iou_vs_elevation')} / {tp.get('aspect_vs_expected')}) |")
open(f"{HERE}/sheet_metrics.md", "w").write("\n".join(md) + "\n"); print("\n".join(md))
