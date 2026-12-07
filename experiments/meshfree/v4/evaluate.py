#!/usr/bin/env python3
"""v3 evaluate: Tripo vs round-2 A/B/C/Cs vs v3 B0/Hh/Hs -> v3/compare/<subj>_compare.png + metrics.json"""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, os, json
import numpy as np
from scipy import ndimage
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, f"{MFROOT}/v2"); sys.path.insert(0, f"{MFROOT}/scripts")
import lib
from evaluate import drawing_metrics
from compare import load, norm_iou, render, fit
V2, V3, V4 = f"{MFROOT}/v2", f"{MFROOT}/v3", f"{MFROOT}/v4"
ROWS = [("C", V2, "r2 C Opus parts (raw)"), ("Cs", V2, "r2 Cs Sonnet parts (raw)"), ("Hh", V3, "r3 Hh carve+Haiku hints"), ("Hs", V3, "r3 Hs carve+Sonnet hints"),
        ("Hraw", V4, "v4 Haiku-C, colour only"), ("Hm", V4, "v4 Haiku-C matched"), ("Sraw", V4, "v4 Sonnet-C, colour only"), ("Sm", V4, "v4 Sonnet-C matched"),
        ("Om", V4, "v4 Opus-C(r2 cache) matched")]
def evaluate(subj):
    S = lib.SUBJECTS[subj]; V = {v: lib.load_view(p) for v, p in S["views"].items()}
    A, Ac, _, _ = load(S["base"]); fillA = ndimage.binary_fill_holes(A).sum() / A.size
    out = {"tripo": {"size": list(A.shape), "blocks": int(A.sum()), **drawing_metrics(V, A), "note": f"BPM {S.get('base_bpm', 1)}"}}
    rows = []
    for meth, root, name in ROWS:
        od = f"{root}/results/{subj}__{meth}"
        if not os.path.exists(f"{od}/model.json"): continue
        B, Bc, _, _ = load(f"{od}/model.json"); rep = json.load(open(f"{od}/report.json"))
        i, yaw = norm_iou(A, B); fillB = ndimage.binary_fill_holes(B).sum() / B.size
        m = {"size": list(B.shape), "blocks": int(B.sum()), "iou_vs_tripo": round(i, 3), "fullness_ratio": round(float(fillB / fillA), 2),
             **drawing_metrics(V, B), "seconds": rep.get("seconds"), "audit": rep.get("audit"), "llm": rep.get("llm")}
        out[meth] = m; rows.append((name, B, Bc, m))
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 17)
    def mrow(B, Bc): return [fit(render(B, Bc, s=7), 280), fit(render(B, Bc, s=7, back=True), 280)]
    T = out["tripo"]
    allrows = [("drawings: " + ", ".join(S["views"]), [fit(Image.open(S["views"][v]).convert("RGB"), 200) for v in S["views"]]),
               (f"TRIPO: {T['size']} {T['blocks']} blk, match {T['drawing_match']}, thin {T['thin_recall']} ({T['note']})", mrow(A, Ac))]
    for name, B, Bc, m in rows:
        allrows.append((f"{name}: {m['size']} {m['blocks']} blk | IoU {m['iou_vs_tripo']} | match {m['drawing_match']} | thin {m['thin_recall']} | x{m['fullness_ratio']}", mrow(B, Bc)))
    # two columns of model rows to keep the sheet compact
    head, body = allrows[:2], allrows[2:]
    cw = max(max(sum(i.width for i in r) + 10 * len(r) for _, r in allrows) + 20, 800)
    def h(r): return max(i.height for i in r) + 36
    Ht = 50 + sum(h(r) for _, r in head) + sum(max(h(body[k][1]), h(body[k + 1][1]) if k + 1 < len(body) else 0) for k in range(0, len(body), 2))
    img = Image.new("RGB", (2 * cw, Ht), "white"); dr = ImageDraw.Draw(img)
    dr.text((10, 10), f"{subj}: Tripo vs r2/r3 vs v4 C-first (front-right | back-left)", fill="black", font=font); y = 40
    def put(lab, r, x0, y0):
        dr.text((x0, y0), lab, fill=(30, 30, 120), font=font); x = x0
        for im in r: img.paste(im, (x, y0 + 24)); x += im.width + 10
    for lab, r in head: put(lab, r, 10, y); y += h(r)
    for k in range(0, len(body), 2):
        put(*body[k], 10, y)
        if k + 1 < len(body): put(*body[k + 1], cw + 10, y)
        y += max(h(body[k][1]), h(body[k + 1][1]) if k + 1 < len(body) else 0)
    p = f"{V4}/compare/{subj}_compare.png"; img.save(p); out["png"] = p
    mp = f"{V4}/compare/metrics.json"; allm = json.load(open(mp)) if os.path.exists(mp) else {}
    allm[subj] = out; json.dump(allm, open(mp, "w"), indent=1)
    for k, v in out.items():
        if isinstance(v, dict): print(f"{subj:12s} {k:6s}", {kk: v.get(kk) for kk in ("size", "blocks", "iou_vs_tripo", "drawing_match", "thin_recall", "fullness_ratio")})
if __name__ == "__main__":
    for s in sys.argv[1:]: evaluate(s)
