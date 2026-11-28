#!/usr/bin/env python3
"""Template gallery (stencil v2, Opus round 4 B4): every template stamped on synthetic hosts at several sizes, resolved to
blocks with mc_map (_place + connect) and rendered with mc_render. Deterministic, no subject data, no LLM, no network.

    python template_gallery.py OUTDIR [--sizes 24,48,96] [--only name,...] [--palette stone|terracotta] [--no-render]

Hosts: a flat wall 3 thick, a round tower (diameter 7 / 15 / 31 by size), a gable-roofed box and a flat-roofed box.
Writes OUTDIR/<template>_<host>_<size>.png tiles, OUTDIR/gallery.png (contact sheet, one row per template) and
OUTDIR/gallery.json (per tile: counts, LOD, canvas log: conflicts / rollbacks / backing, detached cells, stray glass)."""
import argparse, json, os, sys
import numpy as np
from scipy import ndimage
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stamp_v2 as SV

PALETTES = {"stone": {"wall": "stone_bricks", "trim": "polished_andesite", "shadow": "cracked_stone_bricks", "smooth": "smooth_stone",
                      "roof": "deepslate_tiles", "roof_trim": "polished_deepslate", "glass": "light_blue_stained_glass_pane", "door": "spruce_planks",
                      "accent": "dark_oak_log"},
            "terracotta": {"wall": "terracotta", "trim": "white_terracotta", "shadow": "brown_terracotta", "smooth": "smooth_sandstone",
                           "roof": "red_terracotta", "roof_trim": "brown_terracotta", "glass": "glass_pane", "door": "dark_oak_planks",
                           "accent": "stripped_spruce_log"}}

# ------------------------------------------------------------------ hosts (occ, roof cells, description)
def flat_wall(L):
    occ = np.zeros((L + 8, L, 12), bool); occ[4:L + 4, :, 4:7] = True; return occ
def round_tower(L):
    d = 7 if L <= 24 else (15 if L <= 48 else 31); H = max(L, 2 * d)
    occ = np.zeros((d + 8, H, d + 8), bool); c = (d + 8) / 2.0
    x, z = np.meshgrid(np.arange(d + 8) + 0.5, np.arange(d + 8) + 0.5, indexing="ij")
    m = (x - c) ** 2 + (z - c) ** 2 <= (d / 2.0) ** 2
    occ[m[:, None, :].repeat(H, 1)] = True; return occ
def gable_box(L):
    W, D = L, max(8, int(0.6 * L)); Hw = max(6, int(0.45 * L)); half = (D + 1) // 2
    occ = np.zeros((W + 8, Hw + half + 4, D + 8), bool); occ[4:W + 4, :Hw, 4:D + 4] = True
    for k in range(half):                                                         # ridge along x, staircased full blocks
        occ[4:W + 4, Hw + k, 4 + k:D + 4 - k] = True
    return occ
def flat_box(L):
    W, D = L, max(8, int(0.6 * L)); Hw = max(6, int(0.5 * L))
    occ = np.zeros((W + 8, Hw + 4, D + 8), bool); occ[4:W + 4, :Hw, 4:D + 4] = True; return occ
def cone_tower(L):
    occ = round_tower(L); W, H, D = occ.shape; d = W - 8; Hb = int(0.6 * H); occ[:, Hb:, :] = False
    c = W / 2.0; x, z = np.meshgrid(np.arange(W) + 0.5, np.arange(D) + 0.5, indexing="ij"); r = (x - c) ** 2 + (z - c) ** 2
    rr = d / 2.0 + 1                                                              # 1-cell eave overhang, 45-degree cone
    for k in range(int(rr) + 1):
        if Hb + k >= H: break
        occ[:, Hb + k, :] = r <= (rr - k) ** 2
    return occ
def pod_tower(L):
    occ = round_tower(L); W, H, D = occ.shape; c = W / 2.0; d = W - 8
    big = np.zeros((W + 8, H, D + 8), bool); big[4:W + 4, :, 4:D + 4] = occ; W2 = W + 8
    x, z = np.meshgrid(np.arange(W2) + 0.5, np.arange(W2) + 0.5, indexing="ij"); r2 = (x - W2 / 2.0) ** 2 + (z - W2 / 2.0) ** 2
    for y in range(int(0.6 * H), int(0.7 * H)): big[:, y, :] |= r2 <= (d / 2.0 + 3) ** 2
    return big
def dome_drum(L):
    R = 3 if L <= 24 else (7 if L <= 48 else 14); W = 2 * R + 10; Hd = max(4, L // 3); H = Hd + R + 6
    occ = np.zeros((W, H, W), bool); c = W / 2.0
    x, z = np.meshgrid(np.arange(W) + 0.5, np.arange(W) + 0.5, indexing="ij"); r2 = (x - c) ** 2 + (z - c) ** 2
    occ[:, :Hd, :] = (r2 <= (R + 0.5) ** 2)[:, None, :]
    for k in range(R + 1): occ[:, Hd + k, :] = r2 <= (R + 0.5) ** 2 - k * k
    return occ
def porch_box(L):
    occ = flat_box(L); W, H, D = occ.shape; zf = int(np.nonzero(occ.any(axis=(0, 1)))[0].max())
    w = max(5, L // 2); x0 = (W - w) // 2; h = max(3, H // 3)
    occ[x0:x0 + w, :h, zf - 2:zf + 1] = False; return occ                           # a recessed porch under the front wall
HOSTS = {"porch_box": porch_box, "dome_drum": dome_drum, "pod_tower": pod_tower, "wall": flat_wall, "tower": round_tower, "gable_box": gable_box, "flat_box": flat_box, "cone_tower": cone_tower}

def front_plane(occ):
    zs = np.nonzero(occ.any(axis=(0, 1)))[0]; return int(zs.max())
def det(face, u0, u1, y0, y1, plane, kind="window", arch=False):
    out = {"front": [0, 0, 1], "back": [0, 0, -1], "right": [1, 0, 0], "left": [-1, 0, 0]}[face]
    return {"kind": kind, "out": out, "rect": {"axis": "z" if face in ("front", "back") else "x", "plane": plane, "u": [u0, u1], "y": [y0, y1]},
            "w": u1 - u0 + 1, "h": y1 - y0 + 1, "arch": arch, "ring": {"dE": 20.0}, "colour": "#304050"}
def part(t, faces=("front",), count=1, **kw):
    p = {"kind": "feature", "type": t, "count": count, "face": list(faces), "where": "front", "notes": kw.pop("notes", t),
         "built_as": kw.pop("built_as", ["set_back"])}
    p.update(kw); return p

# ------------------------------------------------------------------ cases: name -> (hosts, builder(occ, L) -> (feats, P))
def _opening(t, kind="window", wf=8, hf=4, level="middle", built=("set_back",)):
    def b(occ, L):
        xs = np.nonzero(occ.any(axis=(1, 2)))[0]; cx = int((xs.min() + xs.max()) / 2)
        w = max(2, L // wf); h = max(3, L // hf); y0 = 1 if kind == "door" else max(2, L // 6)
        if t in ("opening.rose", "opening.round"): h = w = max(3, L // 5)
        if t == "arcade": w = max(6, L // 2); h = max(4, L // 5)
        return [det("front", cx - w // 2, cx - w // 2 + w - 1, y0, y0 + h - 1, front_plane(occ), kind=kind)], \
               {"parts": {"p": part(t, level=level, built_as=list(built))}, "symmetry": "bilateral"}
    return b
def _proud(t, faces=("front",), count=2, **kw):
    def b(occ, L): return [], {"parts": {"p": part(t, faces=faces, count=count, built_as=["proud"], **kw)}, "symmetry": "bilateral"}
    return b
def _windows3(occ, L):
    """three evenly spaced windows on the front (a bay rhythm for buttresses / pilasters)"""
    xs = np.nonzero(occ.any(axis=(1, 2)))[0]; x0, x1 = int(xs.min()), int(xs.max()); w = max(2, L // 12); h = max(3, L // 8); y0 = max(2, L // 8)
    cs = [int(x0 + (i + 1) * (x1 - x0) / 4) for i in range(3)]
    return [det("front", c - w // 2, c - w // 2 + w - 1, y0, y0 + h - 1, front_plane(occ)) for c in cs]
CASES = {
    "opening.rect": (("wall", "tower"), _opening("opening.rect")),
    "opening.lancet": (("wall", "tower"), _opening("opening.lancet", wf=10, hf=3)),
    "opening.rose": (("wall",), _opening("opening.rose")),
    "portal": (("wall",), _opening("portal", kind="door", wf=6, hf=3, level="ground")),
    "door": (("wall", "tower"), _opening("door", kind="door", wf=10, hf=5, level="ground")),
    "arcade": (("wall",), _opening("arcade", built=("open",))),
    "belfry_opening": (("wall",), _opening("belfry_opening", wf=10, hf=3)),
    "niche": (("wall",), _opening("niche")),
    "buttress": (("flat_box",), _proud("buttress", faces=("front",), count=3)),
    "parapet.battlement": (("flat_box",), lambda occ, L: ([], {"parts": {"p": part("parapet.battlement", faces=("top",), built_as=["proud"])}})),
    "gable": (("flat_box",), lambda occ, L: ([], {"parts": {"p": part("gable", faces=("front",), built_as=["outline"])}, "symmetry": "near"})),
    "balcony": (("tower", "flat_box"), _proud("balcony", faces=("front",), count=1, level="upper")),
    "window_grid": (("pod_tower", "flat_box"), lambda occ, L: ([], {"parts": {
        "body": {"kind": "mass", "type": "tower", "count": 1, "face": "all", "notes": "shaft", "built_as": ["outline"], "photo_box": [0.0, 0.0, 1.0, 1.0]},
        "pod": {"kind": "mass", "type": "other", "count": 1, "face": "all", "notes": "disc pod", "built_as": ["outline"], "photo_box": [0.2, 0.3, 0.8, 0.4]},
        "glz": dict(part("opening.rect", faces=("front",), notes="continuous glazed ring under the rim"), parent="pod", photo_box=[0.25, 0.31, 0.75, 0.36]),
        "grid": dict(part("window_grid", faces=("right",), notes="curtain wall grid"), parent="body")}})),
    "dome": (("dome_drum",), lambda occ, L: ([], {"parts": {"d": dict(part("dome", faces=("top",), built_as=["outline"]), kind="mass"),
                                                          "f": part("pinnacle", faces=("top",), notes="crescent finial", built_as=["proud"])}})),
    "finial": (("cone_tower",), lambda occ, L: ([], {"parts": {"f": part("pinnacle", faces=("top",), notes="cross finial", built_as=["proud"])}})),
    "plinth": (("flat_box", "tower"), lambda occ, L: ([], {"parts": {"b": dict(part("plinth", faces=("front", "right"), built_as=["outline"]), kind="mass")}})),
    "cornice": (("flat_box", "gable_box"), lambda occ, L: ([], {"parts": {"c": part("cornice", faces=("front", "right"), built_as=["proud"])}})),
    "string_course": (("flat_box",), lambda occ, L: ([], {"parts": {"s": part("string_course", faces=("front",), built_as=["proud"])}})),
    "wall_pattern": (("flat_box", "tower"), lambda occ, L: ([], {"parts": {"t": part("wall_pattern", faces=("front", "right"), notes="half-timbered dark wood frame", built_as=["proud"]),
                                                                          "b": part("wall_pattern", faces=("left", "back"), notes="horizontal bands", built_as=["proud"])}})),
    "arcade_trim": (("wall",), _opening("arcade", built=("open",))),
    "buttress_caps": (("flat_box",), lambda occ, L: ([G_det for G_det in _windows3(occ, L)], {"parts": {"p": part("buttress", faces=("front",), count=4, built_as=["proud"]),
                                                                                                  "w": part("opening.rect", faces=("front",), count=3)}, "symmetry": "bilateral"})),
    "parapet_trim": (("flat_box",), lambda occ, L: ([], {"parts": {"p": part("parapet.battlement", faces=("top",), built_as=["proud"])}})),
    "gable_trim": (("gable_box",), lambda occ, L: ([], {"parts": {"g": part("gable", faces=("right",), built_as=["outline"])}})),
    "balcony_ring": (("tower",), lambda occ, L: ([], {"parts": {
        "body": {"kind": "mass", "type": "tower", "count": 1, "face": "all", "notes": "minaret shaft", "built_as": ["outline"], "photo_box": [0.0, 0.0, 1.0, 1.0]},
        "gal": dict(part("balcony", faces=("front", "right", "back", "left"), notes="gallery ring"), parent="body", photo_box=[0.0, 0.3, 1.0, 0.36])}})),
    "pilaster": (("flat_box",), lambda occ, L: (_windows3(occ, L), {"parts": {"w": part("opening.rect", faces=("front",), count=3), "p": part("pilaster", faces=("front",), count=4, built_as=["proud"]),
                                                             "q": part("quoin", faces=("right",), built_as=["proud"])}})),
    "column": (("porch_box",), lambda occ, L: ([], {"parts": {"c": part("column", faces=("front",), count=4, built_as=["proud"])}})),
    "dormer": (("gable_box",), lambda occ, L: ([], {"parts": {"d": part("dormer", faces=("front",), count=2, built_as=["proud"])}})),
    "roof_revolve": (("cone_tower",), lambda occ, L: ([], {"parts": {"r": dict(part("roof.cone", faces=("top",), built_as=["outline"]), kind="mass")}})),
    "roof_skin": (("gable_box", "cone_tower"), lambda occ, L: ([], {"parts": {"r": dict(part("roof.gable", faces=("top",), built_as=["outline"]), kind="mass")}})),
}

# ------------------------------------------------------------------ blocks
def resolve(occ2, own, shapes, roles, feats, pal):
    import mc_map as MM
    glass = {tuple(c) for f in feats if f.get("template") for c in f.get("glass_cells", [])}
    G = {}
    lab = lambda b: MM.lab_of(MM.BL[b], "side")
    for p in map(tuple, np.argwhere(occ2)):
        r = roles.get(p, "wall")
        if p in glass: G[p] = {"id": pal["glass"], "props": {}}; continue
        base = {"trim": pal["trim"], "frame": pal["trim"], "ridge": pal["roof_trim"], "accent": pal.get("accent", pal["trim"]), "shadow": pal["shadow"],
                "deck": pal["smooth"], "roof": pal["roof"], "door": pal["door"]}.get(r, pal["wall"])
        bid, props, _ = MM._place(base, shapes.get(p), [base, pal["wall"]], lab(base))
        G[p] = {"id": bid, "props": dict(props)}
    MM.connect(G)
    return G, glass
def write_blocks(G, size, path):
    pal, vox = {}, []
    for (x, y, z), g in G.items():
        k = (g["id"], json.dumps(g["props"], sort_keys=True))
        if k not in pal: pal[k] = f"b{len(pal)}"
        vox.append({"x": int(x), "y": int(y), "z": int(z), "b": pal[k]})
    P = {v: {"key": v, "id": k[0], "props": json.loads(k[1]), "state": "minecraft:" + k[0]} for k, v in pal.items()}
    json.dump({"name": os.path.basename(path), "size": [int(s) for s in size], "palette": P, "voxels": vox, "format": "mc_blocks"}, open(path, "w"))

def detached(occ):
    lab, k = ndimage.label(occ)
    if not k: return 0
    g = np.unique(lab[:, 0, :]); g = g[g > 0]; sz = np.bincount(lab.ravel()); sz[0] = 0
    return int(sz.sum() - sz[g].sum())

def run_case(name, host, L, pal, outdir, render=True, mirror=False):
    hosts_, build = CASES[name]
    occ = HOSTS[host](L); feats, P = build(occ, L)
    if mirror: occ = occ[::-1].copy(); feats = [dict(f, rect=dict(f["rect"], u=[occ.shape[0] - 1 - f["rect"]["u"][1], occ.shape[0] - 1 - f["rect"]["u"][0]])) for f in feats]
    d0 = detached(occ)
    res = SV.stamp(occ.copy(), feats, P, log=lambda *a, **k: None)
    occ2, rep, feats2, own, shapes = res[:5]; roles = res[5] if len(res) > 5 else {}
    G, glass = resolve(occ2, own, shapes, roles, feats2, pal)
    exposed = sum(1 for (x, y, z) in glass if any(not (0 <= x + dx < occ2.shape[0] and 0 <= y + dy < occ2.shape[1] and 0 <= z + dz < occ2.shape[2])
                                                  or not occ2[x + dx, y + dy, z + dz] for dx, dy, dz in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))))
    tag = f"{name}_{host}_{L}{'_m' if mirror else ''}"
    jp = os.path.join(outdir, tag + ".json"); write_blocks(G, occ2.shape, jp)
    c = rep["counts"]
    info = {"tile": tag, "template": name, "host": host, "size": L, "blocks": len(G), "added": int(occ2.sum() - occ.sum()),
            "lod": sorted(k for k in c if k.startswith(("template:", "proud:", "outline:", "v2:"))), "not_built": sorted(k for k in c if k.startswith("not_built")),
            "canvas": rep.get("canvas"), "stencil_path": rep.get("stencil_path"), "detached_new": detached(occ2) - d0,
            "glass": len(glass), "glass_not_exposed": len(glass) - exposed, "shapes": dict(__import__("collections").Counter(s.get("type") for s in shapes.values()))}
    if render:
        import mc_render as MR
        im, _ = MR.render(jp, azim=28, elev=18, size=360); im.save(os.path.join(outdir, tag + ".png"))
    os.remove(jp) if not os.environ.get("GALLERY_KEEP_JSON") else None
    return info

def contact_sheet(infos, outdir, cell=240):
    from PIL import Image, ImageDraw
    rows = {}
    for i in infos: rows.setdefault(i["template"], []).append(i)
    ncol = max(len(v) for v in rows.values())
    sheet = Image.new("RGB", (160 + ncol * cell, len(rows) * (cell + 18)), "white"); dr = ImageDraw.Draw(sheet)
    for r, (t, its) in enumerate(rows.items()):
        y = r * (cell + 18); dr.text((6, y + cell // 2), t, fill=(0, 0, 0))
        for c, i in enumerate(its):
            p = os.path.join(outdir, i["tile"] + ".png")
            if not os.path.exists(p): continue
            im = Image.open(p).resize((cell, cell)); sheet.paste(im, (160 + c * cell, y + 16))
            bad = i["glass_not_exposed"] or i["detached_new"] > 0 or (i["canvas"] or {}).get("rollbacks")
            dr.text((164 + c * cell, y + 2), f"{i['host']} {i['size']}{' M' if i['tile'].endswith('_m') else ''}  {i['blocks']}b" + ("  !" if bad else ""),
                    fill=(200, 0, 0) if bad else (0, 0, 0))
    sheet.save(os.path.join(outdir, "gallery.png")); return sheet.size

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("outdir"); ap.add_argument("--sizes", default="24,48,96"); ap.add_argument("--only", default="")
    ap.add_argument("--palette", default="stone"); ap.add_argument("--no-render", action="store_true")
    a = ap.parse_args(); os.makedirs(a.outdir, exist_ok=True); np.random.seed(0)
    os.environ.setdefault("STENCIL_TEMPLATES", "all")   # the gallery shows flagged templates too
    sizes = [int(s) for s in a.sizes.split(",")]; only = [s for s in a.only.split(",") if s]
    pal = PALETTES[a.palette]; infos = []
    for name, (hosts, _) in CASES.items():
        if only and name not in only: continue
        for host in hosts:
            for L in sizes:
                infos.append(run_case(name, host, L, pal, a.outdir, not a.no_render))
        infos.append(run_case(name, hosts[0], sizes[len(sizes) // 2], pal, a.outdir, not a.no_render, mirror=True))
    json.dump(infos, open(os.path.join(a.outdir, "gallery.json"), "w"), indent=1)
    if not a.no_render: print("sheet", contact_sheet(infos, a.outdir))
    bad = [i["tile"] for i in infos if i["glass_not_exposed"] or i["detached_new"] > 0 or (i["canvas"] or {}).get("rollbacks")]
    print(f"{len(infos)} tiles, flagged {len(bad)}: {bad[:20]}")

if __name__ == "__main__":
    main()
