"""round 19c: reading the top plan. A white area enclosed by the plan's drawn lines is either open to the sky (a courtyard)
or a WHITE ROOF (an air dome drawn white on a white page). The panel mask is made from pixels that differ from the page, with
thin lines opened away, so a white roof is missing from it and its outline is broken wherever it is drawn thin: the school's
dome was a ring with gaps, and the hull under it was cut away. Rule (general): every area the drawn lines enclose (lines =
any pixel that differs from the page by more than INK; no opening; gaps up to GAP of the plan's size closed) belongs to the
plan. An enclosed white area is a roof when the front drawing shows white object pixels over at least ROOF_SHARE of its
columns, otherwise it is an opening (kept in `holes`, which depth19 cuts to the ground). Enclosed non-white areas are solid."""
import numpy as np
from scipy import ndimage
INK = 24             # a pixel is a drawn line when it differs from the white page by more than this
GAP = 0.015          # outline gaps up to this share of the plan's longer side are closed
ROOF_SHARE = 0.5     # share of an enclosed white area's columns over which the front drawing must show white object pixels
MIN_AREA = 0.002     # enclosed areas smaller than this share of the plan are ignored
def fix_top(V):
    if "top" not in V or "front" not in V or V["top"].get("plan19"): return None
    t = V["top"]; m = t["mask"].copy(); holes = t["holes"].copy(); h, w = m.shape; r = max(2, int(round(GAP * max(h, w)))); rep = {"roofs": 0, "openings": 0, "solid": 0}
    a = t["rgb"][..., :3].astype(int); white = a.min(-1) > 215; ink = (255 - a).max(-1) > INK
    yy, xx = np.ogrid[-r:r + 1, -r:r + 1]; disk = yy * yy + xx * xx <= r * r; solid = m & ~holes; p = r + 1
    drawn = np.pad(solid | ink, p); cand = ndimage.binary_fill_holes(ndimage.binary_closing(drawn, disk))[p:-p, p:-p] & ~solid
    f = V["front"]; fw = ((f["rgb"][..., :3].astype(int).min(-1) > 215) & f["mask"]).mean(0) >= 0.05      # front columns that show white
    lab, n = ndimage.label(ndimage.binary_opening(cand, np.ones((3, 3))))
    for i in range(1, n + 1):
        g = lab == i
        if g.sum() < MIN_AREA * h * w: continue
        g = ndimage.binary_dilation(g, np.ones((3, 3))) & cand
        if white[g].mean() <= 0.6: m |= g; holes &= ~g; rep["solid"] += 1; continue
        cols = np.nonzero(g.any(0))[0]; fc = np.clip((cols + 0.5) / w * len(fw), 0, len(fw) - 1).astype(int)
        if fw[fc].mean() >= ROOF_SHARE: m |= g; holes &= ~g; rep["roofs"] += 1
        else: m |= g; holes |= g; rep["openings"] += 1
    t["mask"] = m & ~holes; t["holes"] = holes; t["plan19"] = rep; return rep
