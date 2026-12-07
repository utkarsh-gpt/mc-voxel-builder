import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, json
sys.path.insert(0, f"{MFROOT}/v15")
import h15, hybrid14 as H14
from h15 import *
def proj_to(occ, shape, v, subvox):
    p = projections(occ)[v]; ys, xs = np.nonzero(p); p = p[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    return resize(p.astype(float), shape, order=0) > 0.5, p.shape
res = {}
for s in sys.argv[1:] or ("castle", "tavern", "fox", "bus", "pagoda", "santorini_chapel", "onion_church", "panda"):
    for var in ("v8", "P14"):
        if var == "v8": views, a0, rho = dict(lib.SUBJECTS[s]["views"]), None, None
        else: views, a0, rho, _ = H14.select(s)
        rep, stages, final, V, tr, st = h15.run(f"d{var.lower()}_{s}", s, views, a0, rho)
        cat = dict(covered=0, no_support=0, lost_blocks=0, lost_frag=0, total=0)
        for v in V:
            if v == "top": continue
            fin = st["clean"]; pfin, shp = proj_to(fin, (1, 1), v, False) if False else (None, None)
            p = projections(fin)[v]; ys, xs = np.nonzero(p); p = p[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
            m6, thin = thin_set(V[v]["mask"], p.shape)
            if not thin.sum(): continue
            def pr(occ): return proj_to(occ, m6.shape, v, False)[0]
            P_fin = resize(p.astype(float), m6.shape, order=0) > 0.5
            P_hull = pr(tr["hull"]); P_thin = pr(st["thin"])
            T = thin; miss = T & ~P_fin
            cat["total"] += int(T.sum()); cat["covered"] += int((T & P_fin).sum())
            cat["no_support"] += int((miss & ~P_hull).sum()); cat["lost_frag"] += int((miss & P_hull & P_thin).sum()); cat["lost_blocks"] += int((miss & P_hull & ~P_thin).sum())
        t = max(cat["total"], 1); res[f"{var}_{s}"] = {k: round(v / t, 3) for k, v in cat.items() if k != "total"} | {"thin_px": cat["total"]}
        print(var, s, res[f"{var}_{s}"], flush=True)
json.dump(res, open(f"{MFROOT}/v15/diag15.json", "w"), indent=1)
