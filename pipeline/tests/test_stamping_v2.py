"""Stamping redesign (DESIGN.md) unit tests: templates + LOD, material reconciliation, auto_cfg fixes, matching / speckle,
mirroring, ownership priority, mc_map template glass. Synthetic geometry only (no subject data).
    cd pipeline && python -m pytest tests/test_stamping_v2.py -q"""
import os, sys
import numpy as np
import pytest
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import stamp_templates as ST, materials as MT, stamp_v2 as SV, parts_list as PL

# ---------------------------------------------------------------- templates / LOD
def test_lancet_lod():
    assert ST.lancet(2, 5)["lod"] == "slot"
    s = ST.lancet(3, 7)
    assert s["lod"] == "pointed" and (1, 6) in s["cut"] and (0, 6) not in s["cut"]       # pointed head
    s5 = ST.lancet(5, 9)
    assert "mullion" in s5["lod"] and s5["cut"][(2, 0)] == 1 and (2, 0) not in s5["glass"]
    assert all(s5["cut"][k] == 2 for k in s5["glass"])

def test_round_and_rose_lod():
    assert ST.round_window(2, 2)["lod"] == "square"
    assert ST.round_window(5, 5)["lod"] == "disc"
    assert ST.round_window(7, 7)["lod"] == "disc+cross"
    r = ST.round_window(11, 11, rose=True)
    assert r["lod"].startswith("rose") and r["add"] and r["glass"]
    assert all(r["cut"][k] == 3 for k in r["glass"])
    assert r["cut"][(5, 5)] == 1                                                         # hub is tracery, not glass

def test_portal_steps_and_door():
    assert ST.portal(3, 7)["lod"] == "archivolt1"
    p = ST.portal(7, 10)
    assert p["lod"] == "archivolt3" and p["add"]                                           # gable over 2+ steps
    di = sorted({i for i, _ in p["door"]})
    assert di == [3] and {j for _, j in p["door"]} == {0, 1}                              # centred single leaf in odd width
    assert ST.portal(8, 10)["door"] and len({i for i, _ in ST.portal(8, 10)["door"]}) == 2

def test_arcade_and_belfry():
    a = ST.arcade(8, 4)
    assert a["lod"] == "3x2" and not a["glass"]
    b = ST.belfry(3, 8)
    assert "louvres" in b["lod"] and 1 in b["cut"].values() and not b["glass"]

# ---------------------------------------------------------------- materials
def test_lookup():
    assert MT.lookup("Dark grey slate") == "slate"
    assert MT.lookup("sandy-gold limestone") == "limestone"
    assert MT.lookup("stained glass") == "glass"
    assert MT.lookup("purple glazed tile") == "painted"
    assert MT.lookup("zzz") is None

def test_reconcile_slate_never_tan():
    r = MT.reconcile("slate", "#3c3f44", "#8b6a44")                                        # photo cluster was tan
    L, C, h = MT.lch(MT.hex2lab(r["hex"]))
    assert r["class"] == "neutral" and C < 9 and r["conflict"]
    assert "deepslate" in r["families"] and "sandstone" not in r["families"]

def test_reconcile_photo_wins_when_it_fits():
    r = MT.reconcile("slate", "#3c3f44", "#323234")
    assert r["hex"] == "#323234" and r["source"] == "photo"

def test_reconcile_unknown_name():
    r = MT.reconcile("unobtainium", "#aa2020", "#a82222")
    assert r["lex"] is None and r["source"] == "photo"

def test_block_guard():
    rec = MT.reconcile("slate", "#3c3f44", None)
    assert MT.block_ok(rec, MT.hex2lab("#404246")) and not MT.block_ok(rec, MT.hex2lab("#c49a62"))
    lime = MT.reconcile("limestone", "#c49a62", None)
    assert MT.block_ok(lime, MT.hex2lab("#d0b080")) and not MT.block_ok(lime, MT.hex2lab("#808080"))

# ---------------------------------------------------------------- auto_cfg fixes
def test_green_window_excludes_sandstone():
    import auto_cfg as AC
    sand = MT.hex2lab("#c49a62"); grass = MT.hex2lab("#5a7a3a")
    assert not AC._is_green(sand) and AC._is_green(grass)
    assert "moss" not in AC.colour_fams(*sand) and "sandstone" in AC.colour_fams(*sand)

def test_mask_loaded_by_path(tmp_path, monkeypatch):
    import auto_cfg as AC
    from PIL import Image
    monkeypatch.chdir(tmp_path); os.makedirs("refs")
    a = np.full((40, 40, 3), 236, np.uint8); a[10:30, 10:30] = (196, 154, 98)
    Image.fromarray(a).convert("RGB").save("refs/x.jpg")
    m = np.zeros((40, 40), np.uint8); m[12:28, 12:28] = 255; Image.fromarray(m).save("refs/x_mask.png")
    im, mk = AC._photo_and_mask("x")
    assert mk.sum() == 16 * 16                                                            # the mask file, not a threshold

def test_roof_role_low_sloped_cluster():
    import auto_cfg as AC
    cl = [{"lab": MT.hex2lab(h), "share": s, "hex": h} for h, s in (("#c49a62", 0.6), ("#36383c", 0.2), ("#6a5033", 0.2))]
    vs = [{"hfrac": 0.4, "up": 0.1, "sloped": 0.1}, {"hfrac": 0.52, "up": 0.6, "sloped": 0.8}, {"hfrac": 0.3, "up": 0.05, "sloped": 0.05}]
    named = AC._name_roles("__none__", cl, vs, [0.4, 0.52, 0.3])
    roles = {c["hex"]: r for _, c, r, *_ in named}
    assert roles["#36383c"] == "roof"

# ---------------------------------------------------------------- parts list v2
def test_parts_v1_normalize_infers_types():
    P = PL.normalize({"parts": {"rose_window": {"kind": "feature", "count": 1, "face": "front", "where": "centre", "notes": "big round window", "built_as": ["set_back"]},
                                "nave_roof": {"kind": "mass", "count": 1, "face": "top", "where": "top", "notes": "steep slate roof", "built_as": ["outline"],
                                              "material": {"name": "slate", "hex": "#3C3F44", "confidence": "0.8"}}}}, "t")
    assert P["parts"]["rose_window"]["type"] == "opening.rose" and P["parts"]["nave_roof"]["type"] == "roof.gable"
    assert P["parts"]["nave_roof"]["material"] == {"name": "slate", "hex": "#3c3f44", "confidence": 0.8}
    assert P["schema"] == 2

def test_each_side_means_both():
    P = {"parts": {"w": {"kind": "feature", "count": 6, "face": "right", "where": "along each side of the nave", "notes": "pointed windows", "built_as": ["set_back"]}}}
    p = next(PL.iter_parts(P))
    assert set(p["faces"]) == {"right", "left"}

# ---------------------------------------------------------------- stamp_v2 on a synthetic box
def _box():
    occ = np.zeros((30, 24, 40), bool); occ[4:26, 0:18, 4:36] = True                     # 22 x 18 x 32 block
    return occ

def _det(face, u0, u1, y0, y1, plane, kind="window", ring=15.0, arch=False):
    out = {"front": [0, 0, 1], "back": [0, 0, -1], "right": [1, 0, 0], "left": [-1, 0, 0]}[face]
    axis = "z" if face in ("front", "back") else "x"
    return {"kind": kind, "out": out, "rect": {"axis": axis, "plane": plane, "u": [u0, u1], "y": [y0, y1]}, "w": u1 - u0 + 1, "h": y1 - y0 + 1,
            "arch": arch, "ring": {"dE": ring}, "colour": "#303030"}

def test_speckle_dropped_and_rows_mirrored():
    occ = _box()
    feats = [_det("right", z, z + 1, 6, 11, 25) for z in (8, 14, 20, 26)]                # 4 lancets on the right face
    feats += [_det("right", 31, 31, 14, 14, 25, ring=2.0)]                                # 1x1 speckle
    P = {"parts": {"aisle_windows": {"kind": "feature", "type": "opening.lancet", "count": 8, "face": ["right", "left"], "where": "each side",
                                     "notes": "tall pointed windows", "built_as": ["set_back"]}}}
    occ2, rep, feats2, own, shapes, *_ = SV.stamp(occ, feats, P, log=lambda *a: None)
    c = rep["counts"]
    assert c.get("dropped_speckle") == 1
    assert c.get("mirrored:aisle_windows") == 4
    wins = [f for f in feats2 if f.get("template")]
    assert len([f for f in wins if f["view"] == "left"]) == 4 and len([f for f in wins if f["view"] == "right"]) == 4
    for f in wins:                                                                        # glass only on recess floors, inside the rect
        r = f["rect"]
        for x, y, z in f["glass_cells"]:
            u, pl = (x, z) if r["axis"] == "z" else (z, x)
            assert r["u"][0] <= u <= r["u"][1] and r["y"][0] <= y <= r["y"][1] and abs(pl - r["plane"]) <= 3
            assert occ2[x, y, z]
    assert own and all(occ2[k] for k in own)

def test_recess_depth_on_flattened_wall():
    occ = _box(); occ[4:26, 0:18, 35] = False; occ[10:12, 6:12, 35] = True                # bumpy facade: plane at z = 34
    P = {"parts": {"win": {"kind": "feature", "type": "opening.rect", "count": 1, "face": "front", "where": "front", "notes": "a window", "built_as": ["set_back"]}}}
    occ2, rep, feats2, own, *_ = SV.stamp(occ, [_det("front", 9, 12, 6, 10, 35, ring=20)], P, log=lambda *a: None)
    f = [f for f in feats2 if f.get("template")][0]
    assert f["rect"]["plane"] == 32                                                       # depth 2 behind the local plane (34)
    assert not occ2[10, 7, 34] and not occ2[10, 7, 33] and occ2[10, 7, 32]

def test_ownership_priority_big_first():
    occ = _box()
    feats = [_det("front", 12, 18, 4, 10, 35, ring=20), _det("front", 14, 15, 6, 8, 35, ring=20)]   # big round + overlapping small
    P = {"parts": {"rose": {"kind": "feature", "type": "opening.rose", "count": 1, "face": "front", "where": "centre", "notes": "round window", "built_as": ["set_back"]},
                   "w": {"kind": "feature", "type": "opening.rect", "count": 2, "face": "front", "where": "front", "notes": "small windows", "built_as": ["set_back"]}}}
    occ2, rep, feats2, own, *_ = SV.stamp(occ, feats, P, log=lambda *a: None)
    c = rep["counts"]
    assert any(k.startswith("template:opening.rose") for k in c)

def test_battlement_on_plateau():
    occ = _box()
    P = {"parts": {"cren": {"kind": "feature", "type": "parapet.battlement", "count": 1, "face": "top", "where": "top", "notes": "merlons on the roof edge", "built_as": ["proud"]}}}
    occ2, rep, *_ = SV.stamp(occ, [], P, log=lambda *a: None)
    assert rep["counts"].get("outline:cren") == 1 and occ2[:, 18].sum() > 10 and occ2[:, 19].sum() == 0

def test_flying_buttress_on_step():
    occ = np.zeros((40, 40, 40), bool)
    occ[10:30, 0:30, 5:35] = True                                                         # nave 30 tall
    occ[30:36, 0:14, 5:35] = True                                                         # aisle on the right, 14 tall
    P = {"parts": {"fb": {"kind": "feature", "type": "flying_buttress", "count": 2, "face": "right", "where": "right side", "notes": "arches over the aisle", "built_as": ["proud", "outline"]}}}
    occ2, rep, feats2, own, shapes, *_ = SV.stamp(occ, [], P, log=lambda *a: None)
    assert rep["counts"].get("proud:fb") == 2
    assert any(s.get("type") == "stairs" for s in shapes.values())
    from scipy import ndimage
    lab, n = ndimage.label(occ2)                                                          # 6-connected to the building
    assert n == 1

# ---------------------------------------------------------------- mc_map template glass
def test_feature_pass_template_glass_only_on_cells():
    os.environ["MC_GLASS"] = "windows"
    import importlib, mc_map as MM
    importlib.reload(MM)
    G = {}
    for x in range(0, 6):
        for y in range(0, 6):
            for z in range(0, 3): G[(x, y, z)] = {"id": "stone", "props": {}, "m": "wall", "role": "plain", "lab": MM.hex2lab("#808080")}
    f = {"kind": "window", "template": "opening.rect", "rect": {"axis": "z", "plane": 1, "u": [2, 3], "y": [2, 3]}, "out": [0, 0, 1], "w": 2, "h": 2,
         "arch": False, "colour": "#2a3550", "glass_cells": [[2, 2, 1], [3, 2, 1], [2, 3, 1], [3, 3, 1]], "kit": ""}
    for p in ((2, 2, 2), (3, 2, 2), (2, 3, 2), (3, 3, 2)): del G[p]
    log, built = MM.feature_pass(G, {"features": [f], "kits": {}}, {"wall": "stone"}, {"wall": ["stone"]}, (6, 6, 3))
    glass = {p for p, g in G.items() if g["id"] in MM.PANE_IDS}
    assert glass == {(2, 2, 1), (3, 2, 1), (2, 3, 1), (3, 3, 1)}
    assert log.get("template_windows") == 1 and not log.get("hoods") and not log.get("sills")


def test_infer_type_ignores_where_and_proud_parts():
    import parts_list as PL
    p = {"kind": "feature", "where": "under the windows of the chamber", "notes": "carved bracket", "built_as": ["proud"]}
    assert PL.infer_type("eave_ornament", p) not in PL.OPENING_TYPES_PL
    p2 = {"kind": "feature", "notes": "tall pointed window", "built_as": ["proud", "outline"]}
    assert PL.infer_type("trim", p2) not in PL.OPENING_TYPES_PL     # a proud part is never cut as an opening
    p3 = {"kind": "feature", "notes": "tall pointed window", "built_as": ["set_back"]}
    assert PL.infer_type("x", p3) in PL.OPENING_TYPES_PL


def test_colour_words_steer_stone_class():
    import materials as M
    assert M.lookup("tan rubble stone") == "limestone"
    assert M.lookup("rubble stone") == "grey_stone"
    assert M.lookup("grey sandstone") == "grey_stone"


def test_assign_is_optimal_not_first_come():
    import collections, stamp_v2 as SV
    dets = [{"w": 3, "h": 6}, {"w": 3, "h": 6}]
    oparts = [{"id": "a", "count": 1}, {"id": "b", "count": 1}]
    # greedy would give det0 -> a (2.0) and leave det1 with nothing (a full); optimal: det0 -> b, det1 -> a
    pairs = [(2.0, 0, "a"), (1.9, 0, "b"), (1.8, 1, "a")]
    cap = {"a": 1, "b": 1}; used = collections.Counter()
    got = SV._assign(dets, pairs, oparts, cap, used, lambda i: False)
    assert got == {0: "b", 1: "a"}


def test_pointed_types_are_never_two_wide():
    import stamp_templates as ST
    assert ST.lancet(2, 8)["w"] == 1 and ST.lancet(2, 8)["lod"] == "slot"
    assert ST.lancet(3, 4)["lod"] == "slot"                      # a pointed head needs h >= 5
    assert ST.lancet(3, 7)["lod"].startswith("pointed")


def test_size_row_uses_bay_period():
    import collections, numpy as np, stamp_v2 as SV
    class FI: pass
    fi = FI(); fi.S = np.full((40, 30), 5); fi.top = np.full(40, 29)
    row = [{"a0": 4 + 6 * k, "b0": 5, "w": 2, "h": 2} for k in range(5)]
    rep = collections.Counter()
    SV.size_row(row, "right", {"right": fi}, {"type": "opening.lancet"}, rep)
    assert all(o["w"] == 3 and o["h"] >= 7 for o in row)         # period 6 -> 3 wide (odd, <= period-2), h >= 2w+1
    cs = [o["a0"] + o["w"] / 2 for o in row]; assert len(set(np.diff(cs))) == 1


def test_parse_closes_truncated_json():
    import parts_list as PL
    assert PL._parse('{"parts": {"a": {"count": 1}}')["parts"]["a"]["count"] == 1


def test_lookup_head_noun_and_colour_words():
    import materials as M
    assert M.lookup("dark glazed glass") == "glass"
    assert M.lookup("lavender purple slate") == "painted"
    assert M.lookup("dark blue-grey slate") == "slate"
    assert M.lookup("light stone with dark wood trim") != "wood"


def test_bilateral_side_features_get_both_flanks():
    import parts_list as PL
    P = {"symmetry": "near", "parts": {"nave": {"kind": "mass"}, "win": {"kind": "feature", "parent": "nave", "face": "right", "built_as": ["set_back"], "notes": "pointed window"}}}
    q = {p["id"]: p for p in PL.iter_parts(P)}
    assert q["win"]["faces"] == ["right", "left"] and q["win"]["count"] == 2


def _scale_env(tmp_path, monkeypatch, parts):
    import json, os
    (tmp_path / "art/final/meta").mkdir(parents=True)
    if parts is not None: (tmp_path / "art/final/meta/s_parts.json").write_text(json.dumps(parts))
    monkeypatch.chdir(tmp_path)


def test_load_scale_haiku_height_then_ceiling(tmp_path, monkeypatch):
    import shape_fit as SF
    _scale_env(tmp_path, monkeypatch, {"size_estimate": {"height_m": 60, "width_m": 30, "confidence": 0.8}, "parts": {}})
    sc, s = SF.load_scale("s", (1.0, 2.0, 1.0))
    assert sc["branch"] == "haiku_height+conflict" or sc["branch"].startswith("haiku_height")
    _scale_env(tmp_path / "b", monkeypatch, {"size_estimate": {"height_m": 553, "confidence": 0.8}, "parts": {}})
    sc, s = SF.load_scale("s", (1.0, 10.0, 1.0))
    assert sc["branch"].endswith("+ceiling") and abs(s * 10.0 - (SF.SCALE_MAX_H - 1)) < 1e-6


def test_load_scale_min_feature_floor(tmp_path, monkeypatch):
    import shape_fit as SF
    parts = {"size_estimate": {"height_m": 10, "confidence": 0.8}, "parts": {
        "body": {"kind": "mass", "type": "wall", "photo_box": [0.0, 0.5, 1.0, 1.0]},
        "minaret": {"kind": "mass", "type": "tower", "photo_box": [0.9, 0.0, 1.0, 0.6]},
        "antenna": {"kind": "feature", "type": "spire", "photo_box": [0.5, 0.0, 0.505, 0.4]}}}
    _scale_env(tmp_path, monkeypatch, parts)
    sc, s = SF.load_scale("s", (10.0, 10.0, 10.0))
    assert "min_feature" in sc["branch"] and sc["thinnest_part"]["blocks_after"] >= 2 - 1e-6


def test_explicit_scale_wins(tmp_path, monkeypatch):
    import json, shape_fit as SF
    _scale_env(tmp_path, monkeypatch, {"size_estimate": {"height_m": 999}, "parts": {}})
    (tmp_path / "art/final/meta/s_scale.json").write_text(json.dumps({"length_m": 30}))
    sc, s = SF.load_scale("s", (2.0, 1.0, 1.0))
    assert sc["branch"] == "explicit" and abs(s - 15) < 1e-6


def test_balcony_rings_a_round_shaft():
    import numpy as np, stamp_v2 as SV
    occ = np.zeros((21, 40, 21), bool)
    X, Z = np.meshgrid(np.arange(21), np.arange(21), indexing="ij")
    disc = (X - 10) ** 2 + (Z - 10) ** 2 <= 9
    for y in range(40): occ[:, y, :] |= disc
    occ[:, 0, :] = True   # a base plate so the shaft is under 35% of the footprint
    S_ = SV.Stamper(occ); S_.S0 = {}
    n, why = S_.balcony("bal", (0.45, 1.0), ["front", "right", "back", "left"])
    assert n == 1 and why == "ok"
    ring = [p for p, k in S_.own.items() if k == "bal" and S_.shapes.get(p, {}).get("type") == "slab"]
    rail = [p for p, k in S_.own.items() if k == "bal" and S_.shapes.get(p, {}).get("type") == "wall"]
    assert len(ring) >= 12 and len(rail) >= 8 and len({p[1] for p in ring}) == 1


def test_gable_on_flat_wall_top():
    import numpy as np, stamp_v2 as SV
    occ = np.zeros((20, 20, 12), bool); occ[2:17, 0:10, 3:9] = True
    S_ = SV.Stamper(occ); S_.S0 = {}
    r = S_.gable(S_.faces["front"], "wall", check_id="gable")
    assert r == "ok"
    added = [p for p, k in S_.own.items() if k == "wall"]
    assert max(p[1] for p in added) >= 15        # apex ~ half the 15-wide wall above the top (y=9)


def test_gable_skipped_when_mesh_already_peaked():
    import numpy as np, stamp_v2 as SV
    occ = np.zeros((20, 24, 12), bool); occ[2:17, 0:10, 3:9] = True
    for x in range(2, 17):                                   # an existing stepped gable on the wall top
        occ[x, 10:10 + min(x - 2, 16 - x), 3:9] = True
    S_ = SV.Stamper(occ); S_.S0 = {}
    assert S_.gable(S_.faces["front"], "wall", check_id="gable") == "mesh_has_gable" and not S_.own


def test_low_confidence_estimate_falls_back_to_default(tmp_path, monkeypatch):
    import shape_fit as SF
    _scale_env(tmp_path, monkeypatch, {"size_estimate": {"height_m": 300, "confidence": 0.2}, "parts": {}})
    sc, s = SF.load_scale("s", (1.0, 1.0, 1.0))
    assert "haiku_low_conf" in sc["branch"] and s * 1.0 <= 64


def test_scale_height_rule_slender_tower(tmp_path, monkeypatch):
    """round 4 (Opus A2): a slender 553 m landmark is limited by the world height, not a flat 128"""
    import shape_fit as SF
    _scale_env(tmp_path, monkeypatch, {"size_estimate": {"height_m": 553, "width_m": 46, "confidence": 0.8}, "parts": {}})
    sc, s = SF.load_scale("s", (1.0, 12.0, 1.0), fill=0.02)
    assert sc["binding"] == "height" and abs(s * 12.0 - (SF.H_WORLD - 1)) < 1e-6 and SF.H_WORLD == 320
    assert sc["est_filled"] < SF.SCALE_MAX_FILLED


def test_scale_filled_budget_binds_dense_blocks(tmp_path, monkeypatch):
    import shape_fit as SF
    _scale_env(tmp_path, monkeypatch, {"size_estimate": {"height_m": 100, "width_m": 100, "confidence": 0.8}, "parts": {}})
    sc, s = SF.load_scale("s", (1.0, 1.0, 1.0), fill=0.9)
    assert sc["binding"] == "filled" and sc["est_filled"] <= SF.SCALE_MAX_FILLED * 1.001


def test_explicit_scale_hard_height(tmp_path, monkeypatch):
    import json, shape_fit as SF
    _scale_env(tmp_path, monkeypatch, {"parts": {}})
    (tmp_path / "art/final/meta/s_scale.json").write_text(json.dumps({"length_m": 100}))
    sc, s = SF.load_scale("s", (1.0, 20.0, 1.0), fill=0.01)
    assert sc["branch"] == "explicit+hard_ceiling" and abs(s * 20 - (SF.H_WORLD - 1)) < 1e-6


def test_fill_fraction_anisotropic():
    import trimesh, shape_fit as SF
    m = trimesh.creation.box((1.0, 12.0, 1.0))
    assert SF.fill_fraction(m) > 0.8
    c = trimesh.creation.cylinder(radius=0.5, height=12.0, sections=32); c.apply_transform(trimesh.transformations.rotation_matrix(1.5708, [1, 0, 0]))
    assert 0.6 < SF.fill_fraction(c) < 0.95
