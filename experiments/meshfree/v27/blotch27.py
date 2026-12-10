"""round 27 research: READ-ONLY blotch measurement on built models (no build, no write except the json it prints).
For each model and each of 4 elevations (front +z, back -z, right +x, left -x) take, per grid cell, the NEAREST voxel's block
(the block the camera sees there). Metrics over the cells of the elevation (4-neighbour pairs):
  ids          distinct block ids in the elevation; top3 = share of cells in its 3 most used blocks
  edge         share of neighbour pairs with different block ids
  hard         share of pairs whose OKLab distance (x100) > 10   (a visible colour step, as the BlockLab/GoFeDaKo guides: <3 same, >10 loose)
  needless     share of pairs with different ids but dE < 3      (variety the eye cannot see = texture without colour reason)
  patches      4-connected same-id components; small = components of < 4 cells; small_per100 = small components per 100 cells
  sheet_hard   the same 'hard' measure on the drawn sheet panel averaged to the block grid (what the SHEET itself says)
Block colour = mean of the bake side colours (linear light) -> OKLab, as blocks.json 'overall'.
   python blotch27.py <tag ...>   (v26/runs/<tag>/models/m18_<s>/model.json)"""
import json, os, sys
import numpy as np
from scipy import ndimage as ndi
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE)
sys.path[:0] = [f"{E}/v2", f"{E}/scripts"]
def lin(c): c = np.asarray(c, float) / 255; return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
def oklab(rgb):
    l = lin(rgb).reshape(-1, 3); M1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566], [0.0883024619, 0.2817188376, 0.6299787005]])
    lms = np.cbrt(l @ M1.T); M2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468], [1.9779984951, -2.4285922050, 0.4505937099], [0.0259040371, 0.7827717662, -0.8086757660]])
    return (lms @ M2.T).reshape(np.shape(rgb))
def hexs(h): return [int(h[i:i + 2], 16) for i in (1, 3, 5)]
def load(path):
    m = json.load(open(path)); W, H, D = m["size"]; pal = m["palette"]; keys = sorted(pal); idx = {k: i for i, k in enumerate(keys)}
    def bc(k):
        s = (pal[k].get("bake") or {}).get("side"); s = [h for h in (s or []) if h]
        if not s: return [np.nan] * 3
        l = np.mean([lin(hexs(h)) for h in s], 0); return oklab(np.clip(l, 0, 1) ** (1 / 2.4) * 255 if False else (np.where(l <= 0.0031308, l * 12.92, 1.055 * l ** (1 / 2.4) - 0.055) * 255))
    col = np.array([bc(k) for k in keys])
    A = np.full((W, H, D), -1, int)
    for v in m["voxels"]: A[v["x"], v["y"], v["z"]] = idx[v["b"]]
    return A, col, [pal[k]["id"] for k in keys]
def elevation(A, view):
    W, H, D = A.shape
    if view in ("front", "back"): ax = 2; B = A if view == "front" else A[:, :, ::-1]
    else: ax = 0; B = A if view == "right" else A[::-1]
    occ = B >= 0; last = B.shape[ax] - 1 - np.argmax(np.flip(occ, ax), axis=ax); has = occ.any(axis=ax)
    E = np.take_along_axis(B, np.expand_dims(last, ax), ax).squeeze(ax); E = np.where(has, E, -1)
    return E.T[::-1]                                  # rows top -> bottom
def pairs(E, col):
    out = []
    for a, b in ((E[:, :-1], E[:, 1:]), (E[:-1], E[1:])):
        ok = (a >= 0) & (b >= 0); a, b = a[ok], b[ok]; d = 100 * np.linalg.norm(col[a] - col[b], axis=1); out.append((a != b, d))
    return np.concatenate([p[0] for p in out]), np.concatenate([p[1] for p in out])
def metrics(E, col):
    ne, d = pairs(E, col); ok = ~np.isnan(d); ne, d = ne[ok], d[ok]; ids, cnt = np.unique(E[E >= 0], return_counts=True)
    small = 0; ncomp = 0
    for i in ids:
        lab, n = ndi.label(E == i); sz = np.bincount(lab.ravel())[1:]; ncomp += n; small += int((sz < 4).sum())
    cells = int((E >= 0).sum())
    return dict(ids=int(len(ids)), top3=round(float(np.sort(cnt)[::-1][:3].sum() / cnt.sum()), 3), edge=round(float(ne.mean()), 3), hard=round(float((d > 10).mean()), 3),
                needless=round(float((ne & (d < 3)).mean()), 3), patches=ncomp, small_per100=round(100 * small / max(cells, 1), 2), cells=cells)
def sheet_hard(s, view, shape):
    import lib
    p = f"{E}/v19/views/o5_{s}/{view}.png"
    if not os.path.exists(p): return None
    V = lib.load_view(p); h, w = shape; img = V["rgb"].astype(float); m = V["mask"]
    from PIL import Image
    I = np.asarray(Image.fromarray(img.astype(np.uint8)).resize((w, h), Image.BOX)).astype(float); M = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).resize((w, h), Image.BOX)) > 200
    O = oklab(I.reshape(-1, 3)).reshape(h, w, 3); ds = []
    for a, b, ma, mb in ((O[:, :-1], O[:, 1:], M[:, :-1], M[:, 1:]), (O[:-1], O[1:], M[:-1], M[1:])):
        ok = ma & mb; ds.append(100 * np.linalg.norm(a[ok] - b[ok], axis=1))
    d = np.concatenate(ds); return round(float((d > 10).mean()), 3)
if __name__ == "__main__":
    out = {}
    for tag in sys.argv[1:]:
        for s in ("st_james", "university_college", "robarts", "mississauga_ss", "cathedral"):
            A, col, names = load(f"{E}/v26/runs/{tag}/models/m18_{s}/model.json"); r = {}
            for v in ("front", "right"):
                Ev = elevation(A, v); r[v] = metrics(Ev, col)
                if tag == sys.argv[1]: r[v]["sheet_hard"] = sheet_hard(s, v, Ev.shape)
            out[f"{tag}/{s}"] = r; print(tag, s, json.dumps(r), flush=True)
    json.dump(out, open(f"{HERE}/blotch27.json", "w"), indent=1)
