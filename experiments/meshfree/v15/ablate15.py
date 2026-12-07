import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, json
sys.path.insert(0, f"{MFROOT}/v15")
import h15, hybrid14 as H14
from h15 import *
mode = sys.argv[1]; subs = sys.argv[2:] or ("castle", "tavern", "fox", "bus", "pagoda", "santorini_chapel", "onion_church", "panda")
cfg = {"default": {}, "rescue": {"frag": "rescue"}, "cell20": {"cell": 0.2}, "cell20rescue": {"cell": 0.2, "frag": "rescue"}, "cell25rescue": {"cell": 0.25, "frag": "rescue"}, "cell25": {"cell": 0.25}, "thin20": {"cell_thin": 0.2}, "thin15": {"cell_thin": 0.15}, "off": {"depth": "off"}, "protect": {"depth": "protect"}}[mode]
h15.MODE.update(cfg)
B = json.load(open(f"{E}/v14/baseline14.json")); out = {}
for s in subs:
    views, a0, rho, _ = H14.select(s)
    nm = f"p15{mode}_{s}"
    rep, stages, final, V, tr, st = h15.run(nm, s, views, a0, rho)
    od = f"{E}/v15/results/{nm}__V8"; Bm, _, _, _ = load(f"{od}/model.json"); A, _, _, _ = load(lib.SUBJECTS[s]["base"]); C = rep["checks"]
    out[s] = dict(dims=rep["dims"], frame=frame_recall(V, st['clean'], rep['dims'])[0], thin_own=final["thin"]["thin"], match_own=final["thin"]["match"], thin_orig=final["orig"]["thin_recall"], match_orig=final["orig"]["drawing_match"], iou=round(norm_iou(A, Bm)[0], 3),
                  ghost=round(100 * C["a_ghost_grid"]["value"], 1), clean=rep["cleanliness"]["score"], blocks=rep["audit"]["blocks"], model=f"{od}/model.json", stages=[(a, c["thin"]) for a, b, c in stages])
    print(mode, s, {k: v for k, v in out[s].items() if k not in ("stages", "model")}, flush=True)
json.dump(out, open(f"{E}/v15/ablate_{mode}.json", "w"), indent=1, default=float)
