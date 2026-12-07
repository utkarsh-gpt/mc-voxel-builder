"""v8 sheet views: white-normalised cells carry a sidecar object mask (<view>_mask.png). lib.load_view falls back to rembg-only
when non-white >> rembg (meant for grey studio backdrops), which drops most of a TOP view (rembg keeps only turret roofs /
the chimney). For sidecar views the silhouette = sidecar mask UNION rembg (holes kept from rembg)."""
import os, numpy as np
from PIL import Image
from scipy import ndimage
import lib
_orig = lib.load_view
def load_view8(path):
    v = _orig(path); sc = path[:-4] + "_mask.png"
    if not os.path.exists(sc): return v
    side = np.asarray(Image.open(sc)) > 0
    # elevations: lib's own segmentation is better (the sidecar can include studio floor); use the sidecar only when rembg
    # clearly failed (covers < 50% of the sidecar object) - in practice the TOP views
    if v["mask"].sum() >= 0.5 * side.sum(): return v
    a = np.asarray(Image.open(path).convert("RGB")); H, W = a.shape[:2]
    full = np.zeros((H, W), bool); hol = np.zeros((H, W), bool); y0, y1, x0, x1 = v["box"]
    full[y0:y1, x0:x1] = v["mask"]; hol[y0:y1, x0:x1] = v["holes"]
    m = ndimage.binary_fill_holes(full | (np.asarray(Image.open(sc)) > 0))
    ys, xs = np.nonzero(m); b = (ys.min(), ys.max() + 1, xs.min(), xs.max() + 1); c = lambda q: q[b[0]:b[1], b[2]:b[3]]
    hol &= m
    return {**v, "mask": c(m & ~hol), "holes": c(hol), "rgb": c(a), "box": b, "src": v["src"] + "+v8mask"}
def install(): lib.load_view = load_view8
