"""round 24 step 0: export check. Exports a model.json to .schem and .litematic, reads both back and compares every voxel's
block id and properties with model.json.   usage: [N24_STATE=1] python state24.py <model.json> [...]"""
import sys, os, json, gzip, tempfile, collections
E_ = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, E_)
from bloxy_pipeline import mc_render
def want(d):
    out = {}
    for v in d["voxels"]:
        p = d["palette"][v["b"]]; out[(v["x"], v["y"], v["z"])] = ("minecraft:" + p["id"], tuple(sorted((p.get("props") or {}).items())))
    return out
def lite(path):
    from litemapy import Schematic
    r = list(Schematic.load(path).regions.values())[0]; out = {}
    for x in r.xrange():
        for y in r.yrange():
            for z in r.zrange():
                b = r[x, y, z]
                if b.id != "minecraft:air": out[(x, y, z)] = (b.id, tuple(sorted(b._BlockState__properties.items())) if hasattr(b, "_BlockState__properties") else tuple(sorted(dict(b.properties).items())))
    return out
def schem(path):
    import nbtlib
    n = nbtlib.load(path); n = n.get("Schematic", n); bl = n.get("Blocks", n); pal = {int(v): k for k, v in bl["Palette"].items()}
    raw = bl["Data"] if "Data" in bl else bl["BlockData"]
    W, H, L = int(n["Width"]), int(n["Height"]), int(n["Length"]); data = bytes(x & 0xFF for x in raw); i = 0; vals = []
    while i < len(data):
        v = s = 0
        while True:
            b = data[i]; i += 1; v |= (b & 0x7F) << s; s += 7
            if not b & 0x80: break
        vals.append(v)
    out = {}
    for k, v in enumerate(vals):
        st = pal[v]
        if st == "minecraft:air": continue
        y, rem = divmod(k, W * L); z, x = divmod(rem, W); bid, _, pr = st.partition("[")
        out[(x, y, z)] = (bid, tuple(sorted(tuple(q.split("=")) for q in pr.rstrip("]").split(",") if q)))
    return out
def align(got, w):
    """the schematic box starts at the lowest placed block: shift so both minima agree"""
    if not got: return got
    m = [min(p[a] for p in got) - min(p[a] for p in w) for a in range(3)]
    return {(p[0] - m[0], p[1] - m[1], p[2] - m[2]): v for p, v in got.items()}
def check(path):
    d = json.load(open(path)); w = want(d); tmp = tempfile.mkdtemp(); base = os.path.join(tmp, "m"); wr = mc_render.export(path, base); res = {}
    for name, rd in (("litematic", lite), ("schem", schem)):
        try: got = align(rd(base + "." + name), w)
        except Exception as e: res[name] = f"read failed: {type(e).__name__}: {e}"[:160]; continue
        withp = [p for p, (b, pr) in w.items() if pr]
        okid = sum(1 for p, (b, pr) in w.items() if got.get(p, ("",))[0] == b)
        okall = sum(1 for p in w if got.get(p) == w[p]); okp = sum(1 for p in withp if got.get(p) == w[p])
        bad = collections.Counter((w[p][0], w[p][1], got.get(p)) for p in withp if got.get(p) != w[p]).most_common(2)
        res[name] = dict(voxels=len(w), id_match=round(okid / len(w), 4), exact=round(okall / len(w), 4), with_props=len(withp), props_exact=round(okp / max(1, len(withp)), 4), worst=[str(b)[:150] for b in bad])
    return res
if __name__ == "__main__":
    for p in sys.argv[1:]: print(os.path.basename(os.path.dirname(p)), "N24_STATE=" + os.environ.get("N24_STATE", ""), json.dumps(check(p)), flush=True)
