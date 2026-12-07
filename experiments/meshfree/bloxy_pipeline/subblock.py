"""Block-grid stair pass used by mc_features before block mapping (the legacy mixed-resolution voxeliser was removed).
Directions (Minecraft): +x = east, -x = west, +z = south (the model front), -z = north. Stairs 'facing' = side of the tall step."""
DIRS = {"east": (1, 0), "west": (-1, 0), "south": (0, 1), "north": (0, -1)}
CW = {"north": "east", "east": "south", "south": "west", "west": "north"}; CCW = {v: k for k, v in CW.items()}
def _solid(s): return s is None or s.get("type") in ("full", "slab", "stairs") or s.get("size", 1) >= 0.5
def stair_shape(pos, st, stairs):
    """Minecraft's StairBlock.getStairsShape on our stair map {pos: (facing, half)}."""
    f, h = st; x, y, z = pos
    def at(d, p=pos): dx, dz = DIRS[d]; return stairs.get((p[0]+dx, p[1], p[2]+dz))
    def can_take(d):
        n = at(d); return n is None or n[0] != f or n[1] != h
    a = at(f)                                   # block on the tall side
    if a and a[1] == h and (a[0] in ("east", "west")) != (f in ("east", "west")) and can_take({"north": "south", "south": "north", "east": "west", "west": "east"}[a[0]]):
        return "outer_left" if a[0] == CCW[f] else "outer_right"
    opp = {"north": "south", "south": "north", "east": "west", "west": "east"}[f]; b = at(opp)
    if b and b[1] == h and (b[0] in ("east", "west")) != (f in ("east", "west")) and can_take(b[0]):
        return "inner_left" if b[0] == CCW[f] else "inner_right"
    return "straight"
def stairify(voxels, mats=None, skip=()):
    """Turn stepped/sloped block-grid voxels into stairs. A voxel whose top is open becomes a bottom stair facing d when the
    neighbour toward d and the cell above that neighbour are solid (the slope rises toward d) and the cell toward -d (and above it)
    is open. Mirrored (top-open -> bottom-open) for upside-down stairs under overhangs/eaves. Shape (straight/inner/outer) uses
    Minecraft's own neighbour rule. Only full blocks, 1/2 bottom/top slabs and existing stairs are eligible.
    voxels: list of dicts with x,y,z,s (modified in place); mats: {pos: material}; returns count of stairs."""
    S = {(v["x"], v["y"], v["z"]): v.get("s") for v in voxels}
    solid = {p for p, s in S.items() if _solid(s)}
    def sol(x, y, z): return (x, y, z) in solid
    stairs = {}
    for v in voxels:
        p = (v["x"], v["y"], v["z"]); s = v.get("s"); x, y, z = p
        if mats and mats.get(p) in skip: continue
        if s and s.get("type") == "stairs": stairs[p] = (s["facing"], s.get("half", "bottom")); continue
        if s and not (s.get("type") == "slab" and s.get("size") == 0.5): continue
        for half, dy in (("bottom", 1), ("top", -1)):
            if sol(x, y+dy, z): continue
            if s and s.get("type") == "slab" and (s["align"] == "top") != (half == "top"): continue
            hits = []
            for d, (dx, dz) in DIRS.items():
                if sol(x+dx, y, z+dz) and sol(x+dx, y+dy, z+dz) and not sol(x-dx, y, z-dz) and not sol(x-dx, y+dy, z-dz):
                    hits.append(d)
            if len(hits) == 1 or (len(hits) == 2 and DIRS[hits[0]][0] != -DIRS[hits[1]][0] and DIRS[hits[0]][1] != -DIRS[hits[1]][1]):
                stairs[p] = (hits[0], half); break
    for v in voxels:
        p = (v["x"], v["y"], v["z"])
        if p in stairs: v["s"] = {"type": "stairs", "facing": stairs[p][0], "half": stairs[p][1], "shape": stair_shape(p, stairs[p], stairs)}
    return len(stairs)
