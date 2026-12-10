"""round 24 picture helper. The picture renderer (pipeline/mc_render.py via v19/render21.py) only knows slab, trapdoor and
stairs geometry: walls, fences, panes, bars, doors and shelves were drawn as FULL cubes in every earlier picture. Here its
`boxes` is replaced by the experiments copy (bloxy_pipeline/mc_render.boxes), which draws all of them. Pictures only: no
build, score or export changes. Used for every round-24 picture, baseline included.
    python view24.py <model.json> <out.png> [azim] [elev] [size]"""
import sys, os
E = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(E, "v19")); sys.path.insert(0, E)
import render21
_MR = None
def mr():
    global _MR
    if _MR is None:
        _MR = render21.mr(); from bloxy_pipeline import mc_render as X
        _MR.boxes = X.boxes; _MR.blocks()          # same table (render21 adds the experiments blocks to it)
    return _MR
def render(path, azim=35, elev=22, size=600):
    pic, _ = mr().render(path, azim=azim, elev=elev, size=size); return pic
if __name__ == "__main__":
    a = sys.argv; render(a[1], float(a[3]) if len(a) > 3 else 35, float(a[4]) if len(a) > 4 else 22, int(a[5]) if len(a) > 5 else 600).save(a[2])
