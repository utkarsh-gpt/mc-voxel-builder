"""Round 23, Track A rule 1: the top plan registered per axis instead of rejected.

Round 22 used the sheet's top plan only when the depth-ratio guard (v14/hybrid14) kept it inside the consensus cluster
(|log(rho_top / rho)| <= 0.15), or when split8 dropped it only for its footprint aspect. St James' plan was rejected
(depth ratio 1.53 vs 1.27): NB2 draws the plan's proportions loosely. But the hull never uses the plan's own proportions:
lib.view_masks resizes the cropped plan to (D, W), i.e. it already scales x to the front's width and z to the side's depth
SEPARATELY (and votes the plan's orientation by the projections). So a plan whose only fault is its aspect is usable.

Rule (fixed before scoring):
  - a plan split8 kept, and the guard put OUT of the cluster, is used when the per-axis stretch it needs is at most
    MAX_STRETCH: |log(rho_top / rho)| <= log(MAX_STRETCH), rho_top in the orientation the guard picked. Beyond that the plan
    disagrees with the elevations about more than proportions and stays rejected.
  - the same bound now also applies to the round-19c exception (plan dropped by split8 for its footprint aspect, which
    had no bound): that plan is used only when its aspect error is within MAX_STRETCH.
  - registration itself is unchanged (x to the front width, z to the side depth, orientation vote, lib.view_masks).
St James: 1.53 / 1.27 = 1.20 -> used. University College (aspect 0.75x = 1/1.33) -> still used."""
import math, re, os
MAX_STRETCH = 1.35
def accept(s, sel, tp, why):
    if not os.path.exists(tp): return False, why
    if why.startswith("footprint aspect off"):
        m = re.search(r"\(([\d.]+)x\)", why); r = float(m.group(1)) if m else None
        ok = r is not None and abs(math.log(r)) <= math.log(MAX_STRETCH) + 1e-9
        return ok, f"{why}; per-axis stretch {1 / r if r and r < 1 else r:.2f} {'<=' if ok else '>'} {MAX_STRETCH} (plan23)"
    if why: return False, why                               # dropped by split8 for another reason (e.g. looks like an elevation)
    est = [e for e in sel.get("estimators", []) if e.startswith(f"o5_{s}.top=")]
    if not est: return False, why
    rt = float(re.search(r"top=([\d.]+)", est[0]).group(1)); rho = float(sel["rho"]); k = max(rt / rho, rho / rt)
    ok = k <= MAX_STRETCH + 1e-9
    return ok, f"guard OUT (top {rt:.2f} vs rho {rho:.2f}): per-axis stretch {k:.2f} {'<=' if ok else '>'} {MAX_STRETCH} (plan23)"
