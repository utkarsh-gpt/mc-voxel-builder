#!/usr/bin/env python3
"""Per-part material colours: a name (from the parts list) + a measured photo colour, reconciled against a generic lexicon.

    m = materials.reconcile("slate", "#3c3f44", measured_hex)   # -> {"hex", "lex", "class", "families", "prefer", "role", ...}

Rules (no subject names, no per-subject colours):
  * the lexicon entry (materials_lexicon.json) fixes the chroma class, L range and hue window of a named material;
  * the photo measurement wins when it fits that entry (lighting changes L most, so a measured L inside the range is kept);
  * when it does not fit, the named colour's hue/chroma are kept and only L comes from the measurement (clamped into the
    entry's L range) -> a named neutral (slate) can never become warm (tan), a named warm stone never turns grey;
  * an unknown name falls back to the colour itself: measured if the two agree (dE <= 15), else the more confident one.
"""
import json, os, re
import numpy as np
from skimage import color as skc

_HERE = os.path.dirname(os.path.abspath(__file__))
_LEX = None

def lexicon():
    global _LEX
    if _LEX is None:
        d = json.load(open(os.path.join(_HERE, "materials_lexicon.json")))
        _LEX = {k: v for k, v in d.items() if not k.startswith("_")}
    return _LEX

def hex2lab(h):
    h = h.lstrip("#"); rgb = np.array([[[int(h[i:i + 2], 16) for i in (0, 2, 4)]]], float) / 255.0
    return skc.rgb2lab(rgb)[0, 0]

def lab2hex(lab):
    rgb = np.clip(skc.lab2rgb(np.asarray(lab, float).reshape(1, 1, 3))[0, 0], 0, 1)
    return "#%02x%02x%02x" % tuple((rgb * 255).round().astype(int))

def lch(lab):
    L, a, b = [float(x) for x in lab]
    return L, float(np.hypot(a, b)), float(np.degrees(np.arctan2(b, a)) % 360)

def dE(h1, h2):
    a = hex2lab(h1) if isinstance(h1, str) else np.asarray(h1, float)
    b = hex2lab(h2) if isinstance(h2, str) else np.asarray(h2, float)
    return float(skc.deltaE_ciede2000(a[None], b[None])[0])

def _norm(s): return re.sub(r"[^a-z ]+", " ", (s or "").lower()).strip()

def lookup(name):
    """lexicon key for a material name: the longest alias found as whole words in the name (None if nothing matches)"""
    head = re.split(r",|;|\(|\bwith\b|\band\b|\bin\b|\bunder\b|\bover\b", (name or "").lower())[0]   # "light stone with dark wood trim" -> "light stone"
    s = " " + _norm(head if _norm(head).strip() else name) + " "
    if not s.strip(): return None
    best = None
    for key, e in lexicon().items():
        for al in e["aliases"] + [key.replace("_", " ")]:
            a = " " + _norm(al) + " "
            if a in s:
                sc = (s.rstrip().endswith(a.rstrip()), len(a))     # the head noun ("dark glazed GLASS") beats a modifier
                if best is None or sc > best[0]: best = (sc, key)
    if not best: return None
    key = best[1]
    chroma = re.search(r"\b(purple|lavender|violet|lilac|mauve|blue|red|green|orange|pink|teal|turquoise|yellow)\b", s)
    if key in ("slate", "lead", "grey_stone", "white_stone", "iron_dark") and chroma and not re.search(r"\b(grey|gray)\b|-grey|-gray", s):
        key = "painted"        # "lavender purple slate": a coloured roof, not a grey one (the colour word wins over the noun's class)
    warm = re.search(r"\b(tan|sandy|honey|golden|buff|ochre|beige|brown|yellow|cream|warm)\b", s)
    grey = re.search(r"\b(grey|gray|ashen|slate grey|slate gray)\b", s)
    if key == "grey_stone" and warm: key = "limestone"          # "tan rubble stone" is a warm stone, not grey masonry
    if key == "limestone" and grey and not warm: key = "grey_stone"
    if key == "brick" and re.search(r"\b(tan|buff|yellow|cream|sand|sandy|beige|honey|golden)\b", s): key = "limestone"   # tan brick is not red
    if re.search(r"\b(painted|paint|enamelled|enameled)\b", s) and key not in ("glass",):   # painted X: the paint colour decides
        if re.search(r"\b(white|off-white|cream|ivory)\b", s): key = "white_stone"
        elif re.search(r"\b(black|dark)\b", s) and not chroma: key = "iron_dark"
        elif re.search(r"\b(grey|gray)\b", s) and not chroma: key = "lead"
        elif chroma: key = "painted"
    if key == "thatch" and grey and not warm: key = "weathered_thatch"    # weathered grey thatch is a grey roof, not golden straw
    if key in ("wood", "earth") and grey and not warm: key = None         # silvered timber / grey soil: the colour decides, not the noun
    return key

def hue_in(h, win):
    lo, hi = win
    return lo <= h <= hi if lo <= hi else (h >= lo or h <= hi)

def classify(lab):
    L, C, h = lch(lab)
    if C < 9: return "neutral"
    if 20 <= h <= 100: return "warm"
    return "chromatic"

def fits(key, lab):
    e = lexicon()[key]; L, C, h = lch(lab)
    if not (e["L"][0] - 4 <= L <= e["L"][1] + 4): return False
    if not (e["C"][0] - 3 <= C <= e["C"][1] + 3): return False
    if e.get("hue") and C >= 8 and not hue_in(h, (e["hue"][0] - 8, e["hue"][1] + 8)): return False
    return True

def _clamp_into(key, lab):
    """move a colour minimally into a lexicon entry's box (L range, chroma range, hue window)"""
    e = lexicon()[key]; L, C, h = lch(lab)
    L = float(np.clip(L, *e["L"])); C = float(np.clip(C, *e["C"]))
    if e.get("hue") and C >= 8 and not hue_in(h, e["hue"]):
        lo, hi = e["hue"]; d = lambda a, b: abs((a - b + 180) % 360 - 180)
        h = lo if d(h, lo) <= d(h, hi) else hi
    return np.array([L, C * np.cos(np.radians(h)), C * np.sin(np.radians(h))])

def clamp_rec(rec, lab):
    """move a colour minimally into a material record's box ({"class", "L", "C", "hue"} as auto_cfg writes it)"""
    L, C, h = lch(lab)
    if rec.get("L"): L = float(np.clip(L, *rec["L"]))
    if rec.get("C"): C = float(np.clip(C, *rec["C"]))
    if rec.get("class") == "neutral": C = min(C, 8.0)
    hue = rec.get("hue")
    if hue and C >= 8 and not hue_in(h, hue):
        lo, hi = hue; d = lambda a, b: abs((a - b + 180) % 360 - 180)
        h = lo if d(h, lo) <= d(h, hi) else hi
    return np.array([L, C * np.cos(np.radians(h)), C * np.sin(np.radians(h))])

def colour_families(lab):
    """block families for a colour with no lexicon entry (same table as auto_cfg, tan stone kept out of 'green')"""
    L, C, h = lch(lab)
    if C < 10:
        if L >= 75: return ["quartz", "calcite", "wool", "concrete", "diorite", "snow", "end_stone"]
        if L <= 30: return ["deepslate", "blackstone", "basalt", "obsidian", "concrete"]
        return ["stone", "andesite", "tuff", "diorite", "concrete", "terracotta"]
    if 95 <= h < 170: return ["moss", "organic", "terracotta", "wool", "concrete"]
    if 170 <= h < 260: return ["prismarine", "concrete", "wool", "terracotta", "copper"]
    if 260 <= h < 330: return ["purpur", "terracotta", "wool", "concrete", "amethyst"]
    if h >= 330 or h < 20: return ["brick", "nether_brick", "terracotta", "red_sandstone", "wood", "granite"]
    if 20 <= h < 50: return ["wood", "terracotta", "mud", "brick", "granite", "soil"]
    return ["sandstone", "end_stone", "terracotta", "wool", "concrete", "calcite", "mud"]

def reconcile(name, named_hex=None, measured_hex=None, confidence=0.6, role=None):
    """one material record from the parts list's name + hex and the photo measurement"""
    key = lookup(name); lex = lexicon().get(key) if key else None
    named = hex2lab(named_hex) if named_hex else None
    meas = hex2lab(measured_hex) if measured_hex else None
    src, conflict = None, False
    if lex:
        if lex.get("hue") is None and lex["class"] == "chromatic":   # "painted": the colour defines it
            out = meas if meas is not None and (named is None or dE(meas, named) <= 20) else named
            if out is None: out = meas
            src = "photo" if out is meas else "named"
        elif meas is not None and fits(key, meas):
            out, src = meas, "photo"
        elif named is not None and fits(key, named):
            out = named.copy(); src = "named"
            if meas is not None:
                out[0] = float(np.clip(meas[0], *lex["L"])); src = "named+photo_L"; conflict = True
        elif named is not None or meas is not None:
            base = named if named is not None else meas
            out = _clamp_into(key, base); src = "clamped"; conflict = meas is not None
        else:
            out, src = (hex2lab(lex["hex"]) if lex.get("hex") else None), "lexicon"
        if out is None: return None
        fam, pref = list(lex["families"]), list(lex["prefer"])
        cls = lex["class"] if lex.get("hue") is not None or lex["class"] != "chromatic" else classify(out)
        if lex.get("hue") is None and lex["class"] == "chromatic":
            cf = colour_families(out); fam = sorted(set(fam) & set(cf)) or cf; pref = [p for p in pref if p in fam] or fam[:2]
        rl = role or lex["role"]
    else:
        if named is None and meas is None: return None
        if named is not None and meas is not None:
            if dE(named, meas) <= 15 or confidence < 0.6: out, src = meas, "photo"
            else: out, src, conflict = named, "named", True
        else:
            out = meas if meas is not None else named; src = "photo" if meas is not None else "named"
        fam = colour_families(out); pref = fam[:2]; cls = classify(out); rl = role or "wall"
    L, C, h = lch(out)
    hue = (lex or {}).get("hue")
    if hue is None and cls != "neutral": hue = [round((h - 25) % 360, 1), round((h + 25) % 360, 1)]
    return {"name": name, "lex": key, "hex": lab2hex(out), "class": cls, "L": list((lex or {}).get("L") or [max(0, L - 20), min(100, L + 20)]),
            "C": list((lex or {}).get("C") or [max(0, C - 12), C + 12]), "hue": hue, "families": fam, "prefer": pref, "role": rl,
            "source": src, "conflict": conflict, "named_hex": named_hex, "measured_hex": measured_hex}

def measure(photo_rgb, mask, box=None):
    """robust colour of the masked photo pixels inside a normalised box [x0, y0, x1, y1] (image fractions): median of the lit
    half (L >= median), specular (L > 95) and deep shadow (L < 8) dropped. None when < 40 pixels."""
    a = np.asarray(photo_rgb); m = np.asarray(mask, bool)
    if box is not None:
        H, W = m.shape; x0, y0, x1, y1 = box
        sel = np.zeros_like(m); sel[int(y0 * H):max(int(y0 * H) + 1, int(y1 * H)), int(x0 * W):max(int(x0 * W) + 1, int(x1 * W))] = True
        m = m & sel
    if m.sum() < 40: return None
    lab = skc.rgb2lab(a[m].astype(float)[None] / 255.0)[0]
    lab = lab[(lab[:, 0] > 8) & (lab[:, 0] < 95)]
    if len(lab) < 40: return None
    lit = lab[lab[:, 0] >= np.median(lab[:, 0])]   # a material's own colour is its lit half (shadowed piers/recesses are lighting)
    return lab2hex([np.percentile(lit[:, 0], 50), np.median(lit[:, 1]), np.median(lit[:, 2])])

def block_ok(rec, block_lab):
    """colour-family guard for one candidate block colour (Lab) against a part material record"""
    L, C, h = lch(block_lab)
    if rec["class"] == "neutral": return C <= rec["C"][1] + 3          # Opus Q4: the max(10, ...) floor never bound
    if C < max(6.0, rec["C"][0] - 3): return False   # never grey out a coloured material
    if rec.get("hue"): return hue_in(h, (rec["hue"][0] - 8, rec["hue"][1] + 8))
    return True
