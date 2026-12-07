"""C: part-based assembly. One Opus call (claude CLI) per subject reads the drawings and returns primitives in block coordinates."""
import os, json, subprocess, re
import numpy as np
import lib

PROMPT = """You are designing a Minecraft voxel model of the object shown in these orthographic drawings of ONE object:
{views}
Build it from simple solid primitives in BLOCK coordinates. The model's bounding box is W={W} (x, left->right as seen in the FRONT view),
H={H} (y, up), D={D} (z, back->front; z={D} is the front face). Origin (0,0,0) is the back-left-bottom corner. 1 unit = 1 block.
Measure proportions carefully from the drawings (e.g. tower radius vs total width, roof height vs wall height, where parts sit).
Some drawings may be slightly perspective or inconsistent; use the most orthographic ones and common sense about the object.
Use these primitive types (all coordinates are floats in blocks):
 {{"type":"box","min":[x0,y0,z0],"max":[x1,y1,z1]}}
 {{"type":"cylinder","center":[cx,cz],"radius":r,"y0":a,"y1":b}}            (vertical)
 {{"type":"cylinder_x","center":[cy,cz],"radius":r,"x0":a,"x1":b}}          (horizontal along x, e.g. wheels: use cylinder_x)
 {{"type":"cone","center":[cx,cz],"radius":r,"y0":a,"y1":b}}                (apex at y1)
 {{"type":"pyramid","min":[x0,z0],"max":[x1,z1],"y0":a,"y1":b}}             (square/rect base, apex at y1)
 {{"type":"gable","min":[x0,z0],"max":[x1,z1],"y0":a,"y1":b,"ridge":"x" or "z"}}  (triangular roof prism, ridge runs along that axis)
 {{"type":"ellipsoid","center":[cx,cy,cz],"radii":[rx,ry,rz]}}
Every primitive also has "name", "role" (one of wall, roof, window, door, trim, detail, ground) and "colour" ("#rrggbb" as drawn).
Add "op":"subtract" to carve (courtyards, arches, gaps); subtract parts are applied after all solid parts, in order.
Windows and doors: thin boxes (0.5-1 block deep) embedded in the facade surface, role window/door, so they show as coloured patches.
Keep it to at most 60 primitives. Reply with ONLY a JSON object: {{"notes":"<one sentence>","parts":[...]}}"""

def ask(subj, V, W, H, D, model="opus"):
    cp = f"{lib.V2}/cache/parts_{subj}.json" if model == "opus" else f"{lib.V2}/cache/parts_{model}_{subj}.json"
    if os.path.exists(cp): return json.load(open(cp))
    S = lib.SUBJECTS[subj]; paths = [os.path.abspath(p) for p in S["views"].values()]
    views = "\n".join(f"- {v} view: read it with the Read tool at {p}" for v, p in S["views"].items())
    prompt = PROMPT.format(views=views, W=W, H=H, D=D)
    cmd = ["claude", "-p", "--model", model, "--output-format", "json", prompt, "--allowedTools", "Read"]
    for d in sorted({os.path.dirname(p) for p in paths}): cmd += ["--add-dir", d]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=600, cwd="/tmp")
    env = json.loads(r.stdout); txt = env.get("result", ""); usd = float(env.get("total_cost_usd") or 0)
    m = re.search(r"\{.*\}", txt, re.S); spec = json.loads(m.group(0))
    out = {"spec": spec, "llm_usd": usd, "dims": [W, H, D]}; json.dump(out, open(cp, "w"), indent=1); return out

def raster(parts, W, H, D, R, with_roles=False):
    xs = (np.arange(W * R) + 0.5) / R; ys = (np.arange(H * R) + 0.5) / R; zs = (np.arange(D * R) + 0.5) / R
    X, Y, Z = xs[:, None, None], ys[None, :, None], zs[None, None, :]
    occ = np.zeros((W * R, H * R, D * R), bool); pid = np.full(occ.shape, -1, np.int16)
    def shape(p):
        t = p["type"]
        if t == "box":
            a, b = p["min"], p["max"]; return (X >= min(a[0], b[0])) & (X <= max(a[0], b[0])) & (Y >= min(a[1], b[1])) & (Y <= max(a[1], b[1])) & (Z >= min(a[2], b[2])) & (Z <= max(a[2], b[2]))
        if t == "cylinder":
            cx, cz = p["center"]; return ((X - cx) ** 2 + (Z - cz) ** 2 <= p["radius"] ** 2) & (Y >= p["y0"]) & (Y <= p["y1"])
        if t == "cylinder_x":
            cy, cz = p["center"]; return ((Y - cy) ** 2 + (Z - cz) ** 2 <= p["radius"] ** 2) & (X >= p["x0"]) & (X <= p["x1"])
        if t == "cone":
            cx, cz = p["center"]; f = np.clip((p["y1"] - Y) / max(p["y1"] - p["y0"], 1e-6), 0, 1)
            return ((X - cx) ** 2 + (Z - cz) ** 2 <= (p["radius"] * f) ** 2) & (Y >= p["y0"]) & (Y <= p["y1"])
        if t == "pyramid":
            (x0, z0), (x1, z1) = p["min"], p["max"]; f = np.clip((p["y1"] - Y) / max(p["y1"] - p["y0"], 1e-6), 0, 1)
            cx, cz, hx, hz = (x0 + x1) / 2, (z0 + z1) / 2, abs(x1 - x0) / 2, abs(z1 - z0) / 2
            return (np.abs(X - cx) <= hx * f) & (np.abs(Z - cz) <= hz * f) & (Y >= p["y0"]) & (Y <= p["y1"])
        if t == "gable":
            (x0, z0), (x1, z1) = p["min"], p["max"]; f = np.clip((p["y1"] - Y) / max(p["y1"] - p["y0"], 1e-6), 0, 1)
            cx, cz, hx, hz = (x0 + x1) / 2, (z0 + z1) / 2, abs(x1 - x0) / 2, abs(z1 - z0) / 2
            if p.get("ridge", "x") == "x": return (np.abs(X - cx) <= hx) & (np.abs(Z - cz) <= hz * f) & (Y >= p["y0"]) & (Y <= p["y1"])
            return (np.abs(Z - cz) <= hz) & (np.abs(X - cx) <= hx * f) & (Y >= p["y0"]) & (Y <= p["y1"])
        if t == "ellipsoid":
            (cx, cy, cz), (rx, ry, rz) = p["center"], p["radii"]
            return ((X - cx) / rx) ** 2 + ((Y - cy) / ry) ** 2 + ((Z - cz) / rz) ** 2 <= 1
        return None
    skipped = 0
    solid = [(i, p) for i, p in enumerate(parts) if p.get("op") != "subtract"]
    sub = [(i, p) for i, p in enumerate(parts) if p.get("op") == "subtract"]
    for i, p in solid:     # walls/roofs first, windows/doors last so their colour wins on the surface
        try: s = np.broadcast_to(shape(p), occ.shape)
        except Exception: s = None
        if s is None: skipped += 1; continue
        occ |= s; pid[s] = i if p.get("role") not in ("window", "door") else pid[s]
    for i, p in solid:
        if p.get("role") in ("window", "door"):
            try: s = np.broadcast_to(shape(p), occ.shape); pid[s] = i
            except Exception: pass
    for i, p in sub:
        try: s = np.broadcast_to(shape(p), occ.shape); occ &= ~s; pid[s] = -1
        except Exception: skipped += 1
    return occ, pid, skipped

def occupancy(subj, V, M, W, H, D, R, model="opus"):
    a = ask(subj, V, W, H, D, model); parts = a["spec"]["parts"]
    W0, H0, D0 = a["dims"]
    occ, pid, sk = raster(parts, W0, H0, D0, R)
    if [W0, H0, D0] != [W, H, D]:   # drawings re-measured since the LLM call: stretch its layout onto the new box
        ix = (np.arange(W * R) * W0 / W).astype(int); iy = (np.arange(H * R) * H0 / H).astype(int); iz = (np.arange(D * R) * D0 / D).astype(int)
        occ = occ[ix][:, iy][:, :, iz]; pid = pid[ix][:, iy][:, :, iz]
    np.save(f"{lib.V2}/cache/parts_pid_{subj}{'' if model == 'opus' else '_' + model}.npy", pid)
    return occ, {"n_parts": len(parts), "skipped": sk, "llm_usd": a["llm_usd"], "notes": a["spec"].get("notes")}

def colours(subj, B, R, model="opus"):
    """block colour = colour of the part owning most of its subvoxels (LLM 'as drawn' colours)"""
    sfx = "" if model == "opus" else "_" + model
    a = json.load(open(f"{lib.V2}/cache/parts_{model + '_' if model != 'opus' else ''}{subj}.json")); parts = a["spec"]["parts"]
    pid = np.load(f"{lib.V2}/cache/parts_pid_{subj}{sfx}.npy"); W, H, D = B.shape
    P = pid.reshape(W, R, H, R, D, R).transpose(0, 2, 4, 1, 3, 5).reshape(W, H, D, -1)
    C = np.zeros(B.shape + (3,)); hexes = [p.get("colour", "#888888") for p in parts]
    rgb = np.array([[int(h[i:i + 2], 16) for i in (1, 3, 5)] if isinstance(h, str) and len(h) == 7 else [136, 136, 136] for h in hexes], float)
    for x, y, z in zip(*np.nonzero(B)):
        v = P[x, y, z]; v = v[v >= 0]
        C[x, y, z] = rgb[np.bincount(v).argmax()] if len(v) else rgb[0]
    return C
