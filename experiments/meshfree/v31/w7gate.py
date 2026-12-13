"""round 31 W7 step 1 (read-only, $0): where WOULD N29_CAST=2 fire?
For each of the 12 subjects with a photo cutout (5 photo builds: v25/cache/mask_<s>.png; 7 Wonders: v30/cache/mask_<s>.png on
wonders/inputs/<s>_photo.jpg, the same pixels the W6 trace used) print cast29's own parameters, computed exactly as cast29.params:
g = clip(1 + K (C_photo / C_sheet - 1), 0.8, 1.8) on the front panel; v2 fires only when g >= G2 = 1.25, and never darkens.
Also prints the median OKLab of photo and sheet so the direction of each drift is visible. Writes v31/w7_gate.json."""
import os, sys, json
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); MF = os.path.dirname(HERE)
for p in (f"{MF}/v2", f"{MF}/v25", f"{MF}/v27", f"{MF}/v29"): sys.path.insert(0, p)
import truth29 as T, lib
from cast29 import K, AB, LMAX, G2
PHOTO = ("st_james", "university_college", "robarts", "mississauga_ss", "cathedral")
WOND = ("petra", "chichen_itza", "great_wall", "taj_mahal", "christ_redeemer", "machu_picchu", "colosseum")

def photo_px(s):
    if s in PHOTO: return T.photo_px(s)
    ph = Image.open(f"{MF}/wonders/inputs/{s}_photo.jpg").convert("RGB"); mk = Image.open(f"{MF}/v30/cache/mask_{s}.png").convert("L")
    ph = np.asarray(ph); mk = np.asarray(mk.resize((ph.shape[1], ph.shape[0]), Image.NEAREST)) > 127
    return T.oklab(ph[mk].reshape(-1, 3))

def one(s):
    vd = f"{MF}/v19/views" if s in PHOTO else f"{MF}/wonders/views"
    P = photo_px(s); V = lib.load_view(f"{vd}/o5_{s}/front.png"); S = T.oklab(V["rgb"][..., :3][V["mask"] & ~V["holes"]].reshape(-1, 3))
    CP, CS = np.hypot(P[:, 1], P[:, 2]).mean(), np.hypot(S[:, 1], S[:, 2]).mean(); g = float(np.clip(1 + K * (CP / max(CS, 1e-4) - 1), 0.8, 1.8))
    mP, mS = np.median(P, 0), np.median(S, 0)
    return dict(g=round(g, 3), fires=g >= G2, ratio=round(float(CP / max(CS, 1e-4)), 2), C_photo=round(float(CP), 4), C_sheet=round(float(CS), 4),
                L_photo=round(float(mP[0]), 3), L_sheet=round(float(mS[0]), 3),
                da=round(float(np.clip(K * (mP[1] - g * mS[1]), -AB, AB)), 4), db=round(float(np.clip(K * (mP[2] - g * mS[2]), -AB, AB)), 4),
                dL=round(float(np.clip(K * (mP[0] - mS[0]), -LMAX, LMAX)), 4))

if __name__ == "__main__":
    R = {}
    for s in PHOTO + WOND:
        R[s] = one(s); r = R[s]
        print(f"{s:20s} g={r['g']:.3f} fires={str(r['fires']):5s} C photo/sheet={r['C_photo']:.3f}/{r['C_sheet']:.3f} L photo/sheet={r['L_photo']:.2f}/{r['L_sheet']:.2f} da={r['da']:+.3f} db={r['db']:+.3f} dL={r['dL']:+.3f}", flush=True)
    json.dump(R, open(f"{HERE}/w7_gate.json", "w"), indent=1)
