"""round 30: before/after picture of two cycles (v29/runs/<A> vs v29/runs/<B>) for every build whose model changed.
Per changed build: two views (A row, B row) + numbers: blocks, pieces, cells whose block changed / added / removed.
usage: python compare30.py <A> <B> <out.png> [--views 35,-35] [--only s1,s2] [--cut] [--all]   (needs MC_BLOCKS with textures for rendering)
--cut (round 31 H0): two extra cut-away views per row: the half x > centre removed seen from azim -35, and the half z > centre
removed seen from azim 35, so the inside of the build shows. --all: every build, not only the changed ones."""
import os, sys, json, hashlib, argparse
import numpy as np
from scipy import ndimage
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); MF = os.path.dirname(HERE); sys.path.insert(0, f"{MF}/v24")
RUNS = f"{MF}/v29/runs"


def cells(p):
    d = json.load(open(p)); return d, {(v["x"], v["y"], v["z"]): d["palette"][v["b"]]["id"] for v in d["voxels"]}


def pieces(d):
    o = np.zeros(d["size"], bool)
    for v in d["voxels"]:
        if v["x"] < o.shape[0] and v["y"] < o.shape[1] and v["z"] < o.shape[2]: o[v["x"], v["y"], v["z"]] = True
    return ndimage.label(o, np.ones((3, 3, 3)))[1]


def diff(a, b):
    pa, pb = f"{RUNS}/{a}/models", f"{RUNS}/{b}/models"; out = []
    for n in sorted(os.listdir(pa)):
        fa, fb = f"{pa}/{n}/model.json", f"{pb}/{n}/model.json"
        if not os.path.exists(fb): continue
        if hashlib.sha256(open(fa, "rb").read()).digest() != hashlib.sha256(open(fb, "rb").read()).digest(): out.append(n)
    return out


def stats(a, b, n):
    da, ca = cells(f"{RUNS}/{a}/models/{n}/model.json"); db, cb = cells(f"{RUNS}/{b}/models/{n}/model.json")
    both = ca.keys() & cb.keys()
    return dict(blocks_a=len(ca), blocks_b=len(cb), pieces_a=pieces(da), pieces_b=pieces(db), recoloured=sum(ca[k] != cb[k] for k in both),
                added=len(cb.keys() - ca.keys()), removed=len(ca.keys() - cb.keys()), dims_a=da["size"], dims_b=db["size"])


def cut_model(path, axis):
    """model.json with the half above the centre on `axis` (0 = x, 2 = z) removed -> temp path"""
    import tempfile
    d = json.load(open(path)); k = "xyz"[axis]; mid = d["size"][axis] // 2
    e = dict(d); e["voxels"] = [v for v in d["voxels"] if v[k] <= mid]
    p = os.path.join(tempfile.gettempdir(), f"cut30_{os.getpid()}_{k}.json"); json.dump(e, open(p, "w")); return p


def picture(a, b, names, out, views=(35, -35), size=420, cut=False):
    import view24
    F = ImageFont.load_default(18); FB = ImageFont.load_default(22); blocks = []
    for n in names:
        st = stats(a, b, n); rows = []
        for tag in (a, b):
            mp = f"{RUNS}/{tag}/models/{n}/model.json"; ims = [view24.render(mp, az, 20, size).convert("RGB") for az in views]
            if cut: ims += [view24.render(cut_model(mp, 0), -35, 25, size).convert("RGB"), view24.render(cut_model(mp, 2), 35, 25, size).convert("RGB")]
            r = Image.new("RGB", (sum(i.width for i in ims) + 150, ims[0].height), "white"); x = 150
            for i in ims: r.paste(i, (x, 0)); x += i.width
            ImageDraw.Draw(r).text((6, 8), tag, fill=(140, 0, 0), font=FB); rows.append(r)
        h = Image.new("RGB", (rows[0].width, 36), "white")
        ImageDraw.Draw(h).text((6, 8), f"{n}: blocks {st['blocks_a']} -> {st['blocks_b']}, pieces {st['pieces_a']} -> {st['pieces_b']}, "
                                       f"recoloured {st['recoloured']}, added {st['added']}, removed {st['removed']}", fill=(0, 0, 0), font=F)
        blk = Image.new("RGB", (rows[0].width, 36 + sum(r.height for r in rows)), "white"); blk.paste(h, (0, 0)); y = 36
        for r in rows: blk.paste(r, (0, y)); y += r.height
        blocks.append((blk, st))
    if not blocks: return None
    W = max(b.width for b, _ in blocks); o = Image.new("RGB", (W, sum(b.height for b, _ in blocks)), "white"); y = 0
    for b, _ in blocks: o.paste(b, (0, y)); y += b.height
    o.save(out); return {n: st for n, (_, st) in zip(names, blocks)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("a"); ap.add_argument("b"); ap.add_argument("out")
    ap.add_argument("--views", default="35,-35"); ap.add_argument("--only", default=""); ap.add_argument("--cut", action="store_true"); ap.add_argument("--all", action="store_true")
    q = ap.parse_args(); names = sorted(os.listdir(f"{RUNS}/{q.a}/models")) if q.all else diff(q.a, q.b)
    if q.only: names = [n for n in names if any(n.endswith(s) for s in q.only.split(","))]
    print("changed:", names)
    print(json.dumps(picture(q.a, q.b, names, q.out, tuple(int(v) for v in q.views.split(",")), cut=q.cut), indent=0) if names else "no change")
