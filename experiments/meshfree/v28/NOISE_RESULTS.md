# Round 28: sheet texture noise -> block noise (report only)

Code: `v28/noise28.py` (rules pre-registered in its docstring). Data: `v28/noise28.json`. Images (git-ignored): `v28/renders/overview28.png`, `v28/renders/noise_<s>.png`.
Cost: $0 (no fal, no LLM; `v18/llm_ledger.jsonl` md5 unchanged 4f9e1e58...). No builds, nothing pushed. 37 materials measured over 10 buildings (5 photo builds + 5 small ones).
Units: OKLab x100, like the block table's `noise` (5.0 = table median, range 1.4-11). Sheet panels run 3.5-6 px per block (photo builds), 7-15 px (small set).

## 1. Calibration verdict: FAIL (the sheet noise does not rank the materials the way the pre-registered expectations say)

Pre-registered expectations, on `total` (fine detail below ~1 block), 6 testable of 7 (E1d: mississauga's white dome membrane is white on white, 1438 clean px < 1500, untestable):

| expectation | numbers | holds |
|---|---|---|
| E1a st_james sandstone wall > robarts textured brown-grey infill | 2.89 vs 3.98 | NO |
| E1b st_james wall > robarts light precast panel | 2.89 vs 0.52 | yes |
| E1c st_james wall > mississauga grey penthouse | 2.89 vs 5.13 | NO |
| E1d st_james wall > mississauga white dome membrane | not measurable | n/a |
| E2a st_james wall > cathedral tan limestone | 2.89 vs 0.49 | yes |
| E2b cathedral limestone > median of the 4 smooth materials | 0.49 vs 3.98 | NO |
| E3 st_james copper roof <= median of the wall materials | 4.65 vs 1.07 | NO |

2 of 6 hold -> FAIL. The same 7 on `pattern`: 2/6 FAIL. On panel-relative values: 2/6 FAIL. Post-hoc check, side panels only (no top panel): 2/6 FAIL (same four fail).
I did not tune anything to change this. Why it fails, from the renders (by eye):
- **The numbers are mostly edges, hatching and wrong-pixel regions, not surface texture.** The drawings are clean line art, so what is left after the high-pass is drawn lines that the feature mask missed
  (the mississauga penthouse's drawn ring and spokes, robarts' infill panel edges), the drawn roof hatching (slate roofs: speckle 3.6 on st_james), and material mis-assignment.
- **2D nearest-colour assignment is not mat19's 3D assignment.** St_james "stone trim steps" (1720 px, noise 9.6, the highest) is slate-roof pixels in the crop. University College "light stone trim"
  (23.5k px, noise 0.14, the lowest) is blank white inside the silhouette on the top panel, and its "slate roof" (0.21) is the flat plan view of a grey roof. Those two "smooth" readings are not real.
- **The robarts and mississauga smooth materials do read smooth** (light precast panel 0.52, mississauga brick 1.06, light stone trim 0.16), and so does the cathedral limestone (0.49), but
  St James's rubble wall (2.89) is not above them by a clear margin and its drawn stone is mid (q 0.56), not rough.
- **Signal vs artefact:** the blank-page speckle floor is 0.05 on the white sheets (so the numbers are not JPEG noise on the page; mississauga's pages are not pure white, floor 0.4-1.6), but the 1-px band is
  71% of the total (median), and it is drawn hatching, not random noise. So scale alone (1 px vs 1 block) cannot separate generator artefacts from real texture here: a drawn slate hatch is real texture
  to the drawing and noise to a block picker. Cross-panel consistency of the per-material ranking is high (median Spearman 0.95), but most buildings only have 3-5 materials, so that is weak evidence; two of
  st_james's panel pairs and castle's single pair come out negative (-0.5, -1.0).

## 2. Numbers per building

total = sheet fine-detail noise; speckle = 1 px; pattern = 1 px .. 1 block. Quantile is among all 37 pooled materials, target = that quantile of the block noise of the allowed blocks of the same kind.
Current block = the P_calm_two plan's base (colour pick, named default). dE = 100 x OKLab distance of the block's face to the listed colour.

### st_james  (model [63, 80, 80], ppb front:5.8, right:5.44, back:5.94, top:5.8)

| material (role, share) | clean px | sheet total | speckle | pattern | quantile -> target | current block (noise, dE) | proposed block (noise, dE) | |
|---|---|---|---|---|---|---|---|---|
| sandstone wall (wall, 0.335) | 86003 | 2.89 | 2.08 | 1.10 | 0.56 -> 5.5 | sandstone (4.8, 16.4) | sandstone (4.8, 16.4) | same |
| slate roof (roof, 0.361) | 130689 | 4.01 | 3.61 | 0.67 | 0.72 -> 6.5 | deepslate_tiles (4.8, 13.4) | deepslate_tiles (4.8, 13.4) | same |
| copper roof (roof, 0.095) | 23713 | 4.65 | 3.04 | 2.19 | 0.81 -> 7.5 | oxidized_copper (5.8, 7.9) | oxidized_copper (5.8, 7.9) | same |
| timber porch (accent, 0.148) | 17649 | 7.02 | 4.98 | 2.84 | 0.89 -> 6.5 | spruce_planks (4.5, 3.8) | spruce_planks (4.5, 3.8) | same |
| stone trim steps (trim, 0.061) | 1720 | 9.60 | 6.95 | 3.36 | 1.00 -> 9.4 | smooth_stone (4.7, 2.6) | diorite (9.4, 7.1) | SWAP |

### university_college  (model [130, 84, 77], ppb front:3.69, right:3.69, back:3.55, top:3.69)

| material (role, share) | clean px | sheet total | speckle | pattern | quantile -> target | current block (noise, dE) | proposed block (noise, dE) | |
|---|---|---|---|---|---|---|---|---|
| stone wall (wall, 0.315) | 48636 | 3.59 | 2.94 | 0.93 | 0.64 -> 6.1 | stone_bricks (5.2, 6.7) | stone_bricks (5.2, 6.7) | same |
| light stone trim (trim, 0.075) | 23546 | 0.14 | 0.11 | 0.03 | 0.00 -> 1.5 | sandstone (4.8, 19.6) | stone (2.8, 6.8) | SWAP robust |
| slate roof (roof, 0.383) | 87589 | 0.21 | 0.17 | 0.07 | 0.06 -> 2.2 | deepslate_tiles (4.8, 18.5) | polished_tuff (3.6, 1.8) | SWAP robust |
| dark stone base (trim, 0.227) | 8216 | 5.95 | 4.70 | 1.54 | 0.86 -> 7.2 | cobbled_deepslate (6.3, 3.1) | cobbled_deepslate (6.3, 3.1) | same |

### robarts  (model [110, 83, 98], ppb front:4.46, right:4.46, back:4.52, top:4.46)

| material (role, share) | clean px | sheet total | speckle | pattern | quantile -> target | current block (noise, dE) | proposed block (noise, dE) | |
|---|---|---|---|---|---|---|---|---|
| concrete ribbed shaft (wall, 0.18) | 38053 | 1.02 | 0.75 | 0.33 | 0.25 -> 4.5 | stone (2.8, 16.1) | stone (2.8, 16.1) | same |
| light precast panel (wall, 0.171) | 29051 | 0.52 | 0.39 | 0.20 | 0.17 -> 3.7 | diorite (9.4, 2.0) | cut_sandstone (3.7, 7.1) | SWAP |
| textured brown-grey infill (wall, 0.428) | 163838 | 3.98 | 2.67 | 1.74 | 0.69 -> 6.3 | andesite (4.3, 2.7) | andesite (4.3, 2.7) | same |
| pale trim concrete (trim, 0.013) | 412 | not measured (<1500 clean px) | | | | calcite (4.93) | - | |
| roof cap grey (roof, 0.208) | 19820 | 1.05 | 0.86 | 0.31 | 0.31 -> 4.7 | smooth_stone (4.7, 3.0) | smooth_stone (4.7, 3.0) | same |

### mississauga_ss  (model [110, 39, 107], ppb front:4.21, right:4.21, back:4.23, top:4.21)

| material (role, share) | clean px | sheet total | speckle | pattern | quantile -> target | current block (noise, dE) | proposed block (noise, dE) | |
|---|---|---|---|---|---|---|---|---|
| brick wall (wall, 0.258) | 65465 | 1.06 | 0.81 | 0.35 | 0.33 -> 4.8 | bricks (7.0, 4.7) | bricks (7.0, 4.7) | same |
| white dome membrane (roof, 0.223) | 1438 | not measured (<1500 clean px) | | | | quartz_pillar (2.04) | - | |
| grey penthouse (wall, 0.329) | 30807 | 5.13 | 3.73 | 1.73 | 0.83 -> 7.1 | polished_diorite (7.9, 3.1) | polished_diorite (7.9, 3.1) | same |
| light stone trim (trim, 0.191) | 42321 | 0.16 | 0.13 | 0.06 | 0.03 -> 1.8 | smooth_stone (4.7, 19.3) | quartz_bricks (1.8, 3.2) | SWAP robust |

### cathedral  (model [71, 110, 112], ppb front:3.99, right:3.84, back:3.96, top:3.99)

| material (role, share) | clean px | sheet total | speckle | pattern | quantile -> target | current block (noise, dE) | proposed block (noise, dE) | |
|---|---|---|---|---|---|---|---|---|
| tan limestone (wall, 0.332) | 35096 | 0.49 | 0.35 | 0.18 | 0.14 -> 3.6 | sandstone (4.8, 11.3) | sandstone (4.8, 11.3) | same |
| slate roof (roof, 0.349) | 82493 | 1.80 | 1.57 | 0.40 | 0.44 -> 5.0 | deepslate_tiles (4.8, 20.7) | deepslate_tiles (4.8, 20.7) | same |
| stone trim and base (trim, 0.319) | 28989 | 7.92 | 6.50 | 2.01 | 0.97 -> 8.4 | smooth_sandstone (1.5, 19.0) | sulfur_bricks (7.1, 6.6) | SWAP robust |

### castle  (model [38, 31, 40], ppb front:11.42, right:9.42)

| material (role, share) | clean px | sheet total | speckle | pattern | quantile -> target | current block (noise, dE) | proposed block (noise, dE) | |
|---|---|---|---|---|---|---|---|---|
| stone wall (wall, 0.644) | 79483 | 0.69 | 0.48 | 0.32 | 0.22 -> 4.3 | stone_bricks (5.2, 9.8) | stone_bricks (5.2, 9.8) | same |
| base course (trim, 0.181) | 12057 | 0.40 | 0.30 | 0.17 | 0.11 -> 3.3 | andesite (4.3, 4.4) | andesite (4.3, 4.4) | same |
| red tile roof (roof, 0.116) | 17359 | 1.88 | 1.43 | 0.55 | 0.47 -> 5.2 | bricks (7.0, 3.5) | granite (5.5, 4.2) | SWAP |
| spire cap (roof, 0.059) | 652 | not measured (<1500 clean px) | | | | stone (2.78) | - | |

### tavern  (model [40, 37, 33], ppb front:7.49, right:8.0, back:9.16)

| material (role, share) | clean px | sheet total | speckle | pattern | quantile -> target | current block (noise, dE) | proposed block (noise, dE) | |
|---|---|---|---|---|---|---|---|---|
| plaster (wall, 0.289) | 36547 | 1.05 | 0.44 | 0.78 | 0.28 -> 4.7 | polished_diorite (7.9, 3.8) | sandstone (4.8, 5.3) | SWAP robust |
| timber (accent, 0.222) | 24766 | 2.39 | 1.36 | 1.36 | 0.50 -> 3.4 | dark_oak_planks (3.8, 6.5) | dark_oak_planks (3.8, 6.5) | same |
| roof tile (roof, 0.293) | 56309 | 7.80 | 3.67 | 4.82 | 0.94 -> 8.0 | chiseled_red_sandstone (4.5, 3.8) | resin_bricks (7.7, 6.3) | SWAP robust |
| chimney stone (trim, 0.196) | 10108 | 3.30 | 2.15 | 1.59 | 0.58 -> 5.7 | cobblestone (8.6, 11.6) | tuff (6.0, 5.4) | SWAP |

### pagoda  (model [37, 64, 36], ppb front:8.0, right:7.03)

| material (role, share) | clean px | sheet total | speckle | pattern | quantile -> target | current block (noise, dE) | proposed block (noise, dE) | |
|---|---|---|---|---|---|---|---|---|
| roof tile (roof, 0.227) | 16245 | 4.33 | 2.55 | 2.34 | 0.78 -> 6.7 | deepslate_tiles (4.8, 19.8) | deepslate_tiles (4.8, 19.8) | same |
| red timber (wall, 0.523) | 51848 | 3.46 | 2.15 | 1.83 | 0.61 -> 4.2 | mangrove_planks (4.1, 14.9) | mangrove_planks (4.1, 14.9) | same |
| white plaster (wall, 0.024) | 1035 | not measured (<1500 clean px) | | | | calcite (4.93) | - | |
| stone base (trim, 0.182) | 7312 | 1.79 | 0.95 | 1.15 | 0.42 -> 5.0 | smooth_stone (4.7, 8.9) | smooth_stone (4.7, 8.9) | same |
| gold metal (accent, 0.043) | 1825 | 7.46 | 4.86 | 3.62 | 0.92 -> 7.9 | cut_sandstone (3.7, 15.8) | sulfur_bricks (7.1, 3.9) | SWAP robust |

### onion_church  (model [40, 35, 33], ppb front:14.63, right:9.71, back:10.37)

| material (role, share) | clean px | sheet total | speckle | pattern | quantile -> target | current block (noise, dE) | proposed block (noise, dE) | |
|---|---|---|---|---|---|---|---|---|
| white stone wall (wall, 0.603) | 160634 | 3.79 | 2.15 | 2.15 | 0.67 -> 6.2 | quartz_pillar (2.0, 1.6) | calcite (4.9, 3.1) | SWAP robust |
| red dome tiles (roof, 0.279) | 74471 | 2.88 | 1.77 | 1.47 | 0.53 -> 5.5 | polished_cinnabar (4.6, 4.8) | cinnabar_bricks (5.3, 5.0) | SWAP robust |
| gold trim (accent, 0.068) | 9132 | 4.12 | 2.57 | 2.28 | 0.75 -> 7.0 | gold_block (5.7, 14.9) | gold_block (5.7, 14.9) | same |
| grass base (trim, 0.049) | 10892 | 0.52 | 0.35 | 0.27 | 0.19 -> 4.1 | moss_block (4.8, 13.9) | moss_block (4.8, 13.9) | same |

### santorini_chapel  (model [34, 30, 40], ppb front:12.27, right:11.47)

| material (role, share) | clean px | sheet total | speckle | pattern | quantile -> target | current block (noise, dE) | proposed block (noise, dE) | |
|---|---|---|---|---|---|---|---|---|
| white plaster walls (wall, 0.509) | 75472 | 0.29 | 0.17 | 0.18 | 0.08 -> 2.6 | quartz_pillar (2.0, 1.1) | quartz_pillar (2.0, 1.1) | same |
| blue dome (roof, 0.17) | 24564 | 1.34 | 0.56 | 1.00 | 0.39 -> 4.9 | polished_basalt (7.2, 13.4) | polished_basalt (7.2, 13.4) | same |
| white trim (trim, 0.321) | 32258 | 1.13 | 0.39 | 0.90 | 0.36 -> 4.8 | calcite (4.9, 1.2) | calcite (4.9, 1.2) | same |

## 3. Notable block swaps (rule NM1 / NM2, proposals are NOT built)

Only 12 of 37 materials change, and the table's wide tolerance (|noise - target| <= 2.5) keeps the named block in most cases. A swap with the "robust" tag is also proposed from the `pattern` measure.
- Swaps that look plausible by eye: tavern roof tile chiseled_red_sandstone -> resin_bricks (the roof tile is the one genuinely busy material, noise 7.8, pattern 4.8, robust); onion church white wall
  quartz_pillar -> calcite (3.8, robust; but quartz_pillar is the colour-closest block, dE 1.6 vs 3.1); castle red roof bricks -> granite (less brick, redder granite, dE 4.2).
- Swaps that are artefacts of the contamination above: University College light stone trim sandstone -> stone and slate roof deepslate_tiles -> polished_tuff (both driven by the blank/flat regions at
  noise 0.14-0.21); st_james stone trim steps smooth_stone -> diorite (slate pixels); cathedral stone trim and base smooth_sandstone -> sulfur_bricks (noise 7.9 from the carved door and window tracery
  that the feature mask did not remove; sulfur_bricks is bright yellow, dE 6.6 but visibly wrong); mississauga light trim smooth_stone -> quartz_bricks (0.16, flat cream trim; it is actually colour-better, dE 3.2 vs 19.3, so the swap is good for colour reasons, not noise).
- Robarts light precast panel diorite (noise 9.4, dE 2.0) -> cut_sandstone (3.7, dE 7.1): the one swap where the signal agrees with the eye (a smooth concrete panel should not be diorite), but the replacement
  is a yellow sandstone, so the colour cost is real. A grey smooth stone-like block with noise ~3.7 would be better; the candidates were limited to dE <= 12.
- Same block kept for the main walls of st_james (sandstone), robarts (andesite), the cathedral (sandstone), and University College (stone_bricks).

## 4. By-eye notes
- Slate roofs on St James and the cathedral show a drawn hatching; that is why they rank mid-to-high (4.0 and 1.8) and why the 1-px share is so high.
- The brown timber porch (7.0), the carved doors and the gold trim are high because they are drawn detail (arches, panels), not a texture. They should not pick a rough block.
- Robarts' infill (3.98, the biggest region) includes the panel edges; its smooth-looking panels read 0.5-1.0.
- The overview (`renders/overview28.png`, sorted by sheet noise) shows the ordering: the smoothest tiles are blank fills and flat plan views; the roughest are doors, carved trim and tile roofs. That is a detail-density ordering, not a surface-roughness ordering.

## 5. Next step (how this could feed palette27, and what to fix first)
The honest result is that sheet noise, as measured here, is not a usable signal yet. Before feeding it into palette27 (base block choice in R3, a noise-match term next to NOISE_TOL in R4) the measurement needs:
1. **The 3D assignment instead of the 2D one:** measure on the pixels mat19's face sampling actually gives each material (project the final model's material cells back onto the panels), so blank fills and other materials' pixels drop out. This is $0 and needs only a build's model, not a new build.
2. **A purity filter:** drop regions whose clean pixels are near-flat white/grey fills, and drop non-surface features (arches, door panels, carved tracery) by a stronger structure mask, or use only the central part of big wall faces.
3. **Calibrate against materials with a known roughness first**, e.g. the existing stone/brick/plaster areas by eye, and only then map. The 7 expectations should pass on the cleaned measurement before any swap is considered (rules as written here).
4. If it passes: the noise decides the base block among the colour candidates (NM1/NM2 above), and the geometry-driven shading (height, depth, edges) replaces the per-cell sheet lightness for the ramp step.
If it keeps failing, the roughness is better taken from the list's material names (rubble, ashlar, smooth plaster, brick) than from the picture.
