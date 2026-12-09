"""round 23 picture helper: render a saved model (v23/runs/<tag>/models/<name>/model.json) at one angle.
    python view23.py <model.json> <out.png> [azim] [elev] [size]"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "v19"))
import render21
_MR = None
def render(path, azim=35, elev=22, size=600):
    global _MR
    if _MR is None: _MR = render21.mr()
    pic, _ = _MR.render(path, azim=azim, elev=elev, size=size); return pic
if __name__ == "__main__":
    a = sys.argv; render(a[1], float(a[3]) if len(a) > 3 else 35, float(a[4]) if len(a) > 4 else 22, int(a[5]) if len(a) > 5 else 600).save(a[2])
