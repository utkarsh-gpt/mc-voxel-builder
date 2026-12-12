"""round 31: how much of a build's inside can you reach from outside? (measure only)
inside = the air cells of model A that are NOT 6-connected to the grid edge (the sealed hollow; the grid is padded by one cell so
air at the border counts as outside). reachable = the share of those same cells that are 6-connected to outside air in model B.
    python inside31.py <runA> <runB> [names...]   -> table; runs are v29/runs/<tag>"""
import os, sys, json
import numpy as np
from scipy import ndimage
HERE = os.path.dirname(os.path.abspath(__file__)); RUNS = f"{os.path.dirname(HERE)}/v29/runs"
def occ(p):
    d = json.load(open(p)); o = np.zeros(d["size"], bool)
    for v in d["voxels"]:
        if v["x"] < o.shape[0] and v["y"] < o.shape[1] and v["z"] < o.shape[2]: o[v["x"], v["y"], v["z"]] = True
    return o
def outside(o):
    a = np.pad(~o, 1, constant_values=True); lab, _ = ndimage.label(a); return (lab == lab[0, 0, 0])[1:-1, 1:-1, 1:-1]
def measure(pa, pb):
    A, B = occ(pa), occ(pb); ins = ~A & ~outside(A)
    if A.shape != B.shape: return dict(inside=int(ins.sum()), reachable=None)
    r = ins & outside(B)
    return dict(inside=int(ins.sum()), reachable=int(r.sum()), share=round(float(r.sum() / max(ins.sum(), 1)), 3), blocks_a=int(A.sum()), blocks_b=int(B.sum()))
if __name__ == "__main__":
    a, b = sys.argv[1:3]; names = sys.argv[3:] or sorted(os.listdir(f"{RUNS}/{a}/models")); out = {}
    for n in names:
        out[n] = measure(f"{RUNS}/{a}/models/{n}/model.json", f"{RUNS}/{b}/models/{n}/model.json"); print(n, out[n], flush=True)
    json.dump(out, open(f"{HERE}/inside31_{a}_{b}.json", "w"), indent=1)
