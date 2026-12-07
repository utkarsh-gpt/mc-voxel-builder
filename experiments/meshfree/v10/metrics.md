# Round 10 — front-anchored hybrid (FREE: 0 fal calls, 0 LLM spend; only the 30 round-9 outputs + the original front drawings)

Columns: **match / thin** = vs the original 4 drawings (the baseline's own input), **IoU** = vs Tripo, **aspect err** = max error of W/H and D/H vs the v8-on-original-drawings dims (a drift measure; clamped dims, e.g. bus 13x21x40, make it approximate), **ghost** = a_ghost_grid %.

**Castle ghost is not drift:** v8 on the original castle drawings already has ghost 22.2% (check a fires; the ambiguity is in the drawings), so a ghost of 11–24% on castle builds is the baseline, not a regression.

## Variants
- **o1 / o4 / o4r (v9)**: round-9 builds (o1 front = original, dims height-anchored; o4 front = generated).
- **A4 / A4r (a only)**: that sheet's own panels, front swapped for the ORIGINAL, dims anchored to the original front (W/H) + depth from the sheet's side (width-anchored unless the panel is fit-to-cell).
- **H1 (a+b+c, iteration 1)**: hybrid selection across o4/o4r/o1 panels by consensus (rules in hybrid10.py).
- **H2 (iteration 2)**: H1 + rule 6, added after I saw the H1 renders: reject side/back panels whose baseline is not flat (<50% of columns on the ground line = elevated/3-4 camera). Hn2 = H2 without the top. H22 = post-hoc sensitivity with consensus tolerance 22% instead of 15% (not adopted).

## Results

| subject | build | views used | rho D/W | dims | ref dims | aspect err % | ghost % | match | thin | IoU Tripo | fullness | clean |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| castle | **v8 (original drawings)** | front,right,back,left | – | [38, 31, 40] | [38, 31, 40] | 0 | 22.2 | 0.832 | 0.787 | 0.544 | 1.56 | 0.76 |
| castle | o1 (v9) | front,right,back,top | – | [40, 35, 37] | [38, 31, 40] | 22 | 14.0 | 0.734 | 0.711 | 0.324 | 0.73 | 7.51 |
| castle | o4 (v9) | front,top,right,left | – | [32, 31, 40] | [38, 31, 40] | 19 | 19.5 | 0.722 | 0.355 | 0.687 | 1.13 | 0.54 |
| castle | o4r (v9) | front,top,right | – | [39, 31, 40] | [38, 31, 40] | 3 | 24.2 | 0.764 | 0.414 | 0.714 | 1.23 | 0.48 |
| castle | A4 | front,top,right,left | 1.14 | [35, 31, 40] | [38, 31, 40] | 9 | 15.2 | 0.76 | 0.607 | 0.449 | 0.82 | 0.77 |
| castle | A4r | front,top,right | 1.146 | [35, 31, 40] | [38, 31, 40] | 9 | 15.4 | 0.773 | 0.46 | 0.448 | 0.81 | 0.91 |
| castle | H1 | front,right,top,back | 1.041 | [38, 34, 40] | [38, 31, 40] | 10 | 14.3 | 0.732 | 0.697 | 0.313 | 0.71 | 1.22 |
| castle | Hn1 | front,right,back | 1.041 | [38, 34, 40] | [38, 31, 40] | 10 | 16.1 | 0.736 | 0.691 | 0.332 | 1.0 | 1.12 |
| castle | H2 | front,right,left,top | 1.103 | [36, 32, 40] | [38, 31, 40] | 9 | 11.4 | 0.765 | 0.622 | 0.374 | 0.62 | 1.51 |
| castle | Hn2 | front,right,left | 1.103 | [36, 32, 40] | [38, 31, 40] | 9 | 14.2 | 0.768 | 0.616 | 0.415 | 0.98 | 1.45 |
| tavern | **v8 (original drawings)** | front,right,back,left | – | [40, 38, 38] | [40, 38, 38] | 0 | 4.8 | 0.95 | 0.815 | 0.663 | 1.38 | 2.04 |
| tavern | o1 (v9) | front,right,back | – | [40, 38, 28] | [40, 38, 38] | 36 | 0.0 | 0.834 | 0.318 | 0.561 | 1.32 | 0.01 |
| tavern | o4 (v9) | front,back,top,right | – | [40, 46, 38] | [40, 38, 38] | 21 | 0.0 | 0.76 | 0.263 | 0.585 | 1.69 | 1.49 |
| tavern | o4r (v9) | front,top,right | – | [39, 50, 40] | [40, 38, 38] | 35 | 0.0 | 0.764 | 0.224 | 0.598 | 1.73 | -0.19 |
| tavern | A4 | front,back,top,right | 0.896 | [40, 37, 36] | [40, 38, 38] | 3 | 0.0 | 0.759 | 0.302 | 0.618 | 1.61 | 0.02 |
| tavern | A4r | front,top,right | 0.919 | [40, 37, 37] | [40, 38, 38] | 3 | 0.0 | 0.843 | 0.288 | 0.65 | 1.56 | 0.06 |
| tavern | H1 | front,right,left,top,back | 0.918 | [40, 37, 37] | [40, 38, 38] | 3 | 0.0 | 0.816 | 0.285 | 0.63 | 1.43 | 0.21 |
| tavern | Hn1 | front,right,left,back | 0.918 | [40, 37, 37] | [40, 38, 38] | 3 | 0.0 | 0.816 | 0.285 | 0.622 | 1.47 | 0.64 |
| tavern | H22v1 | front,right,left,top,back | 0.847 | [40, 37, 34] | [40, 38, 38] | 9 | 0.0 | 0.831 | 0.37 | 0.606 | 1.44 | -0.11 |
| tavern | H2 | front,right,left,top,back | 0.918 | [40, 37, 37] | [40, 38, 38] | 3 | 0.0 | 0.816 | 0.286 | 0.629 | 1.43 | 0.19 |
| tavern | Hn2 | front,right,left,back | 0.918 | [40, 37, 37] | [40, 38, 38] | 3 | 0.0 | 0.816 | 0.286 | 0.621 | 1.47 | 0.7 |
| tavern | H22_2 | front,right,left,top,back | 0.875 | [40, 37, 35] | [40, 38, 38] | 6 | 0.0 | 0.824 | 0.369 | 0.633 | 1.43 | 0.3 |
| fox | **v8 (original drawings)** | front,right,back,left | – | [28, 44, 31] | [28, 44, 31] | 0 | 0.2 | 0.932 | 0.861 | 0.52 | 1.19 | 3.94 |
| fox | o1 (v9) | front,right,back,top | – | [28, 44, 25] | [28, 44, 31] | 24 | 0.0 | 0.843 | 0.677 | 0.496 | 1.13 | 6.92 |
| fox | o4 (v9) | front,back,top,right,left | – | [17, 27, 32] | [28, 44, 31] | 68 | 0.9 | 0.736 | 0.72 | 0.412 | 1.01 | 4.0 |
| fox | A4 | front,back,top,right,left | 1.689 | [19, 29, 32] | [28, 44, 31] | 57 | 0.0 | 0.736 | 0.581 | 0.404 | 1.02 | 4.39 |
| fox | H1 | front,right,top,back | 0.937 | [28, 44, 27] | [28, 44, 31] | 15 | 0.0 | 0.844 | 0.672 | 0.495 | 1.13 | 6.0 |
| fox | Hn1 | front,right,back | 0.937 | [28, 44, 27] | [28, 44, 31] | 15 | 0.1 | 0.85 | 0.651 | 0.512 | 1.2 | 5.64 |
| fox | H2 | front,right,top | 0.937 | [28, 44, 27] | [28, 44, 31] | 15 | 0.0 | 0.845 | 0.699 | 0.492 | 1.13 | 5.78 |
| fox | Hn2 | front,right | 0.937 | [28, 44, 27] | [28, 44, 31] | 15 | 0.1 | 0.848 | 0.682 | 0.505 | 1.22 | 5.53 |
| bus | **v8 (original drawings)** | front,right,back,left | – | [13, 21, 40] | [13, 21, 40] | 0 | 1.2 | 0.948 | 0.775 | 0.536 | 1.84 | 0.2 |
| bus | o1 (v9) | front,right,back | – | [20, 31, 40] | [13, 21, 40] | 48 | 0.6 | 0.937 | 0.626 | 0.533 | 1.88 | 0.1 |
| bus | o4 (v9) | front,back,top,right,left | – | [15, 26, 40] | [13, 21, 40] | 24 | 0.3 | 0.93 | 0.769 | 0.553 | 1.83 | 0.18 |
| bus | A4 | front,back,top,right,left | 2.351 | [17, 26, 40] | [13, 21, 40] | 24 | 0.5 | 0.927 | 0.785 | 0.502 | 2.08 | 0.04 |
| bus | H1 | front,right,back | 1.743 | [23, 35, 40] | [13, 21, 40] | 67 | 1.0 | 0.937 | 0.689 | 0.531 | 1.89 | -0.03 |
| bus | Hn1 | front,right,back | 1.743 | [23, 35, 40] | [13, 21, 40] | 67 | 1.0 | 0.937 | 0.689 | 0.531 | 1.89 | -0.03 |
| bus | H22v1 | front,right,top,back | 2.644 | [15, 23, 40] | [13, 21, 40] | 10 | 0.5 | 0.946 | 0.684 | 0.542 | 1.83 | -0.01 |
| bus | H2 | front,right,back | 1.743 | [23, 35, 40] | [13, 21, 40] | 67 | 1.0 | 0.937 | 0.689 | 0.531 | 1.89 | -0.03 |
| bus | Hn2 | front,right,back | 1.743 | [23, 35, 40] | [13, 21, 40] | 67 | 1.0 | 0.937 | 0.689 | 0.531 | 1.89 | -0.03 |
| bus | H22_2 | front,right,back | 1.743 | [23, 35, 40] | [13, 21, 40] | 67 | 1.0 | 0.937 | 0.689 | 0.531 | 1.89 | -0.03 |

## Hybrid selection log (H2; default tolerance 15%)

**castle** (orig front aspect 1.136, consensus rho 1.102673542350425, supported=True, cluster ['o4_castle.right:1.14', 'o4r_castle.right:1.15', 'o4_castle.top:1.02', 'o1_castle.top:1.14', 'o4r_castle.top(rot):1.04'])  
- right: o4r_castle.right (height-anch (fit-to-cell), rh 1.00, w 0.71); left: o4_castle.right (IoU 0.93 with right); top: o1_castle.top (rho 1.14); back: dropped: no back panel agrees with the original front (>=0.85)  
- back candidates ['o1_castle:0.85']; panels rejected as not-an-elevation: ['o1_castle.right flat 0.23', 'o1_castle.back flat 0.23']

**tavern** (orig front aspect 1.076, consensus rho 0.917997010788707, supported=True, cluster ['o4_tavern.right:0.90', 'o4r_tavern.right:0.92', 'o4r_tavern.top:0.94'])  
- right: o4_tavern.right (width-anch, rh 0.92, w 0.72); left: o4r_tavern.right (IoU 0.97 with right); top: o4r_tavern.top (rho 0.94); back: o1_tavern (IoU vs mirrored original front 0.92)  
- back candidates ['o1_tavern:0.92', 'o4_tavern:0.83']; panels rejected as not-an-elevation: ['o1_tavern.right flat 0.41']

**fox** (orig front aspect 0.643, consensus rho 0.9370076877236607, supported=True, cluster ['o1_fox.right:0.89', 'o1_fox.top:1.00'])  
- right: o1_fox.right (width-anch, rh 1.01, w 0.98); left: none; top: o1_fox.top (rho 1.00); back: dropped: no back panel agrees with the original front (>=0.85)  
- back candidates ['o1_fox:0.94', 'o4_fox:0.84']; panels rejected as not-an-elevation: ['o1_fox.back flat 0.45']

**bus** (orig front aspect 0.652, consensus rho 1.7428571428571429, supported=False, cluster ['o1_bus.right:1.74'])  
- right: o1_bus.right (width-anch, rh 0.87, w 0.79); left: none; top: dropped: no top agrees with the consensus depth ratio (o4_bus 0.35/2.86); back: o1_bus (IoU vs mirrored original front 0.92)  
- back candidates ['o1_bus:0.92', 'o4_bus:0.84']; panels rejected as not-an-elevation: ['o4_bus.right flat 0.23', 'o4_bus.left flat 0.26', 'o4_bus.back flat 0.49']

## Per-panel registration diagnostics (diag10.json)
rh = panel height / its sheet's front panel height; aspect = w/h of the silhouette; iou_front = gen front vs original front (bbox-normalised); iou_mirror = gen back vs mirrored original front.

| sheet | panel | rh | aspect | IoU vs orig front / mirrored front | aspect ratio vs orig |
|---|---|---|---|---|---|
| o1_castle | front | 1.0 | 1.136 | 0.997 | 1.001 |
| o1_castle | right | 0.991 | 1.043 | – | – |
| o1_castle | back | 1.002 | 1.129 | 0.851 | 0.994 |
| o1_castle | top | 1.05 | 0.876 | – | – |
| o4_castle | front | 1.0 | 1.031 | 0.604 | 0.908 |
| o4_castle | top | 1.021 | 0.982 | – | – |
| o4_castle | right | 0.896 | 1.295 | – | – |
| o4_castle | left | 0.896 | 1.295 | – | – |
| o4r_castle | front | 1.0 | 1.258 | 0.709 | 1.108 |
| o4r_castle | top | 1.129 | 1.039 | – | – |
| o4r_castle | right | 1.0 | 1.302 | – | – |
| o1_tavern | front | 1.0 | 1.076 | 0.999 | 1.0 |
| o1_tavern | right | 1.112 | 0.738 | – | – |
| o1_tavern | back | 1.049 | 1.042 | 0.923 | 0.969 |
| o4_tavern | front | 1.0 | 0.858 | 0.828 | 0.797 |
| o4_tavern | back | 1.0 | 0.899 | 0.832 | 0.836 |
| o4_tavern | top | 0.709 | 1.327 | – | – |
| o4_tavern | right | 0.919 | 0.836 | – | – |
| o4r_tavern | front | 1.0 | 0.792 | 0.796 | 0.736 |
| o4r_tavern | top | 0.819 | 1.061 | – | – |
| o4r_tavern | right | 0.906 | 0.804 | – | – |
| o1_fox | front | 1.0 | 0.643 | 0.996 | 1.0 |
| o1_fox | right | 1.015 | 0.561 | – | – |
| o1_fox | back | 1.008 | 0.641 | 0.941 | 0.998 |
| o1_fox | top | 0.643 | 0.996 | – | – |
| o4_fox | front | 1.0 | 0.615 | 0.837 | 0.957 |
| o4_fox | back | 1.003 | 0.61 | 0.838 | 0.949 |
| o4_fox | top | 0.907 | 0.628 | – | – |
| o4_fox | right | 0.887 | 1.172 | – | – |
| o4_fox | left | 0.887 | 1.168 | – | – |
| o1_bus | front | 1.0 | 0.653 | 0.998 | 1.001 |
| o1_bus | right | 0.869 | 1.31 | – | – |
| o1_bus | back | 1.003 | 0.642 | 0.915 | 0.985 |
| o4_bus | front | 1.0 | 0.62 | 0.912 | 0.95 |
| o4_bus | back | 1.0 | 0.556 | 0.842 | 0.853 |
| o4_bus | top | 0.383 | 2.857 | – | – |
| o4_bus | right | 0.729 | 1.534 | – | – |
| o4_bus | left | 0.729 | 1.545 | – | – |

Original front aspects (W/H): castle 1.136, tavern 1.076, fox 0.643, bus 0.652

Baseline flatness (share of columns on the ground line): original castle front 0.23 (the user's castle 'front' is itself an elevated view), tavern 0.94, fox 0.59, bus 0.73; o4 castle elevations 0.94–1.0; o4 bus 0.21–0.49 (wheels); o1 castle 0.23, o1 tavern right 0.41.

Fox/tavern/bus/castle depth-ratio estimates rho = D/W per panel are in est10.py output; v8 reference rho: castle 1.05, tavern 0.95, fox 1.11, bus 3.08.

## Spend
fal calls: 0. LLM calls: 0 (builds with `llm: true` read cached Sonnet parts; no new files in v2/cache or v4/cache parts). Round-9 ledger total unchanged: $1.3988.