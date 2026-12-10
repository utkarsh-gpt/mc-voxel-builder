# Round 28b: texture-tile sheet test (report only)

Code: `v28/tiles28.py`. The rules (prompt, layout, crop, metric, expectations, elevation check) were committed as `4ca309f` BEFORE any paid call.
Data: `v28/tiles28.json`, sheets `v28/raw/t28_<s>.png` (+ the exact prompt `t28_<s>_prompt.txt`), panels `v28/views/t28_<s>/`. Images (git-ignored):
`v28/renders/tiles28_overview.png`, `v28/renders/tiles_<s>.png`.

## Spend
**Exactly 3 fal calls, $0.24** (cap $0.30). All three are `fal-ai/nano-banana-2/edit`, 1K, 4:5 (928x1152), status ok, no retries. They're logged in `v28/fal_ledger.jsonl`, each booked before it was sent:
st_james 02:19 EST (req 01a25ed2-...), robarts, cathedral. No claude/LLM call: the material names come from the cached lists (v27 P_calm_two plans), and
`v18/llm_ledger.jsonl` md5 is unchanged (4f9e1e58...). No build, no default changed, nothing pushed.
Subjects: st_james, robarts and **the cathedral instead of the tavern**. The tavern has no photo; its only inputs are the generated drawings from the old seed run. It also has no
photo-route production sheet to compare elevations with, so the brief's fallback applied.

## Calibration verdict: PARTIAL (6/7), on the pre-registered tile noise (noise16 = the blocks27 `noise` definition on the tile resampled to 16x16)

| expectation | numbers | holds |
|---|---|---|
| T1 st_james sandstone wall > robarts light precast panel | 2.46 vs 0.77 | yes |
| T2 st_james wall > robarts textured infill | 2.46 vs 1.06 | yes |
| T3 st_james wall > robarts ribbed shaft | 2.46 vs 1.02 | yes |
| T4 st_james wall > cathedral tan limestone | 2.46 vs 3.24 | **NO** |
| T5 cathedral limestone > robarts precast panel | 3.24 vs 0.77 | yes |
| T6 st_james copper roof < st_james wall | 2.27 vs 2.46 | yes (narrowly) |
| T7 robarts precast panel <= median of all tiles | 0.77 vs 2.17 | yes |

This is a big step up from the sheet-noise run (noise28: FAIL 2/6). The tiles separate rough stone from smooth concrete, and they do it without any feature masking.
T4 fails because the cathedral's limestone tile came out as large rough ashlar blocks with dark joints, rougher than St James's tile. The cathedral photo is of a scale model, so "mid" was a guess.
Nothing was tuned.

**The absolute scale does not match the blocks.** Tile noise16 runs 0.36-6.9 (median 2.2), while block noise runs 1.4-11 (median 5.0). The photo-like tiles are much smoother at 16x16
than Minecraft's pixel-art textures. So the pre-registered identity map (target = tile noise) pushes every target toward the smoothest blocks. That is a calibration problem in its own right (see the recommendation).
**Two blind spots of noise16, seen by eye:**
- Robarts' **ribbed shaft** has strong vertical ribs. At 16x16 they average out to 1.02, but the full-resolution texel band reads 7.0.
- The **textured infill** is a fine aggregate (speckle 5.4) that box-averaging also flattens to 1.06.
Both fine-grained surfaces read smooth.

## Per material

### st_james  (tiles found 5/5)

| material (role) | tile noise16 (= target) | speckle | texel | light | tile dE vs listed | r28 sheet noise | current block (noise, dE) | proposed block (noise, dE) | |
|---|---|---|---|---|---|---|---|---|---|
| sandstone wall (wall) | 2.46 | 2.98 | 3.33 | 0.80 | 2.5 | 2.89 | sandstone (4.8, 16.4) | sandstone (4.8, 16.4) | same |
| slate roof (roof) | 2.17 | 2.24 | 3.44 | 0.79 | 6.2 | 4.006 | deepslate_tiles (4.8, 13.4) | polished_tuff (3.6, 5.0) | SWAP |
| copper roof (roof) | 2.27 | 0.89 | 1.86 | 0.40 | 4.6 | 4.652 | oxidized_copper (5.8, 7.9) | oxidized_copper (5.8, 7.9) | same |
| timber porch (accent) | 5.20 | 2.86 | 3.35 | 2.46 | 6.1 | 7.02 | spruce_planks (4.5, 3.8) | spruce_planks (4.5, 3.8) | same |
| stone trim steps (trim) | 0.77 | 1.02 | 0.64 | 0.40 (not flat-lit) | 9.8 | 9.595 | smooth_stone (4.7, 2.6) | smooth_stone (4.7, 2.6) | same |

### robarts  (tiles found 5/5)

| material (role) | tile noise16 (= target) | speckle | texel | light | tile dE vs listed | r28 sheet noise | current block (noise, dE) | proposed block (noise, dE) | |
|---|---|---|---|---|---|---|---|---|---|
| concrete ribbed shaft (wall) | 1.02 | 4.34 | 7.01 | 0.24 | 29.0 | 1.025 | stone (2.8, 16.1) | stone (2.8, 16.1) | same |
| light precast panel (wall) | 0.77 | 1.39 | 1.11 | 0.23 | 2.4 | 0.515 | diorite (9.4, 2.0) | smooth_sandstone (1.5, 8.9) | SWAP |
| textured brown-grey infill (wall) | 1.06 | 5.43 | 2.38 | 0.30 | 7.8 | 3.978 | andesite (4.3, 2.7) | andesite (4.3, 2.7) | same |
| pale trim concrete (trim) | 0.36 | 0.30 | 0.34 | 0.16 | 1.6 | - | calcite (4.9, 8.5) | cut_sandstone (3.7, 5.1) | SWAP |
| roof cap grey (roof) | 0.62 | 1.82 | 1.21 | 0.08 | 12.7 | 1.053 | smooth_stone (4.7, 3.0) | smooth_stone (4.7, 3.0) | same |

### cathedral  (tiles found 3/3)

| material (role) | tile noise16 (= target) | speckle | texel | light | tile dE vs listed | r28 sheet noise | current block (noise, dE) | proposed block (noise, dE) | |
|---|---|---|---|---|---|---|---|---|---|
| tan limestone (wall) | 3.24 | 1.81 | 2.52 | 0.75 | 3.3 | 0.488 | sandstone (4.8, 11.3) | sandstone (4.8, 11.3) | same |
| slate roof (roof) | 2.27 | 1.73 | 3.13 | 0.81 | 4.3 | 1.8 | deepslate_tiles (4.8, 20.7) | deepslate_tiles (4.8, 20.7) | same |
| stone trim and base (trim) | 6.89 | 2.04 | 3.69 | 2.96 | 25.6 | 7.922 | smooth_sandstone (1.5, 19.0) | sulfur_bricks (7.1, 6.6) | SWAP |

### Elevations vs the production sheet (v19/views/o5_<s>)

| building | panel | IoU new vs prod | re-roll baseline IoU (o5_S vs o5) | aspect new / prod / re-roll | silhouette height new / prod (px) |
|---|---|---|---|---|---|
| st_james | front | 0.745 | 0.773 | 0.636 / 0.78 / 0.685 | 431 / 464 |
| st_james | right | 0.686 | 0.877 | 0.971 / 1.021 / 0.993 | 412 / 435 |
| st_james | back | 0.858 | 0.716 | 0.801 / 0.737 / 0.73 | 403 / 475 |
| st_james | top | 0.857 | 0.828 | 0.626 / 0.654 / 0.803 | 396 / 462 |
| robarts | front | 0.965 | - | 1.301 / 1.324 / - | 335 / 370 |
| robarts | right | 0.916 | - | 1.158 / 1.176 / - | 336 / 370 |
| robarts | back | 0.952 | - | 1.249 / 1.291 / - | 349 / 375 |
| robarts | top | 0.9 | - | 1.124 / 1.151 / - | 371 / 398 |
| cathedral | front | 0.899 | 0.876 | 0.728 / 0.624 / 0.781 | 437 / 439 |
| cathedral | right | 0.878 | 0.903 | 0.963 / 1.014 / 1.053 | 431 / 422 |
| cathedral | back | 0.817 | 0.954 | 0.568 / 0.67 / 0.708 | 412 / 436 |
| cathedral | top | 0.295 | 0.919 | 2.033 / 0.495 / 0.536 | 215 / 424 |

## Elevation quality: DEGRADED by the pre-registered rule on all 3, but mostly within re-roll variation
- **st_james:** all 4 panels kept. The front aspect is 0.636 vs 0.78, -18% (rule: >10%). A second NB2 sheet of the same photo (round 24 strict) was itself off by -12% (0.685),
  and its front IoU (0.773) is about the same as the tile sheet's (0.745). The right panel IoU is lower (0.686 vs re-roll 0.877): by eye, the side shows the nave longer with a porch on the right.
- **robarts:** IoU 0.90-0.97 on every panel, aspects within 3%. But split8 dropped the back as a "copy of front" (ncc 0.956), where production kept it. By eye the front and back are
  near-identical, which is true of the building (round 25 found the same).
- **cathedral:** front IoU 0.899 (re-roll 0.876), front aspect +17% (re-roll +25%). The **top plan is drawn sideways** inside a tan box, so split8 dropped it ("footprint aspect off").
  That is the same failure the round 24 strict cathedral sheet had.
- **Resolution:** silhouettes are 7-15% shorter in pixels (st_james front 431 vs 464 px, robarts 335 vs 370, cathedral 437 vs 439), as expected from the 4:5 layout.
- **By eye:** the new sheets add captions ("FRONT", "RIGHT SIDE ELEVATION", ...) and, on st_james, panel frame lines. split8 removed them fine, and the drawing style is the same.
  The tile strip never bled into the elevations, and the cut line fell in a clean gap on all three.

## Notable swaps (proposals only, not built)
- st_james slate roof deepslate_tiles -> polished_tuff (tile 2.17; dE 5.0 vs 13.4, so it is closer in colour too).
- robarts light precast panel diorite (9.4) -> smooth_sandstone (1.5, dE 8.9). The direction is right (the panel tile is plain smooth concrete; diorite is the speckled block), but smooth_sandstone
  is yellowish. Noise28's sheet run pointed the same way (cut_sandstone).
- robarts pale trim concrete calcite -> cut_sandstone (yellow, the same colour caveat).
- cathedral stone trim and base smooth_sandstone -> sulfur_bricks. The tile broke the "no ornament" rule (it drew a column base), so its 6.9 is shape, not texture. Don't trust this swap.
- Kept: st_james sandstone wall, timber porch and copper roof, robarts ribbed shaft, infill and roof cap, cathedral limestone and slate.

## By-eye notes on the tiles
- **St James:** all 5 tiles are clean and believable (rubble sandstone, slate, patinated copper, weathered planks, smooth grey stone). The trim tile is very smooth with a faint gradient, so it's flagged not flat-lit.
- **Robarts:** all 5 are clean (ribbed concrete, plain panel with one joint, brown aggregate, plain pale concrete, grey panels with joints).
- **Cathedral:** limestone and slate are clean, but the trim/base tile shows a moulded column base (ornament).
- Labels came out in list order on all three; I checked them by eye and found no mix-ups. The tile colours sit close to the listed colours (dE 1.6-7.8), except the ribbed shaft (29, it's darker),
  the roof cap (12.7) and the cathedral trim (25.6).

## Recommendation
1. **The tile idea works as a texture signal.** It ranks rough vs smooth correctly in 6/7 checks with no masking, at no extra calls, because it rides in the same sheet call. Worth keeping as an
   option, but not as the default yet: it costs the elevations 7-15% resolution, and it triggered two split8 drops. Neither drop looks caused by the tiles: Robarts' back really is a copy of its front,
   and the sideways cathedral plan has happened before.
2. **Before using it to pick blocks, fix the map.** Next round: pre-register a rank/quantile map, or a fitted scale from tile noise to block noise. Also measure at the block's 16x16 by point
   sampling or with the texel band, so ribs and aggregate aren't averaged away. Then re-check T1-T7 on that measure. With the identity map, proposals drift to the smoothest blocks.
3. **Keep the colour guard:** the two Robarts swaps go yellow. Require a tighter colour limit (dE <= 6) for noise-driven swaps, or let noise only choose within the existing palette27 ramp.
4. **Ask the tile for the surface only, harder:** the cathedral trim tile drew an ornament. Possibly name the tile "flat surface texture of <material>" and drop trim materials from the tile row.
5. A tavern photo would be needed to test busy tile roofs and timber on the photo route.
