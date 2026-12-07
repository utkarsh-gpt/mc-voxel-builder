"""Mesh-free stand-in for the Tripo stage: visual hull from the 4 elevation drawings -> coloured GLB in the pipeline frame.
Frame: x = object's right, y = up, z = toward the FRONT (front = +z), same as mesh_gen after turning Tripo.
 front: col -> x, row -> y ; back: col -> x reversed ; right: col -> z reversed (front on the left) ; left: col -> z.
Writes out/N_lowpoly.glb, art/N_lowpoly.json (fal_shape.voxelize, local), art/final/meta/N_mesh.json (model=visual_hull)."""
import json, os, time
import numpy as np, trimesh
from scipy import ndimage
from skimage.transform import resize
from skimage import measure
from bloxy_pipeline.context import p as _p
from bloxy_pipeline import ortho_carve, fal_shape, mesh_gen

def robust_mask(path):
    """ortho_carve.mask_of (rembg | non-white) assumes a white page. Some sheets came back as studio renders on a grey
    backdrop (tavern, castle): there the non-white mask is the whole canvas, so fall back to the rembg mask alone."""
    m_r, im = ortho_carve.rembg_mask(path)
    nw = np.asarray(im).min(-1) < 235
    if nw.sum() > 1.6 * max(m_r.sum(), 1):
        m = ndimage.binary_fill_holes(ndimage.binary_opening(m_r, np.ones((3, 3))))
        # rembg keeps cast ground shadows (thin horizontal strips joined to the base): a vertical opening removes
        # anything thinner than ~2.5% of the subject height while keeping spires and poles (they are vertical)
        k = max(5, int(0.025 * np.ptp(np.nonzero(m)[0])))
        m = ndimage.binary_opening(m, np.ones((k, 1)))
        lab, k = ndimage.label(m)
        if k > 1:
            sz = np.bincount(lab.ravel()); sz[0] = 0; m = np.isin(lab, np.nonzero(sz >= 0.04 * sz.max())[0])
        ys, xs = np.nonzero(m); b = (ys.min(), ys.max() + 1, xs.min(), xs.max() + 1)
        return m[b[0]:b[1], b[2]:b[3]], np.asarray(im)[b[0]:b[1], b[2]:b[3]], "rembg_only"
    m, rgb = ortho_carve.mask_of(path); return m, rgb, "mask_of"

def iou(a, b): return float((a & b).sum() / max((a | b).sum(), 1))

def build(n, tag="_w1", N=96, mode="pair_or", round_p=None, log=print):
    t0 = time.time()
    V = {v: robust_mask(_p(f"ortho/{n}{tag}_{v}.png")) for v in ("front", "right", "back", "left")}
    mask_src = {v: V[v][2] for v in V}; V = {v: V[v][:2] for v in V}
    hf, wf = V["front"][0].shape
    H = N if hf >= wf else max(8, round(N * hf / wf))
    def aspect_w(v): h, w = V[v][0].shape; return w / h * H         # width in voxels at common height H
    W = max(4, round(np.mean([aspect_w("front"), aspect_w("back")])))
    D = max(4, round(np.mean([aspect_w("right"), aspect_w("left")])))
    if max(W, D) > N:                                                # keep the longest side at N
        s = N / max(W, D); W, D, H = max(4, round(W*s)), max(4, round(D*s)), max(4, round(H*s))
    rs = lambda m, sh: resize(m.astype(float), sh, anti_aliasing=True, order=1) >= 0.5
    F = rs(V["front"][0], (H, W)); B = rs(V["back"][0], (H, W))[:, ::-1]           # back mapped into front's x order
    R = rs(V["right"][0], (H, D))[:, ::-1]; L = rs(V["left"][0], (H, D))             # both now: col -> z (z=0 back)
    rep = {"grid_WHD": [W, H, D], "mode": mode, "mask_src": mask_src}
    # AI drawings are sometimes mirrored: keep the orientation that agrees best with its pair partner
    if iou(F, B[:, ::-1]) > iou(F, B) + 0.02: B = B[:, ::-1]; rep["back_flipped"] = True
    if iou(R, L[:, ::-1]) > iou(R, L) + 0.02: L = L[:, ::-1]; rep["left_flipped"] = True
    rep["pair_iou"] = {"front_back": round(iou(F, B), 3), "right_left": round(iou(R, L), 3)}
    if mode == "strict":  Zm, Xm = F & B, R & L
    else:                 Zm, Xm = F | B, R | L                                      # union per axis: robust to inconsistent views
    r = (H - 1 - np.arange(H))
    occ = Zm[r][:, :, None].transpose(1, 0, 2) & Xm[r][None, :, :]                 # occ[x, y, z]
    if round_p:   # each horizontal slice of a 4-view hull is a union of rectangles; organic subjects get a superellipse per run pair
        occ = np.zeros_like(occ); xi = np.arange(W)[:, None]; zi = np.arange(D)[None, :]
        def runs(row):
            d = np.diff(np.r_[0, row.astype(int), 0]); return list(zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]))
        for y in range(H):
            for xa, xb in runs(Zm[H - 1 - y]):
                for za, zb in runs(Xm[H - 1 - y]):
                    cx, cz = (xa + xb - 1) / 2, (za + zb - 1) / 2; a, b = (xb - xa) / 2, (zb - za) / 2
                    occ[:, y, :] |= (np.abs((xi - cx) / a) ** round_p + np.abs((zi - cz) / b) ** round_p) <= 1.0
        rep["round_p"] = round_p
    occ = ndimage.binary_opening(occ, np.ones((2, 2, 2)))                          # drop 1-voxel slivers from mask noise
    lab, k = ndimage.label(occ)
    if k > 1:
        sz = np.bincount(lab.ravel()); sz[0] = 0; occ = np.isin(lab, np.nonzero(sz >= 0.02 * sz.max())[0])
    proj = [iou(occ.any(2).T[::-1], Zm), iou(occ.any(0)[::-1], Xm)]
    rep.update({"voxels": int(occ.sum()), "reproj_iou_z_x": [round(v, 3) for v in proj]})
    # surface: marching cubes on a lightly smoothed field
    fld = ndimage.gaussian_filter(np.pad(occ, 2).astype(float), 0.8)
    verts, faces, nrm, _ = measure.marching_cubes(fld, 0.5)
    verts -= 2
    # vertex colours projected from the drawing the vertex normal faces most (horizontal component)
    cols = np.zeros((len(verts), 3))
    imgs = {v: V[v][1] for v in V}
    def sample(v, u, t):                     # u in [0,1] across, t in [0,1] from top
        im = imgs[v]; h, w = im.shape[:2]
        return im[np.clip((t*(h-1)).astype(int), 0, h-1), np.clip((u*(w-1)).astype(int), 0, w-1)]
    x, y, z = verts[:, 0] / max(W-1, 1), verts[:, 1] / max(H-1, 1), verts[:, 2] / max(D-1, 1)
    t = 1 - y
    on = nrm                                                                       # skimage normals point outward (checked)
    pick = np.argmax(np.stack([on[:, 2], on[:, 0], -on[:, 2], -on[:, 0]], 1), 1)      # front, right, back, left
    bx = (1 - x) if not rep.get("back_flipped") else x
    lz = z if not rep.get("left_flipped") else (1 - z)
    for i, (v, u) in enumerate((("front", x), ("right", 1 - z), ("back", bx), ("left", lz))):
        s = pick == i
        if s.any(): cols[s] = sample(v, u[s], t[s])
    mesh = trimesh.Trimesh(verts, faces[:, ::-1], vertex_colors=np.c_[cols.astype(np.uint8), np.full(len(cols), 255, np.uint8)], process=True)
    os.makedirs(_p("out"), exist_ok=True); glb = _p(f"out/{n}_lowpoly.glb"); mesh.export(glb)
    d = fal_shape.voxelize(glb, mesh_gen.paint_grid(glb)); d["name"] = n + "_lowpoly"; d["camera"] = {"azim": 0, "elev": 10}
    json.dump(d, open(_p(f"art/{n}_lowpoly.json"), "w"))
    os.makedirs(_p("art/final/meta"), exist_ok=True)
    json.dump({"url": None, "model": "visual_hull", "yaw_deg": 0.0, "sheet": tag, "views": ["front", "right", "back", "left"],
               "faces": int(len(faces)), "hull": rep}, open(_p(f"art/final/meta/{n}_mesh.json"), "w"), indent=1)
    np.save(_p(f"out/{n}_hull_occ.npy"), occ)
    rep["seconds"] = round(time.time() - t0, 2); rep["faces"] = int(len(faces)); rep["paint_grid_voxels"] = len(d["voxels"])
    json.dump(rep, open(_p(f"out/{n}_hull_report.json"), "w"), indent=1); log(n, "hull", json.dumps(rep))
    return rep
