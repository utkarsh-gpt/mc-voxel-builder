# Round 12 — pooled hybrid with cross-source depth check (FREE: 0 fal calls, 0 LLM spend; re-ask step dropped)

Inputs: round-9 panels (o1 Qwen, o4/o4r NB2), round-11 pasted-front NB2 sheet (o5; its re-asked panels are NOT used), and the user's original front. Rules in `hybrid12.py` (docstring), no per-subject constants.

Columns: match / thin = vs the original 4 drawings; IoU = vs Tripo; err = dimension error vs v8-on-original-drawings dims; ghost = a_ghost_grid % (castle baseline 22.2%).

**Final rule = P12L.** P12 additionally carved with a second-source left view; that regressed bus thin recall (.799 -> .684) and lowered tavern thin/IoU, so the second-source panel is no longer used as a carving view (one ablation chosen after seeing P12; it helps bus/tavern/castle, fox unchanged). P12Ln = P12L without top.

## Results

| subject | build | views | rho D/W | dims | err % | ghost % | match | thin | IoU Tripo | fullness | clean |
|---|---|---|---|---|---|---|---|---|---|---|---|
| castle | **v8 (original drawings)** | front,right,back,left | – | [38, 31, 40] | 0 | 22.2 | 0.832 | 0.787 | 0.544 | 1.56 | 0.76 |
| castle | r10 H2 | front,right,left,top | 1.103 | [36, 32, 40] | 9 | 11.4 | 0.765 | 0.622 | 0.374 | 0.62 | 1.51 |
| castle | r10 A4r | front,top,right | 1.146 | [35, 31, 40] | 9 | 15.4 | 0.773 | 0.46 | 0.448 | 0.81 | 0.91 |
| castle | r11 S11 | front,right,top | – | [37, 33, 40] | 9 | 18.6 | 0.801 | 0.719 | 0.405 | 0.87 | 1.52 |
| castle | r11 H11 | front,right,top | 0.993 | [40, 32, 40] | 3 | 29.0 | 0.807 | 0.525 | 0.687 | 1.26 | 0.52 |
| castle | P12 (with 2nd-source left) | front,right,left,top | 0.992 | [40, 32, 40] | 3 | 23.9 | 0.785 | 0.532 | 0.722 | 1.21 | 0.72 |
| castle | P12n | front,right,left | 0.992 | [40, 32, 40] | 3 | 23.0 | 0.785 | 0.532 | 0.644 | 1.38 | 0.88 |
| castle | **P12L FINAL** | front,right,top | 0.992 | [40, 32, 40] | 3 | 24.7 | 0.781 | 0.54 | 0.716 | 1.22 | 0.49 |
| castle | P12Ln | front,right | 0.992 | [40, 32, 40] | 3 | 23.7 | 0.78 | 0.542 | 0.637 | 1.4 | 0.61 |
| tavern | **v8 (original drawings)** | front,right,back,left | – | [40, 38, 38] | 0 | 4.8 | 0.95 | 0.815 | 0.663 | 1.38 | 2.04 |
| tavern | r10 H2 | front,right,left,top,back | 0.918 | [40, 37, 37] | 3 | 0.0 | 0.816 | 0.286 | 0.629 | 1.43 | 0.19 |
| tavern | r10 A4r | front,top,right | 0.919 | [40, 37, 37] | 3 | 0.0 | 0.843 | 0.288 | 0.65 | 1.56 | 0.06 |
| tavern | r11 S11 | front,right,back,top | – | [40, 37, 32] | 16 | 0.0 | 0.848 | 0.355 | 0.609 | 1.47 | 1.43 |
| tavern | r11 H11 | front,right,back | 0.825 | [40, 37, 33] | 12 | 0.0 | 0.838 | 0.371 | 0.6 | 1.48 | 0.41 |
| tavern | P12 (with 2nd-source left) | front,right,left,top,back | 0.842 | [40, 37, 34] | 9 | 0.0 | 0.835 | 0.333 | 0.577 | 1.33 | 0.5 |
| tavern | P12n | front,right,left,back | 0.842 | [40, 37, 34] | 9 | 0.0 | 0.835 | 0.333 | 0.572 | 1.35 | 0.55 |
| tavern | **P12L FINAL** | front,right,top,back | 0.842 | [40, 37, 34] | 9 | 0.0 | 0.839 | 0.362 | 0.616 | 1.47 | 0.64 |
| tavern | P12Ln | front,right,back | 0.842 | [40, 37, 34] | 9 | 0.0 | 0.839 | 0.362 | 0.614 | 1.5 | 0.44 |
| fox | **v8 (original drawings)** | front,right,back,left | – | [28, 44, 31] | 0 | 0.2 | 0.932 | 0.861 | 0.52 | 1.19 | 3.94 |
| fox | r10 H2 | front,right,top | 0.937 | [28, 44, 27] | 15 | 0.0 | 0.845 | 0.699 | 0.492 | 1.13 | 5.78 |
| fox | r11 S11 | front,right,back | – | [16, 25, 32] | 82 | 0.1 | 0.711 | 0.802 | 0.442 | 0.88 | 5.83 |
| fox | r11 H11 | front,right | 2.045 | [16, 24, 32] | 89 | 0.1 | 0.717 | 0.805 | 0.429 | 0.91 | 5.62 |
| fox | P12 (with 2nd-source left) | front,right,top,back | 0.937 | [28, 44, 26] | 19 | 0.0 | 0.843 | 0.638 | 0.497 | 1.13 | 7.08 |
| fox | P12n | front,right,back | 0.937 | [28, 44, 26] | 19 | 0.1 | 0.842 | 0.62 | 0.514 | 1.21 | 5.77 |
| fox | **P12L FINAL** | front,right,top,back | 0.937 | [28, 44, 26] | 19 | 0.0 | 0.843 | 0.638 | 0.497 | 1.13 | 7.08 |
| fox | P12Ln | front,right,back | 0.937 | [28, 44, 26] | 19 | 0.1 | 0.842 | 0.62 | 0.514 | 1.21 | 5.77 |
| bus | **v8 (original drawings)** | front,right,back,left | – | [13, 21, 40] | 0 | 1.2 | 0.948 | 0.775 | 0.536 | 1.84 | 0.2 |
| bus | r10 H2 | front,right,back | 1.743 | [23, 35, 40] | 67 | 1.0 | 0.937 | 0.689 | 0.531 | 1.89 | -0.03 |
| bus | r11 S11 | front,right,back,top | – | [15, 23, 40] | 10 | 0.4 | 0.946 | 0.799 | 0.555 | 1.77 | 0.1 |
| bus | r11 H11 | front,right,back | 2.617 | [15, 23, 40] | 10 | 0.4 | 0.946 | 0.799 | 0.54 | 1.79 | 0.08 |
| bus | P12 (with 2nd-source left) | front,right,left,top,back | 2.632 | [15, 23, 40] | 10 | 0.0 | 0.947 | 0.684 | 0.554 | 1.74 | 0.1 |
| bus | P12n | front,right,left,back | 2.632 | [15, 23, 40] | 10 | 0.0 | 0.947 | 0.684 | 0.553 | 1.75 | 0.09 |
| bus | **P12L FINAL** | front,right,top,back | 2.632 | [15, 23, 40] | 10 | 0.4 | 0.946 | 0.799 | 0.541 | 1.79 | 0.02 |
| bus | P12Ln | front,right,back | 2.632 | [15, 23, 40] | 10 | 0.4 | 0.946 | 0.799 | 0.54 | 1.79 | 0.08 |

## Cross-source depth check (P12L selection)

| subject | rho | sources in winning cluster | cross-confirmed (>=2 sources) | confidence (best/runner-up) | runner-up | per-panel estimates (rho) |
|---|---|---|---|---|---|---|
| castle | 0.992 | o1_castle, o4_castle, o4r_castle, o5_castle | True | None | None | {'o5_castle.right': 0.97, 'o4_castle.right': 1.05, 'o4_castle.left': 1.05, 'o4r_castle.right': 1.05, 'o5_castle.top': '1.02/0.98', 'o4_castle.top': '1.02/0.98', 'o4r_castle.top': '0.96/1.04', 'o1_castle.top': '1.14/0.88'} |
| tavern | 0.842 | o1_tavern, o4_tavern, o4r_tavern, o5_tavern | True | 5.29 | {'rho': 1.41, 'score': 0.73, 'sources': ['o4_tavern', 'o5_tavern']} | {'o5_tavern.right': 0.82, 'o4_tavern.right': 0.9, 'o4r_tavern.right': 0.92, 'o1_tavern.right': 0.76, 'o5_tavern.top': '0.71/1.41', 'o4_tavern.top': '0.75/1.33', 'o4r_tavern.top': '0.94/1.06'} |
| fox | 0.937 | o1_fox | False | 1.35 | {'rho': 1.69, 'score': 1.02, 'sources': ['o4_fox']} | {'o5_fox.right': 2.04, 'o4_fox.right': 1.69, 'o4_fox.left': 1.68, 'o1_fox.right': 0.89, 'o4_fox.top': '1.59/0.63', 'o1_fox.top': '1.00/1.00'} |
| bus | 2.632 | o4_bus, o5_bus | True | 2.34 | {'rho': 1.74, 'score': 0.79, 'sources': ['o1_bus']} | {'o5_bus.right': 2.62, 'o4_bus.right': 2.35, 'o4_bus.left': 2.37, 'o1_bus.right': 1.74, 'o5_bus.top': '0.31/3.23', 'o4_bus.top': '0.35/2.86'} |

Selection detail (P12L):
- **castle**: front=LOW-TRUST: o5 back elevation mirrored; right=o4r_castle.right (height-anch (fit), rho 1.05, w 1.00); left=none (not used); top=o5_castle.top (rho 1.02); back=became the front; rejected panels={'o1_castle': ['right flat12 0.45', 'back flat12 0.39']}
- **tavern**: front=user's original front; right=o5_tavern.right (width-anch, rho 0.82, w 0.97); left=none (not used); top=o4_tavern.top (rho 0.75); back=o5_tavern (IoU vs mirrored user front 0.98); rejected panels={'o1_tavern': ['top dropped by split8: looks like an elevation (front: IoU 0.83)']}
- **fox**: front=user's original front; right=o1_fox.right (width-anch, rho 0.89, w 0.98); left=none (not used); top=o1_fox.top (rho 1.00); back=o1_fox (IoU vs mirrored user front 0.94); rejected panels={'o5_fox': ['top dropped by split8: footprint aspect off (0.62x)']}
- **bus**: front=user's original front; right=o5_bus.right (width-anch, rho 2.62, w 1.00); left=none (not used); top=o4_bus.top rotated (rho 2.86); back=o5_bus (IoU vs mirrored user front 0.93); rejected panels={'o1_bus': ['top dropped by split8: looks like an elevation (front: IoU 0.71)']}

## Honest caveats
- **Fox depth is NOT robustly fixed.** At the pre-set 15% tolerance the o1 cluster (Qwen side + top, 1 source) wins (rho .94, err 19%) and it is flagged *not cross-confirmed* (confidence 1.35). Sensitivity of the same rule: tol .10 -> rho 1.64 (o4 long fox), tol .20/.25 -> rho 1.80 (o4+o5 merge into a 2-source cluster, long fox). The three NB2 sheets share the same stretched-tail bias, so they are not independent in failure mode; counting sources is not enough, only a different model family (Qwen) disagrees.
- Tavern proportions did not return to r10 A4r (err 9% vs 3%): the pooled consensus (.84) is pulled down by Qwen's side (.76) and the tops (.71–.75) while NB2 sides say .82–.92. Thin recall .36 (A4r .29, v8 .815).
- Bus and castle: IoU/match/dims keep or improve vs r11; bus thin recall back to .799 after the left-view ablation; castle match .781 vs .807 (r11), IoU .716 vs .687.
- Tolerance sensitivity table is in the NOTES section; castle and bus rho barely move (1.0–1.03, 2.6–2.8).