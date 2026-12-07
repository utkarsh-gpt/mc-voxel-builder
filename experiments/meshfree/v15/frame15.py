import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, json
sys.path.insert(0, f"{MFROOT}/v15")
import h15, hybrid14 as H14
from h15 import *
RES = {}
for s in sys.argv[1:] or ("castle", "tavern", "fox", "bus", "pagoda", "santorini_chapel", "onion_church", "panda"):
    for var in ("v8", "P14"):
        if var == "v8": views, a0, rho = dict(lib.SUBJECTS[s]["views"]), None, None
        else: views, a0, rho, _ = H14.select(s)
        rep, stages, final, V, tr, st = h15.run(f"f{var.lower()}_{s}", s, views, a0, rho); W, H, D = rep["dims"]
        row = {"crop(final)": final["thin"]["thin"]}
        for k in ("base", "thin", "clean"): row[k] = frame_recall(V, st[k], rep["dims"])[0]
        ext = frame_recall(V, st["clean"], rep["dims"])[1]
        full = {v: (e[0] == 0 and e[1] == H and e[2] == 0 and e[3] == (W if v in ("front", "back") else D)) for v, e in ext.items()}
        row["fills_frame"] = all(full.values()); RES[f"{var}_{s}"] = row
        print(var, s, row, "bbox fills frame:", full, flush=True)

json.dump(RES, open(f"{MFROOT}/v15/frame15.json", "w"), indent=1, default=float)
