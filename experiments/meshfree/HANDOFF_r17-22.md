# Bloxy mesh-free sheet pipeline: handoff, rounds 17-22 (2026-12-09, America/Toronto)

Folder `experiments/meshfree/` of utkarsh-gpt/mc-voxel-builder, branch `meshfree-rounds-17-22`. That branch is cut
from `meshfree-sheet-pipeline`, which holds rounds 1-16. Written for the next agent / William.
- History is in `NOTES.md` (lab notebook, rounds 1-22, newest last). It has every number, every rule and every attempt
  that was tried and dropped.
- The previous handoff (rounds 1-16, N16) is `git show bbf7a67:experiments/meshfree/HANDOFF.md`.
- Every step's rules are written in its module's docstring. They were fixed before any build was scored.

## 1. Goal
Build a Minecraft model straight from ONE photo, with no mesh stage (the Tripo mesh stage costs $0.30 a job). The route:
1. One Nano Banana 2 call (`fal-ai/nano-banana-2/edit`, $0.08) turns the photo into a 2x2 sheet of orthographic
   drawings: front | right / back | top plan.
2. One lean LLM "list" call reads the sheet.
3. Free, deterministic steps build the model.

Quality bar: Utkarsh judges each build by eye, and it should look like the building at player scale (about 1 block =
1 m, with small blocks carrying the detail). Shape and structure come before colour.

## 2. Decisions so far (Utkarsh unless noted; all binding)
| When | Decision |
|---|---|
| r17-18 (2026-12-07) | One list call per build, on the claude CLI subscription (`claude -p`, single turn, no tools). Sonnet low effort is the list model; Haiku types masses worse. Costs are still computed and logged as if paid (`v18/llm_ledger.jsonl`). |
| r19 (2026-12-08) | New subjects come straight from a photo (robarts, university_college, mississauga_ss). |
| r19b | The LLM picks the size from the picture: longest footprint side 40-150 blocks (`S|blocks`). Animals and the old small subjects stay at 40 (32 for animals). |
| r19b | **Cost per build below $0.20** (goal $0.10-0.20, hard max $0.30). State the cost per build in every plan. |
| r19b | After ANY added or changed step, every test build is rebuilt from its sheet to the final model before anything is judged. |
| r19c | Top plan used as a hull when split8 keeps it; courtyards from its enclosed openings; an undrawn side is coloured from the opposite drawing mirrored. |
| r20 | Relief is one block (recessed windows/doors, proud framing). On builds of 60 blocks or less, framing may be a thin block (trapdoor) of a material kind the list names. |
| r20 | Colour comes from materials the list names (`C|name|#hex|block`), done together with windows and doors. |
| r20 | One automatic redraw of a bad sheet panel is allowed, build capped at $0.25. The one redraw tried did not pass its own check, so **redraw stays OFF** until a version does. |
| r20 | The model is also compared with the photo (`look19.py`, about $0.03), not only with the drawings. |
| r21 | Spires are one column, tapering full block -> wall -> fence -> iron/copper bars on small builds, material by material. A glass pane only with a block on both sides along the wall, else a full glass block. |
| r22 | Pitched roofs. The test building is the Chapel of St. James-the-Less, Toronto; University College is the harder second test. |
| always | Ask the requirement questions (size, cost, scope, quality bar) before building something new; don't stack fix on fix. Ask before ANY fal spend and state a cap. |

## 3. Current pipeline (what `v19/new19.py build <subject>` runs)
photo -> `new19.py sheet` (NB2 2x2 sheet, $0.08) -> `new19.py split` (`v8/sheet/split8.py`: panels, masks, captions and
borders removed) -> `v14/hybrid14.select` (which panels to trust, depth ratio) -> list call `mass18.ask` (cached per subject
in `v18/cache/list_sonnet_<s>_s_m_p_r.json`) -> `v18/mass18.score` -> `v15/h15.run` (tracing harness) -> `v8/build.py`.
The v8 stages are patched by the later rounds:
1. Hull from the silhouettes on the SC block grid (`v16/h16.py`). The top plan joins as a hull with its holes cut
   (`v19/plan19.py`).
2. Depth relief calibrated across views, as flat steps (`v19/depth19.py`).
3. Mass parts built by type (`v18/mass18.py`):
   - domes, cones and round towers as solids of revolution;
   - tier roofs as slab sheets;
   - **gable/hip roofs (`v19/roof22.py`, round 22)**.
   Hull cells only the parts explain are removed (`mass18.explained`).
4. Colour from the listed materials (`v19/mat19.py`).
5. Features from the list (`v17/feat17.py`):
   - painted;
   - windows/doors recessed one block with glass panes, framing popped out one block (`v19/relief19.py`);
   - spires as one tapering column (`v19/spire21.py`).
6. Export to `model.json`: slabs, panes, bars, trapdoors and walls written per cell (`relief19.install`).

The list call returns, in one reply:
- `S` size;
- `C` materials (3-6 lines);
- `M` mass parts: dome, cone, round_tower, tier_roof, gable_roof, hip_roof;
- `F` features: window, door, beam, band, ..., spire.

Its prompt is `mass18.PROMPT` + `SIZE_PROMPT` + `MAT_PROMPT` + `SPIRE_PROMPT` + `ROOF_PROMPT`.

Switches (env):
| Switch | Effect |
|---|---|
| `N19_PROUD=1` | proud framing (on in the cycle) |
| `N19_NOMAT` | no material lines |
| `N19_NOTOP` | no top plan |
| `N19_DEPTH` | depth step choice |
| `N21_SPIRE=taper\|tower\|off` | spire mode |
| `N21_NOSPIRE` | no spire kind in the list |
| `N22_NOROOF` | no roof lines in the list |
| `N22_NOBUILD` | keep the roof lines, skip building them (A/B) |
| `M18_OFFLINE=1` | use cached lists only |
| `M18_LLM_CAP` | bookkeeping cap on the LLM ledger (default 1.5; the cycle uses 2.6) |
| `N23_A=1` | round 23 roofs and top plan (on in the cycles since r24) |
| `N24_STATE=1` | round 24 export keeps block properties in .litematic/.schem (on in the cycles since r25) |
| `N27_LEAK` | round 27 palette leak limit. **Default ON since 2026-12-10** (Utkarsh chose P_calm_two, pt48u). `N27_LEAK=0` turns it off |
| `N27_PAINT` | round 27 palette painting from per-group ramps. **Default ON since 2026-12-10**. `N27_PAINT=0` turns it off |
| `N27_A=calm\|mottled` | wall ramp style (default calm). mottled is opt-in |
| `N27_B=two\|single` | two = every listed material keeps its own group (default); single = one wall ramp |
| `N27_SHAPE=1` | round 27 option D, flat blocks + frame24 stairs on trim/roofs. Opt-in, default off |
| `N27_PLAN=1` | round 27 report only (writes the palette plan + swatch). Now that LEAK/PAINT are default on, report-only needs `N27_LEAK=0 N27_PAINT=0 N27_PLAN=1` |

**Defaults (2026-12-10):** with no N27_* variable set, the build is **P_calm_two** (LEAK + PAINT, calm walls, two materials, D off).
To get the old round 26 base A2: `N27_LEAK=0 N27_PAINT=0`. Before this change any non-empty value counted as on, so `N27_LEAK=0` used to
mean on; now 0/false/off/no mean off. The cycles (`v25/cycle25.sh`, `v27/cycle27.sh`) do not set N27_*, so they build P_calm_two.

### How to run
```bash
cd experiments/meshfree/v19
export PYTHONIOENCODING=utf-8 MC_BLOCKS=<repo>/mc-blocks N19_PROUD=1 M18_LLM_CAP=2.6 PY=<python with numpy scipy scikit-image pillow>
$PY new19.py build st_james && $PY new19.py show st_james      # one build + its picture (renders/st_james.png)
LOGDIR=/some/tmp bash cycle22.sh c22                            # ALL test builds start to finish + pictures + checks (~5 min)
$PY valid19.py robarts university_college mississauga_ss st_james   # checks against the drawings
```
- New subject: add it to `new19.SUBJ` and put its photo in `v19/inputs/`. Then run `new19.py sheet <s>` (needs `FAL_KEY`;
  ask first, $0.08), then `split` and `build`.
- The list call needs the `claude` CLI logged in. Without it, set `M18_OFFLINE=1` and the cached lists are used.
- Old small subjects: `old20.py castle tavern pagoda onion_church santorini_chapel` (40 blocks, new lists). For fox, bus
  and panda: `M18_OFFLINE=1 N19_NOMAT=1 N21_NOSPIRE=1 N22_NOROOF=1 old20.py fox bus panda` (old lists, regression).
- Pictures need the block table with the round-21 additions. `v19/add_blocks21.py` adds bars and glass to
  `data/blocks.json` from a LOCAL Minecraft asset folder (never commit those assets). `v19/render21.py` loads them for the
  renderer.
- Debug tools: `trace19.py <s>` shows hull slices after every stage, `ctrace19.py <s>` shows colour first-hits.

## 4. Rounds 17-22 in one paragraph each (details: NOTES.md)
- **17 features**: an LLM list of every surface feature per panel; each box is snapped to the drawing and painted on the
  first block hit. Tavern framing, castle slits and fox eyes appeared. Shape is unchanged.
- **18 masses + lean list**: domes, cones, round towers and tier roofs are built by type, not carved. The list call went
  from $0.10-0.17 to $0.03-0.065 (one single-turn call). Onion domes, the castle's round towers and the pagoda's thin roofs
  appeared. **18b**: hull cells only the mass parts explain are removed (no more square-lump residue), plus collars and
  per-part colour.
- **19**: three new photo subjects. **19b**: the LLM picks the size, and depth relief is calibrated across views.
  **19c**: flat depth steps, the top plan as a hull, courtyards, mirrored unseen sides. After 19c the shape is sound on all
  three large builds; colour and roofs were what was left.
- **20**: checks against the drawings (`valid19.py`: outline, colour, detail, features, relief, sheet) and against the photo
  (`look19.py`). Also recessed windows/doors with glass, colour from named materials, and proud framing.
- **21**: spires as a tapering column (pagoda mast FFFFFwfb, 9/10 onion finials). The glass rules gave 0 panes with an
  open side on all builds.
- **22 pitched roofs** (this session, below).

## 5. Round 22: pitched roofs (this session)
**Why roofs were flat.** The two-view outline hull carves a gable only where nothing else fills the gable's outline in that
view. On the chapel, the tower, the chimney and a lower roof behind the gable fill the front outline. So the hull had a
flat top at ridge height, and the roof colour landed on vertical walls. `trace19.py` showed the flat top is already in the
hull, not added later.

**What was added:**
- The list names `gable_roof` / `hip_roof` M lines, one per roof per panel. The box runs eave to ridge; the gable end is
  the whole triangle.
- `v19/roof22.py` builds them. Rules (docstring):
  1. The end panel is the box with less roof colour.
  2. The span across the ridge comes from the end panel, with the ridge at the drawn apex. Heights come from the side
     panel's roof colour.
  3. The length comes from the side panel. When both panels are drawn, it carries on behind a tower **toward the drawn
     gable end only**.
  4. The roof surface steps in half blocks (slabs), watertight. It only carves, never builds over open ground, and
     keeps columns taller than the ridge (towers, chimneys).
  5. The side panel's roof pixels clear hull cells nearer that viewer than the roof (`mass18.explained` rule (a)).
     5b. The undrawn side is the drawn side mirrored, for this claim only. The cut may never empty a ray of the front
     outline. This removed the chimney outline the hull had stretched along the whole nave.
  6. Round 22b: a roof drawn only from its sloping side takes, across the ridge, the hull's run at the eave row nearest
     that panel's viewer. That run is capped at 2 x 1.732 x rise, because no roof is flatter than 30 degrees.

**Results** (same list, step off -> on):

| Build | Outline | Colour | Detail | By eye |
|---|---|---|---|---|
| st_james | 0.814 -> 0.814 | 0.41 -> 0.68 | 0.20 -> 0.50 | a real pitched slate nave roof with stone gable ends; the side shows the long slope as drawn |
| university_college (22b) | 0.951 -> 0.951 | 0.939 -> 0.94 | 0.251 -> 0.215 | courtyards open again, wing roofs slope; the pavilion hips read as steep stepped ramps |

University College in round 22, before 22b: one gable spread over the whole depth, a rear hip cut 14k cells, and part of
a courtyard was roofed over.

Still wrong on the chapel:
- A tower-wide block stands at the back end. The side drawing shows the chimney there above the roof, so nothing claims it.
- The right side is a flat ledge beside the nave. That is the tower's outline under the eave; only the top plan could say,
  and split rejected it (depth ratio 1.53 vs 1.27).
- The walls are packed_mud brown. The drawn sandstone is darker than Minecraft sandstone, and mat19 picks from the listed
  colour.
- The cross arms are lost (spires are one column).

## 6. State of the test builds (last full cycle, round 22b)
| build | size (blocks) | blocks placed | checks against the drawings (outline / colour / detail / features / relief / sheet) | by eye |
|---|---|---|---|---|
| robarts | 110x83x98 | 91,549 | all six pass (0.97 / 0.87 / 0.55 / 1.0 / 0.94 / 0.26) | coherent brutalist mass, recessed glass bays; greys in patches; look 3/10 (r20) |
| university_college | 130x84x77 | 94,245 | detail fails (0.95 / 0.94 / **0.22** / 1.0 / 1.0 / 0.06) | two courtyards, tower, wing roofs now slope; too dark and blotchy, pavilion hips are stepped ramps; the weakest large build |
| mississauga_ss | 110x39x107 | 77,488 | outline, detail, sheet fail (**0.88** / 0.79 / **0.32** / 1.0 / 0.99 / **0.65**) | best large one by eye in r19c-r20: brick front, window rows, glazed entrance, real dome; the sheet's back contradicts its plan |
| st_james | 63x80x80 | 41,676 | outline, colour, detail fail (**0.81** / **0.68** / **0.49** / 1.0 / 0.95 / 0.16), all better than with the roof step off | pitched slate roof, copper broach spire with a finial, stone gables; back block, right ledge, brown walls (section 5) |
| castle (40) | 38x31x40 | 14,283 | detail fails (0.95 / 0.90 / **0.45** / 0.99 / 0.80 / 0.14) | round towers with cones, recessed slits, finial + mast; plank-coloured walls |
| tavern (40) | 40x37x33 | 11,755 | colour, detail fail (0.97 / **0.69** / **0.35** / 1.0 / 1.0 / 0.26) | timber frame as proud trapdoors, gable roofs (two listed, built) |
| pagoda, onion_church, santorini_chapel (40) | | 13,848 / 10,107 / 9,057 | not in the check set | pagoda mast, 9/10 onion finials (a floating gate dome predates r21), chapel dome + crosses as posts |
| fox, bus, panda | | 3,800 / 5,453 / 9,341 | regression only (old lists) | unchanged |

Pictures (local, git-ignored): `v19/renders/<subject>.png` (photo, sheet and four views per photo build),
`v19/renders/r22_small.png` (small builds, round 18 above, now below), `v19/renders/ab_st_james.png` and
`ab_university_college.png` (roof step off above, on below).

Cost per build today:
- photo builds: sheet $0.08 + list $0.045-0.067 = **$0.13-0.15** (+ look $0.03 if run);
- old small subjects: the list only.

The list call's run-to-run variance is large: a re-asked list changes sizes, mass ids, which roofs are listed and which
features land. It moved results more than some steps did. Lists are cached so reruns are stable.

## 7. Spend
- **fal** (`v19/fal_ledger.jsonl`):

  | What | Calls | Cost |
  |---|---|---|
  | rounds 19-22: 4 sheets + 1 failed redraw | 5 | $0.40 |
  | rounds 1-16 (previous handoff) | 56 | $2.82 |

  This session: one sheet (st_james) for $0.08, approved with "go with the pitch roof test".
- **LLM** (claude CLI subscription, costs as the CLI reports them):

  | Ledger | Calls | Cost |
  |---|---|---|
  | `v17/llm_ledger.jsonl` | 8 | $1.06 |
  | `v18/llm_ledger.jsonl` | 56 | $2.32 ($0.41 on 12-07, $1.91 on 12-08) |

  Round 22 added nine list calls (+$0.44).

## 8. What we are looking forward to (next steps, in the order I'd suggest; ask Utkarsh first)
1. **Roofs, round 2.**
   - Use the top plan's ridge lines when the plan is kept. It draws every ridge, which is exactly what the elevations
     cannot show.
   - Guard the hip roof on tall pavilions (University College reads as stepped ramps); a mansard type may be needed.
   - Roof eaves overhang by one block.
   - Stairs instead of slab steps where the pitch is 45 degrees.
2. **The tower/chimney outline problem on undrawn sides.** The chapel's back block and right ledge need the top plan.
   - Why split rejects plans: proportions differ from the side view.
   - Possible fix: register the plan per axis instead of rejecting it.
   - Possible fix: ask the sheet prompt for a plan that matches the side view.
3. **List-call variance.** Run the list twice and keep agreeing lines, or a second cheap pass that checks mass ids.
   Costs about +$0.045 a build; still under $0.20.
4. **Colour.**
   - Sandstone-type materials drawn darker than the block: let the named block win over a wider dE when it is the same
     material family.
   - University College's darkness.
   - The castle's plank walls (it still takes colour from the old parts list).
5. **Small details.** Spire crosses keep their arms (a fence/bar cross piece); the castle finial colour.
6. **Productionise** into williamntlam/bloxy-backend (`bloxy_pipeline`). The experiment monkeypatches v8; the backend needs
   real functions. PR #2 there carries the v2 pipeline (see the project's backend-port notes).
7. Re-score the photo look (`look19.py`) after roofs; it was last run in round 20 (3-4/10 on the large builds).

## 9. Not in git (on Utkarsh's machine, local working copy)
These are git-ignored on purpose: photos (`v19/inputs/`), NB2 sheets and panels (`v19/raw/`, `v19/views/`, `v19/sheets/`),
cached list replies (`v18/cache/`), the split report (`v19/split19_report.json`, absolute local paths; `new19.py split` rewrites it), models (`v18/results/`), renders (`v19/renders/`) and `data/blocks.json`.
- Inputs are third-party photos; keep them and their credits out of git.
- The block table is derived from Mojang assets.
- The round 1-16 data bundle is described in the previous handoff.
- Without the data the code imports but cannot build. Copy the folders above or regenerate them: sheet ($0.08 a subject,
  ask first), split, build.

## 10. Standing rules
- Never print or commit secrets (FAL_KEY, BLOXY_SUPABASE_SECRET_KEY, any token/.env).
- No push to main, no merges; open PRs only when Utkarsh asks. Never run `viewer/sync.sh`; do not deploy to Vercel without
  the live-manifest check.
- Ask before any fal spend and state a cap. Target $0.10-0.20/job, max $0.30. Only one automatic redraw per build
  (<= $0.25 a build) is pre-approved, and it is off until a redraw passes its check.
- Footprint 40 (32 animals) for the old subjects; photo buildings 40-150 chosen by the list. Window-only glass; never
  `creaking_heart`; never `V2_NO_LLM=1`.
- General fixes only; no per-subject tuning; rules pre-registered (in each module's docstring) before scoring.
- Production does not use Qwen. List calls go through the claude CLI subscription, Sonnet.
- Keep reference photos, third-party photo credits and Mojang textures/JARs/assets out of git.
- Inspect renders by eye every round; after any step change rebuild every test build from its sheet.

## 11. File map (rounds 17-22)
- **`v17/`**
  - `feat17.py`: feature list, snapping, placement, check. Spire hook: `CFG["spires"]`.
  - `run17.py`, `overview17.py`, `ortho17.py`.
- **`v18/`**
  - `mass18.py`: the list call, mass parts, explained cells, colour, slab export, scoring.
  - `run18.py`, `order18.py`, overviews; `llm_ledger.jsonl`.
- **`v19/`**
  - `new19.py`: sheet / redraw / split / build / show for photo subjects; `SUBJ` table.
  - `old20.py`: old small subjects with this round's steps.
  - `depth19.py`: depth steps. `plan19.py`: top plan.
  - `mat19.py`: materials colour. `relief19.py`: recess, proud, per-cell export.
  - `spire21.py`: spires. `roof22.py`: gable/hip roofs.
  - `valid19.py`: checks against the drawings. `look19.py`: photo look (LLM).
  - `trace19.py`, `ctrace19.py`, `depth_probe.py`: debug.
  - `add_blocks21.py`, `render21.py`: bars and glass blocks for the picture renderer.
  - `cycle20.sh`, `cycle21.sh`, `cycle22.sh`: rebuild everything.
  - `run19.json` (photo builds), `run20.json` (small builds), `valid19.json`, `look19.json`, `fal_ledger.jsonl`.
- **`v15/h15.py`**: harness (size from the list: `FOOT`).
