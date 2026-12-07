"""D: single view (the existing reference photo, a 3/4-ish product shot). Silhouette + Depth Anything V2 relative depth as a
bas-relief, mirrored about the mid plane (symmetry assumption for the hidden back). Camera assumed frontal orthographic."""
import numpy as np
from skimage.transform import resize
import lib

def _view(S):
    return lib.load_view(S["ref"])

def dims(S, organic):
    v = _view(S); h, w = v["mask"].shape; foot, hcap = (32, 44) if organic else (40, 64)
    W = foot; H = round(W * h / w)
    if H > hcap: H = hcap; W = round(H * w / h)
    return max(3, W), max(3, H), max(3, round(W * (0.9 if organic else 1.0)))

def occupancy(subj, S, W, H, D, R):
    v = _view(S); b = v["box"]; d = lib.depth(S["ref"])[b[0]:b[1], b[2]:b[3]]
    m = lib.rs(v["mask"], (H * R, W * R)); dd = resize(d, (H * R, W * R), order=1)
    lo, hi = np.percentile(dd[m], 2), np.percentile(dd[m], 98); dn = np.clip((dd - lo) / max(hi - lo, 1e-6), 0, 1)
    Ds = D * R; zf = Ds / 2 + (Ds / 2) * (0.25 + 0.75 * dn)          # front surface; silhouette rim keeps 1/4 thickness
    z = np.arange(Ds)[None, None, :]
    occ = m[..., None] & (z <= zf[..., None]) & (z >= (Ds - zf)[..., None])   # (row_top, x, z)
    occ = occ[::-1].transpose(1, 0, 2)                                         # (x, y, z)
    return np.ascontiguousarray(occ), {"assumption": "frontal orthographic camera, mirror-symmetric back", "depth_range": [float(lo), float(hi)]}

def colours(subj, S, B):
    v = _view(S); W, H, D = B.shape; r = H - 1 - np.arange(H)
    g = resize(v["rgb"].astype(float), (H, W, 3), order=1, anti_aliasing=True)[r].transpose(1, 0, 2)   # (x, y, 3)
    C = np.broadcast_to(g[:, :, None], B.shape + (3,)).copy()
    pad = np.pad(B, 1); surf = B & ~(pad[2:, 1:-1, 1:-1] & pad[:-2, 1:-1, 1:-1] & pad[1:-1, 2:, 1:-1] & pad[1:-1, :-2, 1:-1] & pad[1:-1, 1:-1, 2:] & pad[1:-1, 1:-1, :-2])
    return C, surf
