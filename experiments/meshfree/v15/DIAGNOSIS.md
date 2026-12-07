# Round 15 — DIAGNOSIS: where do thin shapes / fine detail get lost? (FREE: no fal, no new LLM)

Harness: `h15.py` (v8 build with every pre-block stage traced; per-stage thin recall vs the views that actually went in), `trace15.py`, `frame15.py`, `cat15.py`, `diag15.py`, `panels15.py`, `perfect15.py`, `hullbound15.py`, `ablate15.py`, `strips15.py`, `overview15.py`; results JSON next to them.

Thin recall = the repo's metric (share of drawing structures narrower than ~3 blocks covered by the model's projection). NB: the thin set is dominated by *tips and sharp corners* (roof peaks, spires, chimney tops, ear tips, finials) because a 3-block opening removes every pointed end; see strips/.

## TL;DR
- **It is mostly the process (and the metric), not the sheets.** Against the panels a model was *built from*, the sheet route (P14) reproduces thin features as well as v8 does on its own drawings (pipeline-frame mean .84 vs .79). The big thin-recall gap of rounds 11-14 comes from scoring a model built from NB2 right/back panels against the *original* drawings: different drawings (NB2 panels cover only ~40% of the originals' thin pixels, silhouette IoU .63-.97).
- The pipeline itself loses ~15-20% of thin pixels on *any* input (v8 drawings, NB2 sheets, even perfect Tripo orthographic renders): sub-block features (~5%), supported-but-lost (~6%), no ray support / view disagreement (~7%). It only gets that far because a chain of rescue stages repairs a base grid that systematically erodes thin parts.
- The bigger limit is the representation: a silhouette-only 4-view hull of a *perfect* Tripo model has IoU .47-.85 vs Tripo (mean 0.702); the pipeline from perfect views gets 0.529.

## 1. Is it the sheets? Own-panel vs original-drawing scoring (P14 final model)

| subject | v8 thin vs its drawings | P14 thin vs ORIGINAL drawings | P14 thin vs the panels it was BUILT from | v8 model thin vs P14's panels |
|---|---|---|---|---|
| castle | 0.787 | 0.494 | 0.62 | 0.647 |
| tavern | 0.815 | 0.371 | 0.968 | 0.549 |
| fox | 0.861 | 0.62 | 0.931 | 0.705 |
| bus | 0.775 | 0.699 | 0.823 | 0.936 |
| pagoda | 0.876 | 0.815 | 0.885 | 0.84 |
| santorini_chapel | 0.976 | 0.844 | 0.773 | 0.781 |
| onion_church | 0.898 | 0.557 | 0.815 | 0.876 |
| panda | 0.542 | 0.519 | 0.746 | 0.729 |
| **mean** | 0.816 | 0.615 | 0.82 | 0.758 |

Symmetry check: the v8 model, which scores 0.816 on its drawings, scores only 0.758 on the NB2 panels. Two sets of drawings of the same object disagree on thin features, so whichever model was not built from them 'loses' them. Thin recall vs original drawings is a poor yardstick for the sheet route.

## 2. Do the NB2 panels contain thin features at usable pixel width?
Yes. Panels are 7-17 px per block (a 0.5-block feature = 3.5-8 px), and the share of silhouette area that is thin is similar to the originals (pagoda .056 vs .059, onion .054 vs .043, fox .056 vs .025, panda equal) except tavern (.015 vs .065) and castle (.017 vs .026). What differs is *where*: the panel covers only .00-.84 (median ~.4) of the original drawing's thin px.

| subject view | thin share orig / panel | panel covers orig thin | orig covers panel thin | silhouette IoU | px/block panel (orig) |
|---|---|---|---|---|---|
| castle_right | 0.026 / 0.017 | 0.175 | 0.622 | 0.784 | 9.4 (11.2) |
| tavern_right | 0.065 / 0.015 | 0.296 | 0.337 | 0.768 | 8.0 (7.5) |
| tavern_back | 0.013 / 0.004 | 0.588 | 0.433 | 0.845 | 9.2 (8.1) |
| fox_right | 0.025 / 0.056 | 0.28 | 0.53 | 0.632 | 9.3 (16.0) |
| bus_right | 0.001 / 0.0 | 0.5 | 0.0 | 0.973 | 15.0 (21.0) |
| bus_back | 0.002 / 0.013 | 0.0 | 1.0 | 0.875 | 16.9 (18.5) |
| pagoda_right | 0.059 / 0.056 | 0.841 | 0.876 | 0.951 | 7.0 (8.0) |
| santorini_chapel_right | 0.004 / 0.006 | 0.0 | 0.172 | 0.661 | 11.5 (12.9) |
| onion_church_right | 0.043 / 0.054 | 0.337 | 0.844 | 0.764 | 9.7 (14.6) |
| onion_church_back | 0.047 / 0.045 | 0.71 | 0.817 | 0.927 | 10.4 (14.6) |
| panda_right | 0.006 / 0.006 | 0.403 | 0.859 | 0.917 | 8.3 (12.2) |
| panda_back | 0.008 / 0.007 | 0.504 | 0.891 | 0.932 | 8.7 (12.2) |

## 3. Stage-by-stage thin recall (vs the views each build used; mean of 8 subjects; per-subject below)
Repo metric (projection bbox-cropped). Stage 1-3 are subvoxel (R=3), 4+ block grid.

| stage | P14 mean | v8 mean | note |
|---|---|---|---|
| 1 hull = AND of silhouettes (subvoxel) | 0.861 | 0.807 | AND of silhouettes: loses where views disagree (v8 tavern .64, bus .70; animals' superellipse prior: panda .52-.65) |
| 2 + see-through hole carve | 0.861 | 0.807 | no effect |
| 3 + depth carve (DA2) | 0.703 | 0.774 | big transient loss (fox .96->.61, castle .98->.58) but REPAIRED later: final recall identical with depth carve OFF/default/thin-protected (section 6) |
| 4 blocks: mean>=.5 of R^3 (no completion) | 0.779 | 0.76 | subvoxel->block, block needs >=50% fill: erodes tips/edges |
| 5 blocks + silhouette completion (to_blocks) | 0.819 | 0.829 | main repair: one block per uncovered silhouette cell with >=35% coverage; cannot make features narrower than .35 block |
| 6 stage 'base' (carve+depth blocks) | 0.746 | 0.724 | reference 'base' blocks (carve+depth, before completion) |
| 7 shapes (gated LLM / trim) | 0.772 | 0.695 | gated LLM shapes / trim: can drop thin (v8 castle .98->.76) |
| 8 thin add-back + thin fill | 0.836 | 0.841 | thin add-back + thin fill: second repair; gated fill offered 0-4 kept 0 |
| 9 fragment removal (final geometry) | 0.82 | 0.816 | fragment removal = final geometry: castle -.13/-.14 (detached tower tips) |

Per subject (P14 | v8): hull / +depth / blocks.5 / +completion / thin / final

| subject | P14 | v8 |
|---|---|---|
| castle | 0.981 / 0.578 / 0.822 / 0.62 / 0.748 / 0.62 | 0.971 / 0.971 / 0.893 / 0.848 / 0.929 / 0.787 |
| tavern | 0.896 / 0.851 / 0.907 / 0.968 / 0.968 / 0.968 | 0.644 / 0.751 / 0.816 / 0.815 / 0.815 / 0.815 |
| fox | 0.969 / 0.83 / 0.839 / 0.927 / 0.931 / 0.931 | 0.959 / 0.608 / 0.78 / 0.861 / 0.861 / 0.861 |
| bus | 0.807 / 0.807 / 0.824 / 0.823 / 0.823 / 0.823 | 0.697 / 0.722 / 0.5 / 0.775 / 0.775 / 0.775 |
| pagoda | 0.955 / 0.814 / 0.818 / 0.871 / 0.871 / 0.885 | 0.859 / 0.815 / 0.756 / 0.879 / 0.879 / 0.876 |
| santorini_chapel | 0.899 / 0.792 / 0.819 / 0.773 / 0.773 / 0.773 | 0.987 / 0.968 / 0.979 / 0.976 / 0.976 / 0.976 |
| onion_church | 0.731 / 0.551 / 0.746 / 0.82 / 0.823 / 0.815 | 0.822 / 0.793 / 0.845 / 0.886 / 0.898 / 0.898 |
| panda | 0.653 / 0.402 / 0.457 / 0.751 / 0.751 / 0.746 | 0.52 / 0.567 / 0.511 / 0.593 / 0.593 / 0.542 |

## 4. Pipeline-frame view (no bbox crop): base / thin / final, and a metric artefact
In the pipeline frame each mask is stretched onto the (H x W|D) grid exactly as view_masks does; the repo's metric instead crops the model projection to its own bbox. They agree when the projection fills the frame and diverge by up to .15 when a tip is missing at an extremity (v8 castle .79 repo vs .67 frame; P14 castle .62 vs .79).

| subject | P14 base | P14 thin | P14 final (frame) | P14 final (repo metric) | v8 base | v8 final (frame) | v8 final (repo) |
|---|---|---|---|---|---|---|---|
| castle | 0.649 | 0.913 | 0.785 | 0.62 | 0.897 | 0.669 | 0.787 |
| tavern | 0.67 | 0.968 | 0.968 | 0.968 | 0.285 | 0.815 | 0.815 |
| fox | 0.58 | 0.931 | 0.931 | 0.931 | 0.404 | 0.861 | 0.861 |
| bus | 0.496 | 0.823 | 0.823 | 0.823 | 0.416 | 0.775 | 0.775 |
| pagoda | 0.735 | 0.871 | 0.858 | 0.885 | 0.647 | 0.876 | 0.876 |
| santorini_chapel | 0.436 | 0.807 | 0.807 | 0.773 | 0.879 | 0.931 | 0.976 |
| onion_church | 0.501 | 0.823 | 0.815 | 0.815 | 0.603 | 0.824 | 0.898 |
| panda | 0.527 | 0.751 | 0.746 | 0.746 | 0.361 | 0.542 | 0.542 |
| **mean** | 0.574 | 0.861 | 0.842 | 0.82 | 0.561 | 0.787 | 0.816 |

## 5. Where the thin pixels still missing in the FINAL model went (share of all thin px, pipeline frame)
sub-block = silhouette cell coverage < .35 (feature narrower than .35 block, cannot be a block); no ray support = cell is silhouette but no hull voxel on its ray (views disagree / animal prior); lost = silhouette cell AND hull support exists, but absent in the final (quantization, gate, fragment drop).

| subject | P14 covered | sub-block | no ray support | lost despite support | v8 covered | sub-block | no support | lost |
|---|---|---|---|---|---|---|---|---|
| castle | 0.785 | 0.045 | 0.0 | 0.17 | 0.669 | 0.072 | 0.0 | 0.259 |
| tavern | 0.968 | 0.032 | 0.0 | 0.0 | 0.815 | 0.027 | 0.151 | 0.007 |
| fox | 0.931 | 0.061 | 0.0 | 0.008 | 0.861 | 0.044 | 0.0 | 0.094 |
| bus | 0.823 | 0.0 | 0.177 | 0.0 | 0.775 | 0.0 | 0.069 | 0.156 |
| pagoda | 0.858 | 0.073 | 0.0 | 0.069 | 0.876 | 0.062 | 0.032 | 0.03 |
| santorini_chapel | 0.807 | 0.098 | 0.0 | 0.095 | 0.931 | 0.045 | 0.0 | 0.025 |
| onion_church | 0.815 | 0.068 | 0.099 | 0.018 | 0.824 | 0.084 | 0.039 | 0.053 |
| panda | 0.746 | 0.034 | 0.12 | 0.101 | 0.542 | 0.034 | 0.301 | 0.123 |
| **mean** | 0.842 | 0.051 | 0.05 | 0.058 | 0.787 | 0.046 | 0.074 | 0.093 |

## 6. Depth carve is NOT the culprit (ablation, P14 inputs)

| subject | thin(frame) default | depth OFF | depth thin-protected | IoU Tripo default / off / protect | clean default / off / protect |
|---|---|---|---|---|---|
| castle | 0.785 | 0.785 | 0.785 | 0.644 / 0.644 / 0.644 | 0.63 / 0.61 / 0.63 |
| tavern | 0.968 | 0.968 | 0.968 | 0.6 / 0.592 / 0.599 | 0.41 / 0.02 / 0.37 |
| fox | 0.931 | 0.931 | 0.931 | 0.416 / 0.415 / 0.416 | 3.1 / 2.49 / 3.1 |
| bus | 0.823 | 0.823 | 0.823 | 0.54 / 0.539 / 0.54 | 0.19 / 0.07 / 0.17 |
| pagoda | 0.858 | 0.857 | 0.864 | 0.64 / 0.629 / 0.641 | 6.01 / 5.0 / 5.88 |
| santorini_chapel | 0.807 | 0.801 | 0.807 | 0.481 / 0.468 / 0.481 | -0.19 / -0.23 / -0.19 |
| onion_church | 0.815 | 0.812 | 0.794 | 0.499 / 0.493 / 0.498 | -1.41 / -1.34 / -1.38 |
| panda | 0.746 | 0.746 | 0.746 | 0.595 / 0.595 / 0.595 | 1.78 / 1.8 / 1.78 |

Final thin results are the same with the depth carve removed: the later rescue stages undo it either way. It only changes surface relief (IoU and cleanliness move by small amounts).

## 7. Controlled input test: PERFECT orthographic views rendered from each Tripo reference (4 consistent views, white background, 14 px per Tripo voxel)

| subject | Tripo grid | pipeline dims | thin(frame) default | thin20 fix | IoU vs Tripo | 4-view visual-hull IoU bound (at Tripo res) | +top bound |
|---|---|---|---|---|---|---|---|
| castle | [50, 39, 50] | [40, 30, 40] | 0.742 | 0.765 | 0.64 | 0.666 | 0.8 |
| tavern | [20, 17, 19] | [40, 27, 29] | 0.924 | 0.934 | 0.583 | 0.759 | 0.846 |
| fox | [30, 43, 33] | [37, 56, 40] | 0.876 | 0.891 | 0.577 | 0.707 | 0.776 |
| bus | [18, 10, 8] | [40, 25, 19] | 0.972 | 0.972 | 0.537 | 0.796 | 0.832 |
| pagoda | [16, 26, 15] | [35, 64, 36] | 0.857 | 0.857 | 0.579 | 0.845 | 0.855 |
| santorini_chapel | [12, 9, 11] | [40, 33, 33] | 0.991 | 0.991 | 0.371 | 0.691 | 0.781 |
| onion_church | [42, 37, 42] | [37, 34, 40] | 0.864 | 0.911 | 0.383 | 0.472 | 0.473 |
| panda | [34, 42, 34] | [39, 53, 40] | 0.838 | 0.85 | 0.564 | 0.682 | 0.759 |
| **mean** | | | 0.883 | 0.896 | 0.529 | 0.702 | 0.765 |

With perfect, mutually consistent views the pipeline still reaches only .74-.99 thin recall and IoU .37-.64: the same band as the sheet route and v8. So the ceiling is the process/representation, not the sheets. (IoU vs Tripo is partly capped by resampling to Tripo's coarse grid; the hull bound is computed at Tripo resolution.)

## 8. General fix prototypes (P14 inputs, all 8 subjects)
- `rescue`: enable the existing cleanliness-gated fragment rescue (THR rescue_fragments=True)
- `cell20`/`cell25`: silhouette-completion cell coverage .35 -> .20/.25 everywhere
- `thin20`/`thin15`: completion coverage .20/.15 ONLY for cells that are thin at block level (cells removed by a 3x3-block opening); thick edges stay at .35
- `off`/`protect`: depth carve off / thin rays exempt from it

| variant | mean thin(frame) | mean match(own) | mean match(orig) | mean thin(orig) | mean IoU Tripo | mean clean (lower=cleaner) | worst clean delta |
|---|---|---|---|---|---|---|---|
| default | 0.842 | 0.941 | 0.84 | 0.615 | 0.552 | 1.315 | +0.00 |
| rescue | 0.843 | 0.942 | 0.839 | 0.615 | 0.552 | 1.304 | +0.00 |
| cell25 | 0.882 | 0.932 | 0.845 | 0.647 | 0.55 | 1.405 | +0.18 |
| cell20 | 0.893 | 0.936 | 0.843 | 0.637 | 0.55 | 1.436 | +0.28 |
| thin20 | 0.871 | 0.954 | 0.845 | 0.599 | 0.551 | 1.335 | +0.10 |
| thin15 | 0.87 | 0.954 | 0.843 | 0.582 | 0.551 | 1.339 | +0.10 |
| off | 0.84 | 0.942 | 0.84 | 0.61 | 0.547 | 1.052 | +0.07 |
| protect | 0.84 | 0.941 | 0.84 | 0.613 | 0.552 | 1.295 | +0.03 |

Per subject, thin20 vs default (thin(frame) / match(own) / clean): castle 0.785->0.825 / 0.908->0.906 / 0.63->0.64; tavern 0.968->0.991 / 0.987->0.986 / 0.41->0.42; fox 0.931->0.946 / 0.942->0.939 / 3.1->3.2; bus 0.823->0.823 / 0.976->0.973 / 0.19->0.22; pagoda 0.858->0.899 / 0.942->0.974 / 6.01->6.02; santorini_chapel 0.807->0.896 / 0.855->0.944 / -0.19->-0.19; onion_church 0.815->0.838 / 0.963->0.959 / -1.41->-1.41; panda 0.746->0.746 / 0.955->0.955 / 1.78->1.78

Visual verdict (overview.png, renders/*_fix.png): thin20 looks almost identical to P14. Slightly crisper finials (pagoda, santorini, fox tail curl); no new spiky debris on 7 of 8; santorini picks up a small dark stub/slab at the base in the back-left view, a minor cleanliness regression by eye. cell20 gains more thin recall (+.05) but fattens edges (match(own) tavern .987->.955) so it is NOT recommended. The threshold tweak is real but small (+.03); it does not change how the models look.

## Stage conclusions
1. **Block quantization (subvoxel mean>=.5) is where thin parts first die** (pipeline-frame thin recall of the base grid ~.5 mean); everything after it (completion .35, thin add-back, gated fill) is an ad-hoc repair chain. Completion cannot create features narrower than .35 block (~5% of thin px: finials, cross tips).
2. **View disagreement in the silhouette AND (hull)** removes thin features that only one view shows (bus .18, panda .12-.35, onion church .10, v8 tavern .15); for animals the superellipse prior additionally rounds off thin parts.
3. **Fragment removal** drops detached tower tips (castle -.13) because quantization leaves tips one block off the body; the existing gated rescue does not fire (rescue on = no change).
4. **Not culprits**: depth carve (ablated), panel pixel width, matting.
5. The sheets matter for *what* the thin features are (redrawn; ~40% overlap with the original drawings), which the original-drawing metric reads as 'loss'.

