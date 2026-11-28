"""Tier-1 templates (templates_v2.py) on synthetic hosts from the gallery harness. cd pipeline && python -m pytest tests/test_templates_v2.py -q"""
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import stamp_v2 as SV, template_gallery as TG

import pytest
@pytest.fixture(autouse=True)
def _all_templates(monkeypatch):   # unit tests cover the flagged templates too (scoped: no leak into other modules)
    monkeypatch.setenv("STENCIL_TEMPLATES", "all")

def _stamp(occ, P, feats=()):
    res = SV.stamp(occ.copy(), list(feats), P, log=lambda *a, **k: None)
    return res[0], res[1]["counts"], res[4], res[3], res[2], (res[5] if len(res) > 5 else {})

def test_roof_skin_gable_slopes_face_the_ridge():
    occ = TG.gable_box(24); P = {"parts": {"r": {"kind": "mass", "type": "roof.gable", "count": 1, "face": "top", "notes": "roof", "built_as": ["outline"]}}}
    occ2, c, shapes, own, *_ = _stamp(occ, P)
    st = {p: s for p, s in shapes.items() if s.get("type") == "stairs"}
    assert c.get("v2:roof_skin:skin", 0) > 100 and all(s.get("soft") for s in st.values())
    zc = (np.nonzero(occ.any(axis=(0, 1)))[0].min() + np.nonzero(occ.any(axis=(0, 1)))[0].max()) / 2.0
    for (x, y, z), s in st.items():                                # every slope stair rises toward the ridge (facing in)
        assert s["facing"] == ("north" if z > zc else "south") and s["half"] == "bottom"
    assert not (set(st) & set(own))

def test_roof_revolve_cone_rings_face_the_axis():
    occ = TG.cone_tower(48); P = {"parts": {"r": {"kind": "mass", "type": "roof.cone", "count": 1, "face": "top", "notes": "cone", "built_as": ["outline"]}}}
    occ2, c, shapes, *_ = _stamp(occ, P)
    assert c.get("v2:roof_revolve:revolve", 0) > 50
    W = occ.shape[0]; cx = W / 2.0
    for (x, y, z), s in shapes.items():
        if s.get("type") != "stairs": continue
        dx, dz = x + 0.5 - cx, z + 0.5 - cx
        want = {"west": dx > 0, "east": dx < 0, "north": dz > 0, "south": dz < 0}[s["facing"]]
        assert want                                                # never facing away from the axis

def test_opening_trim_sill_and_head_stairs():
    occ = TG.flat_wall(24); feats, P = TG.CASES["opening.lancet"][1](occ, 24)
    occ2, c, shapes, own, feats2, roles = _stamp(occ, P, feats)
    f = [f for f in feats2 if f.get("template")][0]
    sills = [p for p, s in shapes.items() if s.get("type") == "slab" and s.get("align") == "top"]
    assert len(sills) >= 3 and all(roles.get(p) == "trim" for p in sills)
    ys = {p[1] for p in sills}; assert ys == {f["rect"]["y"][0] - 1}             # one row under the opening
    heads = [(p, s) for p, s in shapes.items() if s.get("type") == "stairs" and s.get("half") == "top"]
    assert heads and all(roles.get(p) == "frame" for p, _ in heads)
    cx = (f["rect"]["u"][0] + f["rect"]["u"][1]) / 2.0
    for (x, y, z), s in heads: assert s["facing"] == ("east" if x > cx else "west")   # away from the axis
    assert not set(map(tuple, f["glass_cells"])) & set(sills)

def test_window_grid_pod_ring_glass_is_registered_and_set_back():
    occ = TG.pod_tower(48); feats, P = TG.CASES["window_grid"][1](occ, 48)
    P["parts"].pop("grid")
    occ2, c, shapes, own, feats2, roles = _stamp(occ, P, feats)
    wins = [f for f in feats2 if f.get("template") == "window_grid"]
    glass = {tuple(g) for f in wins for g in f["glass_cells"]}
    assert len(glass) >= 40
    from scipy import ndimage
    lab, k = ndimage.label(occ2); assert k == 1                    # nothing detached
    for (x, y, z) in glass:                                        # every pane looks out through an air cell (the removed ring)
        assert occ2[x, y, z] and any(not occ2[x + dx, y, z + dz] for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)))
    for f in wins:
        r = f["rect"]
        for x, y, z in f["glass_cells"]:
            u, pl = (x, z) if r["axis"] == "z" else (z, x)
            assert r["u"][0] <= u <= r["u"][1] and r["y"][0] <= y <= r["y"][1] and abs(pl - r["plane"]) <= 3

def test_window_grid_flat_curtain_wall():
    occ = TG.flat_box(24)
    P = {"parts": {"cw": {"kind": "feature", "type": "window_grid", "count": 1, "face": ["front"], "notes": "curtain wall", "built_as": ["set_back"]}}}
    occ2, c, shapes, own, feats2, roles = _stamp(occ, P)
    glass = [g for f in feats2 if f.get("template") == "window_grid" for g in f["glass_cells"]]
    assert len(glass) > 50 and any(r == "frame" for r in roles.values())

def test_dome_ribs_and_finial_slot():
    occ = TG.dome_drum(96); feats, P = TG.CASES["dome"][1](occ, 96)
    occ2, c, shapes, own, feats2, roles = _stamp(occ, P, feats)
    assert c.get("v2:dome:dome", 0) > 8
    ribs = [p for p, r in roles.items() if r == "trim" and own.get(p) == "d"]
    assert len(ribs) >= 16
    rods = sorted(p for p, s in shapes.items() if s.get("type") == "wall" and own.get(p) == "f")
    assert len(rods) == 3 and all(occ2[x, y - 1, z] for x, y, z in rods[:1])      # the rod stands on the crown
    xs = {p[0] for p in rods}; zs = {p[2] for p in rods}; assert len(xs) == 1 and len(zs) == 1

def test_finial_cross_on_cone_apex():
    occ = TG.cone_tower(48); feats, P = TG.CASES["finial"][1](occ, 48)
    occ2, c, shapes, own, feats2, roles = _stamp(occ, P, feats)
    rods = [p for p, s in shapes.items() if s.get("type") == "wall" and own.get(p) == "f"]
    assert len(rods) == 5                                                           # 3-high rod + 2 arms
    from scipy import ndimage
    assert ndimage.label(occ2)[1] == 1

def test_plinth_course_and_water_table():
    occ = TG.flat_box(48); P = {"parts": {"b": {"kind": "mass", "type": "plinth", "count": 1, "face": ["front"], "notes": "base", "built_as": ["outline"]}}}
    occ2, c, shapes, own, feats2, roles = _stamp(occ, P)
    zf = TG.front_plane(occ) + 1
    xs = range(5, occ.shape[0] - 5)
    assert all(occ2[x, 0, zf] and roles.get((x, 0, zf)) == "shadow" for x in xs)
    wt = [(x, y, z) for (x, y, z), s in shapes.items() if s.get("type") == "stairs" and z == zf]
    assert wt and all(shapes[p]["facing"] == "north" and shapes[p]["half"] == "bottom" for p in wt)
    from scipy import ndimage
    assert ndimage.label(occ2)[1] == 1

def test_cornice_two_rows_at_the_wall_top():
    occ = TG.flat_box(48); P = {"parts": {"c": {"kind": "feature", "type": "cornice", "count": 1, "face": ["front"], "notes": "cornice", "built_as": ["proud"]}}}
    occ2, c, shapes, own, feats2, roles = _stamp(occ, P)
    zf = TG.front_plane(occ) + 1; top = int(np.nonzero(occ.any(axis=(0, 2)))[0].max())
    row = [(x, top, zf) for x in range(5, occ.shape[0] - 5)]
    assert all(occ2[p] and roles.get(p) == "trim" for p in row)
    under = [p for p, s in shapes.items() if p[1] == top - 1 and p[2] == zf]
    assert under and all(shapes[p]["type"] == "stairs" and shapes[p]["half"] == "top" and shapes[p]["facing"] == "north" for p in under)

def test_chimney_cap_on_mesh_stack():
    occ = TG.gable_box(24); top = int(np.nonzero(occ.any(axis=(0, 2)))[0].max())
    occ[8:10, 10:top + 3, 8:10] = True                                              # a 2x2 stack through the roof
    P = {"parts": {"ch": {"kind": "feature", "type": "chimney", "count": 1, "face": ["top"], "notes": "brick chimney", "built_as": ["outline"]}}}
    occ2, c, shapes, own, feats2, roles = _stamp(occ, P)
    cap = [p for p, s in shapes.items() if s.get("type") == "slab" and own.get(p) == "ch"]
    assert len(cap) >= 8 and {p[1] for p in cap} == {top + 2}

def test_wall_pattern_timber_posts_and_no_cell_change():
    occ = TG.flat_box(24); feats, P = TG.CASES["opening.rect"][1](occ, 24)
    P["parts"]["t"] = {"kind": "feature", "type": "wall_pattern", "count": 1, "face": ["front"], "notes": "half-timbered frame", "built_as": ["proud"]}
    occ2, c, shapes, own, feats2, roles = _stamp(occ, P, feats)
    logs = {p: s for p, s in shapes.items() if s.get("type") == "log"}
    assert len(logs) > 30 and all(own[p] == "t" for p in logs)
    assert {s["axis"] for s in logs.values()} == {"x", "y"}                         # beams along the front (u = x), posts up
    glass = {tuple(g) for f in feats2 if f.get("template") for g in f["glass_cells"]}
    assert not set(logs) & glass and c.get("v2_docc:wall_pattern", 0) == 0
