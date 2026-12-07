#!/usr/bin/env python3
"""Steps 1-2 of specs/detailed-parts.md: look at the reference photo(s), write every part with
where / detailed notes / built_as, then check the list against the pictures.

    P, usd = parts_list.ensure(subject)      # one generate + one verify call through llm.ask (Anthropic SDK)

Writes art/final/meta/<n>_parts.json (merged: never clobbers hand-written keys such as zones,
grad, boxes, feature_kinds unless force=True regenerates the blueprint,
and even then those operational keys are preserved). Organic subjects (animals, plants, trees,
statues) get {"organic": true, "parts": {}} and an empty ortho prompt block.

The file is reused downstream by ortho_verify / ortho_gen (prompt_block), stages, combined
and stamp_generic. Existing hand-written lists (a JSON array of {id, faces, built_as: "open"})
are left untouched and are readable through iter_parts() / has_built() alongside the new
dict-of-parts schema from the spec.
"""
from .context import p as _p, PipelineError, subject_label
import hashlib, json, os, re
from . import llm

BUILT = ("set_back", "open", "proud", "outline")
KINDS = ("mass", "feature")
SYMMETRY = ("bilateral", "near", "asymmetric")   # left-right silhouette, from the photo; shape_fit: "asymmetric" vetoes x mirroring
FACES = ("front", "right", "back", "left", "top", "all")
GEO = {"set_back": "set back: a recess cut into the wall, the wall face in front of it and its floor deeper than the wall",
       "open": "open: a hole or gap you can see through or past",
       "proud": "proud: a solid standing out of the surface",
       "outline": "outline: it changes the silhouette"}
# operational keys from hand-written parts files: never overwritten by a generated blueprint
HAND = ("boxes", "feature_kinds", "bridge_gaps", "surfaces",
        "kit_overrides", "carve_axes", "drop_lone_posts", "notes_fix", "note")
INFER = (("arcade", "open"), ("arch", "open"), ("portal", "set_back"), ("door", "set_back"),
         ("window", "set_back"), ("rose", "set_back"), ("niche", "set_back"), ("panel", "set_back"),
         ("buttress", "proud"), ("pilaster", "proud"), ("hood", "proud"), ("trim", "proud"),
         ("sail", "proud"), ("spire", "outline"), ("chimney", "outline"), ("gable", "outline"),
         ("battlement", "outline"), ("cap", "outline"), ("roof", "outline"), ("tower", "outline"),
         ("dome", "outline"), ("porch", "proud"), ("dormer", "outline"), ("step", "proud"))

# parts list v2 (stamping redesign) + template catalog vocabulary (template_catalog.json, 36 types + enum fields).
# p["vtype"] is the catalog type, p["type"] the stamper key: the v1 names stay as aliases (roof.gable = roof style=gable,
# opening.lancet = window head=pointed, ...), new catalog types without a v1 name are their own key.
CATALOG = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "template_catalog.json")))
VTYPES = tuple(CATALOG["types"])
ALIASES = {k: (v[0], v[1]) for k, v in CATALOG["aliases"].items()}
ENUMS = CATALOG["enums"]
TYPES_V1 = ("wall", "tower", "plinth", "roof.gable", "roof.hip", "roof.flat", "roof.cone", "dome", "spire", "chimney", "gable", "dormer",
            "opening.rect", "opening.lancet", "opening.round", "opening.rose", "portal", "door", "arcade", "belfry_opening", "niche",
            "buttress", "flying_buttress", "pinnacle", "pilaster", "string_course", "parapet.battlement", "parapet.balustrade",
            "balcony", "proud.box", "other")
TYPES = tuple(dict.fromkeys(TYPES_V1 + VTYPES))          # every accepted stamper key
PROMPT_TYPES = VTYPES                                     # what the blueprint prompt offers (the catalog vocabulary)
FIELD_KEYS = ("style", "head", "infill", "profile", "accent_material", "symmetric", "storeys", "rose", "orders", "role", "glazing", "plan", "extent",
              "ridge", "drawing_front_box", "drawing_side_box")
# structured fields templates read instead of words in the notes (a "glazed window" is not a glazing band, "round-headed" is not round)
STRUCT_ENUMS = {"glazing": ("band", "discrete"), "plan": ("round", "oval", "square", "rect", "polygon", "irregular"), "extent": ("whole", "part"),
                "ridge": ("front_back", "left_right", "none")}
STRUCT_FOR = {"glazing": lambda p: p.get("kind") == "feature" and (p.get("vtype") in ("window", "window_grid") or str(p.get("type", "")).startswith("opening.")),
              "plan": lambda p: p.get("kind") == "mass",
              "extent": lambda p: p.get("vtype") in ("plinth", "cornice", "string_course", "parapet") or str(p.get("type", "")).startswith(("plinth", "parapet", "string_course"))}

def key_of(vt, f=None):
    """stamper key for a catalog type + fields (the inverse of ALIASES; new types are their own key)"""
    f = f or {}
    if vt == "roof": return "roof." + (f.get("style") or "gable")
    if vt == "window":
        if f.get("infill") == "louvre": return "belfry_opening"
        if f.get("infill") == "blind": return "niche"
        return "opening.lancet" if f.get("head") in ("pointed", "slit", "ogee") else "opening.rect"
    if vt == "oculus": return "opening.rose" if f.get("rose") else "opening.round"
    if vt == "door": return "portal" if (f.get("orders") or 0) >= 1 else "door"
    if vt == "cornice" and f.get("role") == "string": return "string_course"
    if vt == "parapet": return "parapet." + (f.get("style") or "battlement")
    if vt == "finial": return "pinnacle"
    return vt

def canon(t, p=None):
    """(catalog type, fields) for a stamper key or catalog type; fields given on the part win over the alias defaults"""
    p = p or {}
    if t in ALIASES: vt, f = ALIASES[t]; f = dict(f)
    elif t and t.startswith("roof."): vt, f = "roof", {"style": t.split(".", 1)[1]}
    elif t and t.startswith("parapet."): vt, f = "parapet", {"style": t.split(".", 1)[1]}
    elif t in VTYPES: vt, f = t, {}
    else: vt, f = "other", {}
    for k in FIELD_KEYS:
        if p.get(k) not in (None, ""): f[k] = p[k]
    for k, en in (("head", ENUMS["head"]), ("infill", ENUMS["infill"]), ("profile", ENUMS["profile"])) + tuple(STRUCT_ENUMS.items()):
        if k in f and f[k] not in en: f.pop(k)
    st = ENUMS["style"].get(vt)
    if "style" in f and (not st or f["style"] not in st): f.pop("style")
    return vt, f

def _kw(phrases, key):
    return tuple((ph, key) for ph in phrases)
# keywords: catalog-only types first (they would otherwise fall into a v1 catch-all), then the v1 list, then the catalog's
# per-template keyword lists for everything else
_NEW_FIRST = (_kw(("cornice", "entablature", "frieze", "dentil", "corbel table", "crown moulding"), "cornice")
              + _kw(("colonnade", "column", "pillar", "portico", "peristyle"), "column")
              + _kw(("curtain wall", "glass facade", "glazed facade", "grid of windows", "window grid", "window_grid", "observation deck",
                     "observation level", "mullions", "office windows"), "window_grid")
              + _kw(("half-timber", "half_timber", "timber frame", "timber_frame", "fachwerk", "banded", "banding", "stripes", "ablaq",
                     "polychrome", "checker"), "wall_pattern")
              + _kw(("quoin",), "pilaster") + _kw(("steps", "staircase", "stairs", "stair"), "steps")
              + _kw(("finial", "weathervane", "crescent", "antenna", "flagpole", "mast"), "pinnacle"))
TYPE_KEYWORDS_V1 = (("flying_buttress", "flying_buttress"), ("flying", "flying_buttress"), ("rose", "opening.rose"), ("oculus", "opening.round"),
                 ("round_window", "opening.round"), ("portal", "portal"), ("door", "door"), ("entrance", "door"), ("belfry", "belfry_opening"),
                 ("louv", "belfry_opening"), ("arcade", "arcade"), ("lancet", "opening.lancet"), ("clerestory", "opening.lancet"),
                 ("niche", "niche"), ("window", "opening.rect"), ("buttress", "buttress"), ("pier", "buttress"), ("pinnacle", "pinnacle"),
                 ("pilaster", "pilaster"), ("crenel", "parapet.battlement"), ("battlement", "parapet.battlement"),
                 ("merlon", "parapet.battlement"), ("balustrade", "parapet.balustrade"), ("railing", "parapet.balustrade"),
                 ("parapet", "parapet.battlement"), ("string_course", "string_course"), ("string course", "string_course"), ("balcony", "balcony"),
                 ("spire", "spire"), ("chimney", "chimney"), ("dome", "dome"), ("cone", "roof.cone"), ("roof", "roof.gable"),
                 ("gable", "gable"), ("dormer", "dormer"), ("tower", "tower"), ("minaret", "tower"), ("turret", "tower"), ("plinth", "plinth"),
                 ("base", "plinth"), ("wall", "wall"), ("nave", "wall"), ("aisle", "wall"), ("block", "wall"), ("wing", "wall"),
                 ("drum", "wall"), ("shaft", "tower"), ("chamber", "wall"))
_SKIP_KW = {"wall", "fence", "base", "ground", "band", "span", "stack", "legs", "rib", "pod", "lattice", "cross", "sign", "drum", "tiers"}
_CAT_KW = tuple((kw, key_of(*canon(t["type"]))) for t in sorted(CATALOG["templates"], key=lambda t: t["build_order"])
                for kw in t["keywords"] if kw not in _SKIP_KW and t["type"] in VTYPES)
TYPE_KEYWORDS = _NEW_FIRST + TYPE_KEYWORDS_V1 + _CAT_KW
LEVELS = ("ground", "lower", "middle", "upper", "top", "all")
OPENING_TYPES_PL = ("opening.rect", "opening.lancet", "opening.round", "opening.rose", "portal", "door", "arcade", "belfry_opening", "niche")

GEN_PROMPT = """Look at the attached image(s) (look at every one before you write):
{images}

You are writing a blueprint of every architectural PART of this subject ("{subject}") for a 3D mesh and voxel build.

THE SUBJECT IS ONE OBJECT. If the picture(s) show several copies, versions, variants or poses of it (two designs side by side, a before/after, a turnaround), describe ONLY the largest one, once. The summary and the parts must never say "two", "both", "a pair of figures", "side by side" or "versions" about the subject itself (a count of towers or windows on it is fine).

First classify the subject:
- ORGANIC: an animal, plant, character, tree, statue, creature, or other non-building. No architectural parts list.
- STRUCTURE: a building, gate, tower, bridge, vehicle-like architecture, or similar.

Also judge the LEFT-RIGHT symmetry of the subject's silhouette as seen from its front (towers, turrets, minarets, wings, columns and annexes included, not just the central body):
- "bilateral": the left and right halves are mirror images, including every tower / turret / wing
- "near": mirror images apart from small details (a door off-centre, a different window)
- "asymmetric": a tower, turret, minaret, wing, column or other large part exists or differs on only one side

If ORGANIC, reply with ONLY this JSON object and nothing else:
{{"subject": "{subject}", "organic": true, "symmetry": "bilateral, near or asymmetric", "summary": "one paragraph of what the subject is, as the pictures show it", "parts": {{}}}}

If a STRUCTURE, list every visible part. Repeated pieces share one id and a count (three doors are "door" with count 3; two towers are "tower" with count 2).
Each part must have:
- kind: "mass" (the body / outline: walls, roof, towers, plinth, the main block) or "feature" (a part the body carries: door, window, buttress, chimney, sail, porch post, dormer, ...)
- count: integer >= 1
- parent: required on a feature, the mass part id it sits on
- face: "front", "right", "back", "left", "top", "all", or a list of those. Required on a feature.
- where: one or two sentences naming the face or side, the height on that face, and the neighbours (above, below, beside, between).
- notes: at most 15 words. Form, depth (set back / proud / open / outline) and how it meets its neighbours, as the pictures show. No colour-only notes ("a dark window" is not a note; "pointed opening set back with a ledge under it" is). Do not invent anything the pictures do not show.
- type: one of {types}. Pick the closest; "other" if none fits.
- type fields, only when the pictures show them: style (roof: gable|hip|mansard|gambrel|shed|flat|pyramid|cone|helm|sawtooth|tiered|monitor; parapet: battlement|balustrade|deco|plain|rail|coping; wall_pattern: timber|log|banding|checker; gable: plain|stepped|dutch|curved|pediment|bargeboard), head (window / door / arcade: rect|round|pointed|horseshoe|ogee|segmental|slit), infill (window: glass|stained|louvre|lattice|blind|open), profile (dome: hemisphere|onion|pointed|saucer|melon), rose: true (a rose window oculus), orders (a door's number of recessed arch rings), role: "string" (a thin cornice band between storeys).
- level: where on its face it sits vertically: "ground", "lower", "middle", "upper", "top" or "all".
- structured fields (always give them where they apply; programs read these, not the notes):
  glazing (window / opening features): "band" = ONE continuous glazed strip or ring running along or around the building (a curtain wall, an observation-deck ring); "discrete" = separate windows, even many in a row or a ring.
  plan (masses): the footprint seen from above: "round", "oval", "square", "rect", "polygon" or "irregular".
  extent (plinth / cornice / string course / parapet): "whole" when it runs around the whole building, "part" when it belongs to one block only (then photo_box is that block).
- layout (features only, optional): {{"pattern": "single | row | pair | grid", "rows": 1, "per_row": 6, "symmetric": true, "lights": 5}} as the pictures show (lights = openings inside one arcade or window).
- material: {{"name": "what it is made of in plain words (slate, sandy limestone, dark wood, stained glass, purple glazed tile ...)", "hex": "#rrggbb its colour in the photo as lit", "confidence": 0.0-1.0}}. Every mass needs one; a feature needs one only when it is not the same material as its parent. Name ONE dominant material, colour word first ("tan rubble stone", "dark slate"), never a mixture ("stone with wood trim", "ivy-covered ..."): trim, ivy or a second material is its own part. Windows and portals with glass or doors give the glass / door material.
- photo_box: [x0, y0, x1, y1] rough box of the part in the photo as fractions of the image width/height (0,0 = top-left). Masses and big features only.
- built_as: a non-empty list of one or more of:
  set_back — a recess in a wall: a window, a door, a portal, a niche, a panel. The wall face is in front of it, and its floor is deeper than the wall.
  open — a hole or gap you can see through or past (a see-through arch, an arcade passage).
  proud — a solid standing out of the surface (a buttress, a hood, a pilaster, a porch post).
  outline — it changes the silhouette (a spire, a chimney, a gable, a roof, sails).

A part that is only a colour, a dark patch, or a drawing on a flat wall is not a part and must not be listed.
Also:
- List the ground the building stands on (a rock mound, a grassy base, a stepped plinth) as a mass of type "plinth" with its own material when the photo shows one.
- A feature repeated on both sides of a symmetric building gets face ["right", "left"] (or "all") even when only one side is visible; give count per listed face set as the total.
- Walls, towers, roofs and domes are built_as ["outline"]; only openings are set_back / open.
- "buttress" means a structural pier standing on the ground against a wall; small carved brackets / corbels under a ledge or balcony are "other". A doorway is "door" or "portal", whatever its arch shape.
Colour goes ONLY in the material field, never in notes. Do not emit voxels or dimensions; photo_box is the only coordinate.

Also estimate the real-world size of the whole subject in metres from scale cues in the photo (doors are about 2-2.5 m tall,
a storey about 3-4 m, people about 1.7 m, cars about 4.5 m long, window rows, railings, trees). If you recognise a famous
landmark, use its known size. Give "size_estimate": {{"height_m": number, "width_m": number (the visible front width),
"depth_m": number or null, "cues": "which cues you used, briefly", "confidence": 0.0-1.0}}.

Reply with ONLY a JSON object and nothing else:
{{"subject": "{subject}", "organic": false, "symmetry": "bilateral, near or asymmetric", "summary": "one paragraph of what the finished building must still read as",
  "size_estimate": {{"height_m": 30, "width_m": 20, "depth_m": 15, "cues": "...", "confidence": 0.5}},
  "parts": {{"part_id": {{"kind": "mass or feature", "type": "window", "head": "pointed", "count": 1, "parent": "mass_id (features only)", "face": "front", "level": "middle", "layout": {{"pattern": "row", "per_row": 6}}, "where": "...", "notes": "...", "built_as": ["set_back"], "material": {{"name": "...", "hex": "#rrggbb", "confidence": 0.7}}, "photo_box": [0.1, 0.2, 0.5, 0.6]}}}}}}
"""

VER_PROMPT = """Look at the attached image(s) (look at every one before you judge):
{images}

This is a parts-list blueprint written from those pictures:

{blueprint}

If the blueprint has "organic": true, you are only checking that classification. An empty parts object is required and correct for an animal, plant, tree, statue or creature — do not invent anatomical or decorative parts, and do not invent a new built_as vocabulary. If the classification is right, reply with ONLY:
{{"ok": true, "notes": "classified organic; no architectural parts list"}}
If it is actually a structure, reply with ok: false and a full revised structure blueprint (parts with kind, count, where, notes, built_as in set_back / open / proud / outline).

Otherwise check the list against the pictures.
Reject it (and describe how to fix it) if any of these is true:
- a separate visible architectural part in the pictures is missing from the list
- a count disagrees with the pictures
- a part has no where, no built_as, or thin notes (notes that say no more than the part's name, or that describe the part only by its colour and not by how it is formed in depth)
- built_as is wrong (a see-through arch tagged only set_back; a recessed window tagged open; a chimney tagged set_back)
- organic is wrong (a building marked organic, or an animal/plant/tree marked as a structure)
{schema}

If the list is complete and accurate, reply with ONLY:
{{"ok": true, "notes": "one short sentence"}}

If anything is wrong, reply with ONLY a compact patch (not a full blueprint). You may add a part, correct a count, a parent, a face, a where, notes, or built_as. You may not remove a part the list already had unless that part is not in the pictures at all. Keep notes <= 15 words.
{{"ok": false, "notes": "what is wrong and what you changed",
  "add": {{"new_id": {{"kind": "feature", "count": 1, "parent": "...", "face": "front", "where": "...", "notes": "...", "built_as": ["set_back"]}}}},
  "update": {{"existing_id": {{"count": 8, "notes": "..."}}}},
  "remove": ["id_not_in_the_pictures"]}}
"""


def path_of(n):
    return _p(f"art/final/meta/{n}_parts.json")

def load(n):
    p = path_of(n)
    return json.load(open(p)) if os.path.exists(p) else None

def find_images(n, images=None):
    """the ORIGINAL photo only: the rembg cut-out (refs/N_fal_in.png) can slice off pale walls / columns / bases and
    then the list describes the damaged silhouette. The cut-out is a fallback only when no photo exists."""
    if images: return [os.path.abspath(p) for p in images if os.path.exists(p)]
    for p in (_p(f"refs/{n}.jpg"), _p(f"refs/{n}.png"), _p(f"refs/{n}.jpeg")):
        if os.path.exists(p): return [os.path.abspath(p)]
    p = _p(f"refs/{n}_fal_in.png")
    return [os.path.abspath(p)] if os.path.exists(p) else []

def _as_dict(parts):
    if not parts: return {}
    if isinstance(parts, dict): return {k: dict(v) for k, v in parts.items() if isinstance(v, dict)}
    return {p["id"]: dict(p) for p in parts if isinstance(p, dict) and p.get("id")}

def built_list(p):
    b = (p or {}).get("built_as") or []
    if isinstance(b, str): b = [b]
    return [x for x in b if x in BUILT]

def has_built(p, *ops):
    return bool(set(built_list(p)) & set(ops))

def faces_of(p):
    f = (p or {}).get("faces")
    if f is None: f = (p or {}).get("face", "all")
    if f == "all" or f == ["all"]: return ["front", "right", "back", "left"]
    if isinstance(f, str): return [x.strip() for x in re.split(r"[,\s]+", f) if x.strip() in FACES and x.strip() != "all"] or ["front"]
    return [x for x in f if x in FACES and x != "all"]

def stamp_op(p, default=None):
    """single op for stamping: keep a kind's usual op when it is listed (a rose tagged set_back+open+proud stays set_back)."""
    b = built_list(p)
    if not b: return default
    pid = (p.get("id") or "").lower()
    for kw, op in INFER:
        if kw in pid and op in b: return op
    return b[0]

def infer_type(pid, p=None):
    """stamper key for a part: a valid explicit type (catalog type + fields, or a v1 alias), else a keyword in the id, else in
    the notes, else by kind"""
    t = (p or {}).get("type")
    if t in ALIASES or t in TYPES_V1: return t
    if t in VTYPES or (t or "").startswith(("roof.", "parapet.")): return key_of(*canon(t, p))
    pid_l = (pid or "").lower(); pid_s = pid_l.replace("_", " ")
    for kw, ty in TYPE_KEYWORDS:
        if kw in pid_l or kw in pid_s: return ty
    txt = ((p or {}).get("notes") or "").lower()          # notes describe the part; 'where' names its neighbours
    built = built_list(p or {}) if p else []
    for kw, ty in TYPE_KEYWORDS:
        if re.search(r"\b" + kw, txt):
            if ty in OPENING_TYPES_PL and built and not (set(built) & {"set_back", "open"}): continue   # a proud ornament is not an opening
            return ty
    return "wall" if (p or {}).get("kind") == "mass" else ("proud.box" if "proud" in built else "other")

def material_of(p):
    """normalised part material {name, hex, confidence} or None (accepts a bare string name too)"""
    m = (p or {}).get("material")
    if not m: return None
    if isinstance(m, str): m = {"name": m}
    if not isinstance(m, dict) or not (m.get("name") or m.get("hex")): return None
    hx = m.get("hex")
    if not (isinstance(hx, str) and re.fullmatch(r"#?[0-9a-fA-F]{6}", hx.strip())): hx = None
    else: hx = "#" + hx.strip().lstrip("#").lower()
    try: conf = float(m.get("confidence", 0.6))
    except Exception: conf = 0.6
    return {"name": str(m.get("name") or ""), "hex": hx, "confidence": max(0.0, min(1.0, conf))}

def size_estimate(bp):
    """validated size_estimate {height_m, width_m, depth_m, cues, confidence} or None (needs a positive height or width)"""
    se = (bp or {}).get("size_estimate")
    if not isinstance(se, dict): return None
    def num(k):
        try:
            v = float(se.get(k)); return round(v, 2) if 0.5 <= v <= 2000 else None
        except (TypeError, ValueError): return None
    out = {"height_m": num("height_m"), "width_m": num("width_m"), "depth_m": num("depth_m"),
           "cues": " ".join(str(se.get("cues") or "").split())[:300]}
    try: out["confidence"] = max(0.0, min(1.0, float(se.get("confidence"))))
    except (TypeError, ValueError): out["confidence"] = 0.3
    return out if (out["height_m"] or out["width_m"]) else None

def level_of(p):
    """(lo, hi) height band (fraction of the face's height) for matching; from level, else words in where/notes/id"""
    lv = (p or {}).get("level")
    bands = {"ground": (0.0, 0.32), "lower": (0.0, 0.5), "middle": (0.25, 0.8), "upper": (0.45, 1.0), "top": (0.7, 1.0), "all": (0.0, 1.0)}
    if lv in bands: return bands[lv]
    s = ((p or {}).get("id") or "") + " " + ((p or {}).get("where") or "")
    s = s.lower()
    if re.search(r"\b(ground level|ground floor|at ground|low on|doorway|entrance|portal)", s): return bands["ground"]
    if re.search(r"\b(on the ridge|on the roof|rooftop|roof ridge|above the roof|on the very tip|tip of the|apex)", s): return bands["top"]
    if re.search(r"\b(upper band|upper half|upper storey|upper story|clerestory|belfry|under the eave|below the roof|under the spire)", s): return bands["upper"]
    return bands["all"]

def iter_parts(P):
    """yield a legacy-shaped part dict (id, count, faces, built_as as a list, where, notes, ...) from either schema."""
    sym = ((P or {}).get("symmetry") or "").split(",")[0].strip().lower()
    for pid, p in _as_dict((P or {}).get("parts")).items():
        q = dict(p); q["id"] = pid; q["faces"] = faces_of(q); q["built_as"] = built_list(q); q["count"] = int(q.get("count") or 1)
        q["type"] = infer_type(pid, q); q["vtype"], q["fields"] = canon(q["type"], q)
        if sym in ("bilateral", "near") and q.get("kind") == "feature" and q["faces"] in (["right"], ["left"]):
            q["faces"] = ["right", "left"]; q["count"] *= 2   # a symmetric building: a side feature seen on one flank repeats on the other
        both = re.search(r"\b(each|both) (side|sides|flank|flanks)\b", ((q.get("where") or "") + " " + (q.get("notes") or "")).lower())
        if both and set(q["faces"]) & {"right", "left"} and not {"right", "left"} <= set(q["faces"]):
            q["faces"] = sorted(set(q["faces"]) | {"right", "left"}, key=["front", "right", "back", "left", "top"].index)
        yield q

def infer_built(pid, p=None):
    s = (pid or "").lower() + " " + ((p or {}).get("where") or "") + " " + ((p or {}).get("notes") or "")
    for kw, op in INFER:
        if kw in s.lower(): return [op]
    return ["outline"] if (p or {}).get("kind") == "mass" else ["set_back"]

def _img_block(images):
    """the pictures are attached to the request (llm.ask): name them by position, not by a local path"""
    return "\n".join(f"- attached image {i} ({os.path.basename(p)})" for i, p in enumerate(images, 1))

def _parse(text):
    if not text: return {}
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.I | re.S).strip()
    i, j = t.find("{"), t.rfind("}")
    if i < 0 or j <= i: return {}
    try: return json.loads(t[i:j + 1])
    except Exception: pass
    return _balanced(t[i:])

def _balanced(t):
    """a reply that lost its last closing brace(s): close the open objects / arrays (outside strings) and retry"""
    stack, ins, esc = [], False, False
    for ch in t:
        if ins:
            if esc: esc = False
            elif ch == "\\": esc = True
            elif ch == '"': ins = False
            continue
        if ch == '"': ins = True
        elif ch in "{[": stack.append("}" if ch == "{" else "]")
        elif ch in "}]" and stack: stack.pop()
    if ins or not stack or len(stack) > 4: return {}
    try: return json.loads(t.rstrip().rstrip(",") + "".join(reversed(stack)))
    except Exception: return {}

def _ask(prompt, images, model, force=False):
    os.makedirs(_p("out/cache"), exist_ok=True)
    h = hashlib.sha1()
    for p in images:
        h.update(open(p, "rb").read())
    h.update(prompt.encode()); h.update(llm.model_name(model).encode())
    cp = _p(f"out/cache/parts_{h.hexdigest()[:16]}.json")
    if not force and os.path.exists(cp):
        r = json.load(open(cp)); return r.get("text", ""), float(r.get("cost_usd") or 0), True
    text, cost = llm.ask(prompt, images=images, model=model, item="parts")
    json.dump({"text": text, "cost_usd": cost}, open(cp, "w"))
    return text, float(cost or 0), False

def schema_issues(bp):
    if (bp or {}).get("organic"): return []
    parts = _as_dict((bp or {}).get("parts"))
    if not parts: return ["no parts listed for a structure"]
    issues = []
    for pid, p in parts.items():
        if p.get("kind") not in KINDS: issues.append(f"{pid}: kind must be mass or feature")
        try:
            if int(p.get("count") or 0) < 1: issues.append(f"{pid}: count must be >= 1")
        except Exception: issues.append(f"{pid}: count must be an integer >= 1")
        if not (p.get("where") or "").strip(): issues.append(f"{pid}: missing where")
        notes = (p.get("notes") or "").strip()
        if not notes: issues.append(f"{pid}: missing notes")
        elif len(notes.split()) < 3 or notes.lower().replace("_", " ") == pid.replace("_", " "): issues.append(f"{pid}: thin notes")
        raw_b = p.get("built_as"); raw = raw_b if isinstance(raw_b, list) else ([raw_b] if raw_b else [])
        b = built_list(p)
        if not b: issues.append(f"{pid}: missing built_as")
        elif any(x not in BUILT for x in raw): issues.append(f"{pid}: built_as must be a subset of {list(BUILT)}")
        if p.get("kind") == "feature" and not (p.get("face") or p.get("faces")): issues.append(f"{pid}: feature missing face")
    return issues

def normalize(bp, subject):
    bp = dict(bp or {})
    bp["subject"] = bp.get("subject") or subject
    bp["organic"] = bool(bp.get("organic"))
    bp["summary"] = " ".join((bp.get("summary") or "").split())
    se = size_estimate(bp)
    if se: bp["size_estimate"] = se
    else: bp.pop("size_estimate", None)
    sym = str(bp.get("symmetry") or "").strip().lower()
    if sym in SYMMETRY: bp["symmetry"] = sym
    else: bp.pop("symmetry", None)          # unknown / missing: no veto (shape_fit uses it only to veto x mirroring)
    parts = {}
    for pid, p in _as_dict(bp.get("parts")).items():
        q = dict(p)
        q["kind"] = q["kind"] if q.get("kind") in KINDS else ("mass" if any(w in pid.lower() for w in ("wall", "roof", "tower", "nave", "block", "plinth", "hull", "body")) else "feature")
        try: q["count"] = max(1, int(q.get("count") or 1))
        except Exception: q["count"] = 1
        b = built_list(q) or infer_built(pid, q)
        q["built_as"] = b
        fl = faces_of(q) if (q.get("face") or q.get("faces")) else (["all"] if q["kind"] == "mass" else ["front"])
        if fl == ["front", "right", "back", "left"]: q["face"] = "all"
        else: q["face"] = fl[0] if len(fl) == 1 else fl
        q.pop("faces", None)
        q["where"] = " ".join((q.get("where") or "").split())
        q["notes"] = " ".join((q.get("notes") or "").split())
        if q["kind"] != "feature": q.pop("parent", None)
        vt0 = q.get("type") if q.get("type") in VTYPES else None
        q["type"] = infer_type(pid, q); vt, f = canon(q["type"], q)
        q["vtype"] = vt0 or vt
        for k in FIELD_KEYS:
            if k in f: q[k] = f[k]
            elif k in q: q.pop(k)              # empty or outside the enum
        mt = material_of(q)
        if mt: q["material"] = mt
        else: q.pop("material", None)
        if q.get("level") not in LEVELS: q.pop("level", None)
        if not isinstance(q.get("layout"), dict): q.pop("layout", None)
        pb = q.get("photo_box")
        if not (isinstance(pb, (list, tuple)) and len(pb) == 4 and all(isinstance(v, (int, float)) for v in pb) and pb[2] > pb[0] and pb[3] > pb[1]):
            q.pop("photo_box", None)
        else: q["photo_box"] = [round(float(min(1, max(0, v))), 3) for v in pb]
        parts[str(pid)] = q
    bp["parts"] = {} if bp["organic"] else parts
    bp["schema"] = 2
    bp["open"] = [k for k, p in parts.items() if "open" in built_list(p)] if not bp["organic"] else []
    return bp

def _shorten(text, words=12, chars=120):
    s = " ".join((text or "").split())
    w = s.split()
    if len(w) > words: s = " ".join(w[:words])
    if len(s) > chars: s = s[:chars].rsplit(" ", 1)[0]
    return s

def prompt_block(parts_json):
    """compact per-part block for the ortho sheet prompt (~60-120 chars / <=12 words of notes each). '' if organic."""
    if not parts_json or parts_json.get("organic"): return ""
    plist = list(iter_parts(parts_json))
    if not plist: return ""
    lines = ["THE BUILDING IS MADE OF THESE PARTS. Draw every part as its own shape, at its count, built in depth "
             "as BUILT AS says (set_back=recess, open=see-through, proud=stands out, outline=changes the silhouette). "
             "No part may be only a colour or a dark patch on a flat wall."]
    for p in plist:
        face = p.get("face", p.get("faces"))
        if face in ("all", None) or face == ["front", "right", "back", "left"] or face == ["all"]: face_s = ""
        else: face_s = " face " + (",".join(face) if isinstance(face, list) else str(face))
        built = built_list(p) or ["outline"]
        notes = _shorten(p.get("notes") or p.get("where") or "", 12, 120)
        where = _shorten(p.get("where") or "", 8, 80)
        lines.append(f"[{p['id']}] x{p['count']} {p.get('kind') or 'feature'}{face_s} @ {where} — {notes} [{', '.join(built)}]")
    return "\n".join(lines)

def prompt_for(n):
    P = load(n); return prompt_block(P) if P else ""

def generate(subject, images=None, model=None, force=False):
    images = find_images(subject, images)
    if not images: raise PipelineError(f"no reference image for {subject} (tried refs/{subject}.jpg, .png, .jpeg, then refs/{subject}_fal_in.png)")
    text, cost, cached = _ask(GEN_PROMPT.format(subject=subject_label(subject), images=_img_block(images), types=", ".join(PROMPT_TYPES)), images, model, force)
    bp = normalize(_parse(text), subject)
    if not bp.get("parts") and not bp.get("organic"):
        raise PipelineError(f"parts_list generate({subject}) returned no JSON parts (usd {cost}): {text[:400]}")
    bp["source"] = f"parts_list.py (auto, {llm.model_name(model)})"
    bp["model"] = llm.model_name(model)
    bp["cost_usd"] = round(cost, 4)
    bp["_cached"] = cached
    return bp, cost

def _merge_parts(old, new):
    """a revision may add or correct, but may not drop a part the previous list already had (spec)."""
    if new.get("organic") != old.get("organic"): return new
    if new.get("organic"): return new
    op, np_ = _as_dict(old.get("parts")), _as_dict(new.get("parts"))
    for k, v in op.items():
        if k not in np_: np_[k] = v
    new = dict(new); new["parts"] = np_; return new

def apply_patch(bp, data):
    """Apply a compact verify patch (add / update / remove) or a legacy full 'revised' blueprint."""
    if data.get("revised"):
        return _merge_parts(bp, data["revised"])
    out = dict(bp)
    parts = _as_dict(out.get("parts"))
    for pid in data.get("remove") or []:
        parts.pop(str(pid), None)
    for pid, fields in (data.get("update") or {}).items():
        if pid in parts and isinstance(fields, dict):
            q = dict(parts[pid]); q.update(fields); parts[pid] = q
    for pid, fields in (data.get("add") or {}).items():
        if isinstance(fields, dict):
            q = dict(fields); q.setdefault("id", pid)
            parts[str(pid)] = q
    if data.get("organic") is True:
        out["organic"] = True; parts = {}
    elif data.get("organic") is False:
        out["organic"] = False
    if data.get("summary"): out["summary"] = data["summary"]
    if data.get("symmetry"): out["symmetry"] = data["symmetry"]
    out["parts"] = parts
    return out

def visible_delta(old, new):
    """True if verify added/removed a visible part or changed a visible-face count (sheet should be regenerated)."""
    if bool((old or {}).get("organic")) != bool((new or {}).get("organic")): return True
    def vis(P):
        out = {}
        if (P or {}).get("organic"): return out
        for p in iter_parts(P or {}):
            out[p["id"]] = int(p.get("count") or 1)
        return out
    a, b = vis(old), vis(new)
    return set(a) != set(b) or any(a[k] != b[k] for k in a)

def verify(subject, bp, images=None, model=None, force=False):
    images = find_images(subject, images)
    bp = normalize(bp, subject)
    issues = schema_issues(bp)
    schema = ("\nProgrammatic schema issues already found, please fix them in the patch:\n- " + "\n- ".join(issues) + "\n") if issues else ""
    slim = {k: bp[k] for k in ("subject", "summary", "organic") if k in bp}
    slim["parts"] = {pid: {kk: vv for kk, vv in p.items() if kk in ("kind", "type", "count", "parent", "face", "level", "layout", "where", "notes", "built_as", "material")}
                     for pid, p in _as_dict(bp.get("parts")).items()}
    text, cost, cached = _ask(VER_PROMPT.format(images=_img_block(images), blueprint=json.dumps(slim, indent=1),
                                                schema=schema), images, model, force)
    data = _parse(text)
    notes = (data.get("notes") or data.get("verify_notes") or "").strip()
    has_patch = bool(data.get("revised") or data.get("add") or data.get("update") or data.get("remove") or ("organic" in data and data.get("ok") is False))
    if bp.get("organic") and not (has_patch and data.get("organic") is False):
        bp["verified"] = True
        bp["verify_notes"] = "classified organic; no architectural parts list"
        bp["parts"] = {}; bp["open"] = []
    elif data.get("ok") and not issues:
        bp["verified"] = True; bp["verify_notes"] = notes or "list matches the pictures"
    elif has_patch:
        rev = normalize(apply_patch(bp, data), subject)
        if bp.get("size_estimate") and not rev.get("size_estimate"): rev["size_estimate"] = bp["size_estimate"]
        issues2 = schema_issues(rev)
        rev["verified"] = not issues2
        rev["verify_notes"] = notes or ("revised; schema still failing: " + "; ".join(issues2) if issues2 else "revised to match the pictures")
        for k in ("source", "model"):
            if k in bp: rev[k] = bp[k]
        bp = rev
    else:
        bp["verified"] = False
        bp["verify_notes"] = ("; ".join(issues + ([notes] if notes else [])) or "verify did not return ok or a revision")
    bp["cost_usd"] = round(float(bp.get("cost_usd") or 0) + cost, 4)
    bp["_verify_cached"] = cached
    return bp, cost

ANN_PROMPT = """Look at the attached image(s) (look at every one before you answer):
{images}

This is the parts list of the subject in the pictures. For each part listed below, give only these structured fields, as the
pictures show them:
- glazing (window / opening features only): "band" = ONE continuous glazed strip or ring running along or around the building
  (a curtain wall, an observation-deck ring); "discrete" = separate windows, even many in a row or a ring.
- plan (masses only): the footprint seen from above: "round", "oval", "square", "rect", "polygon" or "irregular".
- extent (plinth / cornice / string course / parapet only): "whole" when it runs around the whole building, "part" when it
  belongs to one block only.
Parts: {parts}
Reply with ONLY a JSON object: {{"part_id": {{"glazing": "...", "plan": "...", "extent": "..."}}, ...}} (only the fields that apply)."""

def missing_struct(P):
    """part ids lacking a structured field that applies to them"""
    return sorted(p["id"] for p in iter_parts(P or {}) for k, f in STRUCT_FOR.items() if f(p) and not p.get(k))

def annotate(subject, P, images=None, model=None, force=False):
    """add the structured fields (STRUCT_ENUMS) to an existing parts list with one cached Haiku call; nothing else changes.
    Returns (P, cost)."""
    ids = missing_struct(P)
    if not ids or P.get("organic"): return P, 0.0
    images = find_images(subject, images)
    parts = _as_dict(P.get("parts"))
    slim = {pid: {k: parts[pid].get(k) for k in ("kind", "type", "notes", "where") if parts[pid].get(k)} for pid in ids if pid in parts}
    text, cost, cached = _ask(ANN_PROMPT.format(images=_img_block(images), parts=json.dumps(slim)), images, model, force)
    data = _parse(text) or {}
    out = dict(P); np_ = dict(parts); n = 0
    for pid, f in data.items():
        if pid not in np_ or not isinstance(f, dict): continue
        q = dict(np_[pid])
        for k, v in f.items():
            if k in STRUCT_ENUMS and v in STRUCT_ENUMS[k] and not q.get(k): q[k] = v; n += 1
        np_[pid] = q
    out["parts"] = np_; out["struct_annotated"] = {"fields": n, "model": llm.model_name(model), "cost_usd": round(cost, 4), "_cached": cached}
    return out, cost

MAT_PROMPT = """Look at the attached pictures of the same subject (look at every one before you answer):
{images}
The first is the reference photo; the others (when present) are flat orthographic drawings made from it.

Give the MATERIAL of every listed part, and list the main exterior surfaces no part covers (the walls, the roof covering, a
stone base or plinth, a shaft) so that every visible material is named once.
For each: "name" = ONE material, colour word first ("purple glazed tiles", "dark grey weathered thatch", "white limewash",
"grey rubble stone", "dark brown timber"), never a mixture; "hex" = #rrggbb, the material's OWN colour as it would look in
neutral, even daylight: ignore tinted light (sunset, golden hour, blue shade), cast shadows and highlights. If the photo's light
is tinted, judge the colour from what the material is and from the drawings. "confidence" 0.0-1.0.
Parts: {parts}
Reply with ONLY a JSON object:
{{"parts": {{"part_id": {{"name": "...", "hex": "#rrggbb", "confidence": 0.8}}}},
 "surfaces": {{"surface_id": {{"type": "roof | wall | plinth | trim | ground", "where": "...", "name": "...", "hex": "#rrggbb", "confidence": 0.8}}}}}}"""
SURFACE_TYPES = ("roof", "wall", "plinth", "trim", "ground")

def missing_materials(P):
    """True when a structure's parts list names no material at all (lists written before the material field existed)"""
    if not P or P.get("organic"): return False
    return not any(material_of(p) for p in iter_parts(P)) and not P.get("surfaces")

def drawing_images(subject, tag=None):
    """the chosen sheet's flat front / right drawings (colour reference next to the photo); [] when there is no sheet yet"""
    if tag is None:
        vp = _p(f"art/final/meta/{subject}_views.json")
        if not os.path.exists(vp): return []
        tag = json.load(open(vp)).get("chosen")
    return [os.path.abspath(p) for p in (_p(f"ortho/{subject}{tag}_front.png"), _p(f"ortho/{subject}{tag}_right.png")) if os.path.exists(p)]

def annotate_materials(subject, P, tag=None, images=None, model=None, force=False):
    """add {name, hex, confidence} materials to parts that lack one, plus P["surfaces"] (the main surfaces no part covers), from
    one cached Haiku call on the photo + drawings. Parts, ids and every other field stay as they are. Returns (P, cost)."""
    if not P or P.get("organic"): return P, 0.0
    parts = _as_dict(P.get("parts"))
    ids = [p["id"] for p in iter_parts(P) if not material_of(p)]
    if not ids and P.get("surfaces"): return P, 0.0
    images = find_images(subject, images) + drawing_images(subject, tag)
    if not images: return P, 0.0
    slim = {pid: {k: parts[pid].get(k) for k in ("kind", "type", "notes", "where") if parts[pid].get(k)} for pid in ids if pid in parts}
    text, cost, cached = _ask(MAT_PROMPT.format(images=_img_block(images), parts=json.dumps(slim)), images, model, force)
    data = _parse(text) or {}
    out = dict(P); np_ = dict(parts); n = 0
    for pid, m in (data.get("parts") or {}).items():
        if pid in np_ and material_of({"material": m}) and not material_of(np_[pid]):
            np_[pid] = dict(np_[pid], material=material_of({"material": m})); n += 1
    surf = {}
    for sid, s in (data.get("surfaces") or {}).items():
        mt = material_of({"material": s}) if isinstance(s, dict) else None
        if not mt or sid in np_: continue
        t = str(s.get("type") or "wall").split("|")[0].strip().lower()
        surf[sid] = {"type": t if t in SURFACE_TYPES else "wall", "where": str(s.get("where") or ""), "material": mt}
    if isinstance(P.get("parts"), list):                   # legacy list schema keeps its shape
        out["parts"] = [dict(p, material=np_[p["id"]]["material"]) if p.get("id") in np_ and np_[p["id"]].get("material") else p
                        for p in P["parts"]]
    else:
        out["parts"] = np_
    if surf: out["surfaces"] = surf
    out["materials_annotated"] = {"parts": n, "surfaces": len(surf), "model": llm.model_name(model), "cost_usd": round(cost, 4), "_cached": cached}
    return out, cost

def _preserve_hand(existing, generated):
    out = dict(generated)
    if not existing: return out
    for k in existing:
        if k in HAND: out[k] = existing[k]
    # per-part boxes on matching ids (legacy list or new dict)
    old_p, new_p = _as_dict(existing.get("parts")), _as_dict(out.get("parts"))
    for k, v in new_p.items():
        if k in old_p and old_p[k].get("boxes") and not v.get("boxes"):
            v = dict(v); v["boxes"] = old_p[k]["boxes"]; new_p[k] = v
    if new_p: out["parts"] = new_p
    return out

def ensure(subject, images=None, model=None, force=False, verify_list=True):
    """load or generate+verify art/final/meta/<n>_parts.json. Existing parts are returned at $0 unless --force."""
    os.makedirs(_p("art/final/meta"), exist_ok=True)
    existing = load(subject)
    if existing and existing.get("parts") is not None and not force:
        # hand-written or already verified: do not touch
        return existing, 0.0
    bp, c1 = generate(subject, images, model, force)
    c2 = 0.0
    if verify_list: bp, c2 = verify(subject, bp, images, model, force)
    bp = _preserve_hand(existing, bp)
    bp["cost_usd"] = round(c1 + c2, 4)
    bp.pop("_cached", None); bp.pop("_verify_cached", None)
    # compact but readable
    json.dump(bp, open(path_of(subject), "w"), indent=1)
    return bp, c1 + c2
