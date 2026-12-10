"""round 29, fix 2 (N29_TOPFIX): register the sheet's top plan to the elevations (rotation + filled-box removal) before the
accept/reject decision. Switch: N29_TOPFIX=1 (default OFF while testing). Off -> new19 unchanged (the hook is not called).
Rules written here BEFORE any N29_TOPFIX build was scored (pre-registration, round 29 / CHANGELOG.md).

Why: NB2 sometimes draws the plan sideways (front edge on the left/right instead of the bottom) and sometimes on a filled background
box (the round-28 cathedral tile sheet: sideways AND on a tan box, so its mask is the whole box). lib.view_masks resizes the plan to
(D, W) and votes only the four flips (0 / 180 / mirror x / mirror z), never a 90-degree turn, so a sideways plan is either rejected
by the aspect guards or stretched 90 degrees wrong. A filled box gives a rectangle footprint with no transept, apse or courtyard.

Rules (per build, on the top panel the split left; target aspect of the plan image = W/D = 1 / rho, rho = hybrid14's depth ratio):
 T0 mask = non-white pixels (min RGB < 235 or RGB range > 25), as lib.load_view's white-page rule; crop to its bbox.
 T1 filled box: the mask covers >= FILL = 0.95 of its bbox. Then the box colour = median RGB of the outer 4% ring of the bbox; object =
    pixels farther than BOX_D = 40 (RGB distance) from it, opened 3x3, closed 7x7, holes filled, largest component. When the object
    covers COVER = 0.15-0.90 of the bbox, the box is removed (every non-object pixel becomes white); otherwise the plan has no interior
    structure and is REJECTED (the build runs without it, as now).
 T2 rotation: r = w/h of the (cleaned) plan's mask bbox. a0 = |ln(r x rho)| (as drawn), a90 = |ln(rho / r)| (turned 90 degrees).
    Turn by 90 degrees when a90 + ln(1.25) < a0 (clearly better). 90 vs 270 and mirroring are left to lib.view_masks' flip vote
    (270 = 90 + a 180 flip, which it already tests).
 T3 decision: a plan changed by T1 or T2 is used iff its final aspect error <= ln(1.35) (plan23's MAX_STRETCH), regardless of the earlier
    guard text (that text was computed on the unregistered plan). A plan T1/T2 did not change keeps the earlier decision (byte-identical).
 The changed plan is written to v29/cache/top/<s>/top.png; v19/views is never written.
Measures logged per build in v29/cache/top/report.json: fill, cover, r, a0, a90, rotated, decision before/after.

Pre-registered criteria:
 C1 no default-sheet build gets worse: a build whose plan T1/T2 do not touch is byte-identical; a touched one must look right by eye.
 C2 the round-28 cathedral tile sheet (TILE variant, built without a plan in round 28): the plan is recovered (box removed, turned),
    used, and by eye the transept/apse roof masses come back and the towers are not lost (before/after render).
 C3 plan acceptance rate across all builds reported (default sheets + the tile-sheet cathedral).
 Default-on only if C1 and C2 hold.
"""
import os, json, math
import numpy as np
from PIL import Image
from scipy import ndimage
FILL = 0.95; BOX_D = 40.0; COVER = (0.15, 0.90); ROT_GAIN = math.log(1.25); MAX_ERR = math.log(1.35)
HERE = os.path.dirname(os.path.abspath(__file__)); CACHE = f"{HERE}/cache/top"

def _mask(a):
    return (a.min(-1) < 235) | (np.ptp(a, -1) > 25)
def analyse(path, rho):
    a = np.asarray(Image.open(path).convert("RGB")).astype(int); m = _mask(a)
    if not m.any(): return None, dict(empty=True)
    ys, xs = np.nonzero(m); y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    c = a[y0:y1, x0:x1]; mc = m[y0:y1, x0:x1]; h, w = mc.shape; rep = dict(fill=round(float(mc.mean()), 3)); changed = False
    if mc.mean() >= FILL:
        k = max(2, int(0.04 * min(h, w))); ring = np.ones((h, w), bool); ring[k:-k, k:-k] = False
        box = np.median(c[ring], 0); obj = np.linalg.norm(c - box, axis=-1) > BOX_D
        obj = ndimage.binary_opening(obj, np.ones((3, 3))); obj = ndimage.binary_closing(obj, np.ones((7, 7))); obj = ndimage.binary_fill_holes(obj)
        lb, n = ndimage.label(obj)
        if n: obj = lb == (np.bincount(lb.ravel())[1:].argmax() + 1)
        cov = float(obj.mean()); rep.update(box_rgb=[int(v) for v in box], cover=round(cov, 3))
        if not (COVER[0] <= cov <= COVER[1]): rep["result"] = "filled box, no interior structure: rejected"; return None, rep
        c = np.where(obj[..., None], c, 255); mc = obj; changed = True; rep["box_removed"] = True
        ys, xs = np.nonzero(mc); c = c[ys.min():ys.max() + 1, xs.min():xs.max() + 1]; mc = mc[ys.min():ys.max() + 1, xs.min():xs.max() + 1]; h, w = mc.shape
    r = w / h; a0 = abs(math.log(r * rho)); a90 = abs(math.log(rho / r)); rep.update(r=round(r, 3), rho=round(rho, 3), a0=round(a0, 3), a90=round(a90, 3))
    rot = a90 + ROT_GAIN < a0; rep["rotated"] = bool(rot)
    if rot: c = np.rot90(c, 1); changed = True
    rep["err"] = round(a90 if rot else a0, 3); rep["changed"] = changed
    return (c.astype(np.uint8) if changed else None), rep

def decide(s, sel, tp, why, top_ok):
    """-> (top_ok, why, tp). Called by new19.build (and the round-29 tile-sheet demo) after r23.accept_top."""
    os.makedirs(CACHE, exist_ok=True); rp = f"{CACHE}/report.json"; R = json.load(open(rp)) if os.path.exists(rp) else {}
    if not os.path.exists(tp): R[s] = dict(before=top_ok, after=top_ok, why=why, note="no top panel"); json.dump(R, open(rp, "w"), indent=1); return top_ok, why, tp
    img, rep = analyse(tp, float(sel["rho"])); rep.update(before=bool(top_ok), why_before=why)
    if img is None and rep.get("result"): top_ok, why = False, f"n29 topfix: {rep['result']}"
    elif img is not None:
        d = f"{CACHE}/{s}"; os.makedirs(d, exist_ok=True); tp = f"{d}/top.png"
        pad = np.full((img.shape[0] + 20, img.shape[1] + 20, 3), 255, np.uint8); pad[10:-10, 10:-10] = img; Image.fromarray(pad).save(tp)
        top_ok = rep["err"] <= MAX_ERR + 1e-9
        why = f"n29 topfix: {'box removed, ' if rep.get('box_removed') else ''}{'turned 90, ' if rep['rotated'] else ''}aspect error x{math.exp(rep['err']):.2f} {'<=' if top_ok else '>'} {math.exp(MAX_ERR):.2f}"
    rep.update(after=bool(top_ok), why_after=why, path=tp); R[s] = rep; json.dump(R, open(rp, "w"), indent=1)
    print("n29 topfix", s, json.dumps(rep), flush=True); return top_ok, why, tp
