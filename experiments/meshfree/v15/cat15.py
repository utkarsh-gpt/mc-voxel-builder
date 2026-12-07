import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, json
sys.path.insert(0, f"{MFROOT}/v15")
import h15, hybrid14 as H14
from h15 import *
out = {}
for s in sys.argv[1:] or ("castle", "tavern", "fox", "bus", "pagoda", "santorini_chapel", "onion_church", "panda"):
    for var in ("v8", "P14"):
        if var == "v8": views, a0, rho = dict(lib.SUBJECTS[s]["views"]), None, None
        else: views, a0, rho, _ = H14.select(s)
        rep, stages, final, V, tr, st = h15.run(f"c{var.lower()}_{s}", s, views, a0, rho); W, H, D = rep["dims"]; fin = st["clean"]
        hullb = tr["hull"].reshape(W, R, H, R, D, R).any((1, 3, 5)); P = projections(fin); PH = projections(hullb)
        c = dict(covered=0, subblock=0, no_support=0, lost=0); tot = 0
        for v in V:
            if v == "top": continue
            shape = (H, W if v in ("front", "back") else D); m = V[v]["mask"]; m6, thin = thin_set(m, shape)
            if not thin.sum(): continue
            cell = lib.rs(m, shape, 0.35)                                   # block cells the pipeline considers silhouette
            up = lambda a: np.kron(a.astype(np.uint8), np.ones((6, 6), np.uint8)).astype(bool)
            pf, ph, ce = up(P[v]), up(PH[v]), up(cell)
            tot += int(thin.sum()); c["covered"] += int((thin & pf).sum()); miss = thin & ~pf
            c["subblock"] += int((miss & ~ce).sum()); c["no_support"] += int((miss & ce & ~ph).sum()); c["lost"] += int((miss & ce & ph).sum())
        out[f"{var}_{s}"] = {k: round(v / max(tot, 1), 3) for k, v in c.items()} | {"thin_px": tot}; print(var, s, out[f"{var}_{s}"], flush=True)
json.dump(out, open(f"{MFROOT}/v15/cat15.json", "w"), indent=1)
