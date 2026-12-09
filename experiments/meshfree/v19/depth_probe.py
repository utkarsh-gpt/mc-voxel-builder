"""what the depth carve does today on a round-19 subject:  python depth_probe.py <subject> <footprint blocks>"""
import sys, os, json
E = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for v in ("v18", "v17", "v16", "v14"): sys.path.insert(0, f"{E}/{v}")
sys.path.insert(0, f"{E}/v19"); import new19
s, foot = sys.argv[1], int(sys.argv[2]); mass18, feat17, h16, H14 = new19._build_env([s]); lib = mass18.lib; B8 = mass18.B8; h15 = mass18.h15
views, a0, rho, sel = H14.select(s); h15.FOOT["building"] = foot; h15.ANCH.update(a0=a0, rho=rho)
V = {v: lib.load_view(p) for v, p in views.items()}; W, H, D = lib.block_dims(V, False); R = B8.R; M, flips = lib.view_masks(V, W, H, D, R)
occ, rep = lib.hull(M, W, H, D, R, prior=None); n0 = int(occ.sum()); occ2, drep = lib.depth_carve(occ.copy(), V, W, H, D, R, flips=flips)
print(s, "dims", (W, H, D), "hull subvoxels", n0, "after depth carve", int(occ2.sum()), "removed %.1f%%" % (100 * (n0 - occ2.sum()) / n0)); print(json.dumps(drep))
import depth19, numpy as np
from PIL import Image
o3, r3 = depth19.depth_carve(lib)(occ.copy(), V, W, H, D, R, flips=flips); print("cross-view: removed %.1f%%" % (100 * (n0 - o3.sum()) / n0)); print(json.dumps({v: {k: x for k, x in q.items() if k != "curve"} for v, q in r3.items() if isinstance(q, dict)}), {v: q for v, q in r3.items() if not isinstance(q, dict)})
tiles = []
for v in ("front", "right", "back"):
    if v not in V: continue
    f, hit = depth19.first_hit(depth19.to_ray(o3, v)); g = np.where(hit, 60 + 195 * (f - f[hit].min()) / max(np.ptp(f[hit]), 1), 0).astype(np.uint8); tiles.append(Image.fromarray(g))
top = np.where(o3.any(1), 60 + 195 * np.where(o3, np.arange(o3.shape[1])[None, :, None], 0).max(1) / o3.shape[1], 0).astype(np.uint8).T[::-1]; tiles.append(Image.fromarray(top))
hh = 420; tiles = [t.resize((int(t.width * hh / t.height), hh), Image.NEAREST) for t in tiles]; out = Image.new("L", (sum(t.width for t in tiles) + 10 * len(tiles), hh), 255); x = 0
for t in tiles: out.paste(t, (x, 0)); x += t.width + 10
out.save(f"{E}/v19/renders/probe_{s}.png")
