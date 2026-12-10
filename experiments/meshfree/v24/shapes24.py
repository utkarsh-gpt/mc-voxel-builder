"""round 24 step 0: the shape test. A stone-brick wall (x 0..8, z 0 = the wall, its front face looks south / +z) with the
frame shapes set one block out in front of it (z = 1), the way frame24 places them, rendered from four sides.
Row y0: stairs half=bottom facing north (steps up to the wall) | y2: slab bottom (sill) | y3: slab top (lintel)
y5: stairs half=top facing north (cornice lip) | y6: wall posts joined east-west (parapet) | x8 column: fence posts y0..4
x0 column: buttress = full blocks y0..3 + stairs half=bottom facing north on top."""
import os, sys, json
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bloxy_pipeline import mc_render
HERE = os.path.dirname(os.path.abspath(__file__))
def model():
    pal = {}; vox = []
    def put(x, y, z, bid, props=None):
        key = (bid, tuple(sorted((props or {}).items())))
        if key not in pal: pal[key] = {"key": f"s{len(pal)}", "id": bid, "props": dict(props or {}), "state": "minecraft:" + bid, "count": 0}
        pal[key]["count"] += 1; vox.append({"x": x, "y": y, "z": z, "b": pal[key]["key"]})
    for x in range(9):
        for y in range(7): put(x, y, 0, "stone_bricks")
    for x in range(1, 8):
        put(x, 0, 1, "stone_brick_stairs", {"facing": "north", "half": "bottom", "shape": "straight"})
        put(x, 5, 1, "stone_brick_stairs", {"facing": "north", "half": "top", "shape": "straight"})
        put(x, 7, 0, "stone_brick_wall", {"up": "false" if 0 < x < 8 else "true", "east": "low" if x < 8 else "none", "west": "low" if x > 0 else "none"})
    for x in range(3, 6): put(x, 2, 1, "stone_brick_slab", {"type": "bottom"}); put(x, 3, 1, "stone_brick_slab", {"type": "top"})
    put(0, 7, 0, "stone_brick_wall", {"up": "true", "east": "low"}); put(8, 7, 0, "stone_brick_wall", {"up": "true", "west": "low"})
    for y in range(5): put(8, y, 1, "spruce_fence", {})
    for y in range(4): put(0, y, 1, "stone_bricks")
    put(0, 4, 1, "stone_brick_stairs", {"facing": "north", "half": "bottom", "shape": "straight"})
    d = {"size": [9, 8, 2], "palette": {q["key"]: q for q in pal.values()}, "voxels": vox, "name": "shapes24"}
    return mc_render.attach_bake(d)
if __name__ == "__main__":
    p = f"{HERE}/scratch/shapes24.json"; json.dump(model(), open(p, "w"))
    import view24 as view23
    im = Image.new("RGB", (4 * 420, 420), "white")
    for k, (az, el) in enumerate(((20, 15), (90, 5), (160, 25), (0, 60))): im.paste(view23.render(p, az, el, 420).resize((420, 420)), (k * 420, 0))
    im.save(f"{HERE}/renders/shapes24.png"); print(f"{HERE}/renders/shapes24.png")
    z = Image.new("RGB", (2 * 600, 600), "white")
    for k, (az, el) in enumerate(((60, 10), (100, 0))): z.paste(view23.render(p, az, el, 600).resize((600, 600)), (k * 600, 0))
    z.save(f"{HERE}/renders/shapes24_side.png")
