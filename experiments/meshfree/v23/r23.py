"""Round 23: two independent, switchable fixes ("do both and compare", Utkarsh 2026-12-09). Both default OFF, so the
round-22 baseline stays reproducible bit for bit.

    N23_A=1   Track A, roofs and the top plan: plan23.py (per-axis registration of a plan the depth-ratio guard put
              outside its cluster) and roof23.py (gable/hip roofs read from the plan's drawn ridge lines, tall columns
              checked against the plan, truncated hip roofs).
    N23_B=1   Track B, colour: mat23.py (named block wins over a wider dE when only the lightness differs; drawn ink
              lines are not material evidence).

Hooks: v19/new19.py (_build_env and the top-plan choice in build) and v19/old20.py call install() / accept_top() when a
flag is set; with no flag nothing here is imported."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path: sys.path.insert(0, HERE)
def on(track): return bool(os.environ.get(f"N23_{track}"))
def any_on(): return on("A") or on("B")
def install(mass18):
    """after mat19 / relief19 / roof22 are installed on mass18"""
    if on("A"):
        import roof22, roof23; roof23.install(roof22)
    if on("B"):
        import mat19, mat23; mat23.install(mat19, mass18)
def accept_top(s, sel, tp, why, top_ok):
    """new19.build's top-plan choice; Track A may keep a plan the round-22 rules rejected (plan23.accept)"""
    if not on("A") or (top_ok and not why.startswith("footprint aspect off")): return top_ok, why
    import plan23; return plan23.accept(s, sel, tp, why)
