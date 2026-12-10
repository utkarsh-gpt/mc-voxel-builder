"""round 27 Stage 0: block table upgrade (offline, one-time; no switch). Rules fixed before any number was looked at (PLAN 2, Stage 0).
For every full block in data/blocks.json (not biome-tinted), from the local vanilla textures (MC_BLOCKS/assets, never in git):
  side / top texture pixels (alpha > 0; an animated strip = all frames pooled) -> OKLab
  ok_side, ok_top   OKLab mean of the face's pixels (the linear-light/OKLab mean, as blocks.json 'overall')
  noise             100 x mean OKLab distance of the side pixels from their mean (playlist v17 'texture noise')
  noise_k           100 x mean over pixels of the mean OKLab distance to the 5x5 neighbours (wrap-around; v17 'kernel noise')
  dominant          mean shift on the side pixels: flat kernel, bandwidth 0.03 OKLab, every distinct colour a seed (weighted by
                    count), modes closer than 0.02 merged; up to 3 clusters (OKLab, share) by share, the rest folded into the nearest
  bimodal           the two largest clusters each >= 30% and 100 x their distance > 12
  lit_side          ok_side with the side light factor 0.8 applied in linear light (the commonly quoted N/S face factor; NOT
                    cross-verified, stored only, the picker does not use it)
Checks printed (test alone): agreement with blocks.json faces.side.oklab (|dL| < 0.005 and |dab| < 0.005 on >= 95% of blocks),
the 20 noisiest and the bimodal blocks.   usage: python table27.py  -> v27/cache/blocks27.json (git-ignored: derived from Mojang textures)"""
import json, os, sys
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE)
TEX = os.path.join(os.environ.get("MC_BLOCKS", "/workspace/meshfree-r22/mc-blocks"), "assets", "assets", "minecraft", "textures", "block")
BW, MERGE = 0.03, 0.02
def lin(c): c = np.asarray(c, float); return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
def srgb(l): l = np.clip(l, 0, 1); return np.where(l <= 0.0031308, l * 12.92, 1.055 * l ** (1 / 2.4) - 0.055)
M1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566], [0.0883024619, 0.2817188376, 0.6299787005]])
M2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468], [1.9779984951, -2.4285922050, 0.4505937099], [0.0259040371, 0.7827717662, -0.8086757660]])
def lin_to_ok(l): return np.cbrt(np.asarray(l, float) @ M1.T) @ M2.T
def ok_to_lin(o):
    lms = np.asarray(o, float) @ np.linalg.inv(M2).T; return (lms ** 3) @ np.linalg.inv(M1).T
def rgb_to_ok(rgb255): return lin_to_ok(lin(np.asarray(rgb255, float) / 255))
def ok_to_rgb(o): return srgb(ok_to_lin(o)) * 255
def tex_pixels(name):
    p = os.path.join(TEX, name.replace("minecraft:block/", "") + ".png")
    if not os.path.exists(p): return None, None
    a = np.asarray(Image.open(p).convert("RGBA")); h, w = a.shape[:2]
    frames = [a[i:i + w] for i in range(0, h - h % w, w)] if h > w and h % w == 0 else [a]
    f0 = frames[0]; px = np.concatenate([f[..., :3][f[..., 3] > 0] for f in frames]).astype(float)
    return px, f0
def mean_shift(ok, cnt):
    pts = ok.copy(); w = cnt.astype(float)
    for _ in range(60):
        d = np.linalg.norm(pts[:, None] - ok[None], axis=2); K = (d <= BW) * w[None]
        new = (K @ ok) / np.maximum(K.sum(1, keepdims=True), 1e-9)
        if np.abs(new - pts).max() < 1e-5: pts = new; break
        pts = new
    lab = -np.ones(len(pts), int); modes = []
    for i in np.argsort(-w):
        for k, m in enumerate(modes):
            if np.linalg.norm(pts[i] - m) < MERGE: lab[i] = k; break
        else: modes.append(pts[i]); lab[i] = len(modes) - 1
    sh = np.array([w[lab == k].sum() for k in range(len(modes))]) / w.sum()
    cen = np.array([(ok[lab == k] * w[lab == k, None]).sum(0) / w[lab == k].sum() for k in range(len(modes))])
    o = np.argsort(-sh); cen, sh = cen[o], sh[o]
    if len(cen) > 3:                                          # fold the rest into the nearest of the top 3
        for k in range(3, len(cen)):
            j = int(np.linalg.norm(cen[:3] - cen[k], axis=1).argmin()); cen[j] = (cen[j] * sh[j] + cen[k] * sh[k]) / (sh[j] + sh[k]); sh[j] += sh[k]
        cen, sh = cen[:3], sh[:3]
    return cen, sh
def kernel_noise(f0):
    if f0 is None or f0.shape[0] < 5: return None
    a = f0[..., 3] > 0; ok = rgb_to_ok(f0[..., :3].reshape(-1, 3)).reshape(f0.shape[0], f0.shape[1], 3); acc = np.zeros(a.shape); n = 0
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            if dy == 0 and dx == 0: continue
            acc += np.linalg.norm(ok - np.roll(np.roll(ok, dy, 0), dx, 1), axis=2); n += 1
    return float(100 * (acc / n)[a].mean())
def face(names):
    pxs = []; f0 = None
    for nm in names:
        px, f = tex_pixels(nm)
        if px is not None: pxs.append(px); f0 = f if f0 is None else f0
    if not pxs: return None
    px = np.concatenate(pxs); ok = rgb_to_ok(px); m = ok.mean(0)
    return dict(px=px, ok=ok, mean=m, f0=f0)
def build():
    B = json.load(open(f"{E}/data/blocks.json"))["blocks"]; out = {}; agree = []
    for b in B:
        if b.get("shape") != "full_block" or b.get("biome_tinted"): continue
        t = b.get("textures") or {}; s = face(t.get("side") or []); tp = face(t.get("top") or []) or s
        if s is None: continue
        u, inv, cnt = np.unique(np.round(s["px"]).astype(int), axis=0, return_inverse=True, return_counts=True)
        cen, sh = mean_shift(rgb_to_ok(u), cnt)
        noise = float(100 * np.linalg.norm(s["ok"] - s["mean"], axis=1).mean())
        bim = bool(len(sh) >= 2 and sh[1] >= 0.30 and 100 * np.linalg.norm(cen[0] - cen[1]) > 12)
        lit = lin_to_ok(0.8 * ok_to_lin(s["mean"]))
        out[b["id"]] = dict(family=b.get("family"), ok_side=[round(float(q), 4) for q in s["mean"]], ok_top=[round(float(q), 4) for q in tp["mean"]],
                            noise=round(noise, 2), noise_k=round(kernel_noise(s["f0"]) or 0, 2), dominant=[dict(ok=[round(float(q), 4) for q in c], share=round(float(w), 3)) for c, w in zip(cen, sh)],
                            bimodal=bim, lit_side=[round(float(q), 4) for q in lit], hex_side="#%02x%02x%02x" % tuple(int(round(q)) for q in np.clip(ok_to_rgb(s["mean"]), 0, 255)),
                            faces_differ=bool(b.get("faces_differ")), busyness=b.get("busyness"))
        ref = ((b.get("faces") or {}).get("side") or {}).get("oklab")
        if ref: agree.append((b["id"], abs(s["mean"][0] - ref[0]), float(np.linalg.norm(s["mean"][1:] - np.array(ref[1:])))))
    return out, agree
if __name__ == "__main__":
    out, agree = build(); os.makedirs(f"{HERE}/cache", exist_ok=True)
    json.dump(dict(rules="table27 docstring", blocks=out), open(f"{HERE}/cache/blocks27.json", "w"))
    ok = [a for a in agree if a[1] < 0.005 and a[2] < 0.005]
    print(f"blocks {len(out)}; agreement with blocks.json side oklab: {len(ok)}/{len(agree)} = {len(ok) / max(len(agree), 1):.3f}")
    bad = sorted(agree, key=lambda a: -(a[1] + a[2]))[:8]; print("largest disagreements:", [(i, round(x, 4), round(y, 4)) for i, x, y in bad])
    print("noisiest 20:", [(k, v["noise"]) for k, v in sorted(out.items(), key=lambda kv: -kv[1]["noise"])[:20]])
    print("smoothest 10:", [(k, v["noise"]) for k, v in sorted(out.items(), key=lambda kv: kv[1]["noise"])[:10]])
    print("bimodal:", [k for k, v in out.items() if v["bimodal"]])
    for k in ("stone_bricks", "sandstone", "packed_mud", "bricks", "deepslate_tiles", "orange_terracotta", "white_concrete", "birch_planks"):
        if k in out: print(k, out[k]["noise"], out[k]["noise_k"], [(d["share"], d["ok"]) for d in out[k]["dominant"]])
