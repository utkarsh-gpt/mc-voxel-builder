# Round 14 — NB2-only (no Qwen) sheet route on 8 subjects (metrics)

FREE: zero fal calls, zero paid LLM calls (cached Sonnet parts via PARTS_ALIAS only; no new parts cache files; V2_NO_LLM never set). Rule pre-registered in PREREG.md before scoring (4:33 PM Toronto).

Variants: **P14** = NB2-only pool (o5, plus o4/o4r where they exist), front+right+back carve, no top, no left, guard G14. **P14a** = same without the guard (round-12 consensus on the NB2-only pool, ablation). **P12Ln** = the round-12 design with Qwen in the pool (new subjects: P13n from round 13). Tripo base is the IoU reference; v8 = 4 drawings.

Bar: dim err <=15%, match >= v8 -.08, IoU >= v8 -.05, no wrong pose.

## Metrics
| subject | variant | views | rho | dims | err% | ghost% | match | thin | IoU | fullness | clean |
|---|---|---|---|---|---|---|---|---|---|---|---|
| castle | v8 | 4 drawings | - | [38, 31, 40] | 0 | 22.2 | 0.832 | 0.787 | 0.544 | 1.56 | 0.76 |
| castle | P12Ln | front,right | 0.992 | [40, 32, 40] | 3 | 23.7 | 0.78 | 0.542 | 0.637 | 1.4 | 0.61 |
| castle | P14a | front,right | 1.012 | [40, 32, 40] | 3 | 23.7 | 0.78 | 0.542 | 0.637 | 1.4 | 0.61 |
| castle | P14 | front,right | 1.04 | [38, 31, 40] | 0 | 23.4 | 0.767 | 0.494 | 0.644 | 1.36 | 0.63 |
| tavern | v8 | 4 drawings | - | [40, 38, 38] | 0 | 4.8 | 0.95 | 0.815 | 0.663 | 1.38 | 2.04 |
| tavern | P12Ln | front,right,back | 0.842 | [40, 37, 34] | 9 | 0.0 | 0.839 | 0.362 | 0.614 | 1.5 | 0.44 |
| tavern | P14a | front,right,back | 0.861 | [40, 37, 34] | 9 | 0.0 | 0.839 | 0.362 | 0.614 | 1.5 | 0.44 |
| tavern | P14 | front,right,back | 0.837 | [40, 37, 33] | 12 | 0.0 | 0.838 | 0.371 | 0.6 | 1.48 | 0.41 |
| fox | v8 | 4 drawings | - | [28, 44, 31] | 0 | 0.2 | 0.932 | 0.861 | 0.52 | 1.19 | 3.94 |
| fox | P12Ln | front,right,back | 0.937 | [28, 44, 26] | 19 | 0.1 | 0.842 | 0.62 | 0.514 | 1.21 | 5.77 |
| fox | P14a | front,right | 1.64 | [20, 30, 32] | 51 | 6.0 | 0.764 | 0.482 | 0.411 | 0.95 | 3.66 |
| fox | P14 | front,right | 1.565 | [20, 32, 32] | 42 | 5.6 | 0.773 | 0.62 | 0.416 | 0.96 | 3.1 |
| bus | v8 | 4 drawings | - | [13, 21, 40] | 0 | 1.2 | 0.948 | 0.775 | 0.536 | 1.84 | 0.2 |
| bus | P12Ln | front,right,back | 2.632 | [15, 23, 40] | 10 | 0.4 | 0.946 | 0.799 | 0.54 | 1.79 | 0.08 |
| bus | P14a | front,right,back | 2.632 | [15, 23, 40] | 10 | 0.4 | 0.946 | 0.799 | 0.54 | 1.79 | 0.08 |
| bus | P14 | front,right,back | 2.864 | [14, 21, 40] | 8 | 0.5 | 0.941 | 0.699 | 0.54 | 1.81 | 0.19 |
| pagoda | v8 | 4 drawings | - | [37, 64, 36] | 0 | 5.0 | 0.962 | 0.876 | 0.639 | 1.31 | 1.96 |
| pagoda | P12Ln | front,right | 1.047 | [37, 64, 39] | 8 | 1.6 | 0.905 | 0.649 | 0.646 | 1.29 | 4.11 |
| pagoda | P14a | front,right | 1.023 | [37, 64, 38] | 6 | 2.0 | 0.953 | 0.845 | 0.635 | 1.42 | 5.99 |
| pagoda | P14 | front,right | 0.984 | [37, 64, 36] | 0 | 2.0 | 0.916 | 0.815 | 0.64 | 1.42 | 6.01 |
| santorini_chapel | v8 | 4 drawings | - | [40, 33, 40] | 0 | 0.3 | 0.763 | 0.976 | 0.355 | 3.02 | 0.66 |
| santorini_chapel | P12Ln | front,right | 0.995 | [40, 35, 40] | 6 | 3.8 | 0.745 | 0.718 | 0.433 | 1.92 | 2.9 |
| santorini_chapel | P14a | front,right | 1.387 | [29, 25, 40] | 32 | 1.8 | 0.724 | 0.887 | 0.487 | 1.99 | -0.23 |
| santorini_chapel | P14 | front,right | 1.179 | [34, 30, 40] | 10 | 2.7 | 0.722 | 0.844 | 0.481 | 1.99 | -0.19 |
| onion_church | v8 | 4 drawings | - | [40, 34, 40] | 0 | 8.8 | 0.881 | 0.898 | 0.429 | 2.19 | 9.97 |
| onion_church | P12Ln | front,right,back | 1.074 | [37, 33, 40] | 5 | 5.3 | 0.827 | 0.495 | 0.392 | 1.48 | 0.69 |
| onion_church | P14a | front,right,back | 1.099 | [36, 32, 40] | 6 | 7.7 | 0.838 | 0.583 | 0.51 | 1.68 | -0.09 |
| onion_church | P14 | front,right,back | 0.826 | [40, 35, 33] | 25 | 7.6 | 0.852 | 0.557 | 0.499 | 1.74 | -1.41 |
| panda | v8 | 4 drawings | - | [30, 41, 32] | 0 | 0.0 | 0.921 | 0.542 | 0.565 | 1.36 | 5.77 |
| panda | P12Ln | front,right,back | 1.038 | [31, 43, 32] | 5 | 0.0 | 0.909 | 0.402 | 0.598 | 1.33 | 2.21 |
| panda | P14a | front,right,back | 1.052 | [30, 42, 32] | 2 | 0.0 | 0.91 | 0.519 | 0.595 | 1.32 | 1.78 |
| panda | P14 | front,right,back | 1.051 | [30, 42, 32] | 2 | 0.0 | 0.91 | 0.519 | 0.595 | 1.32 | 1.78 |

## Per-subject verdict (P14 final) vs the bar

| subject | err | d match | d IoU | numeric | visual | verdict | P12Ln numeric | P14a numeric |
|---|---|---|---|---|---|---|---|---|
| castle | 0% | -0.065 | +0.100 | pass | clean, coherent towers/keep; identical look to P12Ln | PASS | pass | pass |
| tavern | 12% | -0.112 | -0.063 | FAIL | clean roof and gable, walls blotchy grey/dark, chimney stub sticks out; same as P12Ln | FAIL | FAIL | FAIL |
| fox | 42% | -0.159 | -0.104 | FAIL | WRONG POSE/depth: stretched long body leaning with a curled tail, torn ears; spiky and sloppy | FAIL | FAIL | FAIL |
| bus | 8% | -0.007 | +0.004 | pass | clean and coherent, same as P12Ln | PASS | pass | pass |
| pagoda | 0% | -0.046 | +0.001 | pass | clean tiers, tidiest of the set (tidier than P12Ln); red/grey banding noisy but regular | PASS | pass | pass |
| santorini_chapel | 10% | -0.041 | +0.126 | pass | no wrong pose (P12Ln had one); boxy white body, blue roof ok, ragged stair-stepped annex on the right; clearly weaker than v8 | PASS | pass | FAIL |
| onion_church | 25% | -0.029 | +0.070 | FAIL | coherent building with domes (P12Ln scattered); but shortened in depth (33 vs 40 blocks) so it reads squashed | FAIL | pass | pass |
| panda | 2% | -0.011 | +0.030 | pass | clean, matches P12Ln; small green bamboo blob | PASS | pass | pass |

Numeric passes /8: P12Ln 6 (fails: tavern, fox), P14a 5 (fails: tavern, fox, santorini), P14 5 (fails: tavern, fox, onion). Counting visual pose, P12Ln drops to 4 effective (its santorini and onion carve a Qwen elevated 3/4 side, round 13). Match/IoU deltas vs v8 are pre-existing for tavern (P12Ln also -.111).

## What the guard did (honest)
- Fixed: santorini (rho 1.39 -> 1.18, err 32% -> 10%, because the row-profile estimator and the top disagreed with the contaminated side extent), pagoda 6% -> 0%, bus 10% -> 8%, castle 3% -> 0%.
- Broke: onion church (rho 1.10 -> 0.83, err 6% -> 25%: the profile estimator read 0.80 and pulled the median off the side extent 1.03), tavern 9% -> 12%, thin recall dropped for castle/bus/pagoda.
- Fox not fixed: both NB2 sheets (o4, o5) have a stretched side (2.04 and 1.69) and o4's own top agreed (1.59); the o5 row-profile (1.15, correct) was outvoted by the 3 o4 estimators. This is the shared-bias caveat in action: two NB2 sheets from the same model agree on the same wrong tail.
- Net: guard = a wash (swaps one failure for another, 5/8 numeric passes either way). It is NOT validated; do not adopt without a fresh test.

## Selection logs (P14)

| subject | rho | centre | sheets | estimators (* = inside the +-15% cluster) | carve side | back |
|---|---|---|---|---|---|---|
| castle | 1.04 | 1.039 | 3 | o5_castle.side=0.97(w0.97)*; o5_castle.profile=1.09(w0.80)*; o4_castle.side=1.05(w0.83)*; o4_castle.profile=1.18(w0.80)*; o4r_castle.side=1.05(w1.00)*; o4r_castle.profile=0.96(w0.80)*; o5_castle.top=1.02(w0.80)*; o4_castle.top=1.02(w0.80)*; o4r_castle.top=1.04(w0.80)* | o4_castle.right (own extent rho 1.05 vs consensus 1.04) | became the front |
| tavern | 0.837 | 0.827 | 3 | o5_tavern.side=0.82(w0.97)*; o5_tavern.profile=0.74(w0.80)*; o4_tavern.side=0.90(w0.72)*; o4_tavern.profile=0.83(w0.66)*; o4r_tavern.side=0.92(w0.68)*; o4r_tavern.profile=0.97(w0.64) OUT; o5_tavern.top=0.71(w0.80) OUT; o4_tavern.top=0.75(w0.66)*; o4r_tavern.top=0.94(w0.64)* | o5_tavern.right (own extent rho 0.82 vs consensus 0.84) | o5_tavern (IoU vs mirrored user front 0.98) |
| fox | 1.565 | 1.592 | 2 | o5_fox.side=2.04(w0.96) OUT; o5_fox.profile=1.15(w0.80) OUT; o4_fox.side=1.69(w0.69)*; o4_fox.profile=1.42(w0.67)*; o4_fox.top=1.59(w0.67)* | o4_fox.left (own extent rho 1.68 vs consensus 1.57) | none agrees (>=0.85) |
| bus | 2.864 | 2.857 | 2 | o5_bus.side=2.62(w1.00)*; o5_bus.profile=3.04(w0.80)*; o4_bus.side=2.35(w0.48) OUT; o4_bus.profile=2.67(w0.73)*; o5_bus.top=3.23(w0.80)*; o4_bus.top=2.86(w0.73)* | o5_bus.right (own extent rho 2.62 vs consensus 2.86) | o5_bus (IoU vs mirrored user front 0.93) |
| pagoda | 0.984 | 1.0 | 1 (single-sheet) | o5_pagoda.side=1.00(w0.99)*; o5_pagoda.profile=1.00(w0.80)*; o5_pagoda.top=0.95(w0.80)* | o5_pagoda.right (own extent rho 1.00 vs consensus 0.98) | none agrees (>=0.85) |
| santorini_chapel | 1.179 | 1.179 | 1 (single-sheet) | o5_santorini_chapel.side=1.39(w0.66) OUT; o5_santorini_chapel.profile=1.18(w0.80)*; o5_santorini_chapel.top=1.00(w0.80) OUT | o5_santorini_chapel.right (own extent rho 1.39 vs consensus 1.18) | none agrees (>=0.85) |
| onion_church | 0.826 | 0.855 | 1 (single-sheet) | o5_onion_church.side=1.03(w0.71) OUT; o5_onion_church.profile=0.80(w0.80)*; o5_onion_church.top=0.86(w0.80)* | o5_onion_church.right (own extent rho 1.03 vs consensus 0.83) | o5_onion_church (IoU vs mirrored user front 0.92) |
| panda | 1.051 | 1.052 | 1 (single-sheet) | o5_panda.side=1.05(w0.99)*; o5_panda.profile=1.05(w0.80)*; o5_panda.top=1.05(w0.80)* | o5_panda.right (own extent rho 1.05 vs consensus 1.05) | o5_panda (IoU vs mirrored user front 0.92) |

## Ledger
No fal calls (no ledger file). LLM: 0 new calls; castle/tavern/fox/panda reuse cached Sonnet parts, buildings from r13 run offline. New files in v2/cache are local rembg/depth-anything outputs only.

