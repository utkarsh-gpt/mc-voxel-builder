import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, json
sys.path.insert(0, f"{MFROOT}/v15")
import h15
from h15 import *
from PIL import Image
K = 14
def ortho_views(A, C, s):
    W, H, D = A.shape; out = {}
    def img(front_ok, col2d, p):
        im = np.full(p.shape + (3,), 255, np.uint8); im[p] = col2d[p]; im = np.kron(im, np.ones((K, K, 1), np.uint8))
        m = int(0.05 * max(im.shape[:2])); return Image.fromarray(np.pad(im, ((m, m), (m, m), (0, 0)), constant_values=255))
    zi = np.where(A, np.arange(D)[None, None, :], -1).max(2); zj = np.where(A, np.arange(D)[None, None, :], D).min(2)
    xi = np.where(A, np.arange(W)[:, None, None], -1).max(0); xj = np.where(A, np.arange(W)[:, None, None], W).min(0)
    P = projections(A)
    fc = np.zeros((W, H, 3), np.uint8); bc = fc.copy()
    for x in range(W):
        for y in range(H):
            if A[x, y].any(): fc[x, y] = C[x, y, zi[x, y]]; bc[x, y] = C[x, y, zj[x, y]]
    rc = np.zeros((H, D, 3), np.uint8); lc = rc.copy()
    for y in range(H):
        for z in range(D):
            if A[:, y, z].any(): rc[y, z] = C[xi[y, z], y, z]; lc[y, z] = C[xj[y, z], y, z]
    cols = {"front": fc.transpose(1, 0, 2)[::-1], "back": bc.transpose(1, 0, 2)[::-1, ::-1], "right": rc[::-1, ::-1], "left": lc[::-1]}
    for v in ("front", "right", "back", "left"):
        p = P[v]; out[v] = f"{HERE}/perfect/{s}_{v}.png"; img(True, cols[v], p).save(out[v])
    return out
rows = {}
for s in sys.argv[1:] or ("castle", "tavern", "fox", "bus", "pagoda", "santorini_chapel", "onion_church", "panda"):
    A, C, _, _ = load(lib.SUBJECTS[s]["base"]); views = ortho_views(A, C, s)
    for tag, cfg in (("default", {}), ("thin20", {"cell_thin": 0.2})):
        h15.MODE.update({"depth": "default", "frag": "default", "cell": 0.35, "cell_thin": None}); h15.MODE.update(cfg)
        rep, stages, final, V, tr, st = h15.run(f"perf{tag}_{s}", s, views); od = f"{HERE}/results/perf{tag}_{s}__V8"
        Bm, _, _, _ = load(f"{od}/model.json"); fr = frame_recall(V, st["clean"], rep["dims"])[0]
        rows[f"{tag}_{s}"] = dict(tripo=list(A.shape), dims=rep["dims"], frame=fr, match_own=final["thin"]["match"], iou=round(norm_iou(A, Bm)[0], 3), clean=rep["cleanliness"]["score"], stages=[(a, c["thin"]) for a, b, c in stages])
        print(tag, s, {k: v for k, v in rows[f"{tag}_{s}"].items() if k != "stages"}, flush=True)
json.dump(rows, open(f"{HERE}/perfect15.json", "w"), indent=1, default=float)
