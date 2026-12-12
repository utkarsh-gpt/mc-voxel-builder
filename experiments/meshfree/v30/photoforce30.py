"""round 30 diagnostic (owner 2026-12-12: "see s_photo only in other structures to see what it does"): N26_PHOTO's hull cut
FORCED onto every build that has a photo, skipping round 26's eligibility gate (comparable camera + front axis + near-frontal).
Never a default: it is read only when N26_PHOTO=1 AND N30_PHOTO_FORCE=1 (v26/photo26.adjust).
Rules fixed before any forced build was looked at:
  mask    the 5 photo builds: their accepted v25 mask (cache/mask_<s>.png) and veg_cols (photo25_masks.json), unchanged.
          the 7 Wonders: photo25.mask run unchanged on wonders/inputs/<s>_photo.jpg (the photo as sent to NB2) against the
          Wonders front panel; the accepted mask if photo25 accepts one, else the isnet mask (logged as "not accepted").
          (cv2 was missing from the local venv; opencv-python-headless installed 2026-12-12 so photo25 runs unchanged.)
  nudge   only part (c), the hull cut, exactly as photo26.plan_nudge computes it (64 bins, skyline + use); k = 1, xmap none
          (parts a/b need the camera fit, which the gate is about). Robarts' real nudge has k = 1 and no xmap, so forced
          Robarts must equal P31 Robarts byte for byte (sanity check).
  output  v30/cache/nudge30_force.json, v30/cache/mask_<wonder>.png (git-ignored).
    python photoforce30.py masks      (Wonders masks; rembg isnet, $0)
    python photoforce30.py plan       (nudge30_force.json for all 12)"""
import os, sys, json
import numpy as np
from PIL import Image, ImageOps
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE); W = f"{E}/wonders"
for p in (f"{E}/v25", f"{E}/v19", f"{E}/v2", f"{E}/scripts"):
    if p not in sys.path: sys.path.insert(0, p)
PHOTO5 = ("st_james", "university_college", "robarts", "mississauga_ss", "cathedral")
WONDERS = ("great_wall", "petra", "christ_redeemer", "machu_picchu", "chichen_itza", "colosseum", "taj_mahal")
C = f"{HERE}/cache"; os.makedirs(C, exist_ok=True)

def masks():
    import photo25, lib
    rep = {}
    for s in WONDERS:
        im = ImageOps.exif_transpose(Image.open(f"{W}/inputs/{s}_photo.jpg")).convert("RGB"); im.thumbnail((photo25.SIDE, photo25.SIDE))
        photo25.photo = lambda _s, im=im: im
        photo25.sheet_front = lambda _s, panel="front", s=s: lib.load_view(f"{W}/views/o5_{s}/{panel}.png")["mask"]
        photo25.photo_path = lambda _s, s=s: f"{W}/inputs/{s}_photo.jpg"
        h0 = photo25.HERE; photo25.HERE = HERE
        try: out, r = photo25.mask(s, save=True)
        finally: photo25.HERE = h0
        if out is None:
            out = np.asarray(Image.open(f"{C}/isnet_{s}.png")) > 127; r["forced_stage"] = "isnet (not accepted)"
            Image.fromarray(out.astype(np.uint8) * 255).save(f"{C}/mask_{s}.png")
        else: r["forced_stage"] = r["stage"]
        rep[s] = r; print(s, r["forced_stage"], r.get("isnet", {}).get("why"), r.get("grabcut", {}).get("why"), flush=True)
    json.dump(rep, open(f"{C}/masks30.json", "w"), indent=1, default=float)

def hull(pm, vc):
    """photo26.plan_nudge part (c), copied unchanged"""
    ys, xs = np.nonzero(pm); y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1; c = pm[y0:y1, x0:x1]; h, w = c.shape
    sky, use = [], []
    for i in range(64):
        cols = range(int(i * w / 64), max(int((i + 1) * w / 64), int(i * w / 64) + 1)); top = h; bot = -1; veg = 0
        for x in cols:
            r_ = np.nonzero(c[:, x])[0]
            if len(r_): top = min(top, r_[0]); bot = max(bot, r_[-1])
            veg += (x0 + x) in vc
        sky.append(round(1 - top / h, 4) if bot >= 0 else 0.0); use.append(bool(bot >= 0 and (bot - top + 1) / h >= 0.30 and veg < 0.5 * len(cols)))
    return sky, use

def plan():
    out = {}; v25 = json.load(open(f"{E}/v25/photo25_masks.json")); wm = json.load(open(f"{C}/masks30.json"))
    for s in PHOTO5 + WONDERS:
        if s in PHOTO5: pm = np.asarray(Image.open(f"{E}/v25/cache/mask_{s}.png")) > 127; vc = set(v25[s].get("veg_cols", []))
        else: pm = np.asarray(Image.open(f"{C}/mask_{s}.png")) > 127; vc = set(wm[s].get("veg_cols", []))
        sky, use = hull(pm, vc); out[s] = dict(eligible=True, role="FORCED (round 30 diagnostic)", k=1.0, xmap=None, skyline=sky, use=use)
        print(s, "bins used", sum(use), flush=True)
    json.dump(out, open(f"{C}/nudge30_force.json", "w"), indent=1)

if __name__ == "__main__":
    {"masks": masks, "plan": plan}[sys.argv[1]]()
