"""round 29, fix 3 (N29_CAST): per-sheet colour correction toward the photo, applied to the photo builds' panels as they are loaded
(lib.load_view wrapped), i.e. before mat19 / feat17 / palette27 see any colour. Default OFF while testing (now default ON as =2, see the end of this docstring).
Rules written BEFORE any N29_CAST build was scored (pre-registration).

Evidence (v29/truth29.py on BASE29, cache/truth29_BASE29.json; OKLab, dE x100): UC's sheet is close to its photo (weighted per-material
dE 3.2; sheet chroma 0.016 vs photo 0.033, L -0.045). The build is where it goes grey (dE 8.3, chroma 0.006, hue -105 deg): the drift is
half a sheet cast (chroma halved) and half block choice. This switch tests only the sheet-cast half.

Rule (per photo build s in SUBS whose v25 photo cutout exists; small builds, st_james_S and every non-photo build untouched):
  photo P = photo25.photo(s) inside v25 cache/mask_<s>.png; sheet S = the front panel inside lib.load_view's mask minus holes (unwrapped).
  g  = clip(1 + K * (C_P / C_S - 1), 0.8, 1.8)                          C = mean OKLab chroma
  da = clip(K * (med a_P - g * med a_S), -AB, AB), db likewise          gray-world style shift, limited strength
  dL = clip(K * (med L_P - med L_S), -LMAX, LMAX)
  every object pixel (mask) of every panel of s: a, b <- g * (a, b) + (da, db); L <- L + dL. Background pixels unchanged.
  K = 0.75, AB = 0.02, LMAX = 0.06. Parameters logged to v29/cache/cast29.json.
Pre-registered criteria (vs BASE29, truth29 build numbers + score27 + by eye):
  C1 UC: build weighted per-material dE to photo drops by >= 1.0 AND build mean chroma rises to >= 0.010, and by eye warmer.
  C2 cathedral, Robarts, Mississauga: build weighted dE to photo not up by > 0.5, and by eye no worse. St James reported (its photo is a
     different, darker daylight shot than its sheet's input, so its photo numbers are confounded).
  C3 score27 colour guard not down by > 0.03 on any photo build; small builds byte-identical.
  Default-on iff C1, C2 and C3 all hold.
AMENDMENT v2 (N29_CAST=2), written 2026-12-10 ~11:25 EST AFTER v1 (cycle CAST29) was scored, so flagged post-hoc: v1 warmed UC but
greyed St James and the Mississauga dome (both sheets are MORE saturated / lighter than their photos, so v1 desaturated and darkened
them). v2 corrects only a sheet that is clearly duller than its photo: applied only when g >= G2 = 1.25 (C_photo / C_sheet >= 1.33),
and never darkens (dL = max(dL, 0)). Same K / AB / LMAX and criteria C1-C3.
AMENDMENT W7 (round 31, written 2026-12-13 BEFORE any Wonders build with CAST; scope only, the rule itself is unchanged):
  v2 also applies to the 7 Wonders (WOND). Their photo = wonders/inputs/<s>_photo.jpg inside v30/cache/mask_<s>.png (the cutout the
  W6 trace used), resized to the photo; their sheet = wonders/views/o5_<s>/front.png. The 5 photo builds keep exactly their old
  inputs. Gate values before building (v31/w7gate.py -> v31/w7_gate.json): fires on university_college, chichen_itza, taj_mahal,
  machu_picchu, colosseum; not on st_james, robarts, mississauga_ss, cathedral, petra, great_wall, christ_redeemer (g 1.18).
  Known before building: Taj / Christ / Machu sheets are much LIGHTER than their photos (L 0.85 / 0.84 / 0.72 vs 0.66 / 0.52 / 0.46);
  v2 never darkens, so for those only the chroma / a-b part acts.
  Criteria (PLAN W7, pre-registered): every build's weighted per-material dE to its photo (truth29 metric, k=3; v31/w7score.py)
  not up by > 0.5 vs the same build without CAST, and none judged "wildly" recoloured by eye (overview + crops of every build it
  fires on); builds where it does not fire byte-identical. Reported, not gating: the dE change on Taj and Machu (W6 targets).
  Default stays off unless the owner picks it.
DEFAULT ON (owner, 2026-12-14, after the W7 result): N29_CAST unset = 2; N29_CAST=0 turns it off."""
import os, sys, re, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE)
SUBS = ("st_james", "university_college", "robarts", "mississauga_ss", "cathedral")
K, AB, LMAX = 0.75, 0.02, 0.06
V2 = os.environ.get("N29_CAST", "2").strip() == "2"; G2 = 1.25
if os.environ.get("N29_CAST", "2").strip() not in ("", "0", "2"): raise SystemExit("N29_CAST: only =2 exists (v1 rejected in round 29, removed in round 30 W4)")
WOND = ("petra", "chichen_itza", "great_wall", "taj_mahal", "christ_redeemer", "machu_picchu", "colosseum")   # amendment W7
PAR = {}; RX = re.compile(r"/views/o5_([a-z_]+?)/(front|right|back|left|top)\.png$")
def _wonder_px(s, T):
    from PIL import Image
    pp, mp = f"{E}/wonders/inputs/{s}_photo.jpg", f"{E}/v30/cache/mask_{s}.png"
    if not (os.path.exists(pp) and os.path.exists(mp)): return None
    ph = np.asarray(Image.open(pp).convert("RGB")); mk = np.asarray(Image.open(mp).convert("L").resize((ph.shape[1], ph.shape[0]), Image.NEAREST)) > 127
    return T.oklab(ph[mk].reshape(-1, 3))
def params(s, lv0):
    if s in PAR: return PAR[s]
    sys.path.insert(0, HERE); import truth29 as T
    P = T.photo_px(s) if s in SUBS else _wonder_px(s, T); p = None
    if P is not None:
        V = lv0(f"{E}/v19/views/o5_{s}/front.png" if s in SUBS else f"{E}/wonders/views/o5_{s}/front.png"); S = T.oklab(V["rgb"][..., :3][V["mask"] & ~V["holes"]].reshape(-1, 3))
        CP, CS = np.hypot(P[:, 1], P[:, 2]).mean(), np.hypot(S[:, 1], S[:, 2]).mean(); g = float(np.clip(1 + K * (CP / max(CS, 1e-4) - 1), 0.8, 1.8))
        mP, mS = np.median(P, 0), np.median(S, 0)
        p = dict(g=round(g, 3), da=round(float(np.clip(K * (mP[1] - g * mS[1]), -AB, AB)), 4), db=round(float(np.clip(K * (mP[2] - g * mS[2]), -AB, AB)), 4), dL=round(float(np.clip(K * (mP[0] - mS[0]), -LMAX, LMAX)), 4),
                 C_photo=round(float(CP), 4), C_sheet=round(float(CS), 4))
    PAR[s] = p; os.makedirs(f"{HERE}/cache", exist_ok=True); json.dump(PAR, open(f"{HERE}/cache/cast29.json", "w"), indent=1); print("n29 cast", s, p, flush=True); return p
def install(lib):
    lv0 = lib.load_view
    def lv(path, *a, **k):
        V = lv0(path, *a, **k); m = RX.search(str(path).replace("\\", "/"))
        if not m or m.group(1) not in SUBS + WOND: return V
        p = params(m.group(1), lv0)
        if not p: return V
        if V2:
            if p["g"] < G2: return V
            p = dict(p, dL=max(p["dL"], 0.0))
        sys.path.insert(0, HERE); import truth29 as T
        V = dict(V); rgb = V["rgb"].copy(); msk = V["mask"]; px = rgb[..., :3][msk]
        L = T.oklab(px.reshape(-1, 3)); L[:, 1:] = L[:, 1:] * p["g"] + np.array([p["da"], p["db"]]); L[:, 0] = L[:, 0] + p["dL"]
        rgb[..., :3][msk] = T.from_oklab(L); V["rgb"] = rgb
        for k2 in ("lab",): V.pop(k2, None)
        return V
    lib.load_view = lv
