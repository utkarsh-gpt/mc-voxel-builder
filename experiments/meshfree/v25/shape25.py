"""round 25 step 2b (shape only): sheet vs photo skyline / peak comparison. Rules written 2026-12-09 21:25 EST, BEFORE any 2b number.

Inputs: the accepted photo cutout (photo25.load_mask, mask rule v2), its veg_cols (photo25_masks.json), the sheet panel cutout
(photo25.sheet_front(s, panel)), and the 2c camera fit of the base model (cam25_fit_<run>.json).
COMPARABLE: the fit is USED (IoU >= 0.70 and margin >= 0.02, cam25 rule) AND the fitted az is within 20 deg of a sheet panel axis
  (0 front, 90 right, 180 back; 270 = right panel mirrored). Else the subject is "not comparable" (PLAN 2b: unstable estimate ->
  comparison skipped). No override for subjects declared near-frontal.
ELIGIBLE for a build change (N25_PHOTO): COMPARABLE, the axis is the FRONT (0), the subject is in photo25.NEAR_FRONTAL (for
  st_james this is exactly the "same front as the sheet" test: fitted az within 20 deg of 0), AND at least one disagreement.
Measures (both cutouts cropped to their bbox; photo height divided by cos(fitted el) to undo vertical foreshortening):
  aspect = h / w; disagreement if |photo / sheet - 1| > 0.15.
  skyline = 64 bins over the width, value = height fraction of the highest mask pixel in the bin (1 = top of bbox). A photo bin
    is IGNORED (NaN in both) when >= 50% of its photo columns are veg_cols.
  peaks = scipy.signal.find_peaks on the skyline padded with 0 at both ends, prominence >= 0.12; matched greedily by nearest x
    (within 0.15); disagreement if a matched |dx| > 0.06 or |dh| > 0.15, or an unmatched (missing / extra) peak.
  Informational only: mean |skyline diff| over the bins kept.
Corrections (only on ELIGIBLE subjects, PLAN 2b caps): (a) a0 / k with k = photo aspect / sheet aspect clipped to [0.85, 1.15];
  (b) one monotone piecewise-linear x map (shift <= 0.06 of width) on front/back/top images + list box x; (c) front hull cut above
  the photo skyline only where the photo column reaches down >= 30% of the height, cut <= 15% of the height; never adds mass.
  Not implemented unless some subject is ELIGIBLE (section 8: a detector-only result ships as a report).
Output: v25/photo25.json (report, outside git).
"""
import json, os, sys, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import photo25 as P
NB = 64; AX = {0: "front", 90: "right", 180: "back", 270: "right_mirror"}
def bbox(m):
    ys, xs = np.nonzero(m); return ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
def skyline(m, veg=None, x0=0):
    y0, y1, a, b = bbox(m); c = m[y0:y1, a:b]; h, w = c.shape; out = np.full(NB, np.nan)
    tops = np.array([np.argmax(c[:, x]) if c[:, x].any() else h for x in range(w)])
    vs = set(veg or [])
    for i in range(NB):
        xs = range(int(i * w / NB), max(int((i + 1) * w / NB), int(i * w / NB) + 1))
        if vs and sum((a + x) in vs for x in xs) >= 0.5 * len(xs): continue
        out[i] = 1 - min(tops[x] for x in xs) / h
    return out, h, w
def peaks(sk):
    from scipy.signal import find_peaks
    v = np.nan_to_num(sk, nan=0.0); p, pr = find_peaks(np.r_[0, v, 0], prominence=0.12)
    return [((i - 1 + 0.5) / NB, float(v[i - 1])) for i in p]
def compare(s, fit):
    rep = dict(fit={k: fit[k] for k in ("az", "el", "iou", "margin", "used")})
    ax = min(AX, key=lambda a: min(abs(fit["az"] - a), 360 - abs(fit["az"] - a))); off = min(abs(fit["az"] - ax), 360 - abs(fit["az"] - ax))
    rep["axis"] = AX[ax]; rep["az_off"] = off
    rep["comparable"] = bool(fit["used"] and off <= 20)
    rep["why"] = "ok" if rep["comparable"] else ("fit not used (ambiguous or IoU < 0.70)" if not fit["used"] else f"az {fit['az']} is {off} deg from the nearest panel axis (> 20)")
    pm = P.load_mask(s); vc = json.load(open(f"{HERE}/photo25_masks.json"))[s].get("veg_cols", [])
    sm = P.sheet_front(s, "right" if ax in (90, 270) else rep["axis"])
    if ax == 270: sm = sm[:, ::-1]
    psk, ph, pw = skyline(pm, vc); ssk, sh, sw = skyline(sm)
    keep = ~np.isnan(psk); ssk = np.where(keep, ssk, np.nan)
    pa = ph / math.cos(math.radians(fit["el"])) / pw; sa = sh / sw
    pp, sp = peaks(psk), peaks(ssk); dis = []
    if abs(pa / sa - 1) > 0.15: dis.append(f"aspect photo {pa:.3f} vs sheet {sa:.3f} ({pa / sa - 1:+.0%})")
    left = list(sp)
    for x, hgt in pp:
        if not left: dis.append(f"extra photo peak at x {x:.2f}"); continue
        j = min(range(len(left)), key=lambda i: abs(left[i][0] - x))
        if abs(left[j][0] - x) > 0.15: dis.append(f"extra photo peak at x {x:.2f}"); continue
        sx, shh = left.pop(j)
        if abs(sx - x) > 0.06: dis.append(f"peak x photo {x:.2f} vs sheet {sx:.2f}")
        if abs(shh - hgt) > 0.15: dis.append(f"peak h photo {hgt:.2f} vs sheet {shh:.2f}")
    dis += [f"sheet peak at x {x:.2f} missing in photo" for x, _ in left]
    rep.update(aspect=[round(pa, 3), round(sa, 3)], peaks_photo=[[round(a, 3), round(b, 3)] for a, b in pp],
               peaks_sheet=[[round(a, 3), round(b, 3)] for a, b in sp], bins_kept=int(keep.sum()),
               skyline_mad=round(float(np.nanmean(np.abs(psk - ssk))), 3), disagreements=dis)
    rep["eligible"] = bool(rep["comparable"] and ax == 0 and s in P.NEAR_FRONTAL and dis)
    rep["role"] = "correction candidate" if rep["eligible"] else ("report only" if rep["comparable"] else "not comparable (scoring only, 2c)")
    return rep
if __name__ == "__main__":
    fits = json.load(open(sys.argv[1] if len(sys.argv) > 1 else f"{HERE}/cam25_fit_A.json")); out = {}
    for s in P.SUBJECTS:
        out[s] = r = compare(s, fits[s]); print(s, json.dumps({k: r[k] for k in r if k != "fit"}))
    json.dump(out, open(f"{HERE}/photo25.json", "w"), indent=1)
