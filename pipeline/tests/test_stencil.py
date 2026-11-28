"""Stencil v2 infrastructure (stencil.py, Opus round 4 B1-B5): facing map, apply / layers / protect / backing, connectivity
guard, legacy adapter equivalence, mc_map v2 shapes + vanilla stair corners. Synthetic geometry only.
    cd pipeline && python -m pytest tests/test_stencil.py -q"""
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import stencil as STC, stamp_v2 as SV

def _S(occ=None):
    if occ is None:
        occ = np.zeros((20, 16, 20), bool); occ[4:16, 0:12, 4:16] = True
    return SV.Stamper(occ)

def test_world_facing_right_is_cross_up_out():
    for face, out in STC.FACE_OUT.items():
        o = np.array(STC.DV[out]); r = np.array(STC.DV[STC.world_facing(face, "right")])
        assert (np.cross([0, 1, 0], o) == r).all()
        assert STC.world_facing(face, "in") == STC.OPP[out]
        assert STC.world_facing(face, "right", mirror=True) == STC.world_facing(face, "left")
    assert STC.shape_dict(STC.solid("stairs", facing="in", half="top"), "front") == {"type": "stairs", "facing": "north", "half": "top", "shape": "auto"}

def test_face_axes_match_stamper_faces():
    S_ = _S()
    for nm, F in S_.faces.items():
        p0 = np.array(F.xyz(5, 3, 5)); pa = np.array(F.xyz(6, 3, 5)); pn = np.array(F.xyz(5, 3, 6))
        assert tuple(pn - p0) == STC.DV[STC.FACE_OUT[nm]]          # +n = out
        assert tuple(pa - p0) == STC.DV[STC.FACE_RIGHT[nm]]        # +a = right
        assert SV._abn(F, tuple(int(c) for c in p0)) == (5, 3, 5)

def test_apply_recess_glass_backing_and_roles():
    S_ = _S(); F = S_.faces["front"]; ref = int(F.surf()[8, 5])
    st = STC.Stamp("face", "w", STC.L_OPEN, face="front", a0=7, b0=4, ref=ref)
    for i in range(3):
        for j in range(3): st.put(i, j, 0, STC.air())
        st.put(i, 3, 1, STC.solid("stairs", role="trim", facing="in", half="top"))      # hood above
    r = STC.apply(S_, st)
    assert r["ok"] and len(r["cut"]) == 9 and len(r["add"]) == 3
    for q in r["add"]: assert S_.shapes[q]["facing"] == "north" and S_.cv.role[q] == "trim"
    assert S_.cv.log["backing"] == 9 and all(S_.occ[x, y, ref - 1] for x, y, _ in r["cut"])
    assert all(S_.cv.role[(x, y, ref - 1)] == "shadow" for x, y, _ in r["cut"])

def test_layers_higher_wins_equal_keeps_existing_and_protect():
    S_ = _S(); F = S_.faces["front"]; ref = int(F.surf()[8, 5])
    a = STC.Stamp("face", "A", STC.L_OPEN, face="front", a0=8, b0=5, ref=ref).put(0, 0, 1, STC.solid(role="trim"))
    b = STC.Stamp("face", "B", STC.L_OPEN, face="front", a0=8, b0=5, ref=ref).put(0, 0, 1, STC.solid(role="accent"))
    c = STC.Stamp("face", "C", STC.L_TRIM, face="front", a0=8, b0=5, ref=ref).put(0, 0, 1, STC.solid(role="deck"))
    p = (8, 5, ref + 1)
    STC.apply(S_, a); STC.apply(S_, b); assert S_.own[p] == "A"
    STC.apply(S_, c); assert S_.own[p] == "C"
    d = STC.Stamp("face", "D", STC.L_ADDON, face="front", a0=8, b0=6, ref=ref).put(0, 0, 1, STC.solid(protect=True))
    e = STC.Stamp("face", "E", STC.L_ADDON, face="front", a0=8, b0=6, ref=ref).put(0, 0, 1, STC.air())
    STC.apply(S_, d); STC.apply(S_, e); assert S_.occ[8, 6, ref + 1] and S_.own[(8, 6, ref + 1)] == "D"
    assert S_.cv.log["conflicts"] >= 2

def test_guard_rolls_back_a_cut_that_detaches_mass():
    occ = np.zeros((12, 20, 12), bool); occ[5:7, 0:10, 5:7] = True; occ[2:10, 10:13, 2:10] = True   # thin stem + a cap
    S_ = _S(occ)
    st = STC.Stamp("volume", "cut", STC.L_OPEN)
    for x in range(5, 7):
        for z in range(5, 7): st.cells[(x, 5, z)] = STC.air(through=True)
    r = STC.apply(S_, st)
    assert r["rolled_back"] and S_.occ[5:7, 5, 5:7].all() and S_.cv.log["rollbacks"] == 1
    small = STC.Stamp("volume", "cut", STC.L_OPEN, cells={(5, 5, 5): STC.air(through=True)})
    assert not STC.apply(S_, small)["rolled_back"] and not S_.occ[5, 5, 5]

def test_legacy_adapter_matches_v1_geometry():
    from tests.test_stamping_v2 import _box, _det
    P = {"parts": {"aw": {"kind": "feature", "type": "opening.lancet", "count": 8, "face": ["right", "left"], "where": "each side",
                          "notes": "tall pointed windows", "built_as": ["set_back"]},
                   "rose": {"kind": "feature", "type": "opening.rose", "count": 1, "face": "front", "where": "centre", "notes": "round window", "built_as": ["set_back"]}}}
    feats = [_det("right", z, z + 1, 6, 11, 25) for z in (8, 14, 20, 26)] + [_det("front", 9, 19, 3, 13, 35, ring=20)]
    out = {}
    for flag in ("1", "0"):
        os.environ["STENCIL_V1"] = flag
        try: out[flag] = SV.stamp(_box(), [dict(f) for f in feats], P, log=lambda *a: None)
        finally: os.environ.pop("STENCIL_V1", None)
    o1, o2 = out["1"][0], out["0"][0]
    assert out["1"][1]["stencil_path"] == "v1" and out["0"][1]["stencil_path"] == "v2"
    b = _box(); cut1, cut2 = b & ~o1, b & ~o2
    assert (cut1 != cut2).sum() <= 0.05 * max(1, cut1.sum())                # same recesses / tracery (v2 trim only adds outside)
    g = lambda r: sorted(map(tuple, (c for f in r[2] if f.get("template") for c in f["glass_cells"])))
    assert g(out["1"]) == g(out["0"])
    assert out["0"][5] and set(out["0"][5]) <= set(out["0"][3]) | set(map(tuple, np.argwhere(o2)))

def test_glass_feature_groups_round_band_by_plane():
    S_ = _S(); cells = [(x, 6, 15) for x in range(6, 10)] + [(15, 6, z) for z in range(6, 9)]
    fs = STC.register_glass_by_face(S_, cells, "band")
    assert sorted(f["view"] for f in fs) == ["front", "right"] and all(f["template"] for f in fs)

# ---------------------------------------------------------------- mc_map v2 shapes / stair corners
def test_place_v2_shapes():
    import mc_map as MM
    lab = MM.lab_of(MM.BL["spruce_planks"], "side")
    bid, pr, _ = MM._place("spruce_planks", {"type": "trapdoor", "facing": "south", "half": "top", "open": True}, ["spruce_planks"], lab)
    assert MM.BL[bid]["shape"] == "trapdoor" and pr == {"facing": "south", "half": "top", "open": "true"}
    bid, pr, _ = MM._place("oak_log", {"type": "log", "axis": "x"}, ["oak_log"], MM.lab_of(MM.BL["oak_log"], "side"))
    assert pr == {"axis": "x"}
    bid, pr, _ = MM._place("stone_bricks", {"type": "rod", "facing": "up"}, ["stone_bricks"], MM.lab_of(MM.BL["stone_bricks"], "side"))
    assert MM.BL[bid]["shape"] in ("wall", "fence", "full_block")

def test_vanilla_stair_corners():
    import mc_map as MM
    S = lambda f: {"id": "stone_brick_stairs", "props": {"facing": f, "half": "bottom", "shape": "auto"}}
    G = {(0, 0, 0): S("north"), (1, 0, 0): S("north"), (0, 0, 1): S("west")}     # an L of eave stairs
    MM.stair_shapes(G)
    assert G[(0, 0, 0)]["props"]["shape"] == "inner_left" and G[(1, 0, 0)]["props"]["shape"] == "straight"
    G = {(0, 0, 0): S("north"), (0, 0, -1): S("west")}                             # back neighbour faces west = ccw(north)
    MM.stair_shapes(G)
    assert G[(0, 0, 0)]["props"]["shape"] == "outer_left"
    assert all(g["props"]["shape"] != "auto" for g in G.values())

# ---------------------------------------------------------------- catalog vocabulary (template_catalog.json)
def test_vocabulary_36_types_and_aliases_roundtrip():
    import parts_list as PL
    assert len(PL.VTYPES) == 36 and "cornice" in PL.VTYPES and "window_grid" in PL.VTYPES
    for old, (vt, f) in PL.ALIASES.items():
        assert PL.key_of(vt, f) == old, old                               # every v1 name is an alias of a catalog type + fields
    assert PL.infer_type("x", {"type": "window", "head": "pointed"}) == "opening.lancet"
    assert PL.infer_type("x", {"type": "window", "infill": "louvre"}) == "belfry_opening"
    assert PL.infer_type("x", {"type": "roof", "style": "mansard"}) == "roof.mansard"
    assert PL.infer_type("main_cornice", {"kind": "feature"}) == "cornice"
    assert PL.infer_type("front_colonnade", {"kind": "feature"}) == "column"
    assert PL.infer_type("roof_finial", {"kind": "feature"}) == "pinnacle"
    P = PL.normalize({"parts": {"r": {"kind": "mass", "type": "roof", "style": "hip", "notes": "hipped roof", "built_as": ["outline"]},
                                "w": {"kind": "feature", "type": "window", "head": "horseshoe", "infill": "nonsense", "face": "front", "notes": "arched", "built_as": ["set_back"]}}}, "t")
    assert P["parts"]["r"]["type"] == "roof.hip" and P["parts"]["r"]["vtype"] == "roof" and P["parts"]["r"]["style"] == "hip"
    assert P["parts"]["w"]["vtype"] == "window" and P["parts"]["w"]["head"] == "horseshoe" and "infill" not in P["parts"]["w"]

# ---------------------------------------------------------------- gallery harness
def test_gallery_runs_clean_without_render():
    import template_gallery as TG
    pal = TG.PALETTES["stone"]; infos = []
    for name in ("opening.lancet", "opening.rose", "portal", "balcony"):
        hosts, _ = TG.CASES[name]
        infos.append(TG.run_case(name, hosts[0], 24, pal, "/tmp", render=False))
    for i in infos:
        assert i["stencil_path"] == "v2" and i["detached_new"] <= 0 and i["glass_not_exposed"] == 0 and not i["canvas"]["rollbacks"], i
        assert i["lod"], i

def test_bridge_mast_gaps():
    import numpy as np, run_combined as RC
    o = np.zeros((9, 40, 9), bool); o[2:7, 0:20, 2:7] = True; o[4, 20:25, 4] = True; o[4, 30:36, 4] = True   # mast, 5-row gap
    o[0, 30:33, 0] = True                                                                                       # off to the side: kept as is
    out, n = RC.bridge_mast_gaps(o)
    assert n == 5 and out[4, 25:30, 4].all() and not out[0, 0:30, 0].any()

def test_bridge_skips_flat_pieces():
    import numpy as np, run_combined as RC
    o = np.zeros((9, 30, 9), bool); o[2:7, 0:20, 2:7] = True; o[3:6, 23, 3:5] = True   # a flat 3x2 slab 3 rows above: not a mast
    assert RC.bridge_mast_gaps(o)[1] == 0
