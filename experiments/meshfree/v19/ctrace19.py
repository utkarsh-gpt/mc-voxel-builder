"""colour trace: python ctrace19.py <subject>. Per view (front, right, back, left, top): the drawing as sampled, which first-hit
cells got drawing samples, their mean sampled colour, and the block colour the stage chose -> renders/colour_<subject>.png"""
import sys, os, json, numpy as np
from PIL import Image, ImageDraw
from skimage import color as skc
import new19
s = sys.argv[1]; mass18, feat17, h16, H14 = new19._build_env([s]); lib = mass18.lib; v4b = mass18.v4b; REC = {}
cmp0 = mass18._cmp
def cmp2(B, bpid, parts, V, T, W, H, D, rep):
    blk, ids = cmp0(B, bpid, parts, V, T, W, H, D, rep); S, N, _ = v4b.face_samples(B, V, T, W, H, D)
    REC.update(B=B.copy(), blk=blk.copy(), ids=list(ids), S=S, N=N, T=list(T), V=V, bpid=bpid.copy())
    import pickle; pickle.dump(dict(B=B, bpid=bpid, parts=parts, V={v: dict(rgb=q["rgb"], mask=q["mask"]) for v, q in V.items()}, T=list(T), dims=(W, H, D), top=dict(mass18.B8.v5._TOP),
                                    own=mass18.CTX.get("own"), blk=blk, ids=list(ids)), open(f"{new19.HERE}/renders/cin_{s}.pkl", "wb"))
    return blk, ids
mass18._cmp = cmp2
views, a0, rho, sel = H14.select(s); lst = mass18.ask(s, views, "sonnet", "low", size=True)
tp = f"{new19.HERE}/views/o5_{s}/top.png"; vw = dict(views, top=tp)
h16.CFG.update(grid="sc", tips=True, animal_thin=True, rescue=True); feat17.CFG.update(features=True, recess=False); mass18.CFG.update(mass=True, mirror_unseen=True)
for k, v in [q.split("=") for q in os.environ.get("N19_CFG", "").split(",") if q]: mass18.CFG[k] = json.loads(v)
r = mass18.score(f"trace_{s}", s, vw, a0, rho, lst); B, blk, S, N = REC["B"], REC["blk"], REC["S"], REC["N"]; W, H, D = B.shape
_, labs = v4b.block_table(); rgbb = (skc.lab2rgb(labs[None])[0] * 255).astype(np.uint8); print("trusted", REC["T"], "parts", len(np.unique(REC["bpid"][B])), "sampled share of surface", None)
def first(ax, rev):
    b = np.flip(B, ax) if rev else B; c = np.cumsum(b, ax); f = b & (c == 1); return np.flip(f, ax) if rev else f
def img(v):
    """(sampled?, sampled colour, block colour) as that viewer sees the model; rows top first"""
    ax, rev = {"front": (2, True), "back": (2, False), "right": (0, True), "left": (0, False), "top": (1, True)}[v]; f = first(ax, rev)
    hit = f.any(ax); idx = np.argmax(f, ax); take = lambda A: np.take_along_axis(A, np.expand_dims(idx, ax), ax).squeeze(ax)
    n = take(N) > 0; sc = (skc.lab2rgb(np.stack([take(S[..., c]) for c in range(3)], -1)) * 255).astype(np.uint8); bc = rgbb[np.clip(take(blk), 0, None)]
    a = np.where(hit[..., None], np.where(n[..., None], [40, 160, 60], [220, 40, 40]), 255).astype(np.uint8); sc[~(hit & n)] = 255; bc[~hit] = 255
    def lay(A):
        if v in ("front", "back"): A = A.transpose(1, 0, 2)[::-1]; A = A[:, ::-1] if v == "back" else A          # [y, x]
        elif v in ("right", "left"): A = A[::-1]; A = A[:, ::-1] if v == "right" else A                           # [y, z]
        else: A = A.transpose(1, 0, 2)[::-1]                                                                      # [z, x], front at the bottom
        return A
    return [lay(q) for q in (a, sc, bc)], float((n & hit).sum() / max(hit.sum(), 1))
z = 3; rows = []
for v in ("front", "right", "back", "left", "top"):
    (a, sc, bc), sh = img(v); print(v, "first-hit cells with drawing samples:", round(sh, 3))
    src = REC["V"].get(v); h_, w_ = a.shape[:2]; dr = Image.fromarray(np.where(src["mask"][..., None], src["rgb"][..., :3], 255).astype(np.uint8)).resize((w_ * z, h_ * z)) if src else Image.new("RGB", (w_ * z, h_ * z), (230, 230, 230))
    rows.append([dr] + [Image.fromarray(q).resize((w_ * z, h_ * z), Image.NEAREST) for q in (a, sc, bc)])
Wd = max(sum(q.width + 10 for q in r_) for r_ in rows); Ht = sum(r_[0].height + 10 for r_ in rows); im = Image.new("RGB", (Wd + 10, Ht + 10), "white"); y = 10
for r_ in rows:
    x = 10
    for q in r_: im.paste(q, (x, y)); x += q.width + 10
    y += r_[0].height + 10
im.save(f"{new19.HERE}/renders/colour_{s}.png"); print("saved", im.size)
