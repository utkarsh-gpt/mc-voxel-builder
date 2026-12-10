"""round 27 shared helpers (no rules here): OKLab conversion, the Stage 0 table, block id -> its full base block, model loading."""
import json, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE)
from table27 import rgb_to_ok, ok_to_rgb, lin_to_ok, ok_to_lin
_T = {}
def t27():
    if "t" not in _T: _T["t"] = json.load(open(f"{HERE}/cache/blocks27.json"))["blocks"]
    return _T["t"]
def bj():
    if "b" not in _T: _T["b"] = {b["id"]: b for b in json.load(open(f"{E}/data/blocks.json"))["blocks"]}
    return _T["b"]
def _tk(b): return tuple(sorted((k, (v[0] if isinstance(v, list) else v)) for k, v in (b.get("textures") or {}).items() if k in ("side",)))
def base_of(bid):
    """full block with the same side texture (stairs/slab/wall forms), else name rules, else the id itself"""
    c = _T.setdefault("base", {})
    if bid in c: return c[bid]
    T = t27(); B = bj(); out = bid
    if bid not in T:
        b = B.get(bid)
        if b and (b.get("stairs") or {}).get("source_block") in T: out = b["stairs"]["source_block"]
        elif b:
            k = _tk(b); cand = [i for i, x in B.items() if x.get("shape") == "full_block" and i in T and _tk(x) == k]
            if cand: out = min(cand, key=len)
        if out == bid:
            for suf in ("_stairs", "_slab", "_wall", "_fence_gate", "_fence", "_trapdoor", "_pane", "_bars"):
                if bid.endswith(suf):
                    s = bid[: -len(suf)]
                    for c2 in (s, s + "s", s + "_planks", s.replace("_brick", "_bricks"), s.replace("_tile", "_tiles")):
                        if c2 in T: out = c2; break
                    break
    c[bid] = out; return out
def is_glass(bid): return "glass" in bid
def ok_of(bid, face="side"):
    """OKLab of a block (its base), None for glass / unknown"""
    if is_glass(bid): return None
    b = t27().get(base_of(bid))
    return None if b is None else np.array(b["ok_" + face], float)
def load_model(path):
    d = json.load(open(path)); W, H, D = d["size"]; keys = list(d["palette"]); ix = {k: i for i, k in enumerate(keys)}
    A = np.full((W, H, D), -1, int)
    for v in d["voxels"]: A[v["x"], v["y"], v["z"]] = ix[v["b"]]
    ids = [d["palette"][k]["id"] for k in keys]
    def bake(k):
        s = [h for h in ((d["palette"][k].get("bake") or {}).get("side") or []) if h]
        return rgb_to_ok(np.mean([[int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in s], 0)) if s else None
    col = []
    for k, i in zip(keys, ids):
        o = ok_of(i)
        if o is None and not is_glass(i): o = bake(k)
        col.append(o if o is not None else [np.nan] * 3)
    return A, np.array(col, float), ids, d
