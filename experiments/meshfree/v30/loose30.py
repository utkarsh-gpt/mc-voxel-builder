"""round 30 B4: floating loose parts are removed from the finished model (default ON; N30_LOOSE=0 turns it off).

Bug: stages after the hull (features, relief, spires, roofs) can leave small parts that touch nothing: the onion church's gate-dome
bits float over the front (13 cells at y 18-19, exported as a second piece), the Taj Mahal exports as 4 pieces (thin slabs above
the roof). In Minecraft such a part hangs in the air.

Rules (pre-registered 2026-12-11, before any build was scored with them):
  L1 a piece is a 26-connected component of the finished model's cells (every block: full, slab, pane, stair, ...).
  L2 the largest piece is always kept. A piece whose lowest cell is on the model's ground row (its lowest y) stands, and is always kept (a free-standing tower is real:
     the castle's corner tower stands 1 block away from the keep).
  L3 a piece that does not reach the ground floats. It is removed when it has at most max(27, 0.5% of the model's cells) cells.
  L4 a larger floating piece is kept and reported (a big part with no support is a shape problem, not debris).
  It runs last, on the finished model dict (after every to_model_json wrapper), so palette entries keep their keys; counts are
  recomputed and entries left with no cells are dropped.
Criteria: C1 every default build that is one piece today stays byte-identical; C2 onion church 2 -> 1 piece, castle keeps its
standing tower; C3 Taj Mahal fewer pieces (needs the data bundle); C4 by eye nothing visible is lost apart from the floating bits.
"""
import os
import numpy as np
from scipy import ndimage

LIMIT_SHARE, LIMIT_MIN = 0.005, 27
LOG = {}


def on():
    return os.environ.get("N30_LOOSE", "1").strip().lower() not in ("0", "false", "off", "no")


def prune(d):
    """-> d with floating loose pieces removed (in place); LOG['last'] has what was done"""
    vox = d["voxels"]; W, H, D = d["size"]
    if not vox: return d
    xyz = np.array([(v["x"], v["y"], v["z"]) for v in vox]); occ = np.zeros((W, H, D), bool); occ[tuple(xyz.T)] = True
    lb, n = ndimage.label(occ, np.ones((3, 3, 3)))
    rep = dict(pieces=int(n), removed=[], kept_floating=[])
    if n > 1:
        idx = lb[tuple(xyz.T)]; size = np.bincount(idx, minlength=n + 1); low = np.full(n + 1, H); np.minimum.at(low, idx, xyz[:, 1])
        limit = max(LIMIT_MIN, int(LIMIT_SHARE * len(vox))); drop = set(); ground = int(xyz[:, 1].min()); main = int(np.argmax(size[1:])) + 1
        for k in range(1, n + 1):
            if k == main or low[k] == ground: continue
            sel = idx == k; box = [int(q) for q in (*xyz[sel].min(0), *xyz[sel].max(0))]
            if size[k] <= limit: drop.add(k); rep["removed"].append(dict(cells=int(size[k]), box=box))
            else: rep["kept_floating"].append(dict(cells=int(size[k]), box=box))
        if drop:
            keep = ~np.isin(idx, list(drop)); d["voxels"] = [v for v, k in zip(vox, keep) if k]
            cnt = {}
            for v in d["voxels"]: cnt[v["b"]] = cnt.get(v["b"], 0) + 1
            d["palette"] = {k: dict(p, count=cnt[k]) for k, p in d["palette"].items() if k in cnt}
            rep["pieces"] = int(n - len(drop))
    LOG["last"] = rep
    return d


def install(lib):
    if not on() or getattr(lib.to_model_json, "_loose30", False): return
    prev = lib.to_model_json

    def to_model_json(B, blk, ids, name):
        d = prev(B, blk, ids, name); prune(d)
        r = LOG["last"]
        if r["removed"] or r["kept_floating"]: print("loose30:", name, r, flush=True)
        return d
    to_model_json._loose30 = True
    lib.to_model_json = to_model_json
