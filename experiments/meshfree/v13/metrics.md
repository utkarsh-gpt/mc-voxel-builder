# Round 13 — generalisation test on 4 new subjects (metrics)

Sheet route (NB2 sheet with the user's real front pasted in, round-11 prompt) + one Qwen right view, built with the round-12 pooled hybrid (P12L: no second-source left carve). Reference = v8 (4 drawings) and Tripo base (all four exist; pagoda 16x26x15 and santorini 12x9x11 blocks are very coarse, so IoU there is noisy).

Pre-registered bar: aspect/dim error <=15%, match >= v8 - .08, IoU >= v8 - .05, no wrong pose (visual).

## Variants
- S13: NB2 sheet as parsed (split8), user front, default dims (no hybrid)
- P13: pooled hybrid (frozen, pre-registered final)
- P13n: P13 without the top view
- P13c: POST-HOC ablation, disclosed, not counted in pass/fail: other-family (Qwen) panels may vote on depth but never supply the carving side silhouette while a sheet panel exists

## Metrics
| subject | variant | views | rho | route | dims | err% | ghost% | match | thin | IoU Tripo | fullness | clean |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pagoda | v8 | 4 drawings | - | building | [37, 64, 36] | 0 | 5.0 | 0.962 | 0.876 | 0.639 | 1.31 | 1.96 |
| pagoda | S13 | front,right,top | None | building | [37, 64, 37] | 3 | 2.0 | 0.957 | 0.863 | 0.622 | 1.42 | 5.54 |
| pagoda | P13 | front,right,top | 1.047 | building | [37, 64, 39] | 8 | 1.6 | 0.906 | 0.649 | 0.643 | 1.29 | 4.32 |
| pagoda | P13n | front,right | 1.047 | building | [37, 64, 39] | 8 | 1.6 | 0.905 | 0.649 | 0.646 | 1.29 | 4.11 |
| pagoda | P13c | front,right,top | 1.047 | building | [37, 64, 39] | 8 | 2.0 | 0.955 | 0.859 | 0.632 | 1.41 | 5.86 |
| santorini_chapel | v8 | 4 drawings | - | building | [40, 33, 40] | 0 | 0.3 | 0.763 | 0.976 | 0.355 | 3.02 | 0.66 |
| santorini_chapel | S13 | front,right,back,top | None | building | [31, 32, 40] | 25 | 3.4 | 0.704 | 0.527 | 0.385 | 2.56 | 1.07 |
| santorini_chapel | P13 | front,right,top | 0.995 | building | [40, 35, 40] | 6 | 3.8 | 0.745 | 0.718 | 0.433 | 1.92 | 2.9 |
| santorini_chapel | P13n | front,right | 0.995 | building | [40, 35, 40] | 6 | 3.8 | 0.745 | 0.718 | 0.433 | 1.92 | 2.9 |
| santorini_chapel | P13c | front,right,top | 0.995 | building | [40, 35, 40] | 6 | 2.7 | 0.723 | 0.83 | 0.499 | 1.99 | 0.72 |
| onion_church | v8 | 4 drawings | - | building | [40, 34, 40] | 0 | 8.8 | 0.881 | 0.898 | 0.429 | 2.19 | 9.97 |
| onion_church | S13 | front,right,back,top | None | building | [40, 36, 34] | 25 | 8.1 | 0.826 | 0.641 | 0.51 | 1.7 | 0.08 |
| onion_church | P13 | front,right,top,back | 1.074 | animal | [37, 33, 40] | 5 | 5.3 | 0.827 | 0.495 | 0.392 | 1.48 | 0.67 |
| onion_church | P13n | front,right,back | 1.074 | animal | [37, 33, 40] | 5 | 5.3 | 0.827 | 0.495 | 0.392 | 1.48 | 0.69 |
| onion_church | P13c | front,right,top,back | 1.074 | building | [37, 33, 40] | 5 | 8.2 | 0.853 | 0.546 | 0.501 | 1.7 | 0.08 |
| panda | v8 | 4 drawings | - | animal | [30, 41, 32] | 0 | 0.0 | 0.921 | 0.542 | 0.565 | 1.36 | 5.77 |
| panda | S13 | front,right,back,top | None | animal | [31, 42, 32] | 2 | 0.0 | 0.911 | 0.497 | 0.599 | 1.31 | 2.55 |
| panda | P13 | front,right,top,back | 1.038 | animal | [31, 43, 32] | 5 | 0.0 | 0.91 | 0.402 | 0.602 | 1.31 | 2.22 |
| panda | P13n | front,right,back | 1.038 | animal | [31, 43, 32] | 5 | 0.0 | 0.909 | 0.402 | 0.598 | 1.33 | 2.21 |
| panda | P13c | front,right,top,back | 1.038 | animal | [31, 43, 32] | 5 | 0.0 | 0.91 | 0.402 | 0.602 | 1.31 | 2.22 |

## Pass/fail vs the pre-registered bar
Numeric columns: err<=15 / match>=v8-.08 / IoU>=v8-.05. Visual = pose/structure read from close-up renders (renders/<s>_variants.png).

| subject | variant | err | d match | d IoU | numeric | visual (pose) | verdict |
|---|---|---|---|---|---|---|---|
| pagoda | P13 | 8% | -0.056 | +0.004 | pass | ok (Qwen side is a clean elevation) | PASS |
| santorini_chapel | P13 | 6% | -0.018 | +0.078 | pass | WRONG POSE: carving side is Qwen's elevated 3/4 view with cast shadow; build gets diagonal slabs | FAIL |
| onion_church | P13 | 5% | -0.054 | -0.037 | pass | WRONG POSE: carving side is Qwen's elevated 3/4 view with ground plane; router flips to animal; domes scatter | FAIL |
| panda | P13 | 5% | -0.011 | +0.037 | pass | ok | PASS |
| pagoda | P13c | 8% | -0.007 | -0.007 | pass | ok | PASS (ablation) |
| santorini_chapel | P13c | 6% | -0.04 | +0.144 | pass | more coherent; blocky, still weak vs v8 (thin .83 vs .98) | PASS (ablation) |
| onion_church | P13c | 5% | -0.028 | +0.072 | pass | domes + body coherent, fuzzy red specks; best of the set | PASS (ablation) |
| panda | P13c | 5% | -0.011 | +0.037 | pass | ok (identical to P13) | PASS (ablation) |

Caveats: thin recall is below v8 for every subject in P13 (pagoda .649 vs .876, santorini .718 vs .976, onion .495 vs .898, panda .402 vs .542; P13c recovers pagoda .859, santorini .83, onion .546). Metrics alone passed all four P13 builds, including the two that visibly have the wrong pose.

## Cross-source depth check (P13)
| subject | estimates | cluster | supported | confidence | right | back |
|---|---|---|---|---|---|---|
| pagoda | {'o5_pagoda.right': 1.0, 'o1_pagoda.right': 1.09, 'o5_pagoda.top': '1.05/0.95'} | rho 1.047 srcs 2 | True | None | o1_pagoda.right (width-anch, rho 1.09, w 0.99) | none agrees (>=0.85) |
| santorini_chapel | {'o5_santorini_chapel.right': 1.39, 'o1_santorini_chapel.right': 0.99, 'o5_santorini_chapel.top': '1.00/1.00'} | rho 0.995 srcs 2 | True | 1.99 | o1_santorini_chapel.right (width-anch, rho 0.99, w 0.91) | none agrees (>=0.85) |
| onion_church | {'o5_onion_church.right': 1.03, 'o1_onion_church.right': 1.04, 'o5_onion_church.top': '0.86/1.17'} | rho 1.074 srcs 2 | True | None | o1_onion_church.right (width-anch, rho 1.04, w 0.95) | o5_onion_church (IoU vs mirrored user front 0.92) |
| panda | {'o5_panda.right': 1.05, 'o1_panda.right': 1.01, 'o5_panda.top': '1.05/0.95'} | rho 1.038 srcs 2 | True | None | o5_panda.right (width-anch, rho 1.05, w 0.99) | o5_panda (IoU vs mirrored user front 0.92) |

Depth consensus worked: all four rho within 6% of v8 (santorini correctly overruled the sheet's right panel at 1.39, which includes the bell tower; Qwen + top agreed ~1.0). The failure is carving-panel choice, not depth.

## Rule weakness found
flat12 (bottom-contour flatness) does not reject Qwen right views that are elevated 3/4 shots with a cast shadow or ground plane: the shadow/ground gives a flat-looking base (santorini, onion church). Fix tried post-hoc as P13c (vote vs carve separation). Needs its own confirmation on fresh subjects before being adopted.

## fal ledger (unit price x outputs; usage API not permitted for this key)
| # | tag | model | cost |
|---|---|---|---|
| 1 | o5_pagoda | fal-ai/nano-banana-2/edit | 0.08 |
| 2 | o5_santorini_chapel | fal-ai/nano-banana-2/edit | 0.08 |
| 3 | o5_onion_church | fal-ai/nano-banana-2/edit | 0.08 |
| 4 | o5_panda | fal-ai/nano-banana-2/edit | 0.08 |
| 5 | o1_pagoda_right | fal-ai/qwen-image-edit-2511-multiple-angles | 0.0367 |
| 6 | o1_santorini_chapel_right | fal-ai/qwen-image-edit-2511-multiple-angles | 0.0367 |
| 7 | o1_onion_church_right | fal-ai/qwen-image-edit-2511-multiple-angles | 0.0367 |
| 8 | o1_panda_right | fal-ai/qwen-image-edit-2511-multiple-angles | 0.0367 |

**Total: 8 calls, $0.4668 of the $0.50 cap, 0 re-asks. LLM spend $0 (buildings offline, panda cached parts; V2_NO_LLM never set).**
