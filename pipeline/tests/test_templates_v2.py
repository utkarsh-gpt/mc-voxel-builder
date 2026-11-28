"""Tier-1 templates (templates_v2.py) on synthetic hosts from the gallery harness. cd pipeline && python -m pytest tests/test_templates_v2.py -q"""
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import stamp_v2 as SV, template_gallery as TG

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
