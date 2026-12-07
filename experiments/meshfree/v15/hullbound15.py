import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, json
sys.path.insert(0, f"{MFROOT}/v15")
import h15
from h15 import *
res = {}
print("subject | Tripo | IoU(4-view visual hull, no depth) | IoU(+top view) | IoU(front,right only) | solid fill ratio hull/Tripo")
for s in ("castle", "tavern", "fox", "bus", "pagoda", "santorini_chapel", "onion_church", "panda"):
    A, _, _, _ = load(lib.SUBJECTS[s]["base"]); Af = ndimage.binary_fill_holes(A); W, H, D = A.shape
    Z = Af.any(2); X = Af.any(0); T = Af.any(1)       # Z[x,y] front/back silhouette, X[y,z] left/right, T[x,z] top
    hull = Z[:, :, None] & X[None, :, :]; hullT = hull & T[:, None, :]
    f = lambda a, b: float((a & b).sum() / max((a | b).sum(), 1))
    res[s] = dict(tripo=[W, H, D], iou4=round(f(Af, hull), 3), iou_top=round(f(Af, hullT), 3), fill=round(float(hull.sum() / Af.sum()), 2))
    print(s, res[s])
json.dump(res, open(f"{HERE}/hullbound15.json", "w"), indent=1)
