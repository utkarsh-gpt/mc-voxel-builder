# Round 24 PLAN (planning only, 2026-12-09). Nothing here has been run: no fal, no LLM call, no pipeline change.
Two jobs: (1) a stricter ortho sheet prompt (+ optional template); (2) a relief rework so framing can be slabs, stairs, walls, fences.
Base for every build: round 23 track A on (`N23_A=1`). Both jobs use switches that are OFF by default.

## 0. Facts found while planning (all read from the code or the cached files, $0)
- Sheet today: `new19.photo_prompt` + `STYLE`, 1:1 1K, photo only, no template, $0.08. Redraw (`new19.redraw`) = one more $0.08.
- The sheets are drawn dark: object L* median UC 44.8, St James 46.6 (Robarts 56.0, Mississauga 62.5). STYLE already says "flat albedo", so wording alone did not work.
- BUG, found by reading a tavern export back: `.schem` / `.litematic` lose all block properties. The palette `state` is written as `minecraft:<id>` with no `[props]`, and `mc_render.export` uses `state`. Top slabs become bottom slabs, trapdoors lose facing/open, walls/panes lose connections. model.json and the viewer keep them. This must be fixed first or no stair/slab work can reach the file.
- "Shelves": the code only builds trapdoors. The renderer knows the 26.3 `shelf` shape and blocks.json has 13 wood shelves, but nothing places them.
- Cached lists already name the shapes needed (`tower cornice`, `left string course`, `roof coping`, `balcony rim`, `porch left post`, `buttress 1`, `front steps`, `base plinth`, `corbels`, `upper rail`).

## 1. Stricter sheet prompt
### What earlier rounds learned (so we do not repeat them)
- v7: first six-view sheet: left panel copied the front (5/7), top missing, castle in perspective with shadows, labels. Fixed later by split + panel checks.
- v9: 2-call NB and Seedream with a labelled template FAILED (copied panels, frames and labels drawn, blank panels, guide lines drawn; Seedream unusable). The NB2 2x3 sheet with blue ground / red top guide lines was the best generator; its repeats failed by wrong face (back = front copy), not by scale.
- v10 draft / v11: template with the real front pasted in, no guides, no labels. Panels came out same-scale. Remaining failures were meaning (fox tail), not layout. v12 draft and v13 (a second model family) and v14 (depth guard) added consensus rules; the guard was "a wash". None of them touched colour, ridge lines or plan proportions.
- r19: photo -> sheet with text only (today). Redrawing the school's back panel did not fix it (62% still different): re-asking with the same style repeats the error.
### What is new (not a repeat)
- A template that carries NO text and NO real front: fixed cell boxes, one ground line per elevation cell, vertical width guides and a depth guide on the plan cell, all in #EEEEEE (above split8's "not background" cut of 235, so left-over guides are ignored). v9 used coloured lines plus labels in one prompt; v11 used a pasted front. Guides of this kind on a photo-only sheet are untested.
- The colour rule is measured, not only worded (below). The plan is told to be drawn FIRST and the elevations derived from it, with the mirror rule spelt out (what is on the plan's right appears on the LEFT of the back drawing).
### Rules in the new text (fixed in `v24/prompt24.py` docstring BEFORE any paid call)
1. Colour: "true colours of the photo under neutral white daylight, as the lightest clean surface colour: no shading, no darker edges, no ink or outline around windows, edges, walls; stone is drawn as its sunlit colour". Free check: object L* median within 8 of the photo's building pixels.
2. Plan: draw EVERY roof ridge and hip as a thin line, same hue as the roof, about 20% darker (not black), 1.5-2% of the cell wide; valley lines the same. This keeps round 23's rule 7 (ridge = line peak) working while "no ink outlines" still holds for walls (the two rules are in tension; this is the main risk).
3. Plan proportions: plan width = front width, plan depth = right-side width, plan touches the template's width guides exactly as the front touches them; front edge at the bottom.
4. Back vs plan: "every part that reaches the ground on the plan's top edge is on the back drawing at the mirrored place; nothing is drawn in front of the dome/tall part unless the plan shows it" (Mississauga).
5. Thin parts: crosses, spires, chimneys, flag-free finials are drawn at least 2% of the object's width and in their true colour, never thinner (they are exaggerated at most 3x; the old text said "true proportions" and they vanished).
- Variants: V0 = today's text (existing sheets, $0); S = strict text; ST = strict text + template as image 2.
### Free sheet gates (new `v24/sheet24.py`, tested on the 4 existing sheets first)
colour L* gap <= 8; plan stretch <= 1.20; ridge found by roof23 on the plan (St James, cathedral); valid19 `sheet` disagreement <= 0.35; thinnest spire/chimney row >= 1 block; 4/4 panels kept by split8; no guide ink left.

## 2. Relief rework (`v24/frame24.py`, switch `N24_FRAME=1`; `N24_FRAME_RULES=sill,lintel,cornice,parapet,column,buttress,steps` for ablation)
### What it does today (`v19/relief19.py`, feat17 place())
- `recessed` (window, door, opening): the wall cell is cut, a glass pane (or the drawn colour) sits one block in; needs 80% of the cells cuttable and no outline change.
- `proud` (band, beam, trim, other): one block is set OUTSIDE the wall in front of every painted cell; the cells live outside the grid and the export grows the model; corners between two faces are filled with full blocks.
- Shape: builds with longest side > 60 blocks (St James 80, UC 130, Robarts 110, Mississauga 110) always get a FULL block of the nearest colour. Builds of 60 or less get an open bottom-half trapdoor if one is within dE 25 of the drawn colour and of a material kind the list names, else a full block.
- Trapdoors exist only in wood (13), copper (8), metal (1). Stone, brick, plaster builds never get thin framing. Kinds spire/sign/light/marking/eye/nose/mouth/wheel are not given relief.
- Today only the tavern really uses it (1,219 trapdoors). `shelf` is not built.
### Proposed shape by job (drawn height/width in blocks decides; same ladder as spire21: 0.19 / 0.375 / 0.75)
| job (list kind + name words) | shape and state | note |
|---|---|---|
| window sill (trim/band "sill", row under a window) | slab, type bottom, one block out | half-high ledge |
| lintel, hood, door head ("lintel","hood","canopy edge") | slab type top; upside-down stairs at both ends | |
| cornice, string course, coping, frieze, corbels, eaves ("cornice","course","coping","eave") | drawn height < 0.75 block: slab (top); 0.75-1.5: stairs half=top, facing = the wall side (overhang lip); > 1.5: full block as now | eaves also from roof23's eave rows (round 23 left overhang undone) |
| buttress ("buttress", vertical strip >= 1 wide, >= 4 high) | full block shaft + stairs half=bottom facing the building as its sloping cap; an extra stairs every 8 rows on tall ones | |
| parapet, railing, balustrade, balcony rim | wall (stone/brick/concrete families) or fence (wood, nether brick), `up=true`; connections north/east/south/west from neighbours | glass rails: pane/bars as now |
| column, post, pillar, mullion (vertical, <= 1.5 wide, >= 3 high) | width < 0.375: fence; < 0.75: wall; else full block | reuses the spire21 ladder |
| steps, plinth steps ("steps","stairs") | stairs half=bottom facing away from the wall, one block out per block down, at most 4 treads | |
| anything else | as today | |
- Size limit: the 60-block gate stays only for the old trapdoor path. Slabs, stairs, walls and fences are allowed at any size, because they are chosen by drawn size, not by build size.
- Fallbacks keep the outline: no block of the wanted shape in the right material -> the full block as today (counted in the report).
### Material family
Start from the block the colour stage already gave the feature (`ids[j["bi"]]`). Variant = a block of the wanted shape with the SAME textures (top/side/bottom) in blocks.json. Exists for 99 of 375 full blocks (slab/stairs 97; wall 29; fence 13). By palette share it covers about 94% of UC, 82% of Robarts, 69% of Mississauga, 22% of St James. No exact twin: nearest colour among that shape in the same material kind (mat19.KIND) within dE 12, else 25, else full block.
### Naming and lists
- Cached lists suffice: rules read `name` words plus kind plus the drawn box. 0 new list calls, so $0 fal and $0 list for this whole job.
- Only if the pilot shows the names are too loose: add a hint letter to the F line (`s` slab, `t` stairs, `w` wall, `f` fence). That needs new list calls for every build (9 lists, about $0.48 as logged on the subscription, fal $0) and changes other list content by chance. Not planned.
### Renderer and export
- `mc_render.boxes` already draws slab bottom/top/double, stairs (facing, half top/bottom, straight/inner/outer; the raised step is on the `facing` side), wall/fence/pane/bars from connection props, shelf. Spire21 already writes wall/fence props through `CTX["cell"]`; panes get connections in relief19's `to_model_json`.
- To add: (a) write the palette `state` as `minecraft:id[prop=value,...]` so .schem/.litematic keep slab type, stairs facing/half, trapdoor state (the bug above; export files only, no build change); (b) connection props for wall/fence cells outside the grid (same neighbour pass as panes); (c) stairs `shape` is `straight` only at first, corners keep full blocks.
- Free checks before any build: a 3x3 render of every facing x half; export -> litemapy read-back equals model.json for 100% of voxels.
### Scoring
valid19 detail and relief (relief must stay >= 0.80), outline unchanged within 0.005, block count within 3%; new report `rep["frame24"]` (cells per shape, fallbacks); by eye: zoomed crops (window row, cornice, parapet, steps) from two angles per large build; scores table as in round 23.

## 3. Budget (binding: $0.70 fal total, target $0.15 and hard limit $0.20 per build; list cost counted as logged)
Lists today: St James $0.0456, UC $0.0574, Mississauga $0.0529, Robarts $0.0668 (tavern $0.058, castle $0.052). Sheet $0.08.
| variant | fal | list | per build |
|---|---|---|---|
| V0 today (existing) | $0 | $0 (cached) | $0.126 SJ / $0.137 UC / $0.133 MSS / $0.147 Robarts (already spent) |
| S strict text | $0.08 | new, about the same | $0.13-0.15 (at/under target) |
| ST strict + template | $0.08 (v11 sent two images for $0.08) | new | $0.13-0.15 |
| any variant + a redraw | $0.16 | new | $0.21-0.23 = OVER the hard limit for every subject |
- The redraw does NOT fit. It also failed once (r19). Plan: no redraw in round 24; a failed sheet is recorded, not redrawn. `BUILD_FAL_CAP` for new calls = $0.08.
- Relief rework: $0 per build.
### Test matrix (exact fal)
| option | sheets (each $0.08) | fal total | new list calls | max logged list cost |
|---|---|---|---|---|
| A: no new subject | St James S, ST; UC S, ST; Mississauga S, ST (6) + Robarts with the winner (1) + 1 spare for a call that returned no image (billed only on success) | 7 = $0.56 (8 = $0.64 max) | 7 | about $0.40 |
| B: one new subject (recommended) | the same 6 + cathedral (`viewer/refs/cathedral.jpg`, never used, a Gothic roof/buttress/spire test; windmill is the alternative) with V0 and the winner (2) | 8 = $0.64 | 8 (cathedral V0 included) | about $0.46 |
- Both leave at least $0.06 under the $0.70 cap. A 9th sheet would be $0.72, so there is no room for both Robarts and a new subject.
- Why B: St James, UC and Mississauga are the subjects the rules were written from; only a new photo shows whether the prompt generalises (the v12 lesson). Cost of B: Robarts (passes today) is not re-checked.
- A ledger `v24/fal_ledger.jsonl` books each call BEFORE it is sent; `N24_FAL_CAP` defaults to 0 so no paid call can run by accident; the cap is set to 0.64 only for stage 2-3 below.
- Order inside the paid part: stage 1 S on St James, UC, Mississauga ($0.24); stage 2 ST on the same three ($0.24); stage 3 winner on the new subject (B) or Robarts (A) plus V0 for the new subject. Lists and builds run only for sheets that pass the free gates.
- List calls go through the claude CLI; each is logged like a paid call in `v18/llm_ledger.jsonl` and counted in the per-build cost.

## 4. Order of work
1. $0 prep: export-state fix (N24_STATE), 3x3 shape render test, `sheet24.py` gates measured on the 4 existing sheets, `prompt24.py` + template images + `frame24.py` rules written into docstrings (nothing scored yet).
2. Relief rework on cached lists, ablate per rule; rebuild ALL 12 builds per rule set (A base, A+frame, each rule on its own once).
3. Freeze the prompt text and thresholds. Paid stages 1-3 (above), gates after each.
4. Builds from passing sheets (A + frame as the base), valid19 + by eye.
5. NOTES round 24, one local commit on `meshfree-rounds-17-22-local` (code and notes only), report.

## 5. Switches (all default off)
`N24_FRAME`, `N24_FRAME_RULES` (list), `N24_STATE` (properties in export), `N24_PROMPT=strict|strict_tpl`, `N24_FAL_CAP` (0 = no paid call), `N24_LIST` (allow list calls, with `N24_LIST_CAP`, default 0). `M18_OFFLINE=1` stays set except for the capped list calls.

## 6. Rebuild after each step
Every test build (st_james, UC, robarts, mississauga_ss, castle, tavern, pagoda, onion_church, santorini_chapel, fox, bus, panda) with `N23_A=1`, using `v23/cycle23.sh`-style runs (about 3 minutes each variant). Base run first, then each switch alone, then together.

## 7. Success criteria
- Prompt, per subject against V0 (gates in section 1): fewer failed gates than V0 on at least 2 of 3 subjects, no panel lost, valid19 outline/colour/detail not lower than A base by more than 0.03 and better on two of three. UC colour gap <= 8; Mississauga `sheet` <= 0.35; plan stretch <= 1.20 on all; ridge read on St James and the new subject. Tie between S and ST: S (simpler).
- Relief, per rule: detail >= A base - 0.02 everywhere and +0.03 on at least two large builds; relief >= 0.80; outline within 0.005; by eye better on 3 of 4 large builds; export read-back 100%.
## 8. Stopping rule
No stacking fixes. A variant that fails its criteria is written down as tried and dropped; no third prompt variant and no redraw. If S fails the gates on 2 of 3 subjects in stage 1, stage 2 and 3 are not run (spend stays $0.24). A relief rule that fails is switched off alone; if no rule passes, round 24 ships nothing for relief and says so. The ledger cap stops any call that would pass $0.64 fal or $0.20 on one build.

## 9. Open questions for Utkarsh
1. New subject (option B, cathedral photo from viewer/refs) or no new subject (option A, Robarts regression instead)?
2. Is a ridge line drawn as a slightly darker tone of the roof colour acceptable, given "no ink outlines" elsewhere?
3. If the pilot says names alone are too loose for the shapes, may I spend about $0.48 (logged, subscription) on new list calls in a later round?
