# Round 27 RESULTS: palette plan, leak limit, palette painting, flat blocks (wrap-up 2026-12-10 01:45 EST)

Plan: v27/PLAN.md. Log: v27/PROGRESS.md. Base A2 = the round 26 base (N23_A=1 N24_STATE=1 N19_PROUD=1 M18_LLM_CAP=2.6 M18_OFFLINE=1).
fal $0, no list/LLM calls, all N27_* switches off by default. Nothing pushed.

Overview: `v27/renders/overview27.png` (photo | A2 | LEAK4 | P_calm_two | P_mot_two | P_calm_single | D_mot_two for the 5 large builds;
built by `v27/over27.py` from the per-building `cmp_<s>.png` strips, aligned grid with one big header per column).
Per-building strips with all 9 variants: `renders/cmp_<s>.png`, facade crops `renders/crop_<s>.png`, swatches `renders/swatch_<s>.png`,
small builds `renders/small27.png`.

## 1. What the variants mean
| tag | switches | meaning |
|---|---|---|
| A2 | none | round 26 base (what ships today) |
| LEAK4 | N27_LEAK=1 | Stage 3: small parts, masses, features, spires, roof/island pass may only use the build's palette. Walls are painted as in A2. |
| P_calm_two | + N27_PAINT=1, N27_A=calm, N27_B=two | LEAK + Stage 2 painting from per-group ramps. **calm** = 3-block wall/roof ramp + a little clumped salt (<= 12.5%). **two** = every listed material keeps its own group (follow the list). |
| P_mot_two | N27_A=mottled, N27_B=two | **mottled** = longer ramps (wall 5, roof 4, trim 3, accent 2), closer to the sheet's mottling, no salt. |
| P_calm_single / P_mot_single | N27_B=single | **single** = wall- and trim-role materials of the same kind as the main wall are merged into one wall ramp. |
| D_* | + N27_SHAPE=1 N24_FRAME=1 | **D** = flat blocks (concrete, terracotta, quartz) allowed for trim/roof/accent groups (walls stay textured) + frame24 stairs/slabs on trim/sills/cornices/roofs. |

D changes nothing on St James (D_* = P_* cell for cell) or on the cathedral in the mottled variants (D_mot_* = P_mot_*); in the calm
variants the cathedral gets 54 deepslate_brick_wall cells. D does change University College (121 deepslate_tile_stairs), Robarts (15-34k
cells: diorite/smooth_stone -> light_gray_concrete, light_gray_terracotta, cyan_terracotta) and Mississauga (20-22k cells: quartz_pillar
-> white_concrete / white_concrete_slab).

## 2. Calibration (score27, run before any round 27 build)
PASS. BI (blotch index = hard + needless + 0.02 x tiny/100, lower = calmer):
- P1 cathedral: v26 B1 (tan) BI 0.182 < A2 (brown blotchy) 0.209 -> ranked as by eye. The old valid19 colour guard ranks it the other way (B1 0.530 < A2 0.726).
- P2 St James: v26 A2 BI 0.121 < B1 (cream/brown patchwork) 0.196 -> ranked as by eye.
- P3 University College "sandstone beats grey": N/A (judged on the r24 sheets, the S sheet was never built, and it is about hue, which score27 does not judge).
So BI passed on 2 of 2 pinned pairs. But in this round BI mostly follows how *few* blocks a facade uses, not how right its colour is:
P_mot_single gets the lowest BI on Mississauga (0.072) while by eye its red brick is gone. Read BI together with the colour guard and the crops.

## 3. Tables (runs/<tag>/score27.json; guards = valid19 outline / colour / detail of the same run)
Columns: distinct blocks per elevation (max over the 4 views) and per building; visible-step rate (4-neighbour pairs with dE > 10) vs
the sheet's own step rate on the same grid; tiny patches (< 4 cells) per 100 cells; leaks (share of shown cells outside the palette plan);
wall/trim dL (lightness gap between the main block and the other blocks with >= 5% share); BI; valid19 outline/colour/detail; dims; blocks.
Dims and block counts do not change in any variant.

### st_james

| variant | distinct blocks/elev | distinct blocks/bldg | visible-step rate | sheet step rate | tiny patches/100 | leaks | wall/trim dL | BI | outline | colour | detail | dims | blocks |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A2 | 27 | 28 | 0.061 | 0.116 | 2.830 | 0.515 | 3.200 | 0.121 | 0.944 | 0.905 | 0.628 | 63x80x80 | 37809 |
| LEAK4 | 11 | 12 | 0.059 | 0.116 | 1.880 | 0.003 | 5.400 | 0.097 | 0.944 | 0.558 | 0.573 | 63x80x80 | 37809 |
| P_calm_two | 17 | 19 | 0.148 | 0.116 | 3.890 | 0.003 | 33.600 | 0.296 | 0.944 | 0.462 | 0.477 | 63x80x80 | 37809 |
| P_mot_two | 19 | 20 | 0.143 | 0.116 | 3.260 | 0.002 | 34.200 | 0.228 | 0.944 | 0.448 | 0.418 | 63x80x80 | 37809 |
| P_calm_single | 16 | 18 | 0.143 | 0.116 | 3.810 | 0.003 | 36.300 | 0.291 | 0.944 | 0.359 | 0.494 | 63x80x80 | 37809 |
| P_mot_single | 16 | 17 | 0.126 | 0.116 | 2.930 | 0.002 | 35.300 | 0.204 | 0.944 | 0.347 | 0.445 | 63x80x80 | 37809 |
| D_mot_two | 19 | 20 | 0.143 | 0.116 | 3.260 | 0.002 | 34.200 | 0.228 | 0.944 | 0.448 | 0.418 | 63x80x80 | 37809 |

### university_college

| variant | distinct blocks/elev | distinct blocks/bldg | visible-step rate | sheet step rate | tiny patches/100 | leaks | wall/trim dL | BI | outline | colour | detail | dims | blocks |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A2 | 16 | 16 | 0.132 | 0.135 | 2.040 | 0.049 | 9.200 | 0.176 | 0.951 | 0.941 | 0.233 | 130x84x78 | 96018 |
| LEAK4 | 10 | 10 | 0.129 | 0.135 | 1.690 | 0.002 | 8.700 | 0.163 | 0.951 | 0.942 | 0.222 | 130x84x78 | 96018 |
| P_calm_two | 16 | 16 | 0.140 | 0.135 | 4.250 | 0.002 | 14.300 | 0.282 | 0.951 | 0.667 | -0.088 | 130x84x78 | 96018 |
| P_mot_two | 19 | 19 | 0.145 | 0.135 | 3.980 | 0.001 | 15.100 | 0.255 | 0.951 | 0.662 | -0.023 | 130x84x78 | 96018 |
| P_calm_single | 15 | 15 | 0.097 | 0.135 | 3.640 | 0.002 | 12.400 | 0.243 | 0.951 | 0.679 | -0.229 | 130x84x78 | 96018 |
| P_mot_single | 16 | 16 | 0.100 | 0.135 | 3.150 | 0.002 | 12.400 | 0.164 | 0.951 | 0.678 | -0.149 | 130x84x78 | 96018 |
| D_mot_two | 19 | 19 | 0.145 | 0.135 | 4.070 | 0.001 | 15.100 | 0.256 | 0.951 | 0.661 | -0.022 | 130x84x78 | 96018 |

### robarts

| variant | distinct blocks/elev | distinct blocks/bldg | visible-step rate | sheet step rate | tiny patches/100 | leaks | wall/trim dL | BI | outline | colour | detail | dims | blocks |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A2 | 18 | 20 | 0.100 | 0.163 | 1.620 | 0.080 | 14.800 | 0.159 | 0.969 | 0.867 | 0.549 | 110x83x98 | 91549 |
| LEAK4 | 5 | 5 | 0.095 | 0.163 | 1.200 | 0 | 14.800 | 0.142 | 0.969 | 0.828 | 0.523 | 110x83x98 | 91549 |
| P_calm_two | 9 | 9 | 0.084 | 0.163 | 3.320 | 0 | 7.300 | 0.216 | 0.969 | 0.848 | 0.187 | 110x83x98 | 91549 |
| P_mot_two | 12 | 12 | 0.084 | 0.163 | 2.230 | 0 | 5.200 | 0.145 | 0.969 | 0.857 | 0.242 | 110x83x98 | 91549 |
| P_calm_single | 5 | 5 | 0.037 | 0.163 | 2.820 | 0 | 0.600 | 0.166 | 0.969 | 0.889 | -0.160 | 110x83x98 | 91549 |
| P_mot_single | 9 | 9 | 0.031 | 0.163 | 1.990 | 0 | 3.800 | 0.081 | 0.969 | 0.893 | 0.049 | 110x83x98 | 91549 |
| D_mot_two | 13 | 13 | 0.054 | 0.163 | 2.390 | 0 | 0.700 | 0.128 | 0.969 | 0.836 | 0.264 | 110x83x98 | 91549 |

### mississauga_ss

| variant | distinct blocks/elev | distinct blocks/bldg | visible-step rate | sheet step rate | tiny patches/100 | leaks | wall/trim dL | BI | outline | colour | detail | dims | blocks |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A2 | 16 | 19 | 0.084 | 0.119 | 1.890 | 0.332 | 33.600 | 0.141 | 0.880 | 0.794 | 0.320 | 111x39x107 | 77488 |
| LEAK4 | 4 | 4 | 0.084 | 0.119 | 0.970 | 0 | 35.200 | 0.115 | 0.880 | 0.782 | 0.384 | 111x39x107 | 77488 |
| P_calm_two | 8 | 8 | 0.098 | 0.119 | 3.280 | 0 | 35.400 | 0.221 | 0.880 | 0.768 | 0.478 | 111x39x107 | 77488 |
| P_mot_two | 7 | 7 | 0.096 | 0.119 | 2.110 | 0 | 35.200 | 0.138 | 0.880 | 0.771 | 0.467 | 111x39x107 | 77488 |
| P_calm_single | 4 | 4 | 0.066 | 0.119 | 2.370 | 0 | 7.600 | 0.244 | 0.880 | 0.279 | 0.522 | 111x39x107 | 77488 |
| P_mot_single | 2 | 2 | 0.066 | 0.119 | 0.290 | 0 | 11.900 | 0.072 | 0.880 | 0.279 | 0.523 | 111x39x107 | 77488 |
| D_mot_two | 8 | 8 | 0.088 | 0.119 | 2.160 | 0 | 29.500 | 0.131 | 0.880 | 0.778 | 0.411 | 111x39x107 | 77488 |

### cathedral

| variant | distinct blocks/elev | distinct blocks/bldg | visible-step rate | sheet step rate | tiny patches/100 | leaks | wall/trim dL | BI | outline | colour | detail | dims | blocks |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A2 | 10 | 10 | 0.158 | 0.149 | 2.330 | 0.418 | 17.800 | 0.209 | 0.911 | 0.726 | 0.285 | 71x110x113 | 87458 |
| LEAK4 | 4 | 4 | 0.170 | 0.149 | 1.310 | 0.000 | 28.300 | 0.196 | 0.911 | 0.698 | 0.303 | 71x110x113 | 87458 |
| P_calm_two | 9 | 9 | 0.073 | 0.149 | 2.770 | 0.000 | 17.900 | 0.166 | 0.911 | 0.208 | 0.311 | 71x110x113 | 87458 |
| P_mot_two | 8 | 8 | 0.074 | 0.149 | 2.210 | 0.000 | 17.100 | 0.118 | 0.911 | 0.282 | 0.317 | 71x110x113 | 87458 |
| P_calm_single | 8 | 8 | 0.073 | 0.149 | 2.690 | 0.000 | 34.000 | 0.207 | 0.911 | 0.208 | 0.312 | 71x110x113 | 87458 |
| P_mot_single | 7 | 7 | 0.074 | 0.149 | 1.370 | 0.000 | 42.200 | 0.101 | 0.911 | 0.278 | 0.317 | 71x110x113 | 87458 |
| D_mot_two | 8 | 8 | 0.074 | 0.149 | 2.210 | 0.000 | 17.100 | 0.118 | 0.911 | 0.282 | 0.317 | 71x110x113 | 87458 |

## 4. Against the pre-registered criteria (PLAN section 5)
- **N27_LEAK (LEAK4): fails.**
  - Leaks: 0 on Robarts, Mississauga and the cathedral, but 0.003 on St James and 0.002 on University College (criterion: 0 on all 13).
  - Distinct blocks per elevation: down >= 30% on all 5 large builds (St James 27->11, UC 16->10, Robarts 18->5, Mississauga 16->4, cathedral 10->4). Pass.
  - Guards: outline unchanged everywhere, but colour drops more than 0.02 on St James (0.905 -> 0.558), Robarts (0.867 -> 0.828) and the cathedral
    (0.726 -> 0.698); detail drops on St James (0.628 -> 0.573) and Robarts (0.549 -> 0.523). Mississauga detail goes up (0.320 -> 0.384).
  - The St James colour drop is the roof: 1,414 cobbled_deepslate roof cells and ~2,450 cobbled_deepslate_slab cells became polished_basalt /
    spruce_slab. In the side crop the roof goes from dark grey to near-black, and the prismarine/raw-iron spire base band becomes oxidized copper.
- **N27_PAINT (P_*): fails.**
  - Distinct blocks per elevation <= 15: 3-4 of 5 (St James stays 16-19, UC 15-19).
  - Visible-step rate <= sheet: 3 of 5 for the two-material variants, 4 of 5 for single. On St James it rises from 0.061 (A2) to 0.126-0.148.
  - Tiny patches <= 2/100: 0 of 5 for calm and two-material variants, 3 of 5 for P_mot_single.
  - Guards: colour drops on every large build except Robarts (+0.02 in the single variants). Detail goes negative on University College (A2 0.233 -> -0.023 to -0.229)
    and drops on Robarts (0.549 -> -0.16 to 0.242) and St James (0.628 -> 0.418 to 0.494).
- **D (N27_SHAPE): fails.** On Robarts and Mississauga it brings flat concrete/terracotta into the roof and panel groups, and by eye it adds
  rust/brown stripes to Robarts. On St James and the cathedral it changes nothing (or 54 wall cells).

## 5. By-eye notes (cmp_* and crop_*, plus small27.png)
- **St James.** A2 is a uniform chocolate brown with a dark grey roof. LEAK4 keeps the brown walls but the side roof turns near-black (polished_basalt)
  and the band under the spire turns green (oxidized copper): a clear regression. All P/D variants turn the walls into a cream sandstone with large
  dark grey and brown patches: blotchier, not calmer, although lighter and closer to the photo's stone. The step rate doubles. The D variants are identical to P.
- **University College.** The photo is warm sandstone; every build is grey, and none of the variants fixes the hue. LEAK4 is almost identical to A2.
  P_calm_two / P_mot_two / D_mot_two add dark patches on the towers and pale lit-window spots, so the facade looks busier. P_calm_single is flat and dark,
  and the window rows and door detail fade. Detail scores are negative for all P/D variants.
- **Robarts.** A2 and LEAK4 are light grey with readable vertical fins, closest to the photo. The P_two variants add blotchy grey panels on the lower half.
  P_calm_single flattens the building to one mid-grey and the fins disappear (wall/trim dL 0.6). D_mot_two adds rust/brown vertical stripes (terracotta) that
  are not in the photo: a regression.
- **Mississauga.** A2, LEAK4, P_two and D_mot_two all keep red brick walls and a light stepped roof, close to the photo, and look nearly the same.
  LEAK4 swaps the pale-oak roof for quartz_pillar (still light). Both single variants lose the red brick (the brick group is merged into the grey
  main wall; colour 0.794 -> 0.279): a clear regression.
- **Cathedral.** A2 and LEAK4 are brown blotchy packed_mud/sandstone. All P/D variants become a clean pale sandstone, which by eye is closer to the tan
  model in the photo, and the brown blotches are gone. The valid19 colour guard disagrees strongly (0.726 -> 0.208-0.282) because it compares with the
  darker drawn sheet. The dark tracery on the front stays. D_mot_two is identical to P_mot_two.
- **Small builds (small27.png).**
  - Fox, bus and panda: unchanged (no material list).
  - Castle: the walls turn from warm grey to plain grey stone in LEAK4 and the P/D variants, because 8k+ poplar_planks cells became andesite /
    smooth_stone (LEAK4 changes 14,061 of 14,283 cells). The red roof cones stay red, just a little darker.
  - Tavern: the roof goes reddish (LEAK4), orange (P), or grey with orange stripes (D_mot_two).
  - Santorini: the blue dome turns purple (LEAK4) or dark grey (P); D_mot_two brings the blue dome back.
  - Pagoda: the eaves go darker/black in P.
  - So the leak limit is not harmless on the small builds either.

## 6. Recommendations (the owner decides)
1. **Calm vs mottled walls:** calm. Mottled uses more blocks per elevation (St James 19 vs 17, UC 19 vs 16, Robarts 12 vs 9) and adds blotchy panels
   (Robarts lower half, UC towers). Calm is not clean either on St James, though (step rate 0.148).
2. **Two materials vs single wall ramp:** two (follow the list). Single removes Mississauga's red brick and flattens Robarts' fins. On St James single is
   only marginally different from two by eye, and it drops the colour guard further (0.462 -> 0.359).
3. **Flat blocks / stairs on trim and roofs (D):** off. It changes nothing on St James and the cathedral (mottled), adds rust stripes to Robarts, and turns
   the tavern roof grey-striped. The one plus is the Santorini blue dome.
4. **Overall:** keep A2 as the base. None of the round 27 switches meets its pre-registered criteria. The clearest by-eye win is the cathedral's pale
   sandstone in the P variants, the same kind of improvement as r26 B1, and it fails the colour guard for the same reason. If you want it, it would be an
   opt-in for your judgement, not a default. LEAK4 does what it was meant to (fewer blocks, leaks ~0) but recolours the St James roof (polished_basalt),
   the castle walls (grey) and the tavern roof, so it should not ship as is.

## 7. Exports (not committed)
`v27/export27/<s>_<tag>.litematic` and `.schem` for s in {st_james, university_college, robarts, mississauga_ss, cathedral} and
tag in {A2, LEAK4, P_calm_two, P_mot_two, P_mot_single, D_mot_two}: 30 pairs, all read back exact 1.0 (state24, N24_STATE=1; `export27/check27.json`).
