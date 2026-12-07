#!/usr/bin/env python3
"""split a 2x3 six-view sheet into view PNGs: equal cells, 3% inset (frames), object = largest non-background component
(+ components >= 15% of it; caption text and specks dropped), re-padded on white. Then panel validity checks:
 - left: must be the mirror of right (silhouette IoU vs mirrored right >= 0.75 and better than vs front) else dropped
 - top: must not look like an elevation (IoU vs front/back < 0.85) and its width must match the front width (+-25%)
 - iso: kept only as a validation image."""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, os, json
import numpy as np
from PIL import Image
from scipy import ndimage
HERE = f"{MFROOT}/v7/sheet"
FRAME = []
def objmask(a):
    h, w, _ = a.shape; border = np.concatenate([a[:4].reshape(-1, 3), a[-4:].reshape(-1, 3), a[:, :4].reshape(-1, 3), a[:, -4:].reshape(-1, 3)])
    bg = np.median(border, 0); d = np.abs(a.astype(int) - bg).max(-1); m = d > 28
    m = ndimage.binary_opening(m, np.ones((3, 3)))
    lab, k = ndimage.label(m)          # drop panel frames / grid lines: components spanning the cell with a sparse bbox
    for i, sl in enumerate(ndimage.find_objects(lab), 1):
        hh, ww = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
        if (hh > 0.85 * h or ww > 0.85 * w) and (lab[sl] == i).mean() < 0.25: m[lab == i] = False; FRAME.append(lab == i)
    m = ndimage.binary_closing(m, np.ones((5, 5)), iterations=2); m = ndimage.binary_fill_holes(m); m = ndimage.binary_opening(m, np.ones((3, 3)))
    lab, k = ndimage.label(m)
    if k == 0: return m, bg
    sz = np.bincount(lab.ravel()); sz[0] = 0; keep = np.nonzero(sz >= 0.15 * sz.max())[0]
    return np.isin(lab, keep), bg
def objmask_raw(a):
    border = np.concatenate([a[:4].reshape(-1, 3), a[-4:].reshape(-1, 3), a[:, :4].reshape(-1, 3), a[:, -4:].reshape(-1, 3)])
    bg = np.median(border, 0); return ndimage.binary_opening(np.abs(a.astype(int) - bg).max(-1) > 28, np.ones((3, 3))), bg
def split(tag):
    meta = json.load(open(f"{HERE}/{tag}_sheet.json")); im = np.asarray(Image.open(f"{HERE}/{tag}_sheet.png").convert("RGB"))
    H, W, _ = im.shape; r, c = meta["rows"], meta["cols"]; out = {}; od = f"{HERE}/views/{tag}"; os.makedirs(od, exist_ok=True)
    # panel gutters: the emptiest row / columns near the nominal grid lines (nano-banana panels are not always equal)
    full, _ = objmask_raw(im)
    def cut(prof, n, k):
        pos = []
        for j in range(1, k):
            c0 = n * j // k; w_ = int(0.15 * n / k * 2); lo, hi = max(1, c0 - w_), min(n - 1, c0 + w_)
            seg = prof[lo:hi]; mn = seg.min(); cand = np.nonzero(seg <= mn + 0.002)[0] + lo
            pos.append(int(cand[np.abs(cand - c0).argmin()]))
        return [0] + pos + [n]
    ry = cut(full.mean(1), H, r); cells = {}
    for i_r in range(r):
        band = full[ry[i_r]:ry[i_r + 1]]; cx = cut(band.mean(0), W, c)
        for i_c in range(c): cells[i_r * c + i_c] = (ry[i_r], cx[i_c], ry[i_r + 1], cx[i_c + 1])
    for i, v in enumerate(meta["order"]):
        y0, x0, y1, x1 = cells[i]
        iy, ix = int(0.03 * (y1 - y0)), int(0.03 * (x1 - x0)); cell = im[y0 + iy:y1 - iy, x0 + ix:x1 - ix]
        FRAME.clear(); m, bg = objmask(cell)
        if not m.any(): continue
        cell = cell.copy()
        for fm in FRAME: cell[ndimage.binary_dilation(fm, iterations=2)] = bg.astype(np.uint8)   # erase frame lines only
        # captions: small separate components lying in the top/bottom 12% band of the cell are painted background
        raw, _ = objmask_raw(cell); lab, k = ndimage.label(ndimage.binary_dilation(raw, iterations=3)); ch_ = cell.shape[0]
        if k > 1:
            sz = np.bincount(lab.ravel()); sz[0] = 0
            for i, sl in enumerate(ndimage.find_objects(lab), 1):
                if sz[i] < 0.05 * sz.max() and (sl[0].stop < 0.12 * ch_ or sl[0].start > 0.88 * ch_): cell[lab == i] = bg.astype(np.uint8)
        crop = cell                                   # whole cell: rembg in lib.load_view segments it (white fur survives)
        ys, xs = np.nonzero(m); mk = m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        p = f"{od}/{v}.png"; Image.fromarray(crop).save(p); out[v] = {"path": p, "mask": mk}   # raw pixels: lib.load_view does rembg
    return out
def sil_iou(a, b, flip=False):
    from skimage.transform import resize
    b = b[:, ::-1] if flip else b; B = resize(b.astype(float), a.shape, order=0) > 0.5
    return float((a & B).sum() / max((a | B).sum(), 1))
def validate(out):
    rep = {}; keep = {k: v["path"] for k, v in out.items() if k != "iso"}
    if "left" in out and "right" in out:
        jm = sil_iou(out["right"]["mask"], out["left"]["mask"], flip=True); jf = sil_iou(out["front"]["mask"], out["left"]["mask"]) if "front" in out else 0
        ar = lambda q: out[q]["mask"].shape[1] / out[q]["mask"].shape[0]; asp = ar("left") / ar("right")
        ok = jm >= 0.75 and jm > jf and 0.85 <= asp <= 1.18
        rep["left"] = {"iou_vs_mirrored_right": round(jm, 3), "iou_vs_front": round(jf, 3), "aspect_vs_right": round(asp, 3), "kept": bool(ok)}
        if not ok: keep.pop("left")
    if "top" in out and "front" in out:
        jt = max(sil_iou(out["front"]["mask"], out["top"]["mask"]), sil_iou(out["back"]["mask"], out["top"]["mask"]) if "back" in out else 0)
        fw = out["front"]["mask"].shape[1] / out["front"]["mask"].shape[0]; tw = None
        # width check in units of the front height is impossible without scale; compare width ratio top_w / side_w vs front_w / side_w
        if "right" in out:
            sw = out["right"]["mask"].shape[1]; tw_ratio = out["top"]["mask"].shape[1] / max(out["top"]["mask"].shape[0], 1)
            want = out["front"]["mask"].shape[1] / max(sw, 1) * (out["right"]["mask"].shape[0] / max(out["front"]["mask"].shape[0], 1))
            tw = round(tw_ratio / max(want, 1e-6), 3)
        ok = jt < 0.85 and (tw is None or 0.75 <= tw <= 1.33 or 0.75 <= 1 / max(tw, 1e-6) <= 1.33)
        rep["top"] = {"iou_vs_elevation": round(jt, 3), "aspect_vs_expected": tw, "kept": bool(ok)}
        if not ok: keep.pop("top")
    for v in ("front", "right", "back"):
        if v not in keep: rep[v] = {"kept": False, "why": "missing"}
    if "right" in out and "back" in out and "front" in out:
        rep["front_back_iou_mirrored"] = round(sil_iou(out["front"]["mask"], out["back"]["mask"], flip=True), 3)
    return keep, rep
if __name__ == "__main__":
    allrep = {}
    for tag in sys.argv[1:]:
        out = split(tag); keep, rep = validate(out); allrep[tag] = {"views": keep, "iso": out.get("iso", {}).get("path"), "checks": rep}
        print(tag, list(keep), json.dumps(rep))
    p = f"{HERE}/split_report.json"; old = json.load(open(p)) if os.path.exists(p) else {}; old.update(allrep); json.dump(old, open(p, "w"), indent=1)
