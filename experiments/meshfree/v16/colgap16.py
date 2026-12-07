"""how different do the v8 and P14 colourings LOOK on the same shape? mean dE between them over first-visible cells (4 views)"""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, json, numpy as np
sys.argv = ["x"]; exec(open(f"{MFROOT}/v16/shapecol16.py").read().split("F = ImageFont")[0])
from skimage import color as skc
out = {}
for s in ("fox", "tavern"):
    M = {k: load(p) for k, p in models(s).items()}; out[s] = {}
    for sh in ("v8", "P14"):
        o = M[sh][0]; ca = M[sh][1] if sh == "v8" else transfer(o, M["v8"][0], M["v8"][1]); cb = M[sh][1] if sh == "P14" else transfer(o, M["P14"][0], M["P14"][1])
        d = []; L = []
        for v in ("front", "right", "back", "left"):
            h, a = first_hit(o, ca, v); _, b = first_hit(o, cb, v); la = skc.rgb2lab(a / 255.); lb = skc.rgb2lab(b / 255.)
            d.append(np.linalg.norm(la - lb, axis=2)[h].mean()); L.append((la[h][:, 0].mean(), lb[h][:, 0].mean()))
        out[s][sh] = dict(dE_between=round(float(np.mean(d)), 1), L_v8col=round(float(np.mean([x[0] for x in L])), 1), L_p14col=round(float(np.mean([x[1] for x in L])), 1))
print(json.dumps(out, indent=1)); json.dump(out, open(f"{OUT}/colgap16.json", "w"), indent=1)
