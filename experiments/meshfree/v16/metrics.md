# Round 16 metrics (FREE: no fal, no LLM calls, cached parts only)

Variants: P14 = round-14 NB2-sheet route (base). N16 = P14 + silhouette-consistent thin-aware block grid (SC) + hull-supported tip keeping (TIPS) + animal plain-hull thin override (ATH), rescue stages kept. N16x = N16 without the thin rescue stages. SC/TIPS/ATH = one component alone.

thin_fair = thin recall in the pipeline frame vs the panels the model was built from (fair metric). match_own = silhouette match vs own panels. thin_orig/match_orig = vs the original 4 drawings (v8's inputs). iou = vs Tripo. clean = cleanliness score (lower = cleaner).

## Means over 8 subjects

| variant | thin_fair | match_own | thin_orig | match_orig | IoU Tripo | clean | protrusion % | glass | creaking |
|---|---|---|---|---|---|---|---|---|---|
| P14 | 0.842 | 0.941 | 0.615 | 0.840 | 0.552 | 1.31 | 0.09 | 0 | 0 |
| N16 | 0.883 | 0.958 | 0.601 | 0.844 | 0.545 | 1.55 | 0.08 | 0 | 0 |
| N16x | 0.897 | 0.950 | 0.589 | 0.844 | 0.545 | 1.09 | 0.09 | 0 | 0 |
| SC | 0.881 | 0.958 | 0.599 | 0.844 | 0.545 | 1.51 | 0.07 | 0 | 0 |
| TIPS | 0.845 | 0.946 | 0.621 | 0.845 | 0.552 | 1.36 | 0.09 | 0 | 0 |
| ATH | 0.843 | 0.941 | 0.616 | 0.840 | 0.552 | 1.32 | 0.10 | 0 | 0 |
| v8 (orig drawings; its thin is vs orig) | 0.816 | 0.899 | - | - | 0.531 | 3.16 | | | |

## Per subject (N16 vs P14 vs v8)

| subject | dims N16 | thin_fair N16 / P14 | match_own N16 / P14 | IoU N16 / P14 / v8 | clean N16 / P14 / v8 | frag blocks dropped N16 / P14 |
|---|---|---|---|---|---|---|
| castle | [38, 31, 40] | 0.825 / 0.785 | 0.909 / 0.908 | 0.629 / 0.644 / 0.544 | 0.96 / 0.63 / 0.76 | 31 / 31 |
| tavern | [40, 37, 33] | 0.991 / 0.968 | 0.986 / 0.987 | 0.601 / 0.6 / 0.663 | 0.36 / 0.41 / 2.04 | 0 / 0 |
| fox | [20, 32, 32] | 0.942 / 0.931 | 0.957 / 0.942 | 0.413 / 0.416 / 0.52 | 3.76 / 3.1 / 3.94 | 13 / 10 |
| bus | [14, 21, 40] | 0.823 / 0.823 | 0.973 / 0.976 | 0.535 / 0.54 / 0.536 | 0.0 / 0.19 / 0.2 | 0 / 0 |
| pagoda | [37, 64, 36] | 0.905 / 0.858 | 0.973 / 0.942 | 0.638 / 0.64 / 0.639 | 6.03 / 6.01 / 1.96 | 0 / 2 |
| santorini_chapel | [34, 30, 40] | 0.896 / 0.807 | 0.944 / 0.855 | 0.472 / 0.481 / 0.355 | -0.22 / -0.19 / 0.66 | 0 / 0 |
| onion_church | [40, 35, 33] | 0.846 / 0.815 | 0.959 / 0.963 | 0.489 / 0.499 / 0.429 | -1.54 / -1.41 / 9.97 | 0 / 1 |
| panda | [30, 42, 32] | 0.84 / 0.746 | 0.96 / 0.955 | 0.587 / 0.595 / 0.565 | 3.04 / 1.78 / 5.77 | 0 / 16 |

## Per subject thin_fair, all variants

| subject | P14 | N16 | N16x | SC | TIPS | ATH |
|---|---|---|---|---|---|---|
| castle | 0.785 | 0.825 | 0.952 | 0.825 | 0.785 | 0.785 |
| tavern | 0.968 | 0.991 | 0.991 | 0.991 | 0.968 | 0.968 |
| fox | 0.931 | 0.942 | 0.931 | 0.934 | 0.931 | 0.944 |
| bus | 0.823 | 0.823 | 0.823 | 0.823 | 0.823 | 0.823 |
| pagoda | 0.858 | 0.905 | 0.902 | 0.898 | 0.874 | 0.858 |
| santorini_chapel | 0.807 | 0.896 | 0.89 | 0.896 | 0.807 | 0.807 |
| onion_church | 0.815 | 0.846 | 0.846 | 0.838 | 0.823 | 0.815 |
| panda | 0.746 | 0.84 | 0.84 | 0.84 | 0.751 | 0.746 |

## Shape vs colour (fox, tavern) - vs the ORIGINAL drawings

Every shape recoloured with every colour source (nearest surface voxel, normalised bbox). IoU = block silhouette IoU (shape only). dE = mean Lab dE76 of the first visible block vs the drawing, on cells where both exist (colour only). Columns: all 4 views / front only (the shared user drawing).

| subject | shape | colour | IoU all | dE all | IoU front | dE front |
|---|---|---|---|---|---|---|
| fox | v8 | v8 | 0.934 | 20.4 | 0.964 | 23.0 |
| fox | v8 | P14 | 0.934 | 22.3 | 0.964 | 23.1 |
| fox | v8 | Tripo | 0.934 | 38.4 | 0.964 | 39.3 |
| fox | P14 | v8 | 0.776 | 19.2 | 0.956 | 22.4 |
| fox | P14 | P14 | 0.776 | 19.0 | 0.956 | 22.1 |
| fox | P14 | Tripo | 0.776 | 37.1 | 0.956 | 38.7 |
| fox | N16 | v8 | 0.77 | 19.1 | 0.965 | 22.2 |
| fox | N16 | P14 | 0.77 | 19.0 | 0.965 | 22.6 |
| fox | N16 | Tripo | 0.77 | 36.8 | 0.965 | 38.3 |
| fox | Tripo | v8 | 0.684 | 21.7 | 0.665 | 27.8 |
| fox | Tripo | P14 | 0.684 | 21.5 | 0.665 | 25.9 |
| fox | Tripo | Tripo | 0.684 | 36.6 | 0.665 | 35.1 |
| tavern | v8 | v8 | 0.95 | 22.0 | 0.896 | 18.9 |
| tavern | v8 | P14 | 0.95 | 24.5 | 0.896 | 17.9 |
| tavern | v8 | Tripo | 0.95 | 35.4 | 0.896 | 31.7 |
| tavern | P14 | v8 | 0.839 | 24.6 | 0.981 | 22.7 |
| tavern | P14 | P14 | 0.839 | 23.4 | 0.981 | 16.3 |
| tavern | P14 | Tripo | 0.839 | 34.5 | 0.981 | 33.5 |
| tavern | N16 | v8 | 0.84 | 24.6 | 0.981 | 22.7 |
| tavern | N16 | P14 | 0.84 | 23.5 | 0.981 | 16.5 |
| tavern | N16 | Tripo | 0.84 | 34.6 | 0.981 | 33.5 |
| tavern | Tripo | v8 | 0.798 | 24.8 | 0.902 | 28.7 |
| tavern | Tripo | P14 | 0.798 | 23.5 | 0.902 | 17.1 |
| tavern | Tripo | Tripo | 0.798 | 35.5 | 0.902 | 36.6 |

How different the two colourings look on the same shape (mean dE between v8-colour and P14-colour; mean L*):

- fox, v8 shape: dE between colourings 5.0; L* v8 colours 58.8, P14 colours 60.7
- fox, P14 shape: dE between colourings 3.2; L* v8 colours 60.8, P14 colours 61.2
- tavern, v8 shape: dE between colourings 21.2; L* v8 colours 60.1, P14 colours 54.9
- tavern, P14 shape: dE between colourings 21.7; L* v8 colours 60.5, P14 colours 54.2

Tripo colour rows are a reference only: Tripo's baked texture is lighter and its axes do not line up exactly (dE 33-39 on any shape).
