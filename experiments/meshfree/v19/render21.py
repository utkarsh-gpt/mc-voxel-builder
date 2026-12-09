"""the picture renderer (pipeline/mc_render.py) with the blocks of experiments/meshfree/data/blocks.json it does not know
(doors, and round 21's bars and full glass blocks) added to its table"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE)
def mr():
    p = os.path.abspath(f"{E}/../../pipeline")
    if p not in sys.path: sys.path.insert(0, p)
    import mc_render as MR
    b = MR.blocks()
    for x in json.load(open(f"{E}/data/blocks.json"))["blocks"]: b.setdefault(x["id"], x)
    return MR
