import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, json
sys.path.insert(0, f"{MFROOT}/v16"); sys.path.insert(0, f"{MFROOT}/v14")
import h16, hybrid14 as H14
VAR = {"P14": dict(grid="default", tips=False, animal_thin=False, rescue=True),
       "N16": dict(grid="sc", tips=True, animal_thin=True, rescue=True),
       "N16x": dict(grid="sc", tips=True, animal_thin=True, rescue=False),
       "SC": dict(grid="sc", tips=False, animal_thin=False, rescue=True),
       "TIPS": dict(grid="default", tips=True, animal_thin=False, rescue=True),
       "ATH": dict(grid="default", tips=False, animal_thin=True, rescue=True)}
vs = sys.argv[1].split(","); subs = sys.argv[2:] or ("castle", "tavern", "fox", "bus", "pagoda", "santorini_chapel", "onion_church", "panda")
mp = f"{MFROOT}/v16/run16.json"
import os; out = json.load(open(mp)) if os.path.exists(mp) else {}
for s in subs:
    views, a0, rho, _ = H14.select(s)
    for v in vs:
        h16.CFG.update(VAR[v]); r = h16.score(f"{v.lower()}_{s}", s, views, a0, rho); out[f"{v}_{s}"] = r
        print(v, s, {k: x for k, x in r.items() if k not in ("stages", "model")}, flush=True)
        json.dump(out, open(mp, "w"), indent=1, default=float)
