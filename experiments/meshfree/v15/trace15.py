import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, json
sys.path.insert(0, f"{MFROOT}/v15")
import h15, hybrid14 as H14
E = h15.E; import numpy as np
OUT = {}
subs = sys.argv[1:] or ("castle", "tavern", "fox", "bus", "pagoda", "santorini_chapel", "onion_church", "panda")
for s in subs:
    for var in ("v8", "P14"):
        if var == "v8": views, a0, rho = dict(h15.lib.SUBJECTS[s]["views"]), None, None
        else: views, a0, rho, _ = H14.select(s)
        rep, stages, final, V, tr, st = h15.run(f"{var.lower()}t_{s}", s, views, a0, rho)
        OUT[f"{var}_{s}"] = {"dims": rep["dims"], "stages": [(a, b, c) for a, b, c in stages], "final_own": final["thin"], "final_orig": final["orig"]["thin_recall"], "match_orig": final["orig"]["drawing_match"]}
        print(var, s, rep["dims"], [(a[:22], c["thin"]) for a, b, c in stages], "FINAL own", final["thin"]["thin"], "orig", final["orig"]["thin_recall"], flush=True)
json.dump(OUT, open(f"{E}/v15/trace15.json", "w"), indent=1, default=float)
