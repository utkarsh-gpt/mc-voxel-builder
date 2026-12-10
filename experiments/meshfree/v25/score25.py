"""round 25 step 2c (shape only): camera-matched outline score of a run's builds against the accepted photo cutouts (rule v2).
Rules (pre-registered in PLAN 2c / cam25 docstring): camera from cam25.fit on the run's own models; outline = photo IoU and recall
of the fitted silhouette (cam25); a fit is USED only if IoU >= 0.70 and margin >= 0.02, unused fits are reported, not scored.
colour25 median dE is added as a REPORT-ONLY column marked UNRELIABLE (its calibration failed, PLAN section 10); it gates nothing.
Pictures: v25/renders/cmp_<s>.png = photo (cutout outline) | build at the fitted camera | outline overlay (green both, red build
only, blue photo only); overview25.png stacks them. The renderer's azimuth is the mirror of cam25's (view24 azim = 360 - az).
    python score25.py <run tag> [fit json]
"""
import json, os, sys
import numpy as np
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, f"{os.path.dirname(HERE)}/v24")
import photo25 as P, cam25, colour25, view24
from scipy import ndimage as ndi
def panel(img, h=360):
    img = img.convert("RGB"); return img.resize((max(1, round(img.width * h / img.height)), h))
def label(img, t):
    d = ImageDraw.Draw(img); d.rectangle((0, 0, 8 * len(t) + 8, 16), fill="white"); d.text((4, 2), t, fill="black"); return img
if __name__ == "__main__":
    tag = sys.argv[1]; fits = json.load(open(sys.argv[2] if len(sys.argv) > 2 else f"{HERE}/cam25_fit_{tag}.json"))
    run = f"{HERE}/runs/{tag}"; val = json.load(open(f"{run}/valid19.json")); out = {}; rows = []
    os.makedirs(f"{HERE}/renders", exist_ok=True)
    for s in P.SUBJECTS:
        mp = f"{run}/models/m18_{s}/model.json"; f = fits[s]; M = cam25.Model(mp); mj = json.load(open(mp))
        col, idimg = colour25.model_score(M, f, s)
        v = val.get(s) or val.get(f"m18_{s}") or {}
        out[s] = r = dict(dims=mj["size"], blocks=len(mj["voxels"]), cam=dict(az=f["az"], el=f["el"], fov=f["fov"]), photo_iou=f["iou"],
                          photo_recall=f["recall"], cam_used=f["used"], margin=f["margin"], colour25_dE_UNRELIABLE=col.get("median_dE"),
                          valid19={k: (x[0] if isinstance(x, (list, tuple)) else x) for k, x in (v.items() if isinstance(v, dict) else [])})
        print(s, json.dumps(r))
        ph = P.photo(s); pm = P.load_mask(s); edge = pm & ~ndi.binary_erosion(pm, iterations=2)
        a = np.asarray(ph).copy(); a[ndi.binary_dilation(edge)] = (255, 0, 255); p1 = label(panel(Image.fromarray(a)), f"{s} photo (mask v2)")
        p2 = label(panel(view24.render(mp, (360 - f["az"]) % 360, f["el"], 600)), f"base {tag} az{f['az']} el{f['el']} {r['blocks']} blk")
        ms = idimg >= 0; ov = np.full(pm.shape + (3,), 255, np.uint8); ov[ms & pm] = (60, 170, 60); ov[ms & ~pm] = (220, 50, 50); ov[~ms & pm] = (50, 80, 220)
        p3 = label(panel(Image.fromarray(ov)), f"IoU {f['iou']} rec {f['recall']} {'used' if f['used'] else 'NOT used (ambiguous)'}")
        W = Image.new("RGB", (p1.width + p2.width + p3.width + 20, 360), "white"); x = 0
        for p in (p1, p2, p3): W.paste(p, (x, 0)); x += p.width + 10
        W.save(f"{HERE}/renders/cmp_{s}.png"); rows.append(W)
    O = Image.new("RGB", (max(r.width for r in rows), 370 * len(rows)), "white")
    for i, r in enumerate(rows): O.paste(r, (0, 370 * i))
    O.save(f"{HERE}/renders/overview25.png"); json.dump(out, open(f"{run}/score25.json", "w"), indent=1)
