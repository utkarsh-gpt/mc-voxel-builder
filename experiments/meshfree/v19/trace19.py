"""stage trace: python trace19.py <subject>. Horizontal slices of the occupancy after every stage -> renders/trace_<subject>.png"""
import sys, os, json, numpy as np
from PIL import Image, ImageDraw
import new19
s = sys.argv[1]; mass18, feat17, h16, H14 = new19._build_env([s]); lib = mass18.lib; h15 = mass18.h15; REC = {}
am = mass18.apply_masses; ex = mass18.explained
def am2(B): REC["mass_in"] = B.copy(); o = am(B); REC["mass_out"] = o[0].copy(); REC["own"] = o[1].copy(); return o
def ex2(B, own, *a, **k):
    kill = ex(B, own, *a, **k)
    if "kill" not in REC: REC["pre_explain"] = B.copy(); REC["kill"] = kill.copy()
    return kill
mass18.apply_masses = am2; mass18.explained = ex2
views, a0, rho, sel = H14.select(s); lst = mass18.ask(s, views, "sonnet", "low", size=True)
tp = f"{new19.HERE}/views/o5_{s}/top.png"; vw = dict(views, top=tp) if not os.environ.get("N19_NOTOP") else views
h16.CFG.update(grid="sc", tips=True, animal_thin=True, rescue=True); feat17.CFG.update(features=True, recess=False); mass18.CFG.update(mass=True, mirror_unseen=True)
for k, v in [q.split("=") for q in os.environ.get("N19_CFG", "").split(",") if q]: mass18.CFG[k] = json.loads(v)
r = mass18.score(f"trace_{s}", s, vw, a0, rho, lst); W, H, D = r["dims"]; R = 3; TR = h15.TR
ds = lambda o: o.reshape(W, R, H, R, D, R).mean((1, 3, 5)) >= 0.5
st = [(k, ds(TR[k])) for k in ("hull", "holes", "depth") if k in TR] + [("to_blocks", TR["tb_out"])] + [(k, REC[k]) for k in ("mass_in", "pre_explain", "mass_out") if k in REC]
m = json.load(open(f"{new19.E}/{r['model']}")); print("model keys", list(m)[:8])
print("dims", W, H, D, "blocks", r["blocks"])
for k, B in st: print(f"{k:12s} total {int(B.sum()):7d}  rows0-9 {int(B[:, :10].sum()):7d}  rear half rows0-9 {int(B[:, :10, :D // 2].sum()):7d}")
if "kill" in REC: print("explained kill", int(REC["kill"].sum()), "rows0-9", int(REC["kill"][:, :10].sum()), "by row", REC["kill"].sum((0, 2)).tolist())
ys = [2, 8, 14, 20, 26]; z = 4; im = Image.new("RGB", (len(st) * (W * z + 10) + 10, len(ys) * (D * z + 24) + 10), "white"); d = ImageDraw.Draw(im)
for i, (k, B) in enumerate(st):
    for j, y in enumerate(ys):
        a = B[:, y, :].T[::-1]                                   # x right, front (z max) at the bottom
        if k == "mass_out" and "kill" in REC: c = np.where(a[..., None], [60, 60, 60], [255, 255, 255]).astype(np.uint8); c[REC["kill"][:, y, :].T[::-1]] = [220, 40, 40]
        else: c = np.where(a[..., None], [60, 60, 60], [255, 255, 255]).astype(np.uint8)
        x0, y0 = 10 + i * (W * z + 10), 20 + j * (D * z + 24); im.paste(Image.fromarray(c).resize((W * z, D * z), Image.NEAREST), (x0, y0)); d.text((x0, y0 - 14), f"{k} y={y}", fill=(0, 0, 0))
im.save(f"{new19.HERE}/renders/trace_{s}.png"); print("saved", im.size)
np.savez_compressed(f"{new19.HERE}/renders/trace_{s}.npz", **{k: B for k, B in st}, **({"kill": REC["kill"], "own": REC["own"]} if "kill" in REC else {}))
