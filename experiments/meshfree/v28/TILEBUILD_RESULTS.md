# Round 28c: Minecraft models from the tile sheets (St James, Robarts, cathedral)

Code: `v28/build28.py` (driver; new19 not edited), `v28/tilecolor28.py` (tile-colour rule, pre-registered and committed as `77b5cea` before any build), `v28/render28.py`.
**$0:** no fal call, no LLM call. The lists are cached (M18_OFFLINE=1), and `runs/<variant>/ledgers.json` shows the llm, fal19, fal24 and fal28 ledger hashes identical before and after both variants
(the llm ledger md5 is still 4f9e1e58...). Base env N23_A=1 N24_STATE=1 N19_PROUD=1 M18_LLM_CAP=2.6 M18_OFFLINE=1, with P_calm_two defaults (no N27_* set). No defaults were changed and nothing was pushed.
Images, exports and json are git-ignored or not added: `v28/renders/tilebuild_overview.png`, `tilebuild_<s>.png`, `tilecol_swatch_<s>.png`;
`v28/export28/<s>_{TILE,TILECOL}.litematic/.schem` (all 6 pairs read back exact 1.0, `export28/check28.json`).

## Panels and fallbacks
- Panels = the tile sheet's elevation block (cut above the swatch row, as in tiles28), split by split8 into `v28/tb/views/o5_<s>/`. For this process new19's HERE points at
  `v28/tb`, so nothing under v19 was written, and palette27's plan caches go to `v28/tb/cache`.
- **robarts back:** split8 dropped it as a copy of the front (ncc 0.956). I put the sheet's own back cell back in as "kept". Robarts' front and back really are near-identical, and production also used its sheet back.
- **cathedral top:** the plan is drawn sideways on a filled tan box, so its mask is the whole box. Rotating it would fix the orientation but not the footprint, so I removed it and the cathedral was built
  without a top plan, the way the pipeline normally runs when the top is missing. Its two roof masses were skipped as a result ("cross_roof / apse_roof: panel not used").
- **Lists:** the cached lists were read from the OLD sheets. Their mass and feature boxes are snapped onto the new panels, which are similar but not identical drawings, so some parts land differently (see St James below).

## Block counts
| building | current default (P_calm_two) | TILE_SHEET | TILE_SHEET+TILECOL |
|---|---|---|---|
| st_james | 63x80x80, 37,809 blocks, 26 kinds | 57x78x81, 34,349, 18 kinds | 57x78x81, 34,349, 23 kinds |
| robarts | 110x83x98, 91,549, 13 kinds | 110x85x101, 106,445, 13 kinds | 110x85x101, 106,445, 19 kinds |
| cathedral | 71x110x113, 87,458, 16 kinds | 83x114x113, 90,240, 17 kinds | 83x114x113, 90,240, 17 kinds |

## Palette per material (tile dominant colour -> TILECOL anchor (dE) | TILECOL ramp; TILE_SHEET ramp for comparison)
dE = 100 x OKLab distance of the block's face colour to the tile's dominant colour.

**st_james**
| material | tile | TILECOL anchor | TILECOL ramp (+salt) | named block | TILE_SHEET ramp |
|---|---|---|---|---|---|
| sandstone wall | #b49e7d | sulfur_bricks (5.5) | sulfur_bricks, salt polished_sulfur | sandstone not kept (dE 13.3 > 12) | sandstone, end_stone_bricks, salt cut_sandstone |
| slate roof | #696d70 | tuff (1.5) | deepslate, tuff, stone_bricks, salt polished_tuff | deepslate_tiles not kept (19.7) | blackstone, deepslate_tiles, deepslate_bricks |
| copper roof | #73a89b | oxidized_copper (5.1) | oxidized_cut_copper, weathered_copper, oxidized_copper | in ramp | same |
| timber porch | #5c5045 | pale_oak_wood (1.6) | pale_oak_wood, spruce_planks | spruce_planks kept (5.3) | spruce_planks |
| stone trim steps | #888887 | andesite (0.3) | andesite, smooth_stone | smooth_stone kept (7.3) | smooth_stone |

**robarts**
| material | tile | TILECOL anchor | TILECOL ramp (+salt) | named block | TILE_SHEET ramp |
|---|---|---|---|---|---|
| textured brown-grey infill | #877765 | polished_granite (4.1) | cinnabar (9.2), polished_granite, salt granite | andesite: already in another ramp | polished_tuff, stone_bricks, andesite |
| roof cap grey | #838483 | stone (2.0) | stone, andesite, salt stone_bricks | light_gray_concrete not allowed (flat) | smooth_stone |
| concrete ribbed shaft | #6e6e6b | tuff (0.8) | polished_basalt, tuff, polished_andesite, salt polished_tuff | stone: in another ramp | stone |
| light precast panel | #b7b6b2 | polished_diorite (3.5) | smooth_stone, polished_diorite, salt diorite | smooth_stone kept (7.6) | diorite, salt polished_diorite |
| pale trim concrete | #cbc8c2 | cut_sandstone (5.5) | cut_sandstone, calcite | calcite kept (7.2) | calcite |

**cathedral**
| material | tile | TILECOL anchor | TILECOL ramp (+salt) | named block | TILE_SHEET ramp |
|---|---|---|---|---|---|
| tan limestone | #b79a74 | sulfur_bricks (5.3) | sulfur_bricks, salt polished_sulfur | sandstone not kept (14.0) | sandstone, end_stone_bricks, salt end_stone |
| slate roof | #646970 | tuff (2.4) | tuff, stone_bricks, salt polished_tuff | deepslate_tiles not kept (18.5) | blackstone, deepslate_tiles, deepslate_bricks |
| stone trim and base | #564c41 | polished_basalt (4.6) | polished_deepslate, polished_basalt, tuff_bricks, salt deepslate | smooth_sandstone not kept (45.2) | smooth_sandstone, salt cut_sandstone |

The must-have colours do appear: every TILECOL anchor is in its model, from 929 cells (St James andesite) up to 42,021 cells (Robarts polished_granite).

## By eye (renders/tilebuild_overview.png, tilebuild_<s>.png, tilecol_swatch_<s>.png)
- **TILECOL is worse on all three. The "tight" dE 6 is not tight on hue.** OKLab distance is dominated by lightness, so a block 5 units away can carry a clearly different hue or chroma:
  - sulfur_bricks (#bba75b vs tile #b49e7d) turns the St James and cathedral walls olive-yellow;
  - polished_granite plus cinnabar (cinnabar came in through palette27's own ramp rule, at dE 9.2 from the tile) turns Robarts red-brown;
  - cut_sandstone puts yellow on Robarts' pale trim.
  That is exactly the yellow drift this was meant to prevent. The rule kept to its pre-registered limits; the limits were wrong. The cathedral's dark trim/base tile (#564c41) came from the tile
  that drew a column base, and it makes the cathedral's lower half dark.
- **TILE_SHEET (new sheet, default palette):**
  - **cathedral:** the best of the three. It's a clean pale sandstone with dark slate roofs, close to the model photo, and has fewer dark blotches than the current default. But with no top plan there is no
    transept or apse roof, and the towers come out shorter and thinner.
  - **robarts:** about the same as the default (grey andesite/stone), slightly lighter panels. The size is a bit larger (106k vs 92k blocks).
  - **st_james:** worse than the default. The building is darker and broken up (more dark grey/black from the roof blocks on the walls, and patchy roofs seen from behind). One mass was skipped ("towerroof: no hull under the
    roof"). This is most likely the old cached list's boxes landing on the new, slightly different drawing.

## Honest problems
1. The TILECOL colour check uses OKLab Euclidean dE with a 6 limit. That allows chroma shifts of ~0.05, which reads as a different colour (yellow, red). It needs a hue/chroma limit as well
   (e.g. |dC| <= 0.02 and hue within 15 deg for chroma >= 0.03), or CIEDE2000.
2. Ramp growth (palette27 R4) around a new anchor can still add a visibly different block (cinnabar).
3. Builds from a new sheet reuse a list that was read from the old sheet. That's fine for materials, but masses and features don't fit exactly (St James). A clean test of a new sheet needs its own list
   (one LLM call, about $0.05-0.07 each), which was not allowed here.
4. The cathedral's sideways top plan cost the transept/apse roofs.

## Recommendation
- Don't ship TILECOL as it stands. If the tile colours stay must-have, re-run it once with a pre-registered hue/chroma-aware match. That costs $0, and needs no new sheet and no new list.
- The TILE_SHEET cathedral is a keeper candidate, and its exports are in `export28/` (cathedral_TILE.litematic/.schem). St James and Robarts should stay on the current default until their
  new sheets get their own list calls.
- Keep the tiles as a colour and texture reference. They are useful, but must-have colours need a perceptual match that respects hue, not plain OKLab distance.
