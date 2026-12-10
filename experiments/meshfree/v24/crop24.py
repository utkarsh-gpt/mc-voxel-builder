"""round 24 zoomed crops of the frame shapes: where model B (with frame24) differs from model A (same build without it),
the largest clusters of changed cells are cut out of both models (box = cluster +-4 blocks, at most 16 across) and rendered
side by side from two angles.     python crop24.py <runA> <runB> <model name> [n clusters] -> v24/renders/crop_<name>.png"""
import sys, os, json
import numpy as np
from scipy import ndimage as ndi
from PIL import Image, ImageDraw
import view24
HERE = os.path.dirname(os.path.abspath(__file__))
def load(p):
    d = json.load(open(p)); P = d["palette"]; return d, {(v["x"], v["y"], v["z"]): (P[v["b"]]["id"], tuple(sorted((P[v["b"]].get("props") or {}).items()))) for v in d["voxels"]}
def sub(d, box, path):
    (x0, y0, z0), (x1, y1, z1) = box; vox = [v for v in d["voxels"] if x0 <= v["x"] <= x1 and y0 <= v["y"] <= y1 and z0 <= v["z"] <= z1]
    keys = {v["b"] for v in vox}; pal = {k: q for k, q in d["palette"].items() if k in keys}
    out = dict(d, voxels=[dict(v, x=v["x"] - x0, y=v["y"] - y0, z=v["z"] - z0) for v in vox], palette=pal, size=[x1 - x0 + 1, y1 - y0 + 1, z1 - z0 + 1])
    json.dump(out, open(path, "w")); return path
def main(ra, rb, name, n=3, T=360):
    da, A = load(f"{HERE}/runs/{ra}/models/{name}/model.json"); db, Bm = load(f"{HERE}/runs/{rb}/models/{name}/model.json")
    import random, itertools
    smp = random.Random(0).sample(sorted(A), min(3000, len(A)))          # models grow where cells stand outside the grid: align
    sh = max(itertools.product(range(-4, 5), repeat=3), key=lambda t: sum(Bm.get((p[0] + t[0], p[1] + t[1], p[2] + t[2])) == A[p] for p in smp))
    if any(sh):
        Bm = {(p[0] - sh[0], p[1] - sh[1], p[2] - sh[2]): v for p, v in Bm.items()}
        db = dict(db, voxels=[dict(v, x=v["x"] - sh[0], y=v["y"] - sh[1], z=v["z"] - sh[2]) for v in db["voxels"]])
    diff = [p for p in set(A) | set(Bm) if A.get(p) != Bm.get(p)]
    if not diff: print(name, "no difference"); return None
    P = np.array(diff); lo = P.min(0); G = np.zeros(P.max(0) - lo + 1, bool); G[tuple((P - lo).T)] = True
    lab, k = ndi.label(ndi.binary_dilation(G, np.ones((3, 3, 3)))); sizes = ndi.sum(G, lab, range(1, k + 1)); order = np.argsort(-sizes)[:n]
    rows = []
    for i in order:
        q = np.argwhere((lab == i + 1) & G) + lo; c = q.mean(0).round().astype(int); half = np.minimum((np.ptp(q, 0) // 2) + 4, 8)
        box = (tuple(int(a) for a in c - half), tuple(int(a) for a in c + half)); names = sorted({Bm.get(tuple(p), ("air",))[0] for p in q})[:3]
        pics = []
        for dd, tag in ((da, ra), (db, rb)):
            pth = sub(dd, box, f"{HERE}/scratch/crop_{tag}.json")
            for az in (30, 210): pics.append(view24.render(pth, az, 20, T))
        rows.append((pics, int(sizes[i]), names, box))
    im = Image.new("RGB", (4 * T, len(rows) * (T + 24) + 30), "white"); d = ImageDraw.Draw(im)
    d.text((8, 8), f"{name}: left two = {ra} (az 30, 210), right two = {rb}; crops round the largest changed clusters", fill=(20, 20, 90))
    for r, (pics, sz, names, box) in enumerate(rows):
        y = 30 + r * (T + 24); d.text((8, y), f"{sz} changed cells; {', '.join(names)}; box {box}", fill=(60, 60, 60))
        for j, p in enumerate(pics): im.paste(p.resize((T, T)), (j * T, y + 20))
    out = f"{HERE}/renders/crop_{name}_{rb}.png"; im.save(out, optimize=True); print(out, len(diff), "changed cells", flush=True); return out
if __name__ == "__main__":
    a = sys.argv; main(a[1], a[2], a[3], int(a[4]) if len(a) > 4 else 3)
