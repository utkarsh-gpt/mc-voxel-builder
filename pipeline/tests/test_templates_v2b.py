"""second-batch Tier-1 templates (templates_v2b) on the gallery hosts: the q2 spec (d) assertions"""
import os, sys
import numpy as np
from scipy import ndimage
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import template_gallery as G, stamp_v2 as SV, templates_v2b as B, stencil as STC

def run(case, host, L=48):
    os.environ["STENCIL_TEMPLATES"] = "all"
    try:
        occ = G.HOSTS[host](L); feats, P = G.CASES[case][1](occ, L)
        res = SV.stamp(occ.copy(), feats, P, log=lambda *a, **k: None)
    finally: os.environ.pop("STENCIL_TEMPLATES", None)
    return occ, res

def cells_of(res, name):
    occ2, rep = res[0], res[1]
    return rep["v2_cells"][name]["cells"]

def test_flagged_by_default():
    import templates_v2 as TV
    os.environ.pop("STENCIL_TEMPLATES", None)
    assert set(B.REGISTRY_B) <= set(TV.FLAGGED) and not set(TV.FLAGGED) & set(TV.enabled())
    assert {"roof_skin", "finial", "window_grid", "dome"} <= set(TV.enabled())

def test_arcade_capitals():
    occ, res = run("arcade_trim", "wall")
    c = [x for x in cells_of(res, "arcade_trim") if x[5]]
    assert c and all(x[4] and x[4]["type"] == "slab" and x[4]["align"] == "top" for x in c)
    assert not any(f.get("glass_cells") for f in res[2] if f.get("template") == "arcade")

def test_parapet_caps_stand_on_solid():
    occ, res = run("parapet_trim", "flat_box"); occ2 = res[0]
    c = [tuple(x[:3]) for x in cells_of(res, "parapet_trim") if x[5]]
    assert c and all(occ2[x, y - 1, z] for x, y, z in c)

def test_gable_rake_stairs_face_peak():
    occ, res = run("gable_trim", "gable_box")
    st = [x for x in cells_of(res, "gable_trim") if x[5] and x[4] and x[4].get("type") == "stairs"]
    assert st
    zs = [x[2] for x in st]; zm = (min(zs) + max(zs)) / 2.0
    for x in st:   # right face (+x): a = D-1-z, the peak is toward the run centre in z
        assert x[4]["facing"] == ("south" if x[2] < zm else "north")

def test_balcony_ring_closed_rail_corbels():
    occ, res = run("balcony_ring", "tower"); occ2 = res[0]
    c = [x for x in cells_of(res, "balcony_ring") if x[5]]
    deck = [x for x in c if x[4] and x[4]["type"] == "slab"]; rail = [x for x in c if x[4] and x[4]["type"] == "wall"]
    cor = [x for x in c if x[4] and x[4]["type"] == "stairs"]
    z = deck[0][1]
    assert {x[1] for x in deck} == {z} and {x[1] for x in rail} == {z + 1} and {x[1] for x in cor} == {z - 1}
    m = np.zeros((occ.shape[0], occ.shape[2]), bool)
    for x in deck: m[x[0], x[2]] = True
    assert ndimage.label(m, np.ones((3, 3)))[1] == 1                     # one closed 8-connected ring
    assert ndimage.binary_fill_holes(m).sum() > m.sum()
    assert G.detached(occ2) == G.detached(occ)

def test_pilasters_avoid_openings():
    occ, res = run("pilaster", "flat_box")
    c = [x for x in cells_of(res, "pilaster") if x[5] and x[3] == "p"]
    xs = sorted({x[0] for x in c}); assert len(xs) >= 4
    for f in G._windows3(occ, 48):
        u0, u1 = f["rect"]["u"]; assert not any(u0 <= x <= u1 for x in xs)

def test_column_shafts_even_and_attached():
    occ, res = run("column", "porch_box"); occ2 = res[0]
    c = [tuple(x[:3]) for x in cells_of(res, "column") if x[5]]
    xs = sorted({p[0] for p in c}); d = np.diff(xs)
    assert len(xs) >= 3 and d.max() - d.min() <= 1
    for x in xs:
        ys = sorted(p[1] for p in c if p[0] == x); z = [p[2] for p in c if p[0] == x][0]
        assert ys[0] == 0 and occ2[x, ys[-1] + 1, z]                      # ground to the overhang
    assert G.detached(occ2) == G.detached(occ)

def test_dormers_symmetric_one_pane_each():
    occ, res = run("dormer", "gable_box"); occ2 = res[0]
    g = [c for f in res[2] if f.get("template") == "dormer" for c in f["glass_cells"]]
    assert len(g) == 2
    xs = sorted(c[0] for c in g); W0, W1 = 4, occ.shape[0] - 5
    assert abs((xs[0] - W0) - (W1 - xs[1])) <= 1
    assert G.detached(occ2) == G.detached(occ)

def test_buttress_setoff_becomes_stairs():
    class P: pass
    occ = np.zeros((10, 10, 10), bool); occ[:, :8, 0:3] = True            # wall
    occ[4, :4, 3:5] = True; occ[4, 4:6, 3] = True                         # a pier with a set-off at y=3, z=4
    S_ = SV.Stamper(occ)
    for q in map(tuple, np.argwhere(occ)):
        if q[2] >= 3: S_.own[q] = "bp"
    r = B.buttress_caps(S_, {"plist": [{"id": "bp", "type": "buttress"}]})
    assert r["n"] >= 1 and S_.shapes[(4, 3, 4)]["type"] == "stairs" and S_.shapes[(4, 3, 4)]["facing"] == "north"
