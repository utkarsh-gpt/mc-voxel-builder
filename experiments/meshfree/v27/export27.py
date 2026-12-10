"""round 27 exports: python export27.py <tag ...> -> export27/<s>_<tag>.litematic/.schem for the 5 large builds (A2 from v26),
each read back with v24/state24.check (N24_STATE=1). Files are NOT committed."""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE)
os.environ.setdefault("N24_STATE", "1"); sys.path[:0] = [E, f"{E}/v24"]
from bloxy_pipeline import mc_render
import state24
from render27 import mp, LARGE
os.makedirs(f"{HERE}/export27", exist_ok=True); res = {}
for t in sys.argv[1:]:
    for s in LARGE:
        p = mp(t, f"m18_{s}"); mc_render.export(p, f"{HERE}/export27/{s}_{t}"); c = state24.check(p)
        res[f"{s}_{t}"] = {k: (v.get("exact") if isinstance(v, dict) else v) for k, v in c.items()}; print(s, t, res[f"{s}_{t}"], flush=True)
json.dump(res, open(f"{HERE}/export27/check27.json", "w"), indent=1)
