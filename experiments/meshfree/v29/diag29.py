"""round 29 diagnosis (report only): which base-block pairs make score27's 'hard' (dE>10) steps, and how much of the surface each
group's ramp positions/levels cover.  python diag29.py <tag> <subject>"""
import sys, os, json, collections
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE); sys.path.insert(0, f"{E}/v27")
import score27 as S, c27, valid19
def run(tag, s):
    A, col, ids, d = c27.load_model(f"{HERE}/runs/{tag}/models/m18_{s}/model.json"); bases = [c27.base_of(i) for i in ids]; ub = sorted(set(bases)); bix = np.array([ub.index(b) for b in bases])
    bcol = np.array([c27.ok_of(b) if c27.ok_of(b) is not None else [np.nan] * 3 for b in ub], float)
    glass = np.array([c27.is_glass(b) for b in ub]); C = collections.Counter(); tot = 0; share = collections.Counter()
    for v in S.VIEWS:
        hit, bi, dep, f = valid19.model_view(A, v); Eid = np.where(hit, bix[np.clip(bi, 0, None)], -1); Eid = np.where((Eid >= 0) & ~glass[np.clip(Eid, 0, None)], Eid, -1)
        for k in Eid[Eid >= 0]: share[ub[k]] += 1
        for a, b in ((Eid[:, :-1], Eid[:, 1:]), (Eid[:-1], Eid[1:])):
            ok = (a >= 0) & (b >= 0); a, b = a[ok], b[ok]; dd = 100 * np.linalg.norm(bcol[a] - bcol[b], axis=1); tot += len(dd)
            for x, y in zip(a[dd > 10], b[dd > 10]): C[tuple(sorted((ub[x], ub[y])))] += 1
    n = sum(share.values()); print(tag, s, "hard", round(sum(C.values()) / tot, 3))
    print(" shown blocks:", [(k, round(v / n, 3)) for k, v in share.most_common(14)])
    for (a, b), c in C.most_common(14): print(f"  {a:28s} {b:28s} {c / tot:.4f}  dE {100*np.linalg.norm(np.array(c27.ok_of(a))-np.array(c27.ok_of(b))):.1f}")
if __name__ == "__main__": run(sys.argv[1], sys.argv[2])
