#!/usr/bin/env python3
"""Map the textured voxel finals to Minecraft 26.3 blocks (rules: MC_BLOCK_RULES.md).
cost(block | slot) = dE2000(target, block face colour) + W_N * noise mismatch + W_T * (1 - technique score) + guards,
slots = (material, shade, role); roles: trim->outline, shadow->hatching/cross-hatching, rough->stippling/scumbling, smooth->glazing.
usage: python mc_map.py [windmill cottage bonsai]"""
import json, sys, collections, os, math, numpy as np
from pathlib import Path
from skimage import color as skc
import mc_features, mc_render, detail_metrics
import materials as _materials
_REPO = Path(__file__).resolve().parent.parent
MC = os.environ.get("MC_BLOCKS", str(_REPO / "mc-blocks"))
D = json.load(open(f"{MC}/blocks.json")); BL = {b["id"]: b for b in D["blocks"]}
EXC = json.dumps(json.load(open(f"{MC}/excluded.json")))
CHAINS = D["gradient_chains"]
W_N, W_T, TECH_SLACK, NOISE_SCALE = 1.2, 4.0, 8.0, 0.5
CRISP = {"windmill": {("stone", "dark_detail"), ("cap_slate", "sail_white"), ("stone", "sail_white")},
         "cottage": {("wall_white", "door_red"), ("wall_white", "glass_dark"), ("thatch", "door_red"), ("door_red", "glass_dark")},
         "bonsai": {("pot", "soil"), ("pot", "foliage"), ("pot", "moss")}}
BAN_FAM = {"ore", "utility", "glazed_terracotta", "coral", "sculk", "light", "froglight", "ice", "gourd", "concrete_powder", "metal"}
BAN_ID = {"bookshelf", "chiseled_bookshelf", "tnt", "jukebox", "note_block", "sponge", "wet_sponge", "beehive", "bee_nest", "barrel", "melon",
          "pumpkin", "carved_pumpkin", "jack_o_lantern", "slime_block", "honey_block", "magma_block", "shroomlight", "crying_obsidian",
          "gold_block", "diamond_block", "emerald_block", "lapis_block", "iron_block", "netherite_block", "raw_gold_block", "raw_iron_block",
          "raw_copper_block", "lodestone", "reinforced_deepslate", "bedrock", "budding_amethyst", "suspicious_sand", "suspicious_gravel",
          "dried_kelp_block", "crimson_nylium", "warped_nylium", "mycelium", "podzol", "respawn_anchor", "potent_sulfur", "chiseled_resin_bricks", "petrified_oak_slab",
          "creaking_heart"}   # creaking_heart: a mob-spawner log with a face texture, never a building block
# material -> block families builders would use for it (out-of-family blocks pay W_FAM; keeps stone looking like stone)
FAMILIES = {
 "stone": {"stone", "andesite", "tuff", "diorite", "calcite", "deepslate", "dripstone", "sandstone", "mud", "basalt", "granite", "end_stone"},
 "cap_slate": {"deepslate", "blackstone", "basalt", "tuff", "stone", "andesite", "concrete", "terracotta", "wool"},
 "sail_white": {"wood", "quartz", "calcite", "wool", "concrete", "diorite", "snow", "terracotta"},
 "dark_detail": {"deepslate", "blackstone", "basalt", "concrete", "wool", "wood", "obsidian", "terracotta"},
 "wall_white": {"concrete", "wool", "quartz", "calcite", "snow", "terracotta", "diorite"},
 "thatch": {"wood", "mud", "tuff", "stone", "terracotta", "wool", "organic", "sandstone", "moss", "andesite", "dripstone", "soil"},
 "moss": {"moss", "terracotta", "wool", "concrete", "organic", "stone", "soil"},
 "door_red": {"wood", "terracotta", "concrete", "wool", "brick", "nether_brick", "granite"},
 "glass_dark": {"deepslate", "blackstone", "concrete", "wool", "obsidian", "basalt"},
 "chimney_brick": {"brick", "mud", "terracotta", "granite", "nether_brick", "wood"},
 "foliage": {"moss", "wool", "concrete", "terracotta", "organic"},
 "trunk": {"wood", "mud", "terracotta", "soil", "granite", "dripstone"},
 "pot": {"terracotta", "brick", "nether_brick", "wool", "concrete", "wood", "granite"},
 "soil": {"soil", "mud", "wood", "terracotta", "wool"},
 # new set (cathedral / landscape / turtle)
 "limestone": {"sandstone", "mud", "terracotta", "dripstone", "granite", "end_stone", "calcite"},   # warm honey stone: no greys
 "roof_slate": {"deepslate", "blackstone", "basalt", "tuff", "stone", "andesite", "concrete", "terracotta", "wool", "purpur"},
 "window_dark": {"deepslate", "blackstone", "basalt", "concrete", "wool", "obsidian", "terracotta", "wood"},
 "grass": {"moss", "soil", "terracotta", "wool", "concrete", "organic"},
 "rock_grey": {"stone", "andesite", "tuff", "diorite", "deepslate", "dripstone", "calcite", "basalt", "granite", "mud"},
 "rock_ochre": {"sandstone", "red_sandstone", "terracotta", "mud", "dripstone", "granite", "stone"},
 "rock_dark": {"deepslate", "blackstone", "basalt", "tuff", "stone", "andesite"},
 "sand": {"sandstone", "soil", "terracotta", "wool", "concrete", "calcite", "end_stone"},
 "water": {"prismarine", "concrete", "terracotta", "wool", "copper", "glazed_terracotta"},
 "foam": {"quartz", "calcite", "wool", "concrete", "snow", "diorite"},
 "shell": {"wood", "mud", "terracotta", "soil", "dripstone", "tuff", "stone", "granite", "moss"},
 "skin": {"stone", "andesite", "tuff", "terracotta", "wool", "concrete", "mud", "dripstone", "diorite", "calcite"},
 "coral": {"terracotta", "wool", "concrete", "copper", "resin", "brick", "granite"},
 "coral_pink": {"terracotta", "wool", "concrete", "granite", "brick", "cherry", "wood"},
 "algae": {"moss", "terracotta", "wool", "concrete", "organic"},
 "fan": {"purpur", "terracotta", "wool", "concrete", "amethyst"},
 # Little Hagia Sophia (brick + stone masonry, rendered drum, lead roofs)
 "masonry": {"brick", "mud", "terracotta", "granite", "stone", "andesite", "tuff", "dripstone", "nether_brick"},
 "drum_render": {"terracotta", "brick", "granite", "mud", "concrete", "dripstone"},
 "lead_roof": {"stone", "andesite", "tuff", "deepslate", "concrete", "terracotta", "basalt", "calcite", "diorite"},
 # suburban house (painted lap siding, dark wood trim, asphalt shingles)
 "siding": {"wood", "sandstone", "end_stone", "terracotta", "wool", "concrete", "calcite", "quartz"},
 "trim_brown": {"wood", "terracotta", "mud", "brick", "granite", "soil"},
 "roof_shingle": {"brick", "terracotta", "granite", "mud", "nether_brick", "wood", "red_sandstone", "resin"},
 # gate (pale fantasy stone, slate roofs, lit slit windows)
 "gate_stone": {"stone", "andesite", "diorite", "calcite", "tuff", "end_stone", "sandstone", "mud", "dripstone"},
 "window_lit": {"terracotta", "concrete", "wool", "wood", "sandstone", "honeycomb"},
 # rapunzel_tower
 "shaft_stone": {"sandstone", "end_stone", "terracotta", "mud", "dripstone", "calcite", "granite"},   # warm tan shaft
 "plaster": {"sandstone", "end_stone", "terracotta", "wool", "concrete", "calcite", "quartz", "diorite"},
 "timber": {"wood", "terracotta", "mud", "brick", "granite", "soil"},
 "corbel": {"terracotta", "brick", "granite", "mud", "nether_brick", "red_sandstone", "wood"},
 "ivy": {"moss", "terracotta", "wool", "concrete", "organic"}}
W_FAM = 10.0
# role-suited families: when another block is within PREF_SLACK dE of the best colour match, take the one a builder would use
# for that role (a brown roof in brick/terracotta rather than granite, trim in wood). Not for siding: pale paint has no
# natural family and sandstone (L 81) was picked over end_stone_bricks (L 87) for a L 94 wall
PREFER = {"roof_shingle": {"brick", "terracotta", "nether_brick", "mud"}, "trim_brown": {"wood"},
          "roof_slate": {"deepslate", "blackstone", "stone"}, "chimney_brick": {"brick"},
          # buff-grey limestone / pale fantasy stone: a grey stone block when one is within PREF_SLACK (was yellow sandstone on the v2 windmill and the gate)
          "stone": {"stone", "andesite", "tuff", "diorite"}, "gate_stone": {"stone", "andesite", "tuff", "diorite", "calcite"}}
PREF_SLACK = 4.0
# per-subject overrides of PREFER (fix round, Nov 26): the v2 windmill's speckled white diorite read as "not stone";
# andesite is within 0.3 dE of diorite for the drawn buff-grey and reads as clean grey masonry
PREFER_SUBJ = {"windmill_v2": {"stone": {"andesite", "stone"}}}
PREFER_NOW = dict(PREFER)

_SUBJ = None
_AUTO = {}

def _auto(subject=None):
    s = subject if subject is not None else _SUBJ
    if not s: return {}
    if s not in _AUTO:
        rec = {}
        fp = f"art/final/meta/{s}_autocfg.json"
        if os.path.exists(fp):
            try: rec = json.load(open(fp)) or {}
            except Exception: rec = {}
        _AUTO[s] = rec
    return _AUTO[s]

def _fallback_fams(mat):
    s = (mat or "").lower()
    if any(w in s for w in ("window", "glass", "pane", "dark_detail")):
        return set(FAMILIES.get("window_dark") or {"deepslate", "blackstone", "basalt", "concrete", "wool", "obsidian", "terracotta", "wood"})
    if any(w in s for w in ("roof", "slate", "shingle", "thatch", "cap")):
        return set(FAMILIES.get("roof_slate") or {"deepslate", "blackstone", "basalt", "tuff", "stone", "terracotta", "brick"})
    if any(w in s for w in ("trim", "timber", "wood", "door", "frame")):
        return set(FAMILIES.get("trim_brown") or {"wood", "terracotta", "mud", "brick", "granite", "soil"})
    if any(w in s for w in ("grass", "foliage", "ivy", "moss", "algae")):
        return set(FAMILIES.get("foliage") or {"moss", "terracotta", "wool", "concrete", "organic"})
    if any(w in s for w in ("ground", "soil", "sand")):
        return set(FAMILIES.get("sand") or {"soil", "mud", "sandstone", "terracotta"})
    if any(w in s for w in ("body", "skin", "shell")):
        return set(FAMILIES.get("shell") or {"wood", "mud", "terracotta", "stone"})
    return set(FAMILIES.get("stone") or {"stone", "andesite", "tuff", "diorite", "sandstone", "terracotta", "mud", "calcite"})

def fams_for(mat, subject=None):
    """FAMILIES entry, else auto-cfg families, else a role/colour/name fallback. Never raises KeyError."""
    if not mat: return set()
    if mat in FAMILIES: return set(FAMILIES[mat])
    rec = _auto(subject)
    fams = (rec.get("families") or {}).get(mat)
    if fams: return set(fams)
    role = (rec.get("roles") or {}).get(mat)
    if role:
        try:
            import auto_cfg
            if role in auto_cfg.ROLE_FAMS: return set(auto_cfg.ROLE_FAMS[role])
        except Exception:
            pass
    return _fallback_fams(mat)

def prefer_for(mat, subject=None):
    """PREFER / PREFER_SUBJ first, then auto-cfg prefer. Returns a set or None."""
    if mat in PREFER_NOW and PREFER_NOW[mat]: return set(PREFER_NOW[mat])
    rec = _auto(subject)
    pref = (rec.get("prefer") or {}).get(mat)
    return set(pref) if pref else None

LEGACY = os.environ.get("MC_LEGACY", "0") == "1"   # A/B switch: 1 = the mapper as it was before DETAIL_DISCOVERY P0
ACCENT_MAX_DE = float(os.environ.get("MC_ACCENT_MAX_DE", 20.0 if LEGACY else 10.0))   # was 20: white_terracotta on sandstone (16 dE) read as pink patches
NATURAL_OK = {"grass_block"}                  # biome-tinted, but the dataset stores its plains-tinted colours; only used via NATURAL
NATURAL = {"grass": {"grass_block": 10.0}}
NATURAL_TOP = {"grass": "grass_block"}   # top-exposed voxels of the material use the natural block (its top face is what is seen)    # builder prior (dE bonus): terrain materials prefer the vanilla natural block
SAT_CAP = False                               # new set: reject blocks far more saturated than the target (no garish lime/orange)
STRICT = {"cathedral": {"limestone", "roof_slate", "window_dark"}, "cathedral_stamped": {"limestone", "roof_slate", "window_dark"}, "hagia": {"masonry", "drum_render", "lead_roof", "window_dark"}, "house": {"siding", "trim_brown", "roof_shingle", "window_dark"}, "landscape": {"rock_grey", "rock_ochre", "rock_dark", "sand", "foam", "water"}, "turtle": {"skin"},
          "windmill_v2": {"stone", "cap_slate", "window_dark"}, "cottage_v2": {"wall_white", "window_dark", "chimney_brick", "thatch"},
          "gate": {"gate_stone", "roof_slate"}}
STRICT_NOW = set()   # set per run: materials whose out-of-family blocks are not allowed at all
CLASSES_NOW = {}     # set per run from auto_cfg "classes" (parts list v2 materials): chroma class / hue window per part material
MAX_STEP = 15.0   # a new ramp block must be within this dE2000 of a block already in the material's ramp
TECH = {"trim": ["outline"], "shadow": ["hatching", "cross_hatching"], "rough": ["stippling", "scumbling"], "smooth": ["glazing"], "plain": []}
def allowed(b):
    return (b["shape"] == "full_block" and not b["emits_light"] and not b["partially_transparent"] and not b["gravity"] and not b["animated"]
            and (not b["biome_tinted"] or b["id"] in NATURAL_OK) and b["family"] not in BAN_FAM and b["id"] not in BAN_ID and not b["id"].startswith("waxed_")
            and "infested" not in b["id"] and not (b.get("sides_differ"))
            and (b["id"] in NATURAL_OK or not (b.get("faces_differ") and (b.get("face_delta_e00") or 0) > 15 and b.get("subfamily") not in ("log", "wood", "stripped_log", "stripped_wood"))))
CAND = [b for b in D["blocks"] if allowed(b)]
def lab_of(b, face): return np.array(b["faces"][face]["lab"] if face in b.get("faces", {}) else b["overall"]["lab"], float)
def dE(a, b): return float(skc.deltaE_ciede2000(np.asarray(a, float)[None], np.asarray(b, float)[None])[0])
def hex2lab(h): return skc.rgb2lab(np.array([[[int(h[i:i+2], 16) for i in (1, 3, 5)]]], float)/255)[0, 0]
def lch(l): return l[0], float(np.hypot(l[1], l[2])), float(np.degrees(np.arctan2(l[2], l[1])) % 360)
GREYISH = {"stone", "gate_stone"}   # warm-grey stones: a tinted albedo (C* 12-16) may still take a grey stone block
def hue_ok(t, c, neutral=12):
    _, Ct, ht = lch(t); _, Cb, hb = lch(c)
    if Ct < neutral:                                   # near-neutral target: greys, or low-chroma blocks of a similar hue
        return Cb < Ct + 10 and (Cb < 6 or abs((hb - ht + 180) % 360 - 180) < 50)
    if Cb < 0.35*Ct: return False                 # do not grey out a coloured material
    return abs((hb - ht + 180) % 360 - 180) < 40
def face_lab(b, f_top): return f_top*lab_of(b, "top") + (1 - f_top)*lab_of(b, "side")
def tech_score(b, role):
    ts = TECH[role]; T = b.get("pattern", {}).get("techniques", {})
    return max(T.get(t, 0) for t in ts) if ts else None
def ramp_hood(base):
    """blocks that can extend the base block's ramp: same family/subfamily, shared gradient chains, 2-hop nearest graph"""
    out = {base}
    for c in CHAINS:
        if base in c["blocks"]: out |= set(c["blocks"])
    nb = {n["id"] for n in BL[base].get("nearest", [])} if isinstance(BL[base].get("nearest"), list) else set()
    for n in list(nb): out |= {m["id"] for m in BL.get(n, {}).get("nearest", [])} if n in BL and isinstance(BL[n].get("nearest"), list) else set()
    out |= nb; fam = BL[base]["family"]; out |= {b["id"] for b in CAND if b["family"] == fam}
    return out
HATCH_POOL = {b["id"] for b in CAND if max(b.get("pattern", {}).get("techniques", {}).get(t, 0) for t in ("hatching", "cross_hatching")) >= 0.3}
CHROMA_GUARD = os.environ.get("MC_CHROMA_GUARD", "1") == "1"
CHROMA_MIN, CHROMA_KEEP, CHROMA_MAX_L = 8.0, 0.5, 45.0   # dark (L* < 45) chromatic targets (C* >= 8) keep at least half their chroma
def slot_cost(b, s, base_L=None, used=()):
    """base_L: L* of the block chosen for the next shade toward the base (same sign), so the ramp stays monotonic"""
    c = face_lab(b, s["f_top"]); de = dE(s["lab"], c)
    if not hue_ok(s["lab"], c, 16 if s["m"] in GREYISH else 12): return 1e9, de
    if s["m"] in CLASSES_NOW and not _materials.block_ok(CLASSES_NOW[s["m"]], c): return 1e9, de   # colour-family guard (slate never tan)
    if CHROMA_GUARD:   # SME-15 house fix: a chromatic target (brown trim C* 10) must not be matched by a grey block (pale_oak_wood
        Ct, Cb = float(np.hypot(*s["lab"][1:])), float(np.hypot(*c[1:]))   # C* 4.7): next to pale siding it reads as a black stain
        if Ct >= CHROMA_MIN and s["lab"][0] < CHROMA_MAX_L and Cb < CHROMA_KEEP*Ct: return 1e9, de
    noise = W_N*min(3.0, abs(s["lstd"] - b["overall"]["l_stddev"])/3.0)
    ts = tech_score(b, s["role"]); tech = W_T*(1 - ts) if ts is not None else 0.0
    mono = 0.0
    if base_L is not None:
        L = c[0]
        if s["sh"] < 0 and L > base_L + 1: mono = 10
        if s["sh"] > 0 and L < base_L - 1: mono = 10
    reuse = -2.0 if b["id"] in used else 0.0
    fam = 0.0 if b["family"] in fams_for(s["m"]) else (1e9 if s["m"] in STRICT_NOW else W_FAM)
    if b["id"] in NATURAL_OK and b["id"] not in NATURAL.get(s["m"], {}): return 1e9, de
    fam -= NATURAL.get(s["m"], {}).get(b["id"], 0.0)
    if SAT_CAP:
        Ct, Cb = float(np.hypot(*s["lab"][1:])), float(np.hypot(*c[1:]))
        if Ct >= 12 and Cb > 1.6*Ct + 8: return 1e9, de
    sp = shape_pen(b["id"], s.get("need"))
    return de + noise + tech + mono + reuse + fam + sp, de - NATURAL.get(s["m"], {}).get(b["id"], 0.0) + sp   # natural prior + shape penalty count in the technique slack
def choose(s, pool, base_L=None, used=()):
    sc = [(slot_cost(BL[i], s, base_L, used), i) for i in pool if i in BL and allowed(BL[i])]
    ok = [x for x in sc if x[0][0] < 1e8]
    if not ok:   # hue guard rejected everything: plain nearest colour (in-family first for strict materials)
        fam_ok = [x for x in sc if s["m"] not in STRICT_NOW or BL[x[1]]["family"] in fams_for(s["m"])] or sc
        if s["m"] in CLASSES_NOW:
            fam_ok = [x for x in fam_ok if _materials.block_ok(CLASSES_NOW[s["m"]], face_lab(BL[x[1]], s["f_top"]))] or fam_ok
        return min(((x[0][1], x[1]) for x in fam_ok), default=(None, None))[1]
    sc = ok
    best_de = min(x[0][1] for x in sc)
    pref = prefer_for(s["m"])
    if pref:
        pr = [x for x in sc if BL[x[1]]["family"] in pref and x[0][1] <= best_de + PREF_SLACK]
        if pr: sc = pr; best_de = min(x[0][1] for x in sc)
    sc = [x for x in sc if x[0][1] <= best_de + TECH_SLACK]          # technique may never cost more than +8 dE
    return min(sc)[1]
# ---------- shapes ----------
TEX_SLAB = {}
for b in D["blocks"]:
    if b["shape"] == "slab" and b["id"] not in BAN_ID: TEX_SLAB.setdefault((tuple(b["textures"]["side"]), tuple(b["textures"]["top"])), b["id"])
def slab_of(bid):
    b = BL[bid]; return TEX_SLAB.get((tuple(b["textures"]["side"]), tuple(b["textures"]["top"])))
def trapdoor_of(bid):
    b = BL[bid]
    if b["family"] == "wood" and b.get("wood_type"):
        t = f"{b['wood_type']}_trapdoor"; return t if t in BL else None
    if b["family"] == "copper":
        for ox in ("oxidized", "weathered", "exposed"):
            if bid.startswith(ox) or bid.startswith("waxed_" + ox): return f"{ox}_copper_trapdoor" if f"{ox}_copper_trapdoor" in BL else None
        return "copper_trapdoor"
    return None
TEX_STAIRS = {}
for b in D["blocks"]:
    if b["shape"] == "stairs" and not b["id"].startswith("waxed_"): TEX_STAIRS.setdefault((tuple(b["textures"]["side"]), tuple(b["textures"]["top"])), b["id"])
def stairs_of(bid):
    b = BL[bid]; return TEX_STAIRS.get((tuple(b["textures"]["side"]), tuple(b["textures"]["top"])))
stairs_exists = stairs_of
TEX_WALL = {}
for b in D["blocks"]:
    if b["shape"] == "wall": TEX_WALL.setdefault(b["textures"]["side"][0], b["id"])
def wall_of(bid):
    b = BL[bid]; return TEX_WALL.get(b["textures"]["side"][0]) if b["shape"] in ("full_block", "slab", "stairs") else None
PANE_IDS = {b["id"] for b in D["blocks"] if b["shape"] == "pane"}
# Glass panes are switched off (user, Nov 26: "they keep popping up everywhere"); MC_ALLOW_PANES=1 restores them.
# blocks.json has no full glass blocks, so windows are filled with the nearest solid block from dark/neutral building
# families instead (concrete, terracotta, wool, deepslate, blackstone, wood ...).
ALLOW_PANES = os.environ.get("MC_ALLOW_PANES", "0") == "1"
WINDOW_FILL_FAM = {"concrete", "terracotta", "wool", "deepslate", "blackstone", "obsidian", "basalt", "tuff"}
PANES = sorted(PANE_IDS) if ALLOW_PANES else [b["id"] for b in CAND if b["family"] in WINDOW_FILL_FAM]
# MC_GLASS=windows (SME-14): glass comes back ONLY in explicit window openings built by the feature pass (detected / hand
# windows with a kit). Paint-stage dark clusters (window_kit), door transoms and everything else stay solid, and the
# safety sweep below still removes any pane that is not one of those feature-window cells, so glass cannot leak onto
# walls or roofs again. Neutral / dark / warm stained panes only (no lime, magenta ... tints).
GLASS_WINDOWS = os.environ.get("MC_GLASS", "") == "windows" and not ALLOW_PANES
GLASS_OK = [b for b in ("glass_pane", "black_stained_glass_pane", "gray_stained_glass_pane", "light_gray_stained_glass_pane",
                        "brown_stained_glass_pane", "yellow_stained_glass_pane", "orange_stained_glass_pane",
                        "cyan_stained_glass_pane", "light_blue_stained_glass_pane") if b in PANE_IDS]
KIT_PANES = GLASS_OK if GLASS_WINDOWS else PANES
LIT_BACK = "shroomlight"   # warm light block behind lit-window glass (MC_GLASS=windows only)
KIT_GLASS = set()   # cells where the feature pass put window glass (the only cells a pane may survive in)
# ---------- shape-aware block choice (DETAIL_DISCOVERY.md P0.1) ----------
# A block that cannot take the shapes its voxels need flattens them to full cubes (white_terracotta has no stairs/slabs).
# Each slot records the share of its voxels that need a slab / stairs / thin vertical piece; a block pays W_SHAPE per unit of
# share it cannot realise. The penalty also counts inside the technique slack, so a shape-capable block may win over a
# slightly closer colour.
W_SHAPE = 0.0 if LEGACY else float(os.environ.get("MC_W_SHAPE", 30.0))
def shape_kind(s):
    if not s: return None
    t = s.get("type")
    if t == "slab": return "slab"
    if t == "stairs": return "stairs"
    if t == "vslab" and not s.get("backed"): return "vthin"
    return None
def can_shape(bid, kind):
    if kind == "slab": return slab_of(bid) is not None or trapdoor_of(bid) is not None
    if kind == "stairs": return stairs_of(bid) is not None
    if kind == "vthin": return wall_of(bid) is not None or trapdoor_of(bid) is not None
    return True
def shape_pen(bid, need):
    return W_SHAPE*sum(f for k, f in (need or {}).items() if not can_shape(bid, k))
FACE_OPP = {"south": "north", "north": "south", "east": "west", "west": "east"}
_PLACE = {}
def place(bid, shape, mat_blocks, target, mat=None):
    key = (bid, json.dumps(shape, sort_keys=True), tuple(mat_blocks), tuple(np.round(np.asarray(target)/2)), mat)
    if key not in _PLACE: _PLACE[key] = _place(bid, shape, mat_blocks, target, mat)
    return _PLACE[key]
def _place(bid, shape, mat_blocks, target, mat=None):
    """(block id, props, note) for a voxel's sub-block shape"""
    if not shape: return bid, {}, "full"
    t = shape.get("type"); size = shape.get("size", 0.5)
    if t == "slab":
        half = "top" if shape.get("align") == "top" else "bottom"
        td = trapdoor_of(bid)
        if size <= 0.3 and td and dE(target, lab_of(BL[td], "top")) <= 10: return td, {"half": half, "open": "false", "facing": "north"}, "trapdoor"
        sl = slab_of(bid)
        if not sl:   # nearest material block that has a slab, if close in colour
            fam = fams_for(mat)
            for pool in (set(mat_blocks), {b["id"] for b in CAND if b["family"] in fam}):     # material's own ramp first, then its families
                alt = sorted([(dE(target, lab_of(BL[m], "top" if half == "bottom" else "side")), m) for m in pool if slab_of(m)])
                if alt and alt[0][0] <= 6: sl = slab_of(alt[0][1]); break
        return (sl, {"type": half}, "slab") if sl else (bid, {}, "full (no slab)")
    if t == "vslab":
        if LEGACY:
            if size > 0.3: return bid, {}, "full (half-width vertical piece)"
        elif shape.get("backed"):
            # a skin layer on a wall (solid cell behind its flush side): round to the nearest whole block instead of
            # inflating a 1/4 skin into a full cube (that inflation is what made surfaces lumpy)
            if size <= 0.3 and not trapdoor_of(bid): return None, {}, "dropped (1/4 skin)"
            if size > 0.3: return bid, {}, "full (half-width skin)"
        else:
            # free-standing thin piece (mullion, pinnacle, spire edge, fin): stone gets its wall block, centred
            wl = wall_of(bid)
            if not wl:
                for pool in (set(mat_blocks), {b["id"] for b in CAND if b["family"] in fams_for(mat)}):
                    alt = sorted([(dE(target, lab_of(BL[m], "side")), m) for m in pool if wall_of(m)])
                    if alt and alt[0][0] <= 10: wl = wall_of(alt[0][1]); break
            if wl and not trapdoor_of(bid): return wl, {}, "wall (thin piece)"
            if size > 0.3: return bid, {}, "full (half-width vertical piece)"
        td = trapdoor_of(bid)
        if td and dE(target, lab_of(BL[td], "side")) > 10: td = None
        if not td:   # a trapdoor of a close-coloured wood/copper block (e.g. pale oak for white sails)
            alt = sorted([(dE(target, lab_of(BL[t], "side")), t) for t in BL if BL[t]["shape"] == "trapdoor" and not t.startswith("waxed_")
                          and BL[t]["family"] in fams_for(mat)])     # only trapdoor families that suit this material
            if alt and alt[0][0] <= 10: td = alt[0][1]
        if td: return td, {"open": "true", "facing": FACE_OPP.get(shape.get("align"), "north"), "half": "bottom"}, "trapdoor (vertical)"
        return bid, {}, "full (no vertical piece)"
    if t == "stairs":
        props = {"facing": shape["facing"], "half": shape.get("half", "bottom"), "shape": shape.get("shape", "straight")}
        st = stairs_of(bid)
        if not st:   # the stair of the material's closest block that has one (own ramp first, then its families)
            fam = fams_for(mat)
            for pool in (set(mat_blocks), {b["id"] for b in CAND if b["family"] in fam}):
                alt = sorted([(dE(target, lab_of(BL[m], "side")), m) for m in pool if stairs_of(m)])
                if alt and alt[0][0] <= 12: st = stairs_of(alt[0][1]); break
        return (st, props, "stairs") if st else (bid, {}, "full (no stairs for material)")
    if t == "trapdoor":   # stencil v2: an explicit trapdoor (shutter, plate, fascia); nearest-colour trapdoor of the material's families
        td = trapdoor_of(bid)
        if td and dE(target, lab_of(BL[td], "side")) > 12: td = None
        if not td:
            alt = sorted([(dE(target, lab_of(BL[x], "side")), x) for x in BL if BL[x]["shape"] == "trapdoor" and not x.startswith("waxed_")
                          and BL[x]["family"] in fams_for(mat)]) or sorted([(dE(target, lab_of(BL[x], "side")), x) for x in BL if BL[x]["shape"] == "trapdoor" and not x.startswith("waxed_")])
            if alt and alt[0][0] <= 14: td = alt[0][1]
        if td: return td, {"facing": shape.get("facing", "north"), "half": shape.get("half", "bottom"), "open": "true" if shape.get("open") else "false"}, "trapdoor (v2)"
        if not shape.get("open"):
            sl = slab_of(bid); return (sl, {"type": shape.get("half", "bottom")}, "slab (no trapdoor)") if sl else (bid, {}, "full (no trapdoor)")
        return bid, {}, "full (no trapdoor)"
    if t == "log":   # stencil v2: an axis-aligned pillar block (logs, quartz/purpur pillars, basalt) keeps its axis
        if any(bid.endswith(x) for x in ("_log", "_wood", "_stem", "_hyphae", "pillar", "basalt", "bone_block", "hay_block", "bamboo_block")):
            return bid, {"axis": shape.get("axis", "y")}, "log (v2)"
        return bid, {}, "full"
    if t in ("bars", "chain", "rod"):   # no bars / chain / rod blocks in the dataset: the material's thin post (wall, else a fence)
        t = "wall" if t == "rod" else "fence"
        shape = dict(shape, type=t)
    if t in ("wall", "fence"):   # shape_fit.py thin posts; connect() sets the arms afterwards
        if t == "wall":
            wl = wall_of(bid)
            if not wl:
                for pool in (set(mat_blocks), {b["id"] for b in CAND if b["family"] in fams_for(mat)}):
                    alt = sorted([(dE(target, lab_of(BL[m], "side")), m) for m in pool if wall_of(m)])
                    if alt and alt[0][0] <= 10: wl = wall_of(alt[0][1]); break
            if wl: return wl, {}, "wall"
        fences = sorted([(dE(target, lab_of(BL[f], "side")), f) for f in BL if BL[f]["shape"] == "fence"])
        if fences and fences[0][0] <= 12: return fences[0][1], {}, "fence"
        return None, {}, "dropped (no thin block close in colour)"
    return bid, {}, "full"
# ---------- window kit (DETAIL_DISCOVERY.md P0.3) ----------
# A dark window cluster at least 2 blocks tall becomes: glass pane in the wall plane (2/16 thick, so it reads recessed),
# a dark backing block behind it, an upside-down stair hood above (in the wall plane, step toward the inside) and a
# top-slab sill one block out under it. Single dark specks are noise from the paint stage and go back to the wall block.
WINDOW_KIT = not LEGACY and os.environ.get("MC_WINDOW_KIT", "1") == "1"
WINDOW_MATS = {"window_dark", "glass_dark"}
BACKING = "polished_blackstone"
DIR4 = {(1, 0, 0): "east", (-1, 0, 0): "west", (0, 0, 1): "south", (0, 0, -1): "north"}
N6 = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))
def _add(p, d): return (p[0]+d[0], p[1]+d[1], p[2]+d[2])
def _components(cells):
    cells, seen, out = set(cells), set(), []
    for p in cells:
        if p in seen: continue
        st, comp = [p], []; seen.add(p)
        while st:
            q = st.pop(); comp.append(q)
            for d in N6:
                r = _add(q, d)
                if r in cells and r not in seen: seen.add(r); st.append(r)
        out.append(comp)
    return out
def window_kit(G, base_of, mat_blocks, size, near=None):
    """near: cells the feature pass built; a dark cluster within 2 cells of them is the same window seen by the paint
    stage (off by a block) and goes back to the wall instead of becoming a second window beside the feature one"""
    W, H, D = size; log = collections.Counter()
    def inb(p): return 0 <= p[0] < W and 0 <= p[1] < H and 0 <= p[2] < D
    def full(g): return BL[g["id"]]["shape"] == "full_block" and not g["props"]
    for comp in _components([p for p, g in G.items() if g["m"] in WINDOW_MATS]):
        ys = [p[1] for p in comp]; out = collections.Counter(d for p in comp for d in DIR4 if _add(p, d) not in G)
        dup = bool(near) and any((p[0] + dx, p[1] + dy, p[2] + dz) in near for p in comp for dx in (-2, -1, 0, 1, 2) for dy in (-1, 0, 1) for dz in (-2, -1, 0, 1, 2))
        roof = sum(_add(p, (0, 1, 0)) not in G for p in comp) >= 0.5*len(comp)   # dark patch on a roof / chimney top (air above), not in a wall
        if roof: log["roof_reverted"] += 1
        if max(ys) - min(ys) + 1 < 2 or not out or dup or roof:      # speck (or a duplicate of a feature window, or a roof patch): back to the wall material
            if dup: log["dup_reverted"] += 1
            for p in comp:
                nb = collections.Counter(G[_add(p, d)]["m"] for d in N6 if _add(p, d) in G and G[_add(p, d)]["m"] not in WINDOW_MATS)
                m2 = nb.most_common(1)[0][0] if nb else None
                if m2 and m2 in base_of: G[p] = dict(G[p], id=base_of[m2], props={}, m=m2); log["specks_reverted"] += 1
            continue
        d_out = out.most_common(1)[0][0]; d_in = (-d_out[0], 0, -d_out[2]); inward = DIR4[d_in]
        lab = np.mean([G[p]["lab"] for p in comp], 0)
        pane = min(PANES, key=lambda b: dE(lab, lab_of(BL[b], "side")))
        cs = set(comp)
        for p in comp:
            G[p] = dict(G[p], id=pane, props={}, m="glass"); log["panes"] += 1
            q = _add(p, d_in)
            if q in G and q not in cs and all(_add(q, d) in G for d in N6) and BACKING in BL:
                G[q] = dict(G[q], id=BACKING, props={}); log["backing"] += 1
        for p in comp:
            a = _add(p, (0, 1, 0))
            if a in cs or a not in G or G[a]["m"] in WINDOW_MATS or not full(G[a]) or _add(a, d_out) in G: continue
            st, props, note = place(G[a]["id"], {"type": "stairs", "facing": inward, "half": "top"}, mat_blocks.get(G[a]["m"], [G[a]["id"]]), G[a]["lab"], G[a]["m"])
            if note == "stairs": G[a] = dict(G[a], id=st, props=props); log["hoods"] += 1
        for p in comp:
            b = _add(p, (0, -1, 0)); s_ = _add(b, d_out)
            if b in cs or b not in G or s_ in G or not inb(s_) or not full(G[b]): continue
            sl, props, note = place(G[b]["id"], {"type": "slab", "size": 0.5, "align": "top"}, mat_blocks.get(G[b]["m"], [G[b]["id"]]), G[b]["lab"], G[b]["m"])
            if note == "slab": G[s_] = dict(G[b], id=sl, props=props); log["sills"] += 1
        log["windows"] += 1
    return dict(log)
# ---------- feature pass (FEATURES.md) ----------
# Openings and small parts from feature_detect.py (art/final/meta/NAME_features.json), built as Minecraft detail:
#  window  -> glass pane in the wall plane (one pane colour per repeating row, so every bay matches), dark backing behind,
#             upside-down stair hood above, top-slab sill one block out; arched windows (>= 2 wide) get upside-down corner
#             stairs at the head so the opening reads round-topped
#  door    -> open wooden trapdoors flush with the inner face (a recessed door leaf, since doors are not in the dataset),
#             upside-down stair lintel above
#  chimney -> column of brick/stone full blocks from the roof to the drawn top, slab cap
#  spire   -> wall-post column (antenna, finial, minaret tip)
# Runs before window_kit, which then only handles dark clusters the features did not cover.
FEATURES = not LEGACY and os.environ.get("MC_FEATURES", "1") == "1"
UDIR = {"z": (1, 0, 0), "x": (0, 0, 1)}
DIR4_INV = {"east": (1, 0, 0), "west": (-1, 0, 0), "south": (0, 0, 1), "north": (0, 0, -1)}            # along-facade axis for a rect on a z-plane / x-plane
def feature_pass(G, fj, base_of, mat_blocks, size):
    feats = fj["features"]; kits = fj.get("kits", {})
    W, H, D = size; log = collections.Counter(); kit_pane = {}; kit_lit = {}; built = set()
    def full(g): return BL[g["id"]]["shape"] == "full_block" and not g["props"]
    def inb(p): return 0 <= p[0] < W and 0 <= p[1] < H and 0 <= p[2] < D
    def skin(rect, out, u, y):
        """first solid cell going inward from just outside the facade plane (facades are not perfectly flat)"""
        for k in range(-1, 3):
            pl = rect["plane"] - k*(out[0] + out[2])
            p = (u, y, pl) if rect["axis"] == "z" else (pl, y, u)
            if p in G and G[p]["m"] != "frame": return p        # trim another opening put outside the wall is not the wall
        return None
    def nearest(shape, lab, fam=None, extra=()):
        ids = [t for t in BL if BL[t]["shape"] == shape and t not in BAN_ID and not t.startswith("waxed_") and not t.endswith("_nylium") and (fam is None or BL[t]["family"] in fam)] + [e for e in extra if e not in BAN_ID]
        return min(ids, key=lambda t: dE(lab, lab_of(BL[t], "side"))) if ids else None
    def kit_of(f): return kits.get(f.get("kit") or f"{f['kind']}|{int(bool(f.get('arch')))}|{f['w']}|{f['h']}", {})
    # one frame material per subject style (consistent across kits): trim trapdoor + the shelf of the same wood
    frame = {}
    for k, ki in kits.items():
        if ki.get("frame_colour") and ki["style"] in ("surround", "shutters", "sill_only"):
            fl = hex2lab(ki["frame_colour"]); td = nearest("trapdoor", fl, {"wood"}, ["iron_trapdoor"] if "iron_trapdoor" in BL else [])
            wood = BL[td].get("wood_type"); sh = f"{wood}_shelf" if wood and f"{wood}_shelf" in BL else nearest("shelf", fl)
            frame[k] = {"trapdoor": td, "shelf": sh, "style": ki["style"]}
    groups = collections.defaultdict(list)
    for f in feats:
        if f.get("rect") and f["kind"] in ("window", "door"): groups[(f["kind"], bool(f.get("arch")), f["w"], f["h"])].append(f)
    for gk, fs in groups.items():
        lab = np.mean([hex2lab(f["colour"]) for f in fs], 0); tgt = lab.copy(); tgt[0] = min(tgt[0], 45)
        fc = kits.get(f"{gk[0]}|{int(gk[1])}|{gk[2]}|{gk[3]}", {}).get("fill_colour")
        if fc: tgt = hex2lab(fc)   # a hand fill colour from the parts list (lit windows are bright, not darkened glass)
        # glass reads darker than the drawn window (frame + glazing average): the pane nearest a darkened version
        kit_pane[gk] = min(KIT_PANES, key=lambda b: dE(tgt, lab_of(BL[b], "side")))
        kit_lit[gk] = bool(fc) and GLASS_WINDOWS and hex2lab(fc)[0] > 55   # lit window behind glass: a warm light block
    def trim(q, facing, blk, what):
        """an open trapdoor flush against the wall face (panel on the side opposite to 'facing' = the wall side)"""
        if q in G or not inb(q) or not blk: return False
        G[q] = {"id": blk, "props": {"facing": facing, "half": "bottom", "open": "true", "powered": "false", "waterlogged": "false"}, "m": "frame", "role": "trim", "lab": lab_of(BL[blk], "side")}
        built.add(q); log[what] += 1; return True
    for gk, fs in groups.items():
        kind, arch = gk[0], gk[1]; pane = kit_pane[gk]; lit = kit_lit.get(gk, False)
        for f in fs:
            r = f["rect"]; out = tuple(f["out"]); d_out = out; d_in = (-out[0], 0, -out[2]); inward, outward = DIR4[d_in], DIR4[d_out]
            ua = UDIR[r["axis"]]; u0, u1 = r["u"]; y0, y1 = r["y"]; ki = kit_of(f); fr = frame.get(f.get("kit") or "", None) if f.get("kit") else None
            if fr is None:   # kits keyed without 'kit' field (older features json): match by key
                fr = frame.get(f"{f['kind']}|{int(bool(f.get('arch')))}|{f['w']}|{f['h']}")
            if f.get("template") and kind == "window":
                # stamp_v2 template window: the stamp already cut the opening (pointed head, mullions, tracery). Glass goes only
                # on the template's glass cells (the recess floor), dark backing behind; no hood, sill, frame or arch stairs.
                ng = 0
                for c in f.get("glass_cells") or []:
                    q = tuple(c)
                    if q not in G or q in built: continue
                    G[q] = dict(G[q], id=pane, props={}, m="glass", role="plain"); built.add(q); KIT_GLASS.add(q); ng += 1
                    b = _add(q, d_in)
                    if b in G and b not in built and all(_add(b, d) in G for d in N6) and BACKING in BL: G[b] = dict(G[b], id=BACKING, props={}); built.add(b); log["backing"] += 1
                log["template_panes"] += ng; log["template_windows" if ng else "template_window_skipped"] += 1; log[kind + "s"] += 1
                continue
            cells = {}
            for u in range(u0, u1 + 1):
                for y in range(y0, y1 + 1):
                    p = skin(r, out, u, y)
                    if p and p not in built: cells[(u, y)] = p
            if len(cells) < max(1, 0.5*(u1 - u0 + 1)*(y1 - y0 + 1)): log[f"{kind}_skipped"] += 1; continue
            style = fr["style"] if fr else "none"
            recess = False
            if kind == "window" and style == "surround" and fr and fr["trapdoor"]:
                # framed window, built the way builders do it: the glass moves one block in (a reveal) and the wall-plane cells
                # of the opening hold the trim: head = closed trapdoor (top half), sill = closed trapdoor (bottom half), jambs =
                # open trapdoors on the two side edges. Trim is 3/16 thick and flush with the wall face (nothing sticks out).
                recess = all(_add(p, d_in) in G and _add(p, d_in) not in built for p in cells.values())
            if recess:
                td = fr["trapdoor"]; uneg, upos = DIR4[tuple(-c for c in ua)], DIR4[ua]
                for (u, y), p in cells.items():
                    q = _add(p, d_in); G[q] = dict(G[q], id=pane, props={}, m="glass"); built.add(q); log["panes"] += 1; KIT_GLASS.add(q)
                    q2 = _add(q, d_in)
                    if q2 in G and all(_add(q2, d) in G for d in N6) and BACKING in BL: G[q2] = dict(G[q2], id=BACKING, props={}); log["backing"] += 1
                    pr = None
                    if y == y1: pr = {"facing": outward, "half": "top", "open": "false"}; what = "frame_heads"
                    elif y == y0: pr = {"facing": outward, "half": "bottom", "open": "false"}; what = "frame_sills"
                    elif u == u0 and u1 > u0: pr = {"facing": upos, "half": "bottom", "open": "true"}; what = "frame_jambs"
                    elif u == u1 and u1 > u0: pr = {"facing": uneg, "half": "bottom", "open": "true"}; what = "frame_jambs"
                    if pr: G[p] = {"id": td, "props": dict(pr, powered="false", waterlogged="false"), "m": "frame", "role": "trim", "lab": lab_of(BL[td], "side")}; log[what] += 1
                    else: del G[p]; log["reveal_air"] += 1
                    built.add(p)
                log["recessed_windows"] += 1
            elif kind == "window":
                for (u, y), p in cells.items():
                    corner = arch and (u1 - u0) >= 1 and y == y1 and u in (u0, u1)
                    if corner:
                        side = DIR4[tuple(-c for c in ua)] if u == u0 else DIR4[ua]   # solid half toward the wall beside it
                        st, props, note = place(G[p]["id"], {"type": "stairs", "facing": side, "half": "top"}, mat_blocks.get(G[p]["m"], [G[p]["id"]]), G[p]["lab"], G[p]["m"])
                        if note == "stairs": G[p] = dict(G[p], id=st, props=props); log["arch_corners"] += 1; built.add(p); continue
                    G[p] = dict(G[p], id=pane, props={}, m="glass"); log["panes"] += 1; built.add(p); KIT_GLASS.add(p)
                    q = _add(p, d_in)
                    if lit and q in G and q not in built and all(_add(q, d) in G for d in N6) and LIT_BACK in BL:   # enclosed: only seen through the glass   # lit window: warm light behind the yellow glass
                        G[q] = dict(G[q], id=LIT_BACK, props={}, m="window_lit"); built.add(q); log["lit_backing"] += 1
                    elif q in G and all(_add(q, d) in G for d in N6) and BACKING in BL: G[q] = dict(G[q], id=BACKING, props={}); log["backing"] += 1
            else:
                # real doors: 2 tall at the bottom of the opening; 2+ wide -> double door (centred), extra width -> glass sidelights,
                # extra height -> glass transom. Leaf flush with the inner face (facing = outward), so the door reads recessed.
                dk = kits.get(f.get("kit", ""), ki)
                dl = hex2lab(dk.get("colour") or f["colour"]); mat = dk.get("material", "wood")
                fam = {"metal"} if mat == "metal" else ({"wood"} if mat == "wood" else None)
                door = nearest("door", dl, fam) or nearest("door", dl)
                w = u1 - u0 + 1; dbl = w >= 2 or dk.get("double")
                leaves = [u0 + (w - 2)//2, u0 + (w - 2)//2 + 1] if (dbl and w >= 2) else [u0 + (w - 1)//2]
                lv = np.array(DIR4_INV[outward]); left = (lv[2], 0, -lv[0])       # the placing player's left (player faces 'facing')
                for i, u in enumerate(leaves):
                    pl = cells.get((u, y0))
                    if not pl or (pl[1] > 0 and _add(pl, (0, -1, 0)) not in G): continue   # a door needs a block under it (or the ground at y 0)
                    toward_low = (i == 0)                                        # this leaf's hinge sits on its outer edge
                    hinge_dir = tuple(-c for c in ua) if toward_low else ua
                    hinge = "left" if (len(leaves) == 1 or np.dot(left, hinge_dir) > 0) else "right"
                    if len(leaves) == 1: hinge = "left"
                    for half, dy in (("lower", 0), ("upper", 1)):
                        p = (pl[0], pl[1] + dy, pl[2])
                        if not inb(p): continue
                        G[p] = {"id": door, "props": {"facing": outward, "half": half, "hinge": hinge, "open": "false", "powered": "false"}, "m": "door", "role": "trim", "lab": dl}
                        built.add(p); log["door_halves"] += 1
                for (u, y), p in cells.items():
                    if p in built: continue
                    if u in leaves and y <= y0 + 1: continue
                    if ALLOW_PANES: G[p] = dict(G[p], id=pane, props={}, m="glass"); built.add(p); log["door_glass"] += 1   # transom / sidelights
                    else:   # no panes: transom / sidelights become the door's own wood (a wide arched door panel, as on the cottage)
                        pk = nearest("full_block", dl, {"wood"}) or pane
                        G[p] = dict(G[p], id=pk, props={}, m="door"); built.add(p); log["door_panel"] += 1
                # threshold: a top slab step just outside the sill line (only where nothing is there and the wall below supports it)
                for u in range(u0, u1 + 1):
                    pb = cells.get((u, y0))
                    if not pb: continue
                    b_ = _add(pb, (0, -1, 0)); s_ = _add(b_, d_out)
                    if b_ in G and full(G[b_]) and s_ not in G and inb(s_):
                        sl, props, note = place(G[b_]["id"], {"type": "slab", "size": 0.5, "align": "top"}, mat_blocks.get(G[b_]["m"], [G[b_]["id"]]), G[b_]["lab"], G[b_]["m"])
                        if note == "slab": G[s_] = dict(G[b_], id=sl, props=props); built.add(s_); log["thresholds"] += 1
            if f.get("template"):   # stamp_v2 door: the archivolts are the stamp's; no lintel, frame or sill on top of them
                log["template_doors"] += 1; log[kind + "s"] += 1; continue
            # head: hood (window) / lintel (door) in the wall plane over each top cell
            for u in range(u0, u1 + 1):
                p = cells.get((u, y1))
                if not p: continue
                a = _add(p, (0, 1, 0))
                if a in G and a not in built and full(G[a]) and _add(a, d_out) not in G:
                    st, props, note = place(G[a]["id"], {"type": "stairs", "facing": inward, "half": "top"}, mat_blocks.get(G[a]["m"], [G[a]["id"]]), G[a]["lab"], G[a]["m"])
                    if note == "stairs": G[a] = dict(G[a], id=st, props=props); built.add(a); log["hoods" if kind == "window" else "lintels"] += 1
            # frame (only when the photo/drawings show one). Builders' trapdoor trick: trapdoors in the cells just in front of the
            # opening, so the trim is 3/16 thick and the glass/door reads recessed behind it:
            #   head = closed trapdoor (top half) in front of the top row, sill = closed trapdoor (bottom half) in front of the
            #   bottom row, jambs = open trapdoors against the opening's two side edges (rows between); shutters = open trapdoors
            #   flush on the wall beside the opening. Big windows (>= 2x3) get a shelf as a heavier sill under the glass.
            td = fr["trapdoor"] if fr else None
            uneg, upos = DIR4[tuple(-c for c in ua)], DIR4[ua]
            def tdoor(q, props, what):
                if not q or q in G or not inb(q) or not td: return
                G[q] = {"id": td, "props": dict(props, powered="false", waterlogged="false"), "m": "frame", "role": "trim", "lab": lab_of(BL[td], "side")}
                built.add(q); log[what] += 1
            def front(u, y):
                p = cells.get((u, y)) or skin(r, out, u, y); return _add(p, d_out) if p else None
            if style == "surround" and td and not recess:
                top_y = y1 if kind == "window" else min(y1, y0 + 1)          # doors: frame the 2-tall leaf, not the transom
                for u in range(u0, u1 + 1):
                    tdoor(front(u, top_y), {"facing": outward, "half": "top", "open": "false"}, "frame_heads")
                    if kind == "window": tdoor(front(u, y0), {"facing": outward, "half": "bottom", "open": "false"}, "frame_sills")
                y_lo = y0 + 1 if kind == "window" else y0
                for y in range(y_lo, top_y):
                    # open trapdoor: panel on the side opposite to 'facing' -> facing upos puts it on the u0 edge
                    tdoor(front(u0, y), {"facing": upos, "half": "bottom", "open": "true"}, "frame_jambs")
                    if u1 > u0: tdoor(front(u1, y), {"facing": uneg, "half": "bottom", "open": "true"}, "frame_jambs")
            if style == "shutters" and td:
                for y in range(y0, y1 + 1):
                    for u in (u0 - 1, u1 + 1):
                        p = skin(r, out, u, y); q = _add(p, d_out) if p else None
                        tdoor(q, {"facing": outward, "half": "bottom", "open": "true"}, "shutters")
            big = kind == "window" and (u1 - u0 + 1) >= 2 and (y1 - y0 + 1) >= 3
            if kind == "window" and fr and fr["shelf"] and ((style == "surround" and big) or style == "sill_only"):
                for u in range(u0, u1 + 1):
                    p = cells.get((u, y0)); b_ = _add(p, (0, -1, 0)) if p else None; q = _add(b_, d_out) if b_ else None
                    if not q or q in G or not inb(q) or b_ not in G: continue
                    G[q] = {"id": fr["shelf"], "props": {"facing": outward, "powered": "false", "side_chain": "unconnected", "waterlogged": "false"}, "m": "frame", "role": "trim", "lab": lab_of(BL[fr["shelf"]], "side")}
                    built.add(q); log["shelf_sills"] += 1
            if kind == "window" and not (fr and fr["shelf"] and ((style == "surround" and big) or style == "sill_only")):
                # plain top-slab sill one block out
                for u in range(u0, u1 + 1):
                    pb = cells.get((u, y0))
                    if not pb: continue
                    b_ = _add(pb, (0, -1, 0)); s_ = _add(b_, d_out)
                    if b_ in G and full(G[b_]) and s_ not in G and inb(s_):
                        sl, props, note = place(G[b_]["id"], {"type": "slab", "size": 0.5, "align": "top"}, mat_blocks.get(G[b_]["m"], [G[b_]["id"]]), G[b_]["lab"], G[b_]["m"])
                        if note == "slab": G[s_] = dict(G[b_], id=sl, props=props); built.add(s_); log["sills"] += 1
            if kind == "door" and style == "stone":
                # stone surround: wall-post jambs one cell out and a top-slab cornice over them, in the wall's own material
                for y in range(y0, y1 + 1):
                    for u in (u0 - 1, u1 + 1):
                        q = outer(u, y); p = skin(r, out, u, y)
                        if q and p and q not in G and inb(q):
                            wl = wall_of(G[p]["id"])
                            if wl: G[q] = dict(G[p], id=wl, props={}); built.add(q); log["door_jambs"] += 1
                for u in range(u0 - 1, u1 + 2):
                    q = outer(u, y1 + 1); p = skin(r, out, u, y1 + 1)
                    if q and p and q not in G and inb(q):
                        sl, props, note = place(G[p]["id"], {"type": "slab", "size": 0.5, "align": "bottom"}, mat_blocks.get(G[p]["m"], [G[p]["id"]]), G[p]["lab"], G[p]["m"])
                        if note == "slab": G[q] = dict(G[p], id=sl, props=props); built.add(q); log["door_cornice"] += 1
            log[kind + "s"] += 1
        log["kits"] += 1
    log["frame_blocks"] = {k: v["trapdoor"] + ("/" + v["shelf"] if v["shelf"] else "") for k, v in frame.items()}
    # protrusions
    # A spire is a short wall-post tip (antenna / finial / minaret cap); a chimney is a short stack sitting on a roof.
    # Never extrude from y=0 or a much-lower terrace just because the detected (x, z) missed the roof by a block —
    # that is what produced the 1x1 vertical poles hanging from eaves / minarets down to the ground.
    STACK = {"brick", "mud", "terracotta", "stone", "deepslate", "granite", "andesite", "tuff", "blackstone", "nether_brick", "sandstone"}
    SPIRE_MAX_H, CHIMNEY_MAX_H = 12, 16
    def roof_under(x, z, yt, radius=2):
        """highest existing cell strictly below yt in a Chebyshev neighbourhood of (x, z)"""
        best = None                                                    # (y, x, z, chebyshev)
        for dx in range(-radius, radius + 1):
            for dz in range(-radius, radius + 1):
                xx, zz = x + dx, z + dz
                if not (0 <= xx < W and 0 <= zz < D): continue
                for y in range(yt - 1, -1, -1):
                    if (xx, y, zz) in G:
                        dist = max(abs(dx), abs(dz))
                        if best is None or y > best[0] or (y == best[0] and dist < best[3]):
                            best = (y, xx, zz, dist)
                        break
        return best
    for f in feats:
        if f["kind"] not in ("chimney", "spire") or f.get("rect"): continue
        x, z = int(np.clip(round(f["x"] - 0.5), 0, W - 1)), int(np.clip(round(f["z"] - 0.5), 0, D - 1))
        yt = int(min(H - 1, math.floor(f["y_top"] - 1e-6)))
        att = roof_under(x, z, yt)
        max_h = CHIMNEY_MAX_H if f["kind"] == "chimney" else SPIRE_MAX_H
        if f.get("h"): max_h = min(max_h, int(math.ceil(float(f["h"]))) + 1)
        # a 1x1 stack taller than 6 already reads as a pole; only a wider chimney (w or d >= 1.5) may go higher
        fw = max(1, int(round(float(f.get("w") or 1))))
        fd = max(1, int(round(float(f.get("d") or 1))))
        if f["kind"] == "chimney" and (fw >= 2 or fd >= 2):
            fw, fd = min(max(fw, 2), 3), min(max(fd, 2), 3)
        else:
            fw, fd = 1, 1
            max_h = min(max_h, 6)
        # skip: nothing to sit on, mesh already reaches the tip, or the nearest roof is far below (a missed column, not a tip)
        if att is None or yt <= att[0] or (yt - att[0]) > max_h:
            log[f["kind"] + "_skipped"] += 1; continue
        if att[3] > 0 and (x, att[0], z) not in G:                     # snap onto the roof we actually attached to
            x, z = att[1], att[2]
        yb = att[0] + 1
        lab = hex2lab(f["colour"])
        # footprint centred on (x, z), each column still required to sit on the same roof level
        cols = []
        ox, oz = -((fw - 1)//2), -((fd - 1)//2)
        for dx in range(fw):
            for dz in range(fd):
                xx, zz = x + ox + dx, z + oz + dz
                if 0 <= xx < W and 0 <= zz < D and (xx, att[0], zz) in G: cols.append((xx, zz))
        if not cols: log[f["kind"] + "_skipped"] += 1; continue
        if f["kind"] == "chimney":
            pool = [b for b in CAND if b["family"] in STACK and b["shape"] == "full_block" and slab_of(b["id"])]
            bid = min(pool, key=lambda b: dE(lab, lab_of(b, "side")))["id"]
            for cx, cz in cols:
                for y in range(yb, yt + 1):
                    p = (cx, y, cz)
                    if p in G: continue
                    G[p] = {"id": bid if y < yt or yt == yb else slab_of(bid), "props": {} if (y < yt or yt == yb) else {"type": "bottom"}, "m": "chimney", "role": "plain", "lab": lab}
                    log["chimney_blocks"] += 1
            log["chimneys"] += 1
        else:
            pool = [b for b in CAND if b["shape"] == "full_block" and wall_of(b["id"])]
            wl = wall_of(min(pool, key=lambda b: dE(lab, lab_of(b, "side")))["id"]) if pool else None
            if not wl: continue
            for cx, cz in cols:
                for y in range(yb, yt + 1):
                    p = (cx, y, cz)
                    if p not in G: G[p] = {"id": wl, "props": {}, "m": "spire", "role": "plain", "lab": lab}; log["spire_blocks"] += 1
            log["spires"] += 1
    return dict(log), built
CONN = {"wall", "pane", "bars", "fence"}
_CCW = {"north": "west", "west": "south", "south": "east", "east": "north"}
_DXZ = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}
_OPPD = {"north": "south", "south": "north", "east": "west", "west": "east"}
def stair_shapes(G):
    """vanilla StairBlock.getStairsShape for stairs whose shape is 'auto' (stencil v2 stamps): a perpendicular stair of the same
    half behind the back -> outer_left/right, in front -> inner_left/right (left = counter-clockwise of facing), else straight"""
    def st(p):
        g = G.get(p); return g if g and BL[g["id"]]["shape"] == "stairs" and "facing" in g["props"] else None
    n = 0
    for (x, y, z), g in G.items():
        if BL[g["id"]]["shape"] != "stairs" or g["props"].get("shape") != "auto": continue
        f, half = g["props"]["facing"], g["props"].get("half", "bottom"); shape = "straight"
        def can_take(face):
            q = st((x + _DXZ[face][0], y, z + _DXZ[face][1])); return not q or q["props"]["facing"] != f or q["props"].get("half") != half
        b = st((x + _DXZ[f][0], y, z + _DXZ[f][1]))
        if b and b["props"].get("half") == half and (b["props"]["facing"] in ("east", "west")) != (f in ("east", "west")) and can_take(_OPPD[b["props"]["facing"]]):
            shape = "outer_left" if b["props"]["facing"] == _CCW[f] else "outer_right"
        else:
            fr = st((x - _DXZ[f][0], y, z - _DXZ[f][1]))
            if fr and fr["props"].get("half") == half and (fr["props"]["facing"] in ("east", "west")) != (f in ("east", "west")) and can_take(fr["props"]["facing"]):
                shape = "inner_left" if fr["props"]["facing"] == _CCW[f] else "inner_right"
        g["props"] = dict(g["props"], shape=shape); n += 1
    return n
def connect(G):
    """Blockstate props for connecting blocks from their neighbours (Minecraft's rules, simplified: full blocks + same group)."""
    stair_shapes(G)
    n = 0
    for (x, y, z), g in G.items():
        sh = BL[g["id"]]["shape"]
        if sh not in CONN: continue
        props, above = {}, G.get((x, y+1, z))
        tall = bool(above) and BL[above["id"]]["shape"] in ("full_block", "wall")
        for side, (dx, dz) in (("north", (0, -1)), ("south", (0, 1)), ("west", (-1, 0)), ("east", (1, 0))):
            q = G.get((x+dx, y, z+dz)); c = False
            if q:
                qs = BL[q["id"]]["shape"]
                c = (qs == "full_block" and not q["props"]) or qs == sh or ({qs, sh} <= {"pane", "bars", "wall"})
            props[side] = (("tall" if tall else "low") if c else "none") if sh == "wall" else ("true" if c else "false")
        if sh == "wall":
            arms = {s for s in ("north", "south", "west", "east") if props[s] != "none"}
            props["up"] = "false" if arms in ({"north", "south"}, {"east", "west"}) and not (above and BL[above["id"]]["shape"] == "wall") else "true"
        props["waterlogged"] = "false"; g["props"] = props; n += 1
    return n
def tech_label(b, role):
    """which technique this block actually serves in this role (only if its texture scores >= 0.25 for it)"""
    if not TECH[role]: return "colour match"
    t = max(TECH[role], key=lambda x: BL[b].get("pattern", {}).get("techniques", {}).get(x, 0)); sc = BL[b].get("pattern", {}).get("techniques", {}).get(t, 0)
    return f"{t} ({sc:.2f})" if sc >= 0.25 else f"colour only (wanted {'/'.join(TECH[role])}, best {sc:.2f})"
# ---------- main ----------
WARM = {"windmill": {"stone": ("#958f81", "#a89f8c")}}   # (palette base, photo stone tone): chroma shift only, L ramp kept
ACCENT_ALL = {"cathedral", "cathedral_stamped", "landscape", "turtle", "hagia", "house"}   # every material may get a low-contrast accent toward its photo base
MAX_BLOCKS_PER_MAT = int(os.environ.get("MC_MAX_BLOCKS", 5))   # colour_proto.py experiments; default unchanged
ACCENTS = os.environ.get("MC_ACCENTS", "1") == "1"                 # warm/accent dither on (default)
ROLE_POOLS = os.environ.get("MC_ROLE_POOLS", "1") == "1"           # shadow/trim/rough roles may pull blocks from outside the ramp neighbourhood (default)
# Variant runs (NAME_stamped from William's run_stamped.py, NAME_combined from run_combined.py) are the same subject:
# the subject-keyed rules (STRICT, ACCENT_ALL, WARM, PREFER_SUBJ, CRISP, eave lips) must follow them. f5a1ee7 fixed this
# for cathedral_stamped by adding the alias to STRICT / ACCENT_ALL; subject_key() generalises that fix to any alias.
VARIANT_SUFFIXES = ("_stamped", "_combined")
def subject_key(n):
    for suf in VARIANT_SUFFIXES:
        if n.endswith(suf): return n[: -len(suf)]
    return n

def run(n):
    k = subject_key(n)
    global STRICT_NOW, SAT_CAP, PREFER_NOW, _SUBJ, CLASSES_NOW
    _SUBJ = k
    STRICT_NOW = STRICT.get(n, STRICT.get(k, set())); SAT_CAP = n in ACCENT_ALL or k in ACCENT_ALL; PREFER_NOW = {**PREFER, **PREFER_SUBJ.get(n, PREFER_SUBJ.get(k, {}))}
    rec = _auto(k)
    STRICT_NOW = set(STRICT_NOW) | set(rec.get("strict") or ())   # parts list v2 part materials: only their lexicon families
    CLASSES_NOW = dict(rec.get("classes") or {})
    general = bool(CLASSES_NOW)   # parts list v2: general rules only, the subject-keyed hand tables are off (Opus bug 5)
    if general:
        STRICT_NOW = set(rec.get("strict") or ()); SAT_CAP = False; PREFER_NOW = dict(PREFER)
    if rec.get("prefer"):
        for m, pref in rec["prefer"].items():
            PREFER_NOW.setdefault(m, set(pref) if not isinstance(pref, set) else pref)
    # colour_albedo.py output (labels colour_mode = albedo): the colours are already clean albedo per material, so no accent
    # dither, <= 3 blocks per material and roles stay inside the material's own ramp
    albedo = json.load(open(f"art/final/meta/{n}_texture_labels.json")).get("colour_mode") == "albedo"
    maxb = 3 if albedo else MAX_BLOCKS_PER_MAT; accents = ACCENTS and not albedo; role_pools = ROLE_POOLS and not albedo
    T, F = mc_features.features(n)
    if n not in WARM and k in WARM and not general: WARM[n] = WARM[k]          # variant runs inherit the subject's warm shift
    if general: WARM.pop(n, None)
    if (n in ACCENT_ALL or k in ACCENT_ALL) and not general:
        bases = json.load(open(f"art/final/meta/{n}_texture_labels.json")).get("bases", {})
        WARM[n] = {}
        for mm, bhex in bases.items():
            tgt_shift = None
            for v in F:
                if v["m"] == mm: v["accent_target"] = bhex
    for mm, (src, dst) in WARM.get(n, {}).items():
        shift = hex2lab(dst) - hex2lab(src); shift[0] = 0
        for v in F:
            if v["m"] == mm: v["warm_shift"] = shift.tolist()
    # vslab context: 'backed' = the cell behind its flush side is solid (skin layer), otherwise a free-standing thin piece
    occ_set = {(v["x"], v["y"], v["z"]) for v in F}; AXV = {"east": (1, 0), "west": (-1, 0), "south": (0, 1), "north": (0, -1)}
    for v in F:
        s = v.get("s")
        if s and s.get("type") == "vslab":
            dx, dz = AXV[s["align"]]; v["s"] = dict(s, backed=(v["x"]+dx, v["y"], v["z"]+dz) in occ_set)
    LBL = json.load(open(f"art/final/meta/{n}_texture_labels.json")); zones = LBL["zones"]
    crisp = CRISP.get(n) or CRISP.get(k) or {tuple(p) for p in LBL.get("crisp", [])}
    for v in F:
        v["lab"] = hex2lab(v["hex"]); lstd = NOISE_SCALE*(v["noise"] if v["noise"] is not None else 8.0); v["lstd"] = lstd
        partner = any((v["m"], o) in crisp or (o, v["m"]) in crisp for o in v["boundary"])
        lip = k in ("windmill", "cottage", "bonsai") and (k == "windmill" and v["m"] == "cap_slate" and v["under_open"]) or (k == "cottage" and v["m"] == "thatch" and v["under_open"] and v["y"] == zones["ye"]) \
              or (k == "bonsai" and v["m"] == "pot" and v["top_open"] and v["y"] >= zones["yp"])
        if v.get("own"): role = v.get("srole") or "plain"   # stamped cells: one clean block; stencil v2 roles (trim / shadow / smooth) pick the ramp block
        elif not v["surf"]: role = "plain"
        elif (partner or lip) and v["m"] not in ("sail_white", "foliage"): role = "trim"
        elif v["sh"] <= -2 or v["open"] < -0.35 or (v["sh"] < 0 and v["under_open"]) or (v.get("blend") and v["blend"][0] in ("thatch", "cap_slate", "soil")): role = "shadow"
        elif lstd >= 6.0: role = "rough"
        elif lstd <= 3.5: role = "smooth"
        else: role = "plain"
        v["role"] = role
    # slots
    slots = collections.defaultdict(list)
    for v in F:
        key = (v["m"], "blend:" + v["blend"][0] + f"{v['blend'][1]}/{v['blend'][2]}" if v.get("blend") else v["sh"], v["role"]); slots[key].append(v)
    S = {}
    for k, vs in slots.items():
        S[k] = {"m": k[0], "sh": k[1] if isinstance(k[1], int) else 0, "blend": not isinstance(k[1], int), "role": k[2], "n": len(vs),
                "lab": np.mean([v["lab"] for v in vs], 0), "lstd": float(np.mean([v["lstd"] for v in vs])),
                "f_top": float(np.mean([v["top_open"] for v in vs])),
                "need": {kk: c/max(1, sum(1 for v in vs if v["surf"])) for kk, c in collections.Counter(shape_kind(v["s"]) for v in vs).items() if kk}}   # share of the slot's visible voxels
    mats = sorted({v["m"] for v in F}, key=lambda m: -sum(1 for v in F if v["m"] == m))
    choice, base_of, used_by_mat, log = {}, {}, {}, []
    for m in mats:
        ks = [k for k in S if k[0] == m and not S[k]["blend"]]
        if not ks: continue
        k0 = max([k for k in ks if S[k]["sh"] == 0] or ks, key=lambda k: S[k]["n"])
        # the base block serves the whole material, so it is judged on the material's shape needs (not just its own slot's)
        vis = [v for v in F if v["m"] == m and v["surf"]]
        need_m = {kk: c/max(1, len(vis)) for kk, c in collections.Counter(shape_kind(v["s"]) for v in vis).items() if kk}
        base = choose(dict(S[k0], need=need_m), [b["id"] for b in CAND]); base_of[m] = base; used = {base}; choice[k0] = base
        bL = face_lab(BL[base], S[k0]["f_top"])[0]; hood = ramp_hood(base)
        for k in sorted(ks, key=lambda k: (abs(S[k]["sh"]), -S[k]["n"])):     # grow the ramp outward from the base
            if k in choice: continue
            pool = hood | (HATCH_POOL if S[k]["role"] == "shadow" and role_pools else set())
            if role_pools: pool |= {b["id"] for b in CAND if S[k]["role"] in ("trim", "rough", "smooth") and dE(S[k]["lab"], lab_of(b, "side")) < 12}
            pool = {p for p in pool if p in BL and (p in used or min(dE(lab_of(BL[p], "side"), lab_of(BL[u], "side")) for u in used) <= MAX_STEP)}
            prevs = [kk for kk in ks if kk in choice and S[kk]["sh"] == S[k]["sh"] - np.sign(S[k]["sh"])]
            refL = float(np.mean([face_lab(BL[choice[kk]], S[kk]["f_top"])[0] for kk in prevs])) if prevs and S[k]["sh"] != 0 else bL
            choice[k] = choose(S[k], pool, refL, used) or base; used.add(choice[k])
        # cap: <= MAX_BLOCKS_PER_MAT (5) blocks per material (drop the least used, reassign its slots)
        while True:
            cnt = collections.Counter()
            for k in ks: cnt[choice[k]] += S[k]["n"]
            if len(cnt) <= maxb: break
            drop = min((b for b in cnt if b != base), key=lambda b: cnt[b]); keep = [b for b in cnt if b != drop]
            for k in ks:
                if choice[k] == drop: choice[k] = choose(S[k], keep, bL, set(keep)) or base
        used_by_mat[m] = sorted({choice[k] for k in ks}, key=lambda b: lab_of(BL[b], "side")[0])
    # blends: pick from both materials' blocks + chain blocks between their bases (max 2 new per pair)
    for k in [k for k in S if S[k]["blend"]]:
        A = k[0]; Bm = k[1][6:].split("/")[0].rstrip("0123456789"); pool = set(used_by_mat.get(A, [])) | set(used_by_mat.get(Bm, []))
        for c in CHAINS:
            if base_of.get(A) in c["blocks"] and base_of.get(Bm) in c["blocks"]: pool |= set(c["blocks"])
        pool |= {b["id"] for b in CAND if dE(S[k]["lab"], lab_of(b, "side")) < 6}
        choice[k] = choose(S[k], pool, None, set(used_by_mat.get(A, []))) or base_of[A]
    # warm dither: no vanilla stone sits at the photo's warm-limestone tone, so sprinkle a family-legal warm accent through the
    # base block's plain/rough voxels (ordered 3D dither, fraction p) so the wall's average colour moves toward the photo tone
    warm_info = {}
    acc_mats = list(WARM.get(n, {})) + ([mm for mm in base_of if any(v["m"] == mm and "accent_target" in v for v in F)] if ((n in ACCENT_ALL or k in ACCENT_ALL) and not general) else [])
    if not accents: acc_mats = []
    for mm in acc_mats:
        vs = [v for v in F if v["m"] == mm and ("warm_shift" in v or "accent_target" in v)]
        if len(vs) < 30 or mm not in base_of: continue
        if "accent_target" in vs[0]:   # photo base of the material, with the material's own mean ramp offset (keeps value)
            tgt = hex2lab(vs[0]["accent_target"]) + (np.mean([v["lab"] for v in vs], 0) - np.mean([v["lab"] for v in vs if v["sh"] == 0] or [v["lab"] for v in vs], 0))
        else: tgt = np.mean([v["lab"] + np.array(v["warm_shift"]) for v in vs], 0)
        base = base_of[mm]; bl = lab_of(BL[base], "side")
        if "accent_target" in vs[0] and dE(bl, tgt) <= 5: continue    # base block already close enough
        best = (dE(bl, tgt), None, 0.0)
        for b in CAND:
            if b["family"] not in fams_for(mm) or b["id"] == base or abs(lab_of(b, "side")[0] - bl[0]) > 12: continue   # low-contrast accents only (no spots)
            if dE(lab_of(b, "side"), bl) > ACCENT_MAX_DE or dE(lab_of(b, "side"), tgt) > 20: continue   # an accent must sit between base and target and stay low-contrast (a 16 dE accent reads as patches)
            if not hue_ok(tgt, lab_of(b, "side")): continue   # never grey out (or recolour) the material
            if b["id"] in NATURAL_OK: continue
            for p in (0.1, 0.15, 0.2, 0.25, 0.3, 0.35):
                e = dE((1-p)*bl + p*lab_of(b, "side"), tgt)
                if e < best[0] - 0.3: best = (e, b["id"], p)
        warm_info[mm] = {"target_lab": [round(float(c), 1) for c in tgt], "base": base, "base_dE": round(dE(bl, tgt), 1), "accent": best[1], "fraction": best[2], "mix_dE": round(best[0], 1)}
    BAYER = lambda x, y, z: ((x*7 + y*3 + z*5) % 8 + 0.5)/8 if False else (((x*37 + y*61 + z*17) * 2654435761) % 1000)/1000
    # per-voxel placement with shapes -> block grid G (post-passes edit G before the palette is built)
    shape_log, tech_use, G = collections.Counter(), collections.defaultdict(collections.Counter), {}
    for v in F:
        key = (v["m"], "blend:" + v["blend"][0] + f"{v['blend'][1]}/{v['blend'][2]}" if v.get("blend") else v["sh"], v["role"]); bid = choice[key]
        wi = warm_info.get(v["m"])
        if wi and wi["accent"] and bid == wi["base"] and v["role"] in ("plain", "rough") and not v["s"] and not v.get("own") and BAYER(v["x"], v["y"], v["z"]) < wi["fraction"]: bid = wi["accent"]
        if v["m"] in NATURAL_TOP and v["top_open"] >= 0.5 and dE(v["lab"], face_lab(BL[NATURAL_TOP[v["m"]]], 1.0)) <= 25: bid = NATURAL_TOP[v["m"]]   # vanilla terrain: grass_block wherever the grass layer sees the sky
        pid, props, note = place(bid, v["s"], used_by_mat.get(v["m"], [bid]), v["lab"], v["m"]); shape_log[note] += 1
        if pid is None: continue
        tech_use[(v["m"], bid)][v["role"]] += 1
        G[(v["x"], v["y"], v["z"])] = {"id": pid, "props": dict(props), "m": v["m"], "role": v["role"], "lab": v["lab"]}
    detail_log = {}
    fp = f"art/final/meta/{n}_features.json"
    fbuilt = None
    if FEATURES and os.path.exists(fp): detail_log["features"], fbuilt = feature_pass(G, json.load(open(fp)), base_of, used_by_mat, T["size"])
    if WINDOW_KIT: detail_log["windows"] = window_kit(G, base_of, used_by_mat, T["size"], fbuilt)
    if not ALLOW_PANES:   # safety sweep: nothing may leave this function as a glass pane
        for p_, g_ in G.items():
            if g_["id"] in PANE_IDS and not (GLASS_WINDOWS and p_ in KIT_GLASS and g_["m"] == "glass"):
                G[p_] = dict(g_, id=min(PANES, key=lambda b: dE(g_["lab"], lab_of(BL[b], "side"))), props={}); detail_log["panes_swept"] = detail_log.get("panes_swept", 0) + 1
    if GLASS_WINDOWS: detail_log["window_glass"] = sum(1 for p_ in KIT_GLASS if G.get(p_, {}).get("id") in PANE_IDS)
    detail_log["connected"] = connect(G)
    pal, vox_out = {}, []
    for (x, y, z), g in sorted(G.items()):
        pid, props = g["id"], g["props"]
        state = "minecraft:" + pid + ("[" + ",".join(f"{a}={b}" for a, b in sorted(props.items())) + "]" if props else "")
        if state not in pal:
            pal[state] = {"key": f"b{len(pal)}", "id": pid, "props": props, "state": state, "material": g["m"], "count": 0, "techniques_served": collections.Counter()}
        p = pal[state]; p["count"] += 1; p["techniques_served"][g["role"]] += 1
        vox_out.append({"x": x, "y": y, "z": z, "b": p["key"]})
    palette = {}
    for st, p in pal.items():
        k = p.pop("key"); ts = p.pop("techniques_served"); p["roles"] = dict(ts)
        role = ts.most_common(1)[0][0]; t = TECH[role]
        p["technique"] = tech_label(p["id"], role)
        palette[k] = p
    # summary: ramps + jumps + stairs availability
    summary = {"materials": {}, "shapes": dict(shape_log), "detail_pass": detail_log, "w_shape": W_SHAPE, "stairs": {"placed": shape_log.get("stairs", 0), "detected": T.get("stairs_added", 0),
               "by_shape": dict(collections.Counter(p["props"]["shape"] for p in palette.values() for _ in range(p["count"]) if p["props"].get("shape")))},
               "warm": warm_info, "noise_scale": NOISE_SCALE, "weights": {"W_N": W_N, "W_T": W_T, "tech_slack_dE": TECH_SLACK}}
    for mm, wi in warm_info.items():
        if wi["accent"] and wi["accent"] not in used_by_mat[mm]: used_by_mat[mm] = sorted(used_by_mat[mm] + [wi["accent"]], key=lambda b: lab_of(BL[b], "side")[0])
    for m, bl in used_by_mat.items():
        Ls = [round(float(lab_of(BL[b], "side")[0]), 1) for b in bl]
        jumps = [round(dE(lab_of(BL[a], "side"), lab_of(BL[b], "side")), 1) for a, b in zip(bl, bl[1:])]
        roles = {b: dict(tech_use[(m, b)]) for b in bl}
        summary["materials"][m] = {"base": base_of[m], "ramp_dark_to_light": bl, "L": Ls, "adjacent_dE": jumps, "roles": roles,
                                   "techniques": {b: {r: tech_label(b, r) for r in rr} for b, rr in roles.items()},
                                   "slab": {b: slab_of(b) for b in bl}, "trapdoor": {b: trapdoor_of(b) for b in bl}, "stairs_variant": {b: stairs_exists(b) for b in bl}}
    summary["blends"] = {f"{k[0]}<-{k[1][6:]}": choice[k] for k in S if S[k]["blend"]}
    out = {"name": f"{n}_mc_blocks", "minecraft_version": "26.3", "size": T["size"], "camera": T.get("camera", {"azim": 30, "elev": 20}),
           "palette": palette, "voxels": vox_out, "summary": summary, "source": f"art/final/{n}_voxels_textured.json", "rules": "MC_BLOCK_RULES.md"}
    out["summary"]["detail_metrics"] = detail_metrics.metrics(detail_metrics.cells_of(out))
    out = mc_render.attach_bake(out)
    dst = os.environ.get("MC_MAP_OUT")   # SME-14: write a variant (e.g. the glass rerun) without touching the subject's model
    if dst: out["summary"]["glass_mode"] = "windows" if GLASS_WINDOWS else "off"; open(dst, "w").write(json.dumps(out))
    else:
        open(f"art/final/{n}_mc_blocks.json", "w").write(json.dumps(out))
        mc_render.export(f"art/final/{n}_mc_blocks.json", f"art/final/schematics/{n}_mc_blocks")
    nb = len({p["id"] for p in palette.values()})
    print(n, "blockstates", len(palette), "block ids", nb, "shapes", dict(shape_log), "detail", detail_log)
    print("   detail metrics", out["summary"]["detail_metrics"])
    for m, s in summary["materials"].items(): print("  ", m, s["ramp_dark_to_light"], "dE", s["adjacent_dE"], s["techniques"])
    print("   blends", summary["blends"])
    return out
if __name__ == "__main__":
    for n in sys.argv[1:] or ["windmill", "cottage", "bonsai"]: run(n)
