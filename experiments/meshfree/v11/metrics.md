# Round 11 — paid test of v10/PROMPT_DRAFT.md (NB2 sheet with the real front pasted; right/back/top only; offline-triggered single-panel re-asks)

**fal spend this round: $0.5167** (cap $0.60; 7 calls). Cumulative with round 9: $1.9155. LLM spend: $0 (cached parts only; no new parts-cache files). Unit prices are the verified round-9 ones (NB2 1K $0.08, Qwen $0.0367 per 1024² call); fal's usage API refuses this key, so the ledger is unit price × outputs.

Columns: match / thin = vs the ORIGINAL 4 drawings; IoU = vs Tripo; err = dimension error vs v8-on-original-drawings dims (max of W/H and D/H error, approximate for the clamped bus); ghost = a_ghost_grid % (castle baseline is 22.2%: ambiguity in the drawings).

Variants: **S11** = sheet as parsed by split8 + user front + default dims (the v9 flow with the new prompt). **H11** = v10 hybrid (consensus depth, flatness, back/mirror checks) + the low-trust rule, BEFORE re-ask. **H11r** = after accepted re-asks. **H11n** = without top. **H11nl** (castle) = low-trust rule disabled (user front kept). r9 o4 / r10 H2 = earlier rounds for comparison.

## Results

| subject | build | views used | rho D/W | dims | err % | ghost % | match | thin | IoU Tripo | fullness | clean |
|---|---|---|---|---|---|---|---|---|---|---|---|
| castle | **v8 (original drawings)** | front,right,back,left | – | [38, 31, 40] | 0 | 22.2 | 0.832 | 0.787 | 0.544 | 1.56 | 0.76 |
| castle | r9 o4 | front,top,right,left | – | [32, 31, 40] | 19 | 19.5 | 0.722 | 0.355 | 0.687 | 1.13 | 0.54 |
| castle | r10 H2 | front,right,left,top | – | [36, 32, 40] | 9 | 11.4 | 0.765 | 0.622 | 0.374 | 0.62 | 1.51 |
| castle | r10 A4r | front,top,right | – | [35, 31, 40] | 9 | 15.4 | 0.773 | 0.46 | 0.448 | 0.81 | 0.91 |
| castle | **S11** | front,right,top | None | [37, 33, 40] | 9 | 18.6 | 0.801 | 0.719 | 0.405 | 0.87 | 1.52 |
| castle | **H11** | front,right,top | 0.993 | [40, 32, 40] | 3 | 29.0 | 0.807 | 0.525 | 0.687 | 1.26 | 0.52 |
| castle | **H11n** | front,right | 0.993 | [40, 32, 40] | 3 | 28.9 | 0.803 | 0.506 | 0.615 | 1.47 | 0.74 |
| castle | **H11nl** | front,right | 1.358 | [29, 26, 40] | 19 | 17.5 | 0.797 | 0.787 | 0.376 | 1.11 | 2.87 |
| tavern | **v8 (original drawings)** | front,right,back,left | – | [40, 38, 38] | 0 | 4.8 | 0.95 | 0.815 | 0.663 | 1.38 | 2.04 |
| tavern | r9 o4 | front,back,top,right | – | [40, 46, 38] | 21 | 0.0 | 0.76 | 0.263 | 0.585 | 1.69 | 1.49 |
| tavern | r10 H2 | front,right,left,top,back | – | [40, 37, 37] | 3 | 0.0 | 0.816 | 0.286 | 0.629 | 1.43 | 0.19 |
| tavern | r10 A4r | front,top,right | – | [40, 37, 37] | 3 | 0.0 | 0.843 | 0.288 | 0.65 | 1.56 | 0.06 |
| tavern | **S11** | front,right,back,top | None | [40, 37, 32] | 16 | 0.0 | 0.848 | 0.355 | 0.609 | 1.47 | 1.43 |
| tavern | **H11** | front,right,back | 0.825 | [40, 37, 33] | 12 | 0.0 | 0.838 | 0.371 | 0.6 | 1.48 | 0.41 |
| tavern | **H11r** | front,right,top,back | 0.782 | [40, 37, 31] | 19 | 0.0 | 0.847 | 0.37 | 0.61 | 1.46 | 1.23 |
| tavern | **H11n** | front,right,back | 0.782 | [40, 37, 31] | 19 | 0.0 | 0.847 | 0.37 | 0.602 | 1.51 | 0.95 |
| fox | **v8 (original drawings)** | front,right,back,left | – | [28, 44, 31] | 0 | 0.2 | 0.932 | 0.861 | 0.52 | 1.19 | 3.94 |
| fox | r9 o4 | front,back,top,right,left | – | [17, 27, 32] | 68 | 0.9 | 0.736 | 0.72 | 0.412 | 1.01 | 4.0 |
| fox | r10 H2 | front,right,top | – | [28, 44, 27] | 15 | 0.0 | 0.845 | 0.699 | 0.492 | 1.13 | 5.78 |
| fox | **S11** | front,right,back | None | [16, 25, 32] | 82 | 0.1 | 0.711 | 0.802 | 0.442 | 0.88 | 5.83 |
| fox | **H11** | front,right | 2.045 | [16, 24, 32] | 89 | 0.1 | 0.717 | 0.805 | 0.429 | 0.91 | 5.62 |
| fox | **H11r** | front,right,top | 2.032 | [16, 25, 32] | 82 | 0.1 | 0.713 | 0.804 | 0.43 | 0.87 | 4.8 |
| fox | **H11n** | front,right | 2.032 | [16, 25, 32] | 82 | 0.1 | 0.713 | 0.804 | 0.43 | 0.91 | 4.95 |
| bus | **v8 (original drawings)** | front,right,back,left | – | [13, 21, 40] | 0 | 1.2 | 0.948 | 0.775 | 0.536 | 1.84 | 0.2 |
| bus | r9 o4 | front,back,top,right,left | – | [15, 26, 40] | 24 | 0.3 | 0.93 | 0.769 | 0.553 | 1.83 | 0.18 |
| bus | r10 H2 | front,right,back | – | [23, 35, 40] | 67 | 1.0 | 0.937 | 0.689 | 0.531 | 1.89 | -0.03 |
| bus | **S11** | front,right,back,top | None | [15, 23, 40] | 10 | 0.4 | 0.946 | 0.799 | 0.555 | 1.77 | 0.1 |
| bus | **H11** | front,right,back | 2.617 | [15, 23, 40] | 10 | 0.4 | 0.946 | 0.799 | 0.54 | 1.79 | 0.08 |
| bus | **H11n** | front,right,back | 2.617 | [15, 23, 40] | 10 | 0.4 | 0.946 | 0.799 | 0.54 | 1.79 | 0.08 |

## Offline triggers and re-asks

| subject | triggers fired by the rules as run | re-ask | cost | result |
|---|---|---|---|---|
| castle | none (low-trust: user front flat 0.31 -> sheet back elevation mirrored becomes the front) | – | – | – |
| tavern | back height 1.16 (outside .85–1.15), top rho .71 vs right .82 (ln diff .154) | TOP via NB2 | $0.08 | passed checks (rho .73), accepted; metrics unchanged (match .838->.847, IoU .600->.610, err 12->19%) |
| fox | top dropped by split8 (aspect), top .31/3.2 vs right 2.04, back height 1.16 | TOP via NB2 | $0.08 | accepted, but circular: the prompt was fed rho 2.05 from the right panel, and the new top agreed (2.02). No metric change; the right panel itself is the problem (see verdict) |
| bus | right baseline flat 0.19 (<0.5) — FALSE POSITIVE (wheels), top rho .31/3.2 vs right 2.6 | RIGHT via Qwen | $0.0367 | rejected: Qwen panel clipped at the image border and at a different scale; sheet right kept |

Post-hoc fixes made while running (disclosed): (1) the bus false positive exposed that flatness measured at a 4%-of-height tolerance rejects bus/vehicle elevations (wheels). I re-measured all panels at 12% (flat12): elevated views stay low (castle user front .31, o1 castle .39/.45), ortho elevations are ≥ .78 except fox (.61–.97). All numbers in this table use flat12. Under flat12 the bus would have triggered a TOP re-ask instead (not run: one re-ask per subject was already used). (2) re-asked single images are checked height-anchored and for border clipping (new).

## Selection log (H11)

- **H11_castle**: rho 0.993; {"low_trust": true, "front_flat": 0.308, "ref": "back", "front": "LOW-TRUST: user front is elevated (flat 0.31) -> sheet back elevation mirrored becomes the front", "right": "width-anch rho 0.97, rh 0.98, flat 0.97", "top": "used", "back": "not used (became the front)", "rho": 0.993}
- **H11_tavern**: rho 0.825; {"low_trust": false, "front_flat": 0.943, "ref": "front", "front": "user's original front", "right": "width-anch rho 0.82, rh 1.02, flat 0.85", "top": "dropped: rho 0.71/1.41 disagrees with right 0.82", "back": "used (IoU vs mirrored user front 0.98)", "rho": 0.825}
- **H11r_tavern**: rho 0.782; {"low_trust": false, "front_flat": 0.943, "ref": "front", "front": "user's original front", "right": "width-anch rho 0.82, rh 1.02, flat 0.85", "top": "used", "back": "used (IoU vs mirrored user front 0.98)", "rho": 0.782, "reasks_accepted": ["top"]}
- **H11_fox**: rho 2.045; {"low_trust": false, "front_flat": 0.918, "ref": "front", "front": "user's original front", "right": "width-anch rho 2.04, rh 1.03, flat 0.85", "top": "dropped: rho 0.31/3.21 disagrees with right 2.04", "back": "not used", "rho": 2.045}
- **H11r_fox**: rho 2.032; {"low_trust": false, "front_flat": 0.918, "ref": "front", "front": "user's original front", "right": "width-anch rho 2.04, rh 1.03, flat 0.85", "top": "used", "back": "not used", "rho": 2.032, "reasks_accepted": ["top"]}
- **H11_bus**: rho 2.617; {"low_trust": false, "front_flat": 0.861, "ref": "front", "front": "user's original front", "right": "width-anch rho 2.62, rh 1.00, flat 1.00", "top": "dropped: rho 0.31/3.23 disagrees with right 2.62", "back": "used (IoU vs mirrored user front 0.93)", "rho": 2.617}

## fal ledger (round 11 section, v11/fal_ledger.jsonl)

| # | time | tag | kind | model | USD | round cum | all-rounds cum |
|---|---|---|---|---|---|---|---|
| 1 | 2026-12-06 13:57:41 EST | o5_castle | sheet | fal-ai/nano-banana-2/edit | 0.08 | 0.08 | 1.4788 |
| 2 | 2026-12-06 13:57:57 EST | o5_tavern | sheet | fal-ai/nano-banana-2/edit | 0.08 | 0.16 | 1.5588 |
| 3 | 2026-12-06 13:58:12 EST | o5_fox | sheet | fal-ai/nano-banana-2/edit | 0.08 | 0.24 | 1.6388 |
| 4 | 2026-12-06 13:58:26 EST | o5_bus | sheet | fal-ai/nano-banana-2/edit | 0.08 | 0.32 | 1.7188 |
| 5 | 2026-12-06 14:00:57 EST | o5re_tavern_top | reask-top-nb2 | fal-ai/nano-banana-2/edit | 0.08 | 0.4 | 1.7988 |
| 6 | 2026-12-06 14:01:12 EST | o5re_fox_top | reask-top-nb2 | fal-ai/nano-banana-2/edit | 0.08 | 0.48 | 1.8788 |
| 7 | 2026-12-06 14:01:59 EST | o5re_bus_right | reask-right-qwen | fal-ai/qwen-image-edit-2511-multiple-angles | 0.0367 | 0.5167 | 1.9155 |

**Round total $0.5167; 4 NB2 sheets $0.32, 2 NB2 re-asks $0.16, 1 Qwen re-ask $0.0367; cap $0.60, headroom $0.0833.**