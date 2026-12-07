"""Orientation: which side of a generated mesh is the front (4-way yaw fit).

shape_fit aligns the walls to the axes (a multiple of 90 degrees) and image-to-3D models differ in which way they face
(Hyper3D put the facade on either +z or -z; Tripo faces +x and mesh_gen turns it -90 degrees about y as its initial frame).
feature_detect, the stamper and the checks all look at the front elevation from +z, so the mesh must end with its front on +z.

fit_yaw(occ, front_path, views) tries the four yaws 0 / 90 / 180 / 270 (a turn about y of the [x, y, z] voxel array) and
scores each against the drawings. No subject priors (no "the tall end is the facade"): organic subjects and buildings are
treated the same.

  1. FRONT drawing silhouette, the primary cue. The side of the model that would become +z under each yaw is compared with
     the front elevation (IoU; the +z and -z silhouettes are mirrors, so yaw 180 is the "mirrored front" cue). A yaw leaves
     0 only when it beats yaw 0 by FRONT_MARGIN.
  2. A move needs a plausible fit and no contradiction: the winning yaw must reach MIN_FIT on the front drawing (a low-IoU
     silhouette, e.g. a filled sail lattice, decides nothing), and when other drawings are available they must not fit the
     winning yaw clearly worse than yaw 0 (VETO). Square-footprint buildings fit the front drawing about equally from two sides
     (a Tripo mosque: 0.69 at yaw 0 vs 0.77 at 270, yet yaw 0 is the true front); the side drawings tell them apart.
  3. A front match that discriminates is never overridden: when every other yaw scores clearly below yaw 0 (more than
     TIE_BAND) the answer is 0, however the side drawings vote.
  4. Only when the front cannot separate yaw 0 from another yaw (a mirror-symmetric or square silhouette scores the same at 0
     and 180) do the OTHER drawings (right / back / left, the ones the caller passes in) break the tie, and only with
     OTHER_MARGIN of mean IoU over yaw 0. Those drawings are the weak cue: a character's "right" view is its own right side
     (the opposite of an architectural right elevation) and a sheet's side view is sometimes drawn from the other side
     (real Tripo jobs: a head, a tower and a mosque voted for 180 by 0.04 to 0.15 while the mesh was right), so the margin is large.
  5. Last resort (_all_views_vote), only where the front silhouette could not decide (front fit below MIN_FIT, or the front-tied
     branch found no separating side drawing): the mean IoU over ALL the drawings (front, right, back, left) for each of the four
     yaws. An asymmetric organic subject (a fox: the snout is on one side, the tail on the other) fits its side and back drawings
     only at the right yaw (0.85 vs 0.43), while the front silhouette alone is nearly the same either way round and, below
     MIN_FIT, used to leave the model facing -z with the face on its back. A square-footprint building or a symmetric subject
     scores the same at every yaw, so nothing moves. Needs ALL_MARGIN over yaw 0.
  Otherwise the yaw stays 0. Deterministic (no randomness, fixed candidate order).
"""
import numpy as np
from PIL import Image
from scipy import ndimage

YAWS = (0, 180, 90, 270)  # candidate order: also the deterministic tie order
FRONT_MARGIN = 0.04       # a yaw must beat yaw 0 on the front drawing by this IoU to leave it
TIE_BAND = 0.02           # a yaw within this of yaw 0 on the front drawing is "not distinguishable" and may be tie-broken
MIN_FIT = 0.55            # the front IoU a yaw needs before it may replace yaw 0
VETO = 0.03               # the other drawings fit the winning yaw this much worse (mean IoU) than yaw 0: no move
OTHER_MARGIN = 0.15       # the other drawings must prefer a yaw by this mean IoU over yaw 0
ALL_MARGIN = 0.08         # all-drawings vote: mean IoU over front + side + back drawings must beat yaw 0 by this (see _all_views_vote)
VIEWS = ("front", "right", "back", "left")   # cyclic order seen from above; the model's sides are +z, +x, -z, -x


def _largest(m):
    lab, n = ndimage.label(m)
    if n <= 1: return m
    return lab == (1 + int(np.argmax(ndimage.sum(m, lab, range(1, n + 1)))))


def _crop(m):
    ys, xs = np.nonzero(m)
    return m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def drawing_mask(path):
    g = np.asarray(Image.open(path).convert("L")) < 235
    g = ndimage.binary_opening(g, iterations=max(1, int(0.004 * max(g.shape))))
    return _crop(_largest(g))


def _iou(a, b):
    return float((a & b).sum() / max((a | b).sum(), 1))


def side_silhouettes(occ):
    """silhouettes of the model seen from outside each side, drawn like the elevations (rows top -> bottom, y descending):
    [+z front (image left = -x), +x right (image left = +z), -z back (image left = +x), -x left (image left = -z)]"""
    zx = occ.any(2).T[::-1]                  # from +z
    zy = occ.any(0)[::-1]                    # [y desc, z asc]
    return [_crop(zx), _crop(zy[:, ::-1]), _crop(zx[:, ::-1]), _crop(zy)]


def front_projection(occ):
    return side_silhouettes(occ)[0]


def side_projection(occ):
    return side_silhouettes(occ)[1]


def _fit(P, D):
    D = np.asarray(Image.fromarray(D.astype(np.uint8) * 255).resize(P.shape[::-1], Image.NEAREST)) > 127
    return _iou(D, P)


def _side_of(view, yaw):
    """index into side_silhouettes of the side that shows `view` once the model is turned by `yaw` degrees about y
    (a turn of +90 brings the -x side to the front: front <- -x, right <- +z, back <- +x, left <- -z)"""
    return (VIEWS.index(view) - yaw // 90) % 4


def _all_views_vote(S, masks_for, front_path, others, out, log, why):
    """mean IoU over every available drawing for each yaw; turn only when one yaw beats yaw 0 by ALL_MARGIN.
    S side_silhouettes(occ); masks_for(path) -> drawing mask; others {view: path}. Returns the yaw (0 = keep)."""
    drawings = {"front": front_path, **others}
    if len(drawings) < 3: return 0                       # a vote needs the side / back drawings too
    try:
        m = {y: float(np.mean([_fit(S[_side_of(v, y)], masks_for(p)) for v, p in sorted(drawings.items())])) for y in YAWS}
    except Exception as e:
        log(f"  orientation: all-drawings vote failed ({e})"); return 0
    out["all_views"] = {y: round(v, 3) for y, v in sorted(m.items())}
    y = max((k for k in YAWS if k), key=lambda k: (m[k], -YAWS.index(k)))
    if m[y] >= m[0] + ALL_MARGIN:
        out.update(yaw=y, reason=f"all drawings vote ({why})")
        log(f"  orientation: {why}; all-drawings mean IoU {out['all_views']} -> turn {y}")
        return y
    return 0


def fit_yaw(occ, front_path=None, views=None, log=print):
    """-> {"yaw": 0|90|180|270, "reason": str, "front": {yaw: iou}, "others": {yaw: mean iou} (when consulted)}

    occ[x, y, z] bool in the mesh frame (front expected on +z); front_path the front elevation; views {name: path} the other
    drawings that may break a tie ("right", "back", "left"; callers leave out dropped views)."""
    out = {"yaw": 0, "reason": "no front drawing", "front": {}}
    if not front_path: log("  orientation: no front drawing, keep"); return out
    try:
        S = side_silhouettes(occ); masks = {}
        def mask(p):
            if p not in masks: masks[p] = drawing_mask(p)
            return masks[p]
        s = {y: _fit(S[_side_of("front", y)], mask(front_path)) for y in YAWS}
    except Exception as e:
        out["reason"] = f"front drawing fit failed ({e})"; log(f"  orientation: {out['reason']}, keep"); return out
    out["front"] = {y: round(v, 3) for y, v in sorted(s.items())}
    txt = " ".join(f"{y}:{v:.3f}" for y, v in sorted(s.items()))
    others = {n: p for n, p in (views or {}).items() if n in VIEWS[1:] and p}
    def mean_other(y):
        return float(np.mean([_fit(S[_side_of(n, y)], mask(p)) for n, p in sorted(others.items())]))
    better = [y for y in YAWS if y and s[y] >= s[0] + FRONT_MARGIN]
    if better:
        y = max(better, key=lambda k: (s[k], -YAWS.index(k)))
        if s[y] < MIN_FIT:
            out["reason"] = f"front fit too weak to move ({s[y]:.2f} < {MIN_FIT})"; log(f"  orientation: front fit {txt} -> keep ({out['reason']})"); return out
        if others:
            try:
                o = {0: mean_other(0), y: mean_other(y)}; out["others"] = {k: round(v, 3) for k, v in sorted(o.items())}
                if o[y] < o[0] - VETO:
                    out["reason"] = "other drawings contradict the front fit"
                    log(f"  orientation: front fit {txt} favours {y}; other views {out['others']} contradict -> keep"); return out
            except Exception as e:
                log(f"  orientation: other drawings failed ({e})")
        out.update(yaw=y, reason="front drawing")
        log(f"  orientation: front fit {txt} -> turn {y}")
        return out
    tied = [y for y in YAWS if y and s[y] >= s[0] - TIE_BAND and s[y] >= MIN_FIT]
    if not tied:
        if s[0] < MIN_FIT and others and _all_views_vote(S, mask, front_path, others, out, log, "front fit too weak to judge"): return out
        out["reason"] = "front match" if s[0] >= MIN_FIT else "front fit too weak to judge"
        log(f"  orientation: front fit {txt} -> keep ({out['reason']})"); return out
    if tied and others:
        try:
            o = {y: mean_other(y) for y in [0] + tied}
            out["others"] = {y: round(v, 3) for y, v in sorted(o.items())}
            y = max(tied, key=lambda k: (o[k], -YAWS.index(k)))
            if o[y] >= o[0] + OTHER_MARGIN:
                out.update(yaw=y, reason=f"front tied; {'/'.join(sorted(others))} drawings")
                log(f"  orientation: front fit {txt} (tied); other views {out['others']} -> turn {y}")
                return out
            if _all_views_vote(S, mask, front_path, others, out, log, "front tied, side views do not separate"): return out
            out["reason"] = "ambiguous (front tied, other views do not separate)"
            log(f"  orientation: front fit {txt} (tied); other views {out['others']} -> keep")
            return out
        except Exception as e:
            log(f"  orientation: other drawings failed ({e})")
    out["reason"] = "ambiguous (front does not separate)"
    log(f"  orientation: front fit {txt} -> keep")
    return out


def rotate_occ(a, yaw):
    """turn an [x, y, z, ...] array by `yaw` (0 / 90 / 180 / 270) degrees about y, the same turn as a mesh rotation by +yaw:
    (x, z) -> (z, W - 1 - x) per quarter turn; the array shape follows (W, D swap for 90 / 270)"""
    for _ in range((yaw // 90) % 4):
        a = np.swapaxes(a[::-1], 0, 2)
    return a


def rotate_voxel_dict(d, yaw):
    """the same turn for a voxel JSON ({'size': [W, H, D], 'voxels': [{'x','y','z',...}]}); other fields (shape facings) are
    only rotated by shape_fit before blocks exist, so none are touched here"""
    for _ in range((yaw // 90) % 4):
        W, H, D = d["size"]
        for v in d["voxels"]:
            v["x"], v["z"] = v["z"], W - 1 - v["x"]
        d["size"] = [D, H, W]
    return d


def flip_occ(a):
    return rotate_occ(a, 180)


def flip_voxel_dict(d):
    return rotate_voxel_dict(d, 180)
