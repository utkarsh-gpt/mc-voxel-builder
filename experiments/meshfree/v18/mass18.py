#!/usr/bin/env python3
"""round 18: mass parts built from the drawing, on top of round 17 (features list + deterministic placement).

A two-view silhouette hull cannot know that a part is ROUND (it carves a square-plan lump) or THIN (it fills a roof's
whole outline into a solid wedge). Those parts are now built by type instead of carved:

1. ask():   ONE lean LLM call per build (panels inline, no tools, compact one-line-per-item reply) lists
            - MASS parts: dome / cone / round_tower / tier_roof, a box on every panel that shows them, their colour;
            - the surface FEATURES of round 17 (same fields, shorter lines).
            Tokens and list-price cost of every call go to v18/llm_ledger.jsonl.
2. round parts (dome, cone, round_tower): the part's colour inside its box (clustered in a space where the part's own shading
            counts less, so a neighbour of a close colour is not taken in) gives its axis and its radius at every half block
            of height. The other horizontal coordinate: the same part's box on a side panel; else the axis of a located round
            part directly under / over it; else the depth a panel gives for a part like it; else the hull lump nearest that
            panel's viewer. Parts alike seen at x1, x2 in one panel and z1, z2 in the other are built at every (x, z) the hull
            fills (four corner towers from two views). The hull's square lump is cleared row by row and the part is written
            as a solid of revolution (slab where only half a cell is inside); slivers of the old lump beside it are removed.
3. tier roofs: the listed boxes are only a window (+-2 blocks). Inside it the hull gives the eave line (lowest row about as
            wide as the widest; the tile colour can only raise it), the roof's plan, the storey above (where the hull's width
            first drops) and the storey's core below (the narrowest row under the eave). The solid wedge is cleared to that
            core, with stepped brackets, and the roof is written as a watertight sheet of slabs rising from the eave to the
            storey above.
4. colour:  a built part takes one block family (a slab family whose full block the colour stage uses) from its drawn
            colour; parts of one type listed in one colour share it. Features are painted afterwards.
5. export:  slab cells are written as slabs of their block's family, everything else as before.

All rules are general (no per-subject constants). Hooks: after fragment rescue (geometry), inside the colour-island
smoothing before round 17 paints (mass colour), and the model writer (slabs)."""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")) and _os.path.dirname(MFROOT) != MFROOT: MFROOT = _os.path.dirname(MFROOT)
import sys, os, json, re, time, base64, subprocess
import numpy as np
from scipy import ndimage
E = MFROOT; HERE = f"{E}/v18"
sys.path.insert(0, f"{E}/v17"); sys.path.insert(0, f"{E}/v16"); sys.path.insert(0, f"{E}/v14")
import feat17 as F17
from feat17 import h15, lib, B8, v4b, CTX
from h15 import load, norm_iou, frame_recall
h15.HERE = HERE; B8.V8 = HERE

CFG = {"mass": False, "explain": True, "order": "mid"}
# explain (round 18b, default): what the mass parts replace is cleaned up: hull cells that every drawing shows only as a mass
#   part are removed (explained), collars are built, pixels that show a mass part colour only that part and each mass is a
#   colour part of its own (_colour), and a listed roof the drawings contradict is not painted from the parts list.
# order: where mass parts enter the build (round 18b experiment):
#   "early"  right after the block grid is made, before thin fill and fragment rescue
#   "mid"    after fragment rescue, before colour (default)
#   "late"   after the colour stage
#   "first"  two passes: pass 1 = "mid" to place the parts; pass 2 carves the hull from silhouettes with the round parts'
#            outlines taken out, then builds the parts where pass 1 put them
MASS_TYPES = ("dome", "cone", "round_tower", "tier_roof", "gable_roof", "hip_roof")   # round 22: pitched roofs (v19/roof22.py builds them)
ROUND = ("dome", "cone", "round_tower")
CAPS = ("dome", "cone")
SAME_COLOUR = 10.0       # dE: built parts of one type whose listed colours are this close share one block family
COLOUR_TOL = 26.0        # dE in the part's shade space inside which a drawing pixel is the part
SHADE_L = 0.4            # shade space: weight of lightness
SHADE_C = 0.6            # shade space: weight of chroma along the part's own hue
HUE_MIN = 8.0            # chroma from which a part has a hue of its own
COLOUR_MIN_SHARE = 0.45  # the colour mask must cover this share of the object pixels in the box, else the box outline is used
SNAP_MIN_SHARE = 0.05    # a box is tightened to the part colour when that colour fills at least this share of the object pixels in it
CLUSTERS = 4             # colours a part's box is split into when its colour is measured
CLUSTER_MERGE = 12.0     # weighted dE: clusters this close to the part's own are its shading, not a neighbour
TIER_PAD = 2.0           # blocks a tier roof may reach beyond its listed box
ALIKE = 1.5              # round parts of one type are alike when their radii differ by at most this factor and they share half their rows
REPEAT_SOLID = 0.75      # an unlisted repeat of a round part needs the hull to fill this share of its plan there
RING = 2.0               # blocks around a rebuilt round part inside which a leftover piece of hull is a sliver of its old lump
COLLAR_MAX = 3           # blocks: at most this many rows between a dome or cone and the round part under it are built as its collar
ROOF_AGREE = 30.0        # dE (lightness x0.5): a roof of the parts list whose cells the drawings show further than this from its listed colour is not painted from the list
COLLAR_WIDER = 1.0       # blocks a collar may be wider than the wider of the two parts it joins
MIN_RADIUS = 0.75        # blocks: a round part thinner than this stays as the hull built it
BRACKET_MAX = 3          # bracket rows under an eave: one per 3 blocks of overhang, at most this many
MIN_OVERHANG = 1.0       # blocks a tier roof must overhang the storey above on each side
RATES = {"sonnet": (2.0, 10.0), "haiku": (0.10, 0.50)}   # list price, $ per million input / output tokens (skill table, 2026-11)

# ---------------------------------------------------------------- 1. the list (one lean LLM call, cached)
SYSTEM = "You read orthographic drawings and answer exactly in the line format asked, with no other text."
PROMPT = """These panels are orthographic drawings of ONE object, each cropped exactly to the object, each with a magenta
percentage grid (x 0-100 left to right, y 0-100 top to bottom, a line every 10). A Minecraft block model of the object is
already roughly built from them. Your lines decide what is refined on it. Panels given: {panels}.

Write only lines of the two kinds below. No headings, no commentary.

MASS lines: big parts whose form an outline cannot give. Only these types:
  dome         a rounded cap: hemisphere, onion, bulb, saucer
  cone         a round pointed roof or spire
  round_tower  a round shaft, drum, column or turret body
  tier_roof    a thin roof that overhangs the storey under it all round (pagoda roof, hipped eave, canopy)
Format:  M|id|type|panel|x0,y0,x1,y1|#rrggbb
- One line per part per panel that shows it. The SAME part in two panels keeps the SAME id; different parts get different ids.
- The box is tight around that part only. dome: from its base ring to its top, without the finial. tier_roof: from its
  lowest eave edge up to where the roof meets the wall above, full width tip to tip.
- Colour: the part's main colour as drawn.
- Write no M line if the object has no such part (a creature, a vehicle, a plain box building).

FEATURE lines: every distinct visible item that sits on a surface and differs from it in colour or depth: windows, doors,
shutters, beams and timber framing, bands and stripes, trims, signs, lamps, wheels, eyes, nose, mouth, inner ears, markings
and colour patches, held objects. Not the main masses themselves (a whole wall, a whole roof, the body).
Format:  F|panel|kind|x0,y0,x1,y1|#colour|#around|relief|name
- kind: one of {kinds}.
- box tight around the item; #colour its main colour as drawn; #around the colour of the surface right around it.
- relief: r (set into the surface: windows, doors, openings), p (stands out of it) or f (colour only).
- One line per individual item per panel (five windows = five lines); an item visible in two panels gets a line in each.
- At most 40 F lines per panel; if there are more, keep the largest and most recognisable."""

_START = {}
def ledger_total():
    p = f"{HERE}/llm_ledger.jsonl"
    return sum(json.loads(l)["usd"] for l in open(p)) if os.path.exists(p) else 0.0

def _box(s):
    b = [float(min(100, max(0, float(q)))) for q in s.split(",")]; assert len(b) == 4
    return [min(b[0], b[2]), min(b[1], b[3]), max(b[0], b[2]), max(b[1], b[3])]

def parse(text, views):
    """reply lines -> (masses, features); bad lines are dropped and counted"""
    masses, feats, bad = [], [], 0
    for ln in text.splitlines():
        p = [q.strip() for q in ln.strip().strip("`").split("|")]
        try:
            if p[0] == "M" and len(p) >= 6:
                if p[2] not in MASS_TYPES or p[3] not in views or p[3] == "top": bad += 1; continue
                masses.append(dict(id=p[1], type=p[2], panel=p[3], box=_box(p[4]), colour=F17._hex(p[5])))
            elif p[0] == "F" and len(p) >= 8:
                if p[1] not in views or p[1] == "top": bad += 1; continue
                feats.append(dict(name="|".join(p[7:]) or p[2], panel=p[1], kind=p[2] if p[2] in F17.KINDS else "other", box=_box(p[3]),
                                  colour=F17._hex(p[4]), around=F17._hex(p[5]), relief={"r": "recessed", "p": "proud"}.get(p[6], "flush")))
            elif ln.strip(): bad += 1
        except Exception: bad += 1
    return masses, feats, bad

SIZE_PROMPT = """

SIZE line, exactly one, first:  S|blocks
- The object is built from cubes. blocks = how many cubes long its longest horizontal side (the longer of width and depth)
  should be, a whole number from 40 to 150. Choose it so that the smallest features worth keeping (a window, a door, a
  column, a chimney) come out about 2 cubes wide. A small or plain object needs 40; a large building with many storeys and
  rows of windows needs 100 to 150."""
MAT_PROMPT = """

MATERIAL lines, 3 to 6, right after the S line if there is one, else first:  C|name|#rrggbb|block
- The object's main surface materials as drawn: every wall material, every roof material, a large base course or trim.
  Not glass and not single small items (those are F lines).
- #rrggbb: the material's flat fill colour in the panels (not an outline, not a shadow).
- block: the id of the Minecraft block that best stands for that material, a full cube building block (for example
  stone_bricks, bricks, smooth_stone, andesite, calcite, white_concrete, light_gray_concrete, deepslate_tiles, sandstone,
  spruce_planks, terracotta). No glass, no ore, no wool unless the material is fabric."""
SPIRE_PROMPT = """

SPIRES: use kind `spire` for a thin upright part that stands on top of a roof, dome or tower and ends in the open air: a
finial, mast, pinnacle, needle, pole, cross or lightning rod. Not a chimney, not a tower, not a cone or pyramid roof.
- One F line per spire per panel that shows it, the WHOLE spire in that one line (do not split it into rings, balls, tips).
- box from its foot (where it leaves the roof) to its tip, tight; #colour its main colour; #around the same colour; relief p.

MASS ids: a part near the front and a look-alike part near the back are DIFFERENT parts with different ids (four corner
towers are four ids: front-left, front-right, back-left, back-right). The front panel shows the front ones, the back
panel the back ones, a side panel one front and one back. Only the very same physical part keeps its id across panels."""
ROOF_PROMPT = """

PITCHED ROOFS: two more MASS types (a building with a sloping roof gets these lines; it is not a plain box building):
  gable_roof   a roof of two slopes meeting at a ridge, closed at its two ends by triangular walls (gables)
  hip_roof     a roof that slopes down on all four sides to its eaves (no gable walls)
- One line per roof per panel that shows it: the main roof, and every smaller wing, cross gable or porch roof of its own.
- box: from the eave (the roof's lowest edge) up to the ridge, over the roof's full width. In a panel that shows a gable
  end, the box is that whole triangle; in a panel that shows a sloping side, the box is that side.
- Not a flat roof, not a spire or a cone. A thin roof that overhangs its storey all round stays tier_roof."""
FOOT_MIN, FOOT_MAX = 40, 150     # blocks: limits of the longest footprint side the list call may choose (Utkarsh, 2026-12-08: max 150)
def foot_blocks(lst): return None if not (lst or {}).get("size_blocks") else int(min(FOOT_MAX, max(FOOT_MIN, round(lst["size_blocks"]))))

def ask(subject, views, model="sonnet", effort="low", size=False, materials=False, spires=False, roofs=False):
    """cached list for the panels this subject is carved from: one lean `claude` CLI call (single turn, no tools).
    size=True (round 19): the reply also carries the object's real size, which sets the footprint in blocks."""
    cp = f"{HERE}/cache/list_{model}_{subject}{'_s' if size else ''}{'_m' if materials else ''}{'_p' if spires else ''}{'_r' if roofs else ''}.json"      # materials=True (round 20): C lines
    hit = _cached_for_sheet(cp, views)
    if hit is not None: return hit
    if os.path.exists(cp) and os.environ.get("M18_OFFLINE"):
        raise RuntimeError(f"{os.path.basename(cp)} was read from another sheet (panels changed: {', '.join(_sheet_diff(cp, views))}); "
                           "unset M18_OFFLINE for a fresh list (about $0.05, ask first) or set M18_STALE_OK=1 to reuse the old list knowingly")
    if os.environ.get("M18_OFFLINE"): return None
    spent = ledger_total()
    if E + "/v30" not in sys.path: sys.path.insert(0, E + "/v30")
    import budget30; budget30.check(0.07, f"list call {subject}")   # round 30: $2.00 cap over every paid call of the round (a list costs up to ~$0.07)
    if os.environ.get("M18_LLM_BUDGET"):                            # round 30 B6: a budget for THIS process on top of the ledger at its first call
        _START.setdefault("usd", spent); cap = _START["usd"] + float(os.environ["M18_LLM_BUDGET"])
        if spent + 0.07 > cap + 1e-9: raise RuntimeError(f"LLM budget ${float(os.environ['M18_LLM_BUDGET']):.2f} for this run used (${spent - _START['usd']:.4f} spent; a list costs up to about $0.07)")
    else:                                                           # cumulative cap over the whole ledger (2.8153 logged by round 29, so 2.6 refuses every call)
        cap = float(os.environ.get("M18_LLM_CAP", "4.8153"))          # round 30: 2.8153 logged + the $2.00 round-30 cap (budget30 is the real limit)
        if spent >= cap: raise RuntimeError(f"LLM cap ${cap:.2f} reached (${spent:.2f} spent in the ledger); set M18_LLM_BUDGET=<usd> for a per-run budget")
    pn = F17.panels(subject, views); content = []
    for v, p in pn.items():
        content += [{"type": "text", "text": f"{v} panel:"},
                    {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": base64.b64encode(open(p, "rb").read()).decode()}}]
    content.append({"type": "text", "text": PROMPT.format(panels=", ".join(pn), kinds=", ".join(k for k in F17.KINDS if spires or k != "spire")).replace("Write only lines of the two kinds below.", "Write only the lines described below." if size or materials else "Write only lines of the two kinds below.") + (SIZE_PROMPT if size else "") + (MAT_PROMPT if materials else "") + (SPIRE_PROMPT if spires else "") + (ROOF_PROMPT if roofs else "")})
    t0 = time.time()
    r = subprocess.run([F17._claude(), "-p", "--model", model, "--effort", effort, "--input-format", "stream-json", "--output-format", "stream-json",
                        "--verbose", "--tools", "", "--system-prompt", SYSTEM, "--disable-slash-commands", "--strict-mcp-config", "--no-session-persistence"],
                       input=json.dumps({"type": "user", "message": {"role": "user", "content": content}}) + "\n",
                       capture_output=True, text=True, encoding="utf-8", timeout=900)
    res = None
    for l in r.stdout.splitlines():
        try: e = json.loads(l)
        except Exception: continue
        if e.get("type") == "result": res = e
    if not res: raise RuntimeError("claude CLI failed: " + (r.stderr or r.stdout or "no output")[-400:])
    txt = res.get("result", "") or ""; u = res.get("usage") or {}; usd = float(res.get("total_cost_usd") or 0)
    tin = int(u.get("input_tokens", 0)) + int(u.get("cache_creation_input_tokens", 0)) + int(u.get("cache_read_input_tokens", 0))
    tout = int(u.get("output_tokens", 0)); think = int((u.get("output_tokens_details") or {}).get("thinking_tokens", 0))
    rin, rout = RATES[model]; plain = (tin * rin + tout * rout) / 1e6            # the same tokens at list price, no cache surcharge
    masses, feats, bad = parse(txt, views); sm = re.search(r"^\s*S\|\s*([0-9.]+)", txt, re.M)
    if sm: bad -= 1
    mats = []
    for ln in txt.splitlines():
        p = [q.strip() for q in ln.strip().strip("`").split("|")]
        if p[0] == "C" and len(p) >= 4: mats.append(dict(name=p[1], colour=F17._hex(p[2]), block=p[3].replace("minecraft:", "").strip().lower())); bad -= 1
    row = {"subject": subject, "model": model, "effort": effort, "usd": usd, "usd_plain": round(plain, 5), "tokens_in": tin, "tokens_out": tout,
           "tokens_thinking": think, "seconds": round(time.time() - t0, 1), "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    with open(f"{HERE}/llm_ledger.jsonl", "a") as fh: fh.write(json.dumps(row) + "\n")
    out = dict(row, panels=list(pn), masses=masses, features=feats, bad_lines=bad, reply_chars=len(txt), size_blocks=float(sm.group(1)) if sm else None, materials=mats)
    os.makedirs(f"{HERE}/cache", exist_ok=True)
    if os.path.exists(cp):                                          # round 30 B3: the list of the old sheet is kept under its sheet key
        old = _sheet_index().get(os.path.basename(cp))
        if old: os.replace(cp, _keyed(cp, old))
    json.dump(out, open(cp, "w"), indent=1); _stamp(cp, views); return out

# round 30 B3: a cached list belongs to the panels it was read from. Before, the cache key was subject + prompt flags only, so a new
# sheet of the same subject silently reused the old sheet's list (the round-28 tile-sheet St James got a skipped tower roof).
# The key of a list = sha256 of the decoded pixels of each panel sent (top is never sent). The index cache/list_sheets.json maps
# a cache file to that key; a cache file made before round 30 is stamped with the current panels the first time it is read (they
# are the panels it was made from as long as no sheet was replaced since). M18_STALE_OK=1 reuses a list across sheets knowingly.
def _sheet_key(views):
    from PIL import Image
    import hashlib
    return {v: hashlib.sha256(np.asarray(Image.open(p).convert("RGB")).tobytes()).hexdigest()[:16] for v, p in sorted(views.items()) if v != "top"}
def _sheet_index():
    ip = f"{HERE}/cache/list_sheets.json"; return json.load(open(ip)) if os.path.exists(ip) else {}
def _stamp(cp, views, key=None):
    ip = f"{HERE}/cache/list_sheets.json"; idx = _sheet_index(); idx[os.path.basename(cp)] = key or _sheet_key(views)
    json.dump(idx, open(ip, "w"), indent=1, sort_keys=True)
def _keyed(cp, key):
    import hashlib
    return cp[:-5] + "__" + hashlib.sha256(json.dumps(key, sort_keys=True).encode()).hexdigest()[:10] + ".json"
def _sheet_diff(cp, views):
    old, new = _sheet_index().get(os.path.basename(cp), {}), _sheet_key(views); return [v for v in sorted(set(old) | set(new)) if old.get(v) != new.get(v)]
def _cached_for_sheet(cp, views):
    """-> the cached list read from these panels, or None"""
    if not os.path.exists(cp): return None
    if os.environ.get("M18_STALE_OK"): return json.load(open(cp))
    key = _sheet_key(views); had = _sheet_index().get(os.path.basename(cp))
    if had is None: _stamp(cp, views, key); return json.load(open(cp))
    if had == key: return json.load(open(cp))
    kp = _keyed(cp, key)
    if os.path.exists(kp): return json.load(open(kp))
    return None

# ---------------------------------------------------------------- 2. measuring a part on its panel
def flipped(v, flips):
    """panel columns run against the object axis (see feat17.to_object)"""
    return v == "right" or (v == "back" and not flips.get("back_flipped")) or (v == "left" and bool(flips.get("left_flipped")))

def shade_space(c):
    """-> 3x3 matrix taking Lab to the space a part of colour c is measured in: directions in which the part's own shading
    moves its colour count less: lightness always, and chroma along the part's own hue when the part has a hue"""
    ch = float(np.hypot(c[1], c[2]))
    if ch < HUE_MIN: return np.diag([SHADE_L, 1.0, 1.0])
    u = np.array([c[1], c[2]]) / ch
    return np.array([[SHADE_L, 0, 0], [0, SHADE_C * u[0], SHADE_C * u[1]], [0, -u[1], u[0]]])

def part_mask(V, box, hexc, min_share=COLOUR_MIN_SHARE):
    """-> (mask in panel pixels, the part's Lab, 'colour' | 'outline'): the object pixels in the box that have the part's colour,
    or the box's whole outline when colour does not single it out. The box's colours are clustered (lightness counts less
    than hue, see shade_space; the first cluster starts at the listed colour, the others at the colours farthest from those already taken):
    the part is the first cluster and its shades, so a neighbour of a nearby colour (a soffit under tiles) is not taken in."""
    h, w = V["mask"].shape; x0, y0, x1, y1 = box; L = F17.view_lab(V)
    bx0, by0 = int(np.floor(x0 / 100 * w)), int(np.floor(y0 / 100 * h)); bx1, by1 = max(bx0 + 2, int(np.ceil(x1 / 100 * w))), max(by0 + 2, int(np.ceil(y1 / 100 * h)))
    lab = L[by0:by1, bx0:bx1]; obj = V["mask"][by0:by1, bx0:bx1]; c = F17._lab(hexc); near = np.zeros_like(obj)
    T = shade_space(c); P = lab[obj] @ T.T
    if len(P) >= 20:
        C = [T @ c]
        for _ in range(CLUSTERS - 1):                               # next start: a colour far from every start so far (98th percentile: not a stray pixel)
            d = np.min([np.linalg.norm(P - q, axis=1) for q in C], 0); C.append(P[np.argsort(d, kind="stable")[int(0.98 * (len(d) - 1))]])
        C = np.array(C)
        for _ in range(12):
            a = np.linalg.norm(P[:, None] - C[None], axis=2).argmin(1)
            C = np.array([P[a == i].mean(0) if (a == i).any() else C[i] for i in range(len(C))])
        a = np.linalg.norm(P[:, None] - C[None], axis=2).argmin(1)
        sel = (np.linalg.norm(C - C[0], axis=1) < CLUSTER_MERGE)[a] & (np.linalg.norm(P - C[0], axis=1) < COLOUR_TOL)
        near[obj] = sel
        if sel.any(): c = np.median(lab[near], 0)
    share = float(near.sum() / max(obj.sum(), 1)); how = "colour"
    if share < min_share: near = obj.copy(); how = "outline"; c = F17._lab(hexc)   # not measurable: the listed colour stands
    lb, k = ndimage.label(near)
    if k > 1: sz = ndimage.sum(near, lb, np.arange(1, k + 1)); near = np.isin(lb, 1 + np.nonzero(sz >= 0.2 * sz.max())[0])
    full = np.zeros((h, w), bool); full[by0:by1, bx0:bx1] = near
    return full, c, how

def profile(mask, H, N):
    """-> (axis position in blocks along the panel, {half-row: radius in blocks}); half-row k covers heights k/2 .. k/2 + 0.5"""
    h, w = mask.shape; rows = np.nonzero(mask.any(1))[0]
    if not len(rows): return None, {}
    a = np.array([np.nonzero(mask[r])[0].min() for r in rows]); b = np.array([np.nonzero(mask[r])[0].max() + 1 for r in rows]); wd = b - a
    c = float(np.median(((a + b) / 2)[wd >= 0.5 * wd.max()])) / w * N; rad = {}
    for k in range(2 * H):
        r1, r0 = h - (k + 1) / (2 * H) * h, h - k / (2 * H) * h; sel = (rows >= r1) & (rows < r0)
        if sel.sum() >= 0.4 * max(r0 - r1, 1): rad[k] = float(np.median(wd[sel])) / w * N / 2
    if rad:                                                     # a stroke-wide gap in the mask does not split the part
        ks = sorted(rad)
        for k in range(ks[0], ks[-1]):
            if k not in rad: lo = max(q for q in ks if q < k); hi = min(q for q in ks if q > k); rad[k] = rad[lo] + (rad[hi] - rad[lo]) * (k - lo) / (hi - lo)
    return c, rad

def snap_box(V, m):
    """the listed box tightened to the part's own colour on the drawing (the list says roughly where, the drawing decides):
    the rows and columns where its colour runs at least 30% as wide / tall as at its widest. -> (box %, Lab, how)"""
    mask, lab, how = part_mask(V, m["box"], m["colour"], SNAP_MIN_SHARE)
    if how != "colour" or not mask.any(): return list(m["box"]), lab, how
    h, w = mask.shape; rw = mask.sum(1); cw = mask.sum(0); rows = np.nonzero(rw >= 0.3 * rw.max())[0]; cols = np.nonzero(cw >= 0.3 * cw.max())[0]
    return [cols.min() / w * 100, rows.min() / h * 100, (cols.max() + 1) / w * 100, (rows.max() + 1) / h * 100], lab, how

def instances(masses):
    """one entry per physical part: its primary panel line (front / back first) and, when the same id is also listed on a
    perpendicular panel, that line. An id used for several boxes in one panel is several parts."""
    by = {}
    for m in masses: by.setdefault((m["id"], m["type"]), {}).setdefault(m["panel"], []).append(m)
    out = []
    for (mid, t), pan in by.items():
        prim = next(p for p in ("front", "back", "right", "left") if p in pan)
        if len(pan[prim]) > 1: out += [dict(id=mid, type=t, prim=m, side=None) for m in pan[prim]]; continue
        perp = [p for p in pan if (p in ("right", "left")) != (prim in ("right", "left")) and len(pan[p]) == 1]
        out.append(dict(id=mid, type=t, prim=pan[prim][0], side=pan[perp[0]][0] if perp else None))
    return out

# ---------------------------------------------------------------- 3. round parts
def measure_round(it, V, flips, dims):
    """a round part as its panels show it -> dict(x, z (one is None when no panel gives it), rad {half-row: r}, ...) or why not"""
    W, H, D = dims; m = it["prim"]; pv = m["panel"]; along_x = pv in ("front", "back"); N, No = (W, D) if along_x else (D, W)
    mask, lab, how = part_mask(V[pv], m["box"], m["colour"]); c, rad = profile(mask, H, N)
    if c is None or len(rad) < 2: return "nothing of its colour in the box"
    rmax = max(rad.values())
    if rmax < MIN_RADIUS: return f"too thin (radius {rmax:.1f} blocks)"
    u = N - c if flipped(pv, flips) else c; o = other = None; masks = {pv: mask}
    if it["side"] is not None and it["side"]["panel"] in V:
        sd = it["side"]; ms, _, _ = part_mask(V[sd["panel"]], sd["box"], sd["colour"]); cs, rs_ = profile(ms, H, No)
        if cs is not None and rs_: o = float(No - cs if flipped(sd["panel"], flips) else cs); other = f"{sd['panel']} panel"; masks[sd["panel"]] = ms
    return dict(id=it["id"], type=it["type"], pv=pv, along_x=along_x, near_max=pv in ("front", "right"), x=float(u) if along_x else o, z=o if along_x else float(u),
                rad=rad, rmax=float(rmax), lab=lab, how=how, other=other, y0=min(rad) // 2, y1=min(H - 1, max(rad) // 2), masks=masks)

def _rows_near(a, b, gap=0): return a["y0"] <= b["y1"] + gap and b["y0"] <= a["y1"] + gap
def _alike(a, b):
    both = min(a["y1"], b["y1"]) - max(a["y0"], b["y0"]) + 1; longer = max(a["y1"] - a["y0"], b["y1"] - b["y0"]) + 1
    return a["type"] == b["type"] and max(a["rmax"], b["rmax"]) <= ALIKE * min(a["rmax"], b["rmax"]) and both >= 0.5 * longer
def _clash(g, x, z, parts): return next((q for q in parts if q is not g and _rows_near(g, q) and np.hypot(x - q["x"], z - q["z"]) < 0.75 * (g["rmax"] + q["rmax"])), None)

def _support(B0, g, x, z):
    """share of the part's plan, in its fattest rows, that the hull fills at (x, z)"""
    W, H, D = B0.shape; X, Z = np.meshgrid(np.arange(W) + 0.5, np.arange(D) + 0.5, indexing="ij"); disc = np.hypot(X - x, Z - z) <= max(g["rmax"] - 0.5, 0.75)
    ys = sorted({k // 2 for k, r in g["rad"].items() if r >= 0.8 * g["rmax"] and k // 2 < H})
    return float(B0[:, ys, :].transpose(0, 2, 1)[disc].mean()) if disc.any() and ys else 0.0

def _lump(B0, g):
    """the other coordinate from the hull: the lump nearest the part's viewer in its column, in its fattest rows"""
    W, H, D = B0.shape; along_x = g["along_x"]; N = W if along_x else D; u = g["x"] if along_x else g["z"]; rmax = g["rmax"]
    ys = sorted({k // 2 for k, r in g["rad"].items() if r >= 0.8 * rmax and k // 2 < H}); a0, a1 = max(0, int(np.floor(u - rmax))), min(N, int(np.ceil(u + rmax)))
    band = (B0[a0:a1][:, ys, :] if along_x else B0[:, ys, a0:a1]).any(axis=(0, 1) if along_x else (1, 2))
    lb, k = ndimage.label(band); best = None
    for i in range(1, k + 1):
        idx = np.nonzero(lb == i)[0]
        if len(idx) < rmax: continue
        if best is None or (idx.max() > best.max() if g["near_max"] else idx.min() < best.min()): best = idx
    if best is None: return None
    if len(best) <= 2 * rmax + 1: return float((best.min() + best.max() + 1) / 2)
    return float((best.max() + 1 - rmax) if g["near_max"] else (best.min() + rmax))

def place_rounds(B0, gs):
    """give every round part both horizontal coordinates and add the ones no line names. A part one panel shows stands, in
    this order: (1) on the axis of a located round part directly under or over it; (2) at the depth a panel gives for a part
    like it (same type, size and rows), where the hull has it; (3) in the hull lump nearest its viewer. Of several candidates
    the one nearest the viewer wins (it is the one that panel shows). Then (4): parts alike seen at x1, x2.. in one panel and
    at z1, z2.. in the other stand at every (x, z) the hull fills (four corner towers from two views).
    -> (located parts, [(part, why not)])"""
    done = [g for g in gs if g["x"] is not None and g["z"] is not None]; todo = [g for g in gs if g not in done]; out = []
    ax = lambda g, q: ((q["x"], q["z"]) if g["along_x"] else (q["z"], q["x"]))        # q's coordinates as (along g's panel, across it)
    def put(g, o, why): g.update(z=o, other=why) if g["along_x"] else g.update(x=o, other=why)
    def find(g):
        u = g["x"] if g["along_x"] else g["z"]; pick = max if g["near_max"] else min; xz = lambda o: (u, o) if g["along_x"] else (o, u)
        st = [q for q in done if abs(ax(g, q)[0] - u) <= max(1.0, 0.25 * max(g["rmax"], q["rmax"])) and _rows_near(g, q, 2) and not _rows_near(g, q, -2)]
        st = [q for q in st if not _clash(g, *xz(ax(g, q)[1]), done)]
        if st: q = pick(st, key=lambda q: ax(g, q)[1]); return ax(g, q)[1], f"axis of {q['id']}"
        sb = [q for q in done if _alike(g, q) and q["other"] and q["other"].endswith("panel") and (q["along_x"] == g["along_x"])]
        sb = [q for q in sb if _support(B0, g, *xz(ax(g, q)[1])) >= 0.5 and not _clash(g, *xz(ax(g, q)[1]), done)]
        if sb: q = pick(sb, key=lambda q: ax(g, q)[1]); return ax(g, q)[1], f"depth of {q['id']}"
        return None
    while todo:
        hit = [(g, f) for g in todo for f in [find(g)] if f]
        if hit:
            for g, (o, why) in hit: put(g, o, why); done.append(g); todo.remove(g)
            continue
        g = todo.pop(0); o = _lump(B0, g)
        if o is None: out.append((g, "no hull where the drawing shows it")); continue
        put(g, o, "hull lump nearest the viewer"); done.append(g)
    kept = []
    for g in done:                                               # one part listed twice
        q = next((q for q in kept if np.hypot(g["x"] - q["x"], g["z"] - q["z"]) < max(g["rmax"], q["rmax"]) / 2 and _rows_near(g, q)), None)
        if q is None: kept.append(g)
        else: out.append((g, f"same part as {q['id']}"))
    for g in list(kept):                                         # (4)
        for q in [q for q in kept if _alike(g, q) and "repeat_of" not in q and "repeat_of" not in g]:
            x, z = g["x"], q["z"]
            if _clash(g, x, z, kept) or any(np.hypot(x - r["x"], z - r["z"]) < 0.75 * (g["rmax"] + r["rmax"]) and _rows_near(g, r) for r in kept): continue
            if _support(B0, g, x, z) < REPEAT_SOLID: continue
            kept.append(dict(g, x=x, z=z, other=f"x of {g['id']}, z of {q['id']}", repeat_of=g["id"], masks={}))
    return kept, out

def collars(kept, V, flips, dims):
    """the band between a dome or cone and the round part it stands on is a round part too. Its rows: from the top of the
    part under it upwards, the half-rows where the cap's panel draws, across the two parts' width, a colour that is neither
    the cap's nor that part's (at most COLLAR_MAX blocks of them, the cap's own lowest rows included: a band hides the neck
    behind it). One disc per half-row on the cap's axis, as wide as the panel draws the object there. Left as hull the band
    is a square lump, and its rows fill in between the towers (two silhouettes). A copy of a cap (rule 4 of place_rounds)
    takes the collar of the cap it copies. -> round parts of type "collar" """
    W, H, D = dims; out = []; labs = {}; made = {}
    for g in sorted(kept, key=lambda g: "repeat_of" in g):
        if g["type"] not in CAPS: continue
        k0 = min(g["rad"]); rb = g["rad"][k0]
        under = [q for q in kept if q is not g and max(q["rad"]) < k0 and k0 - max(q["rad"]) - 1 <= 2 * COLLAR_MAX
                 and np.hypot(g["x"] - q["x"], g["z"] - q["z"]) <= max(1.0, 0.75 * q["rad"][max(q["rad"])])]
        if not under: continue
        q = max(under, key=lambda q: max(q["rad"])); k1 = max(q["rad"]); rt = q["rad"][k1]
        if "repeat_of" in g:
            src = made.get(g["repeat_of"])
            if src is None: continue
            rad, lab = dict(src["rad"]), src["lab"]
        else:
            pv = g["pv"]; v = V[pv]; h, w = v["mask"].shape; N = W if g["along_x"] else D; u = g["x"] if g["along_x"] else g["z"]; a = N - u if flipped(pv, flips) else u
            kk = np.floor(2 * H * (1 - (np.arange(h) + 0.5) / h)).astype(int); px = (np.arange(w) + 0.5) / w * N; rad = {}; sel = np.zeros((h, w), bool)
            if pv not in labs: labs[pv] = F17.view_lab(v)
            L = labs[pv]; core = np.abs(px - a) <= max(rb, rt); own_colour = lambda c: any(np.linalg.norm((c - o["lab"]) @ shade_space(o["lab"]).T) < COLOUR_TOL for o in (g, q))
            for k in range(k1 + 1, min(max(g["rad"]), k1 + 2 * COLLAR_MAX) + 1):
                rows = np.nonzero(kk == k)[0]; m = v["mask"][rows] & core[None, :] if len(rows) else np.zeros((0, w), bool)
                if not m.any() or own_colour(np.median(L[rows][m], 0)):
                    if rad or k >= k0: break                      # the band has ended, or the cap starts right on the part
                    continue                                      # rows of the part under it that its own measure left out
                line = v["mask"][rows].mean(0) >= 0.5; lb, _ = ndimage.label(line); j = int(np.clip(a / N * w, 0, w - 1)); r = max(rb, rt)
                if lb[j]: idx = np.nonzero(lb == lb[j])[0]; r = min(a - px[idx[0]], px[idx[-1]] - a) + 0.5 * N / w
                rad[k] = float(np.clip(r, min(rb, rt), max(rb, rt) + COLLAR_WIDER)); sel[rows] |= (np.abs(px - a) <= rad[k])[None, :] & v["mask"][rows]
            if not rad: continue
            lab = np.median(L[sel], 0)
        c = dict(id=g["id"] + " collar", type="collar", x=g["x"], z=g["z"], rad=rad, rmax=float(max(rad.values())), lab=np.array(lab, float), of=g["id"])
        if "repeat_of" not in g: made[g["id"]] = c
        out.append(c)
    return out

def build_round(B, own, sh, k, g):
    """write the part as a solid of revolution; the hull's square lump is cleared row by row first. -> stats"""
    W, H, D = B.shape; X, Z = np.meshgrid(np.arange(W) + 0.5, np.arange(D) + 0.5, indexing="ij"); rad = g["rad"]
    rho = np.hypot(X - g["cx"], Z - g["cz"]); ax = np.abs(X - g["cx"]); az = np.abs(Z - g["cz"]); free = lambda y: own[:, y, :] < 0
    ys = sorted({q // 2 for q in rad if q // 2 < H}); cut = add = 0
    for y in ys:
        r_lo, r_hi = rad.get(2 * y, -1), rad.get(2 * y + 1, -1); r = max(r_lo, r_hi)
        sq = (ax <= r + 0.75) & (az <= r + 0.75) & free(y); cut += int((B[:, y, :] & sq).sum()); B[:, y, :] &= ~sq
        lo = (rho <= r_lo) & free(y); hi = (rho <= r_hi) & free(y); m = lo | hi
        B[:, y, :] |= m; own[:, y, :][m] = k; sh[:, y, :][m] = np.where(lo & hi, 0, np.where(lo, 1, 2))[m]; add += int(m.sum())
    yb = ys[0]; rb = max(rad.get(2 * yb, -1), rad.get(2 * yb + 1, -1)); disc = rho <= max(rb, 0.75); shaft = 0
    y = yb - 1
    while y >= 0 and B[:, y, :][disc].mean() < 0.5:              # nothing under it: a shaft of its base radius down to solid
        m = disc & free(y); B[:, y, :] |= m; own[:, y, :][m] = k; sh[:, y, :][m] = 0; shaft += 1; y -= 1
    trim = 0
    for y in ys:                                                 # slivers of the old lump left beside the part: pieces of its rows that end within RING blocks of it
        r = max(rad.get(2 * y, -1), rad.get(2 * y + 1, -1)); rest = B[:, y, :] & free(y) & (rho > r); lb, n = ndimage.label(rest)
        if not n: continue
        sq = np.maximum(ax, az) <= r + RING                       # the old lump is square in plan
        for i in set(np.unique(lb[rest & sq])) - set(np.unique(lb[rest & ~sq])):
            m = lb == i; B[:, y, :][m] = False; trim += int(m.sum())
    return dict(rows=[int(ys[0]), int(ys[-1])], hull_cut=cut + trim, cells=add, shaft_rows=shaft)

# ---------------------------------------------------------------- 4. tier roofs
def _centre_comp(sl, cu, co):
    """the piece of a slice that holds the centre, else its largest piece"""
    lb, k = ndimage.label(sl)
    if not k: return None
    i = lb[min(sl.shape[0] - 1, int(cu)), min(sl.shape[1] - 1, int(co))]
    if not i: i = 1 + int(np.argmax(ndimage.sum(sl, lb, np.arange(1, k + 1))))
    return lb == i

def _half(m, axis):
    idx = np.nonzero(m.any(1 - axis))[0]
    return (idx.max() + 1 - idx.min()) / 2.0

def build_tier(B, own, sh, k, it, V, flips):
    """the roof as a watertight sheet of slabs from its eave line up to the storey above; the hull's wedge under the eave is
    cleared to the storey's core. The listed boxes say roughly where the roof is (a window, +-TIER_PAD blocks); the hull
    inside that window gives its extent, the storey above and the eave line (the tile colour can only raise it).
    Works in (u, y, o): u runs along the primary panel. -> stats or a string saying why not"""
    m = it["prim"]; pv = m["panel"]; along_x = pv in ("front", "back")
    A, O, S = (B, own, sh) if along_x else (B.transpose(2, 1, 0), own.transpose(2, 1, 0), sh.transpose(2, 1, 0))
    N, H, No = A.shape; x0, y0, x1, y1 = m["box"]; ua, ub = x0 / 100 * N, x1 / 100 * N
    if flipped(pv, flips): ua, ub = N - ub, N - ua
    oa, ob, other = 0.0, float(No), "hull extent"
    if it["side"] is not None:
        s = it["side"]; oa, ob = s["box"][0] / 100 * No, s["box"][2] / 100 * No; other = f"{s['panel']} panel"
        if flipped(s["panel"], flips): oa, ob = No - ob, No - oa
    U, Oo = np.meshgrid(np.arange(N) + 0.5, np.arange(No) + 0.5, indexing="ij")
    win = (U > ua - TIER_PAD) & (U < ub + TIER_PAD) & (Oo > oa - TIER_PAD) & (Oo < ob + TIER_PAD); cw, ow = (ua + ub) / 2, (oa + ob) / 2
    comp = lambda y: _centre_comp(A[:, y, :] & win, cw, ow)
    wid = lambda y: (lambda c: 0 if c is None else _half(c, 0))(comp(y))
    r0, r1 = max(1, int(np.floor(H * (1 - y1 / 100)))), min(H - 1, int(np.ceil(H * (1 - y0 / 100))))
    if r1 - r0 < 1 or ub - ua < 4: return "too small on the grid"
    sb, lab, how = snap_box(V[pv], m)
    ws = [wid(y) for y in range(r0, r1 + 1)]; s0 = 2 * (r0 + next(i for i, q in enumerate(ws) if q >= max(ws) - 1))   # the eave line: the lowest row about as wide as the widest,
    if how == "colour": s0 = max(s0, min(2 * r1, int(round(2 * H * (1 - sb[3] / 100)))))   # or higher, where the tile colour ends
    ye = s0 // 2
    if ye < 1: return "too small on the grid"
    top = min(H - 1, r1 + (r1 - r0) + 4); yu = None; best = 0.0                    # the hull's wedge ends where its width first drops: the storey above
    for y in range(ye, top + 1):
        q = wid(y)
        if q <= best - 1.5: yu = y; break
        best = max(best, q)
    if yu is None: return "no storey above within reach"
    foot = np.zeros((N, No), bool)                                                # the roof's plan: the hull in its rows
    for y in range(ye, yu):
        c = comp(y)
        if c is not None: foot |= c
    if not foot.any(): return "no hull where the drawing shows it"
    iu, io = np.nonzero(foot.any(1))[0], np.nonzero(foot.any(0))[0]
    cu, hu = (iu.min() + iu.max() + 1) / 2, (iu.max() + 1 - iu.min()) / 2; co, ho = (io.min() + io.max() + 1) / 2, (io.max() + 1 - io.min()) / 2
    du, do = np.abs(U - cu), np.abs(Oo - co); rect = (du <= hu) & (do <= ho); grown = (du <= hu + 1) & (do <= ho + 1)
    R2 = 2 * yu - s0
    up = _centre_comp(A[:, yu, :] & rect, cu, co)                                 # the storey just above the roof (None: the roof is the top)
    uu, uo = (min(_half(up, 0), hu), min(_half(up, 1), ho)) if up is not None else (0.0, 0.0)
    if hu - uu < MIN_OVERHANG or ho - uo < MIN_OVERHANG: return "no overhang over the storey above"
    yc = ye - 1; lim = max(0, ye - 2 * (yu - ye) - 4)
    while yc - 1 >= lim and 0 < wid(yc - 1) <= wid(yc): yc -= 1                   # the storey under the eave: its narrowest row
    core = _centre_comp(A[:, yc, :] & rect, cu, co) if yc >= 0 else None
    if core is None: return "no storey under the eave"
    nb_ = int(min(BRACKET_MAX, round(min(hu - uu, ho - uo) / 3))); free = lambda y: O[:, y, :] < 0; cut = 0
    for y in range(yc + 1, ye):                                                   # under the eave: the core, and brackets stepping out up to the eave
        j = ye - y; keep = ndimage.binary_dilation(core, iterations=nb_ - j + 1) if 1 <= j <= nb_ else core
        gone = A[:, y, :] & grown & ~keep & free(y); cut += int(gone.sum()); A[:, y, :] &= ~gone
    upper = (du <= uu) & (do <= uo) if up is not None else np.zeros_like(rect)
    for y in range(ye, yu):                                                       # the roof's rows: the storey above runs down to the eave row
        gone = A[:, y, :] & grown & ~upper & free(y); cut += int(gone.sum()); A[:, y, :] &= ~gone; A[:, y, :] |= upper & free(y)
    f = np.minimum((hu - du) / max(hu - uu, 0.5), (ho - do) / max(ho - uo, 0.5)); sheet = rect & ~upper
    hh = s0 + np.clip(np.floor(f * R2), 0, R2 - 1).astype(int)
    if it["type"] == "tier_roof":                                                 # eave corners sweep up half a block
        tu, to = hu - du, ho - do; hh = np.where((np.minimum(tu, to) < 1.5) & (np.maximum(tu, to) < 3.5), hh + 1, hh)
    low = hh.copy()                                                               # watertight: a column reaches down to one half step above its lowest neighbour
    big = np.where(sheet, hh, 10 ** 6); pad = np.pad(big, 1, constant_values=10 ** 6)
    nb = np.minimum.reduce([pad[:-2, 1:-1], pad[2:, 1:-1], pad[1:-1, :-2], pad[1:-1, 2:]]); low = np.minimum(hh, np.where(nb < 10 ** 6, nb + 1, hh))
    add = slabs = 0
    for u, o in zip(*np.nonzero(sheet)):
        hs = set(range(int(low[u, o]), int(hh[u, o]) + 1))
        for y in sorted({q // 2 for q in hs}):
            if y >= H or O[u, y, o] >= 0: continue
            lo, hi = 2 * y in hs, 2 * y + 1 in hs
            A[u, y, o] = True; O[u, y, o] = k; S[u, y, o] = 0 if (lo and hi) else (1 if lo else 2); add += 1; slabs += int(not (lo and hi))
    return dict(rows=[int(ye), int(yu - 1)], eave_half=[round(float(hu), 1), round(float(ho), 1)], above_half=[float(uu), float(uo)], core_row=int(yc),
                hull_cut=cut, cells=add, slabs=slabs, other=other, lab=lab, how=how)

# ---------------------------------------------------------------- 5. all masses on one grid
def claim_masks(V, flips, dims, parts, listed=True):
    """per side view: the drawing pixels that show a built mass part: its colour inside its listed box (holes filled), and
    for a round part its own outline in that view, where the drawing has its colour. listed=False: only the outlines
    (exact to the built solid; used where a wrong claim would remove geometry). listed=True (used for colour only) also takes
    a dome's or cone's colour up to RING blocks outside its built outline (the solid is rounded to blocks, the drawing is
    not)."""
    W, H, D = dims; out = {}
    for v in V:
        if v not in ("front", "back", "right", "left"): continue
        h, w = V[v]["mask"].shape; N = W if v in ("front", "back") else D; c = np.zeros((h, w), bool); L = None
        k = np.floor(2 * H * (1 - (np.arange(h) + 0.5) / h)).astype(int); px = (np.arange(w) + 0.5) / w * N
        for p in parts:
            if listed and v in p["masks"]: c |= ndimage.binary_fill_holes(p["masks"][v])
            if "rad" not in p: continue
            a = p["x"] if v in ("front", "back") else p["z"]; a = N - a if flipped(v, flips) else a
            r = np.array([p["rad"].get(int(q), -1.0) for q in k]); rows = np.nonzero(r > 0)[0]
            if not len(rows): continue
            if L is None: L = F17.view_lab(V[v])
            y0, y1 = rows.min(), rows.max() + 1; T = shade_space(p["lab"])
            like = np.linalg.norm((L[y0:y1] - p["lab"]) @ T.T, axis=2) < COLOUR_TOL
            inside = np.abs(px[None, :] - a) <= r[y0:y1, None]
            c[y0:y1] |= inside & like & V[v]["mask"][y0:y1]
            if not listed or p["type"] not in CAPS: continue
            g = int(round(RING * w / N)); sol = np.zeros((h, w), bool); sol[y0:y1] = inside; near = ndimage.binary_dilation(sol, iterations=max(1, g))
            c |= near & V[v]["mask"] & (np.linalg.norm((L - p["lab"]) @ T.T, axis=2) < COLOUR_TOL)
        out[v] = c
    return out

def claim_grid(c, v, flips, N, H):
    """share of each block-sized cell of a view that is claimed -> [object coordinate along the panel, height]"""
    h, w = c.shape; ys = np.clip(np.floor(H * (1 - (np.arange(h) + 0.5) / h)).astype(int), 0, H - 1); us = np.clip(((np.arange(w) + 0.5) / w * N).astype(int), 0, N - 1)
    if flipped(v, flips): us = N - 1 - us
    U, Y = np.broadcast_to(us[None, :], (h, w)), np.broadcast_to(ys[:, None], (h, w)); g = np.zeros((N, H)); n = np.zeros((N, H))
    np.add.at(g, (U, Y), c); np.add.at(n, (U, Y), 1)
    return g / np.maximum(n, 1)

def explained(B, own, cm, flips, rounds=(), caps=None):
    """hull cells the mass parts explain away: the square lumps, and the fill that two silhouettes carve between lumps at
    the height of domes and towers. A cell no mass part owns is removed when
      (a) a drawing shows a dome or cone at its pixel and no mass cell stands between it and that viewer (the drawing would
          show the cell instead). Only caps: a shaft has the colour of the walls, so its pixels cannot be told from a wall
          standing in front of it; or
      (b) every drawing either shows a mass part at its pixel or has a mass part (or what one stands on) in front of it,
          and at least one shows a mass part: nothing drawn is evidence for the cell. "In front" includes a ray that passes
          within one block of a built part (round 19): the built solid is rounded to blocks, so the outermost pixels of its
          drawn outline are not claimed, and each such pixel kept a bar of hull across the whole model.
    What a round part stands on (3 rows under it, inside its plan) is never removed.
    CFG["rules"]: "ab" (default), "a", "b"; "abc" adds (c): a pixel that shows something else is taken as explained by what
    a dome or cone stands on anywhere on its ray (removes more, also real structure: kept for the record, not used)."""
    W, H, D = B.shape; rules = CFG.get("rules", "ab")
    if not ({"front", "back"} & set(cm) and {"right", "left"} & set(cm)): return np.zeros_like(B)
    X, Z = np.meshgrid(np.arange(W) + 0.5, np.arange(D) + 0.5, indexing="ij"); att = np.zeros_like(B); attc = np.zeros_like(B)
    for p in rounds:
        k0 = min(p["rad"]); y0 = k0 // 2; r = p["rad"][k0] + 0.75; sq = (np.abs(X - p["x"]) <= r) & (np.abs(Z - p["z"]) <= r)
        for y in range(max(0, y0 - 3), min(H, y0)):
            att[:, y, :] |= sq
            if p["type"] != "round_tower": attc[:, y, :] |= sq
    att &= B & (own < 0); attc &= att; owned = own >= 0; anchor = owned | att
    contra = np.zeros_like(B); needed = np.zeros_like(B); shown = np.zeros_like(B)
    skin = anchor | ndimage.binary_dilation(owned, np.ones((3, 3, 3), bool))   # a ray that grazes a built part shows that part's edge
    for v, c in cm.items():
        ax = v in ("front", "back"); g = claim_grid(c, v, flips, W if ax else D, H) >= 0.5
        cl = np.broadcast_to(g[:, :, None] if ax else g.T[None, :, :], B.shape); axis = 2 if ax else 0; rev = v in ("front", "right")
        def before(m):                                           # m somewhere nearer this view's viewer on the same ray
            a = np.flip(m, axis) if rev else m; q = (np.cumsum(a, axis) - a) > 0
            return np.flip(q, axis) if rev else q
        if caps and v in caps:
            gc = claim_grid(caps[v], v, flips, W if ax else D, H) >= 0.5; cc = np.broadcast_to(gc[:, :, None] if ax else gc.T[None, :, :], B.shape)
            contra |= cc & ~before(owned) & owned.any(axis, keepdims=True)
        need = ~cl & ~before(skin if CFG.get("skin", True) else anchor)
        if "c" in rules: need &= ~attc.any(axis, keepdims=True)
        needed |= need; shown |= cl
    kill = np.zeros_like(B)
    if "a" in rules: kill |= contra
    if "b" in rules: kill |= ~needed & shown
    return B & ~owned & ~att & kill

def slab_table():
    if "slabs" not in _T:
        bl = json.load(open(f"{E}/data/blocks.json"))["blocks"]
        ok = [b for b in bl if b["shape"] == "slab" and b.get("family") not in v4b.NOFAM and not b.get("faces_differ") and not b.get("sides_differ")
              and not any(w in b["id"] for w in lib.BAN)]
        _T["slabs"] = ([b["id"] for b in ok], np.array([b["overall"]["lab"] for b in ok], float))
    return _T["slabs"]

def slab_base(slab, ids):
    """the full block a slab is cut from, by name (None when it is not in the block table)"""
    b = slab[:-5]
    return next((c for c in (b, b + "s", b + "_planks", b + "_block") if c in ids), None)
_T = {}

def apply_masses(B):
    """build every listed mass part on the block grid -> (B, own, sh, report). own: part index per cell (-1 none);
    sh: 0 full block, 1 bottom slab, 2 top slab"""
    V, flips = CTX["V"], CTX["flips"]; B0 = B; B = B.copy(); own = np.full(B.shape, -1, int); sh = np.zeros(B.shape, np.int8); rep = []; k = 0
    its = instances(CTX.get("masses") or []); gs = []; parts = []
    for it in its:
        r = dict(id=it["id"], type=it["type"], panel=it["prim"]["panel"], also=it["side"]["panel"] if it["side"] else None)
        listed = [round(float(q), 1) for q in F17._lab(it["prim"]["colour"])]
        if it["prim"]["panel"] not in V: rep.append(dict(r, status="skipped", why="panel not used")); continue
        if it["type"] in ROUND:
            g = measure_round(it, V, flips, B.shape)
            if isinstance(g, str): rep.append(dict(r, status="skipped", why=g))
            else: gs.append(dict(g, r=r, listed_lab=listed))
            continue
        s = build_tier(B, own, sh, k, it, V, flips)              # roofs first: round parts (finials, towers) stand on them
        if isinstance(s, str): rep.append(dict(r, status="skipped", why=s)); continue
        lab = s.pop("lab"); r.update(status="built", measured=s.pop("how"), other_axis=s.pop("other"), k=k, lab=[round(float(q), 1) for q in lab], listed_lab=listed, **s)
        rep.append(r); k += 1; tm = {}
        for ln in (it["prim"], it["side"]):
            if ln is not None and ln["panel"] in V:
                mk, _, hw = part_mask(V[ln["panel"]], ln["box"], ln["colour"], SNAP_MIN_SHARE)
                if hw == "colour": tm[ln["panel"]] = mk
        parts.append(dict(type=it["type"], masks=tm))
    kept, out = CTX.get("placed") or place_rounds(B0, gs)
    for g, why in out: rep.append(dict(g["r"], status="skipped", why=why))
    for c in collars(kept, V, flips, B.shape):                   # before the parts they join: a band hides the cap's neck
        s = build_round(B, own, sh, k, dict(cx=c["x"], cz=c["z"], rad=c["rad"])); lab = [round(float(q), 1) for q in c["lab"]]
        rep.append(dict(id=c["id"], type="collar", panel=None, also=None, status="built", axis=[round(c["x"], 1), round(c["z"], 1)], radius=round(c["rmax"], 1),
                        measured="colour", other_axis=f"axis of {c['of']}", k=k, lab=lab, listed_lab=lab, **s))
        k += 1; parts.append(dict(type="collar", masks={}, x=c["x"], z=c["z"], rad=c["rad"], lab=c["lab"]))
    for g in kept:
        s = build_round(B, own, sh, k, dict(cx=g["x"], cz=g["z"], rad=g["rad"])); r = dict(g["r"], also=None) if "repeat_of" in g else g["r"]
        r.update(status="built", axis=[round(g["x"], 1), round(g["z"], 1)], radius=round(g["rmax"], 1), measured=g["how"], other_axis=g["other"], k=k,
                 lab=[round(float(q), 1) for q in g["lab"]], listed_lab=g["listed_lab"], **s)
        if "repeat_of" in g: r["repeat_of"] = g["repeat_of"]
        rep.append(r); k += 1; parts.append(dict(type=g["type"], masks=g["masks"], x=g["x"], z=g["z"], rad=g["rad"], lab=np.array(g["lab"], float)))
    CTX["placed_out"] = (kept, out); CTX["claims_px"] = claim_masks(V, flips, B.shape, parts)
    CTX["rounds"] = [q for q in parts if "rad" in q]; CTX["claims_round"] = claim_masks(V, flips, B.shape, CTX["rounds"], listed=False); CTX["explained"] = 0
    CTX["claims_cap"] = claim_masks(V, flips, B.shape, [q for q in CTX["rounds"] if q["type"] in CAPS], listed=False)
    if CFG["explain"]:
        kill = explained(B, own, CTX["claims_round"], flips, CTX["rounds"], CTX["claims_cap"]); B &= ~kill; CTX["explained"] = int(kill.sum())
    done = [r for r in rep if r["status"] == "built"]
    for r in done:                                               # parts of one type listed in one colour are one material: the colour measured on the drawing where it could be
        same = [q for q in done if q["type"] == r["type"] and np.linalg.norm(np.array(q["listed_lab"]) - np.array(r["listed_lab"])) < SAME_COLOUR]
        seen = [q for q in same if q["measured"] == "colour"] or same
        r["lab_shared"] = [round(float(q), 1) for q in np.median([q["lab"] for q in seen], 0)]
    lb, n = ndimage.label(B)                                     # bits of hull the cuts left hanging (same size rule as the fragment stage)
    if n > 1:
        sz = ndimage.sum(B, lb, np.arange(1, n + 1)); big = sz.max(); thr = max(B8.THR["frag_min"], B8.THR["frag_frac"] * big)
        for i in np.nonzero(sz < thr)[0] + 1:
            m = lb == i
            if (own[m] >= 0).any(): continue
            B[m] = False; CTX["debris"] = CTX.get("debris", 0) + int(m.sum())
    return B, own, sh, rep

# ---------------------------------------------------------------- hooks into the build
_rf = B8.rescue_fragments
def _rescue(Bb, M, T, W, H, D):
    out = _rf(Bb, M, T, W, H, D)
    if CFG["order"] != "early": CTX.update(own=None, sh=None, mass_report=[])
    if not (CFG["mass"] and CTX.get("masses")) or CFG["order"] not in ("mid", "first"): return out
    B, own, sh, rep = apply_masses(out[0]); CTX.update(own=own, sh=sh, mass_report=rep)
    return (B,) + tuple(out[1:])
B8.rescue_fragments = _rescue

_tb0 = lib.to_blocks
def _to_blocks(occ, M, W, H, D, R_, thr=0.5, fallback=None):
    out = _tb0(occ, M, W, H, D, R_, thr, fallback); CTX.update(own=None, sh=None, mass_report=[])
    if not (CFG["mass"] and CTX.get("masses")) or CFG["order"] != "early": return out
    B, own, sh, rep = apply_masses(out[0]); CTX.update(own=own, sh=sh, mass_report=rep)
    return (B,) + tuple(out[1:])
lib.to_blocks = _to_blocks

_vm1 = lib.view_masks
def _view_masks(V, W, H, D, R_):
    cut = CTX.get("cut")
    if not cut: return _vm1(V, W, H, D, R_)
    V2 = {}
    for v, q in V.items():
        if v not in cut: V2[v] = q; continue
        N = W if v in ("front", "back") else D; it = max(1, int(round(0.75 * cut[v].shape[1] / N)))
        V2[v] = dict(q, mask=q["mask"] & ~ndimage.binary_dilation(cut[v], iterations=it))
    out = _vm1(V2, W, H, D, R_); CTX["V"] = V
    return out
lib.view_masks = _view_masks

_si0 = F17._si
def _si(B, blk, ids, bpid, parts, max_island=2):
    """after the colour stage and before round 17 paints: a built part takes one block family from its drawn colour"""
    rd = CTX.get("roof_drawn")
    if rd is not None and rd[0].shape == B.shape: blk = blk.copy(); blk[rd[0] & B] = rd[1][rd[0] & B]; CTX["roof_repainted"] = int((rd[0] & B).sum())
    out, ch = _si0(B, blk, ids, bpid, parts, max_island)
    if CFG["mass"] and CFG["order"] == "late" and CTX.get("masses"):
        Bn, own, sh, rep = apply_masses(B); CTX.update(own=own, sh=sh, mass_report=rep); B[...] = Bn
    own = CTX.get("own")
    if own is not None:
        sid, slab = slab_table(); _, labs = v4b.block_table()
        for r in CTX["mass_report"]:
            if r["status"] != "built": continue
            has = np.array([slab_base(q, ids) is not None for q in sid])   # only families whose full block the colour stage also uses
            d = np.linalg.norm(slab - np.array(r["lab_shared"]), axis=1); j = int(np.where(has, d, np.inf).argmin()); bi = list(ids).index(slab_base(sid[j], ids))
            m = (own == r["k"]) & B; out[m] = bi; r["block"] = ids[bi]; r["slab"] = sid[j]
    return out, ch
F17._si = _si

_cmp = v4b.colour_match_px
def _unseen(V, T):
    """CFG["mirror_unseen"] (round 19c): a side no drawing shows is coloured from the opposite drawing mirrored (back from
    front, left from right) instead of from the nearest seen cell, which smeared a neighbour's colour over the whole wall"""
    V = dict(V); T = list(T)
    for v, src in (("back", "front"), ("left", "right")):
        if v not in V and src in V and src in T: V[v] = dict(V[src], rgb=V[src]["rgb"][:, ::-1], mask=V[src]["mask"][:, ::-1]); T.append(v)
    return V, T

def _colour(B, bpid, parts, V, T, W, H, D, rep):
    """the colour stage, then a note of the parts-list roofs the drawings contradict. The build paints a listed part in its
    listed colour where a shape covers it, whatever the drawings show; a roof is a mass the drawings must show, so a listed
    roof whose cells are drawn (12 or more of them seen) in another colour keeps the colour stage's blocks (_si)."""
    if CFG.get("mirror_unseen"): V, T = _unseen(V, T)
    blk, ids = _colour_claims(B, bpid, parts, V, T, W, H, D, rep); CTX["roof_drawn"] = None
    if not (CFG["mass"] and CFG["explain"]): return blk, ids
    S, N, _ = v4b.face_samples(B, V, T, W, H, D); own = CTX.get("own"); bad = np.zeros_like(B)
    for i in np.unique(bpid[B]):
        if i < 0 or i >= len(parts) or parts[i].get("role") != "roof": continue
        m = B & (bpid == i) & ((own < 0) if own is not None else True); sm = m & (N > 0)
        if sm.sum() >= 12 and np.linalg.norm((np.median(S[sm], 0) - B8.llm_lab(parts[i])) * np.array([0.5, 1, 1])) > ROOF_AGREE: bad |= m
    if bad.any(): CTX["roof_drawn"] = (bad, blk.copy())
    return blk, ids

def _colour_claims(B, bpid, parts, V, T, W, H, D, rep):
    """pixels that show a mass part colour only that part, and a mass part is a part of its own in the colour stage:
      - the stage's palette is found on the same drawing pixels as without mass parts (it does not move);
      - a pixel that shows a mass part (a block of outline included) is not counted for a cell no mass part owns;
      - each built mass is its own colour part, so the stage's own rules (cells no drawing shows take the nearest shown
        cell of their part, majority smoothing, small regions merged) never carry a dome's colour onto the walls."""
    own = CTX.get("own"); cm = CTX.get("claims_px") if CFG["mass"] and CFG["explain"] else None
    if own is None or not cm or not (B & (own >= 0)).any(): return _cmp(B, bpid, parts, V, T, W, H, D, rep)
    ind = {}
    for v, q in V.items():
        c = cm.get(v); src = {"back": "front", "left": "right"}.get(v); z = np.zeros(q["mask"].shape, bool)
        if c is None and src in cm and cm[src].shape == q["mask"].shape: c = cm[src][:, ::-1]      # a mirrored stand-in view
        if c is not None and c.shape == q["mask"].shape:
            N = W if v in ("front", "back") else D; z = ndimage.binary_dilation(c, iterations=max(1, int(round(1.0 * c.shape[1] / N))))
        ind[v] = dict(q, rgb=np.repeat(z[..., None], 3, 2).astype(float))
    fs0, sf0 = v4b.face_samples, v4b.shading_flatten; ownf = (B & (own >= 0)).ravel(); sink = int(np.nonzero(ownf)[0][0]); moved = [0]
    def fs(B_, V_, T_, W_, H_, D_):
        S, N, (ii, ll) = fs0(B_, V_, T_, W_, H_, D_)
        v4b.shading_flatten = lambda rgb, mask: rgb                # same pixels in the same order, carrying "claimed" instead of a colour
        try: _, _, (i2, l2) = fs0(B_, ind, T_, W_, H_, D_)
        finally: v4b.shading_flatten = sf0
        if len(i2) != len(ii) or (i2 != ii).any(): return S, N, (ii, ll)
        mv = (l2[:, 0] > 0.5) & ~ownf[ii]; ii = ii.copy(); ii[mv] = sink; moved[0] = int(mv.sum())
        cnt = np.bincount(ii, minlength=B_.size); N = cnt.reshape(B_.shape).astype(float); S = np.zeros(B_.shape + (3,))
        for ch in range(3): S[..., ch] = (np.bincount(ii, ll[:, ch], minlength=B_.size) / np.maximum(cnt, 1)).reshape(B_.shape)
        N[N < v4b.KPX * v4b.KPX / 4] = 0
        return S, N, (ii, ll)
    n0 = len(parts); bp2 = bpid.copy(); m = B & (own >= 0); bp2[m] = n0 + own[m]
    parts2 = list(parts) + [dict(name=f"mass{k}", role="roof", colour="#888888") for k in range(int(own.max()) + 1)]
    v4b.face_samples = fs
    try: blk, ids = _cmp(B, bp2, parts2, V, T, W, H, D, rep)
    finally: v4b.face_samples = fs0
    CTX["recoloured"] = moved[0]
    return blk, ids
v4b.colour_match_px = _colour

_tmj = lib.to_model_json
def _to_model_json(B, blk, ids, name):
    sh = CTX.get("sh")
    if sh is None or not (sh[B] > 0).any(): return _tmj(B, blk, ids, name)
    if E not in sys.path: sys.path.insert(0, E)
    from bloxy_pipeline import mc_render
    sid, slab = slab_table(); _, labs = v4b.block_table(); pal = {}; vox = []
    slab_of = {i: q for q in sid for i in [list(ids).index(slab_base(q, ids)) if slab_base(q, ids) else None] if i is not None}
    for x, y, z in zip(*np.nonzero(B)):
        u, s = int(blk[x, y, z]), int(sh[x, y, z])
        if s:
            if u not in slab_of: slab_of[u] = sid[int(np.linalg.norm(slab - labs[u], axis=1).argmin())]
            key = (slab_of[u], "bottom" if s == 1 else "top")
        else: key = (ids[u], "")
        if key not in pal: pal[key] = {"key": f"b{len(pal)}", "id": key[0], "props": {"type": key[1]} if key[1] else {}, "state": "minecraft:" + key[0], "count": 0}
        pal[key]["count"] += 1; vox.append({"x": int(x), "y": int(y), "z": int(z), "b": pal[key]["key"]})
    d = {"name": name, "minecraft_version": "26.3", "size": [int(q) for q in B.shape], "camera": {"azim": 35, "elev": 20},
         "palette": {p["key"]: p for p in pal.values()}, "voxels": vox, "source": "bloxy meshfree v2 + masses"}
    return mc_render.attach_bake(d)
lib.to_model_json = _to_model_json

def residue(d, occ):
    """what the mass parts left behind on the finished model (visible shell):
    ghost     cells no mass part owns that every drawing shows only as a mass part (old lumps and the fill between them)
    bleed     cells no mass part owns that are painted in a cap's or roof's colour (dome / cone / tier roof colour on other parts)
    uncovered block-sized cells of the drawn outlines that the model no longer covers, summed over the side views"""
    own, V, flips = CTX["own"], CTX["V"], CTX["flips"]; W, H, D = occ.shape; cm = CTX.get("claims_round") or {}
    ghost = int(explained(occ, own, cm, flips, CTX.get("rounds") or (), CTX.get("claims_cap")).sum()) if cm else 0
    caps = [np.array(r["lab_shared"]) for r in CTX.get("mass_report") or [] if r["status"] == "built" and r["type"] not in ("round_tower", "collar")]
    ids, labs = v4b.block_table(); lab_of = dict(zip(ids, labs))
    like = {k: any(np.linalg.norm((lab_of[q["id"]] - c) @ shade_space(c).T) < COLOUR_TOL for c in caps) for k, q in d["palette"].items() if q["id"] in lab_of}
    bleed = sum(1 for v in d["voxels"] if own[v["x"], v["y"], v["z"]] < 0 and like.get(v["b"])); unc = 0
    for v in V:
        if v not in ("front", "back", "right", "left"): continue
        ax = v in ("front", "back"); g = claim_grid(V[v]["mask"], v, flips, W if ax else D, H) >= 0.5; pr = occ.any(2) if ax else occ.any(0).T
        unc += int((g & ~pr).sum())
    return dict(ghost=ghost, bleed=bleed, uncovered=unc)

def score(name, s, views, a0=None, rho=None, lst=None):
    stash = None
    if CFG["mass"] and CFG["order"] == "first" and (lst or {}).get("masses"):
        CTX.clear(); CTX["feats"] = []; CTX["masses"] = lst["masses"]; CFG["order"] = "mid"
        try: h15.run(name + "_p1", s, views, a0, rho)
        finally: CFG["order"] = "first"
        stash = (CTX.get("placed_out"), CTX.get("claims_round"))
    CTX.clear(); CTX["feats"] = (lst or {}).get("features") or []; CTX["masses"] = (lst or {}).get("masses") or []; CTX["materials"] = (lst or {}).get("materials") or []
    if stash and stash[0]: CTX["placed"], CTX["cut"] = stash
    h15.FOOT.clear(); fb = foot_blocks(lst)
    if fb: h15.FOOT["building"] = fb
    rep, stages, final, V, tr, st = h15.run(name, s, views, a0, rho); od = f"{HERE}/results/{name}__V8"
    base = lib.SUBJECTS[s].get("base"); A = load(base)[0] if base else None; Bm, _, _, _ = load(f"{od}/model.json"); cl = rep["cleanliness"]   # a new subject has no Tripo base
    fr = CTX.get("report") or []; debris = CTX.get("debris", 0); mr = [{q: v for q, v in r.items() if q != "k"} for r in (CTX.get("mass_report") or [])]
    json.dump(fr, open(f"{od}/features.json", "w"), indent=1); json.dump(mr, open(f"{od}/masses.json", "w"), indent=1)
    d = json.load(open(f"{od}/model.json")); occ = np.zeros(d["size"], bool)
    for v in d["voxels"]: occ[v["x"], v["y"], v["z"]] = True
    res = residue(d, occ) if CTX.get("own") is not None and CTX.get("V") else {}
    n = lambda q: sum(1 for x in fr if x["status"] == q); CTX.pop("V", None)
    return dict(dims=rep["dims"], thin_fair=frame_recall(V, st["clean"], rep["dims"])[0], match_own=final["thin"]["match"], iou=round(norm_iou(A, Bm)[0], 3) if A is not None else None,
                clean=cl["score"], blocks=rep["audit"]["blocks"], palette=rep["audit"]["palette"], glass=rep["audit"]["glass"],
                pieces=int(ndimage.label(occ, np.ones((3, 3, 3)))[1]), slabs=sum(p["count"] for p in d["palette"].values() if p["props"].get("type")),
                masses_listed=len(instances(CTX["masses"])), masses_built=sum(1 for r in mr if r["status"] == "built" and r["type"] != "collar"),
                collars=sum(1 for r in mr if r["status"] == "built" and r["type"] == "collar"),
                masses_skipped=[f"{r['id']}: {r['why']}" for r in mr if r["status"] != "built"], debris_removed=debris,
                listed=len(CTX["feats"]), placements=len(fr), landed=n("landed"), kept=n("kept"), flat=n("flat"), mass=n("mass"), missed=n("missed"),
                residue=res, explained=CTX.get("explained", 0), colour=CTX.get("colour_info"), spires=CTX.get("spires"), recessed=sum(1 for x in fr if x.get("recessed", 0) > 0), model=os.path.relpath(f"{od}/model.json", E).replace("\\", "/"))
