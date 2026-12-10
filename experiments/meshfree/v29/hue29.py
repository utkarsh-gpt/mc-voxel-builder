"""round 29, fix 4 (N29_HUE): hue/chroma-aware base-block choice in palette27.plan (rule R3). Default OFF while testing.
Rule written BEFORE any N29_HUE build was scored (pre-registration).
Per palette group: target t = OKLab L of the listed colour, chroma plane (a, b) of whichever of {listed, mat19 drawn (sheet)} has more
chroma. When C_t >= 0.015: cost(i) = dE(i, t) + WH * w * 100 * |ab_i - ab_t|, WH = 2, w = min(1, C_t / 0.03), over palette27's own
candidates of the named block's kind (same pool as today). The named block is kept iff cost(named) <= min cost + KEEP (KEEP = 2.0)
and dE(named) <= NAMED_DE; otherwise the cheapest candidate is the base. C_t < 0.015: palette27 unchanged. Ramps / salt unchanged
(they follow the base's own chroma / hue).
Criteria (vs BASE29; truth29 build dE to photo, score27, by eye): C1 UC build dE_w down >= 1.0 or chroma up to >= 0.010 and warmer by
eye; C2 cathedral, Robarts, Mississauga, St James dE_w not up > 0.5 and by eye no worse; C3 small builds no visible regression.
Default-on iff C1-C3."""
import numpy as np
WH, KEEP, CMIN = 2.0, 2.0, 0.015
LOG = []
def choose(P, T, mats, lead, drawn_lab, cand, nb, kind, face, listed):
    from skimage.color import lab2rgb
    dr = P.rgb_to_ok((np.clip(lab2rgb(np.array([[drawn_lab]], float)), 0, 1)[0, 0] * 255).round().astype(int)) if drawn_lab is not None else listed
    t = np.array(listed, float).copy(); src = "listed"
    if P.chroma(dr) > P.chroma(t): t[1:] = np.array(dr, float)[1:]; src = "drawn"
    Ct = P.chroma(t)
    if Ct < CMIN: return None
    w = min(1.0, Ct / 0.03); k = kind(nb); pool = [i for i in cand if kind(i) == k] or cand
    ok = lambda i: np.array(T[i]["ok_" + face], float)
    cost = lambda i: 100 * np.linalg.norm(ok(i) - t) + WH * w * 100 * np.linalg.norm(ok(i)[1:] - t[1:])
    best = min(pool, key=cost)
    if nb in pool and cost(nb) <= cost(best) + KEEP and 100 * np.linalg.norm(ok(nb) - t) <= P.NAMED_DE: base, why = nb, "named (n29 hue: close)"
    else: base, why = best, f"n29 hue: {best} (cost {cost(best):.1f} vs named {cost(nb) if nb in T else float('nan'):.1f}, target {src} C {Ct:.3f})"
    LOG.append(dict(mat=mats[lead]["name"], named=nb, base=base, why=why)); print("n29 hue", mats[lead]["name"], nb, "->", base, why, flush=True)
    return base, why
def install(P): P.BHOOK = choose
