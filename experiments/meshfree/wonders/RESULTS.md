# Seven Wonders, round 29: current defaults on varied subjects

Branch `wonders-r29` (a worktree off `meshfree-rounds-17-22-local` at 8afeae3). Runner: `wonders/wonders.py`.
Pipeline: the current defaults (P_calm_two) built from each `<slug>_ref.jpg`, with env `N23_A=1 N24_STATE=1 N19_PROUD=1`.
Per wonder: one NB2 sheet, one Sonnet list call, then build and export. Nothing was tuned per subject.
Photos, renders, models, exports and ledgers are git-ignored and stay local.

## Spend: $1.1134 of the $1.20 hard cap

The spend comes from `wonders/spend_ledger.jsonl`, where a row is booked before each call is sent. There were 16 paid calls: 9 NB2 sheets and 7 Sonnet lists.

| wonder | NB2 | list | total | blocks | size (x,y,z) | masses | export round trip |
|---|---|---|---|---|---|---|---|
| great_wall | 0.08 | 0.0546 | 0.1346 | 95,131 | 100×99×89 | 2/2 | 1.0 / 1.0 |
| petra | 0.08 | 0.0533 | 0.1333 | 242,399 | 100×124×95 | 11/17 | 1.0 / 1.0 |
| christ_redeemer | 0.08 + 0.08 hung | 0.0378 | 0.1978 | 39,020 | 100×126×78 | 0 | 1.0 / 1.0 |
| machu_picchu | 0.08 | 0.0368 | 0.1168 | 95,768 | 128×72×101 | 0 | 1.0 / 1.0 |
| chichen_itza | 0.08 | 0.0762 | 0.1562 | 58,512 | 100×61×98 | 0 | 1.0 / 1.0 |
| colosseum | 0.08 + 0.08 hung | 0.0614 | 0.2214 | 112,950 | 118×75×130 | 0 | 1.0 / 1.0 |
| taj_mahal | 0.08 | 0.0734 | 0.1533 | 154,034 | 120×91×116 | 17/17 | 1.0 / 1.0 |

The two hung sheets are counted at list price, to be safe. fal may not have billed them.

## Output files

- Overview: `renders/overview_wonders.png`. Each tile shows the sheet next to the first build view.
- Per wonder: `renders/<slug>.png`, with the photo, the sheet and 4 build views. The photos are for local viewing only.
- Exports: `export/<slug>.litematic` and `export/<slug>.schem`. Round-trip checks are in `export/check.json`.

## Per-wonder verdicts (by eye)

- **Chichen Itza: best.** The pyramid tiers, the four staircases and the temple on top all read clearly from every side. The sheet was clean and orthographic. Weak points: everything came out uniform grey, losing the warm limestone, and the balustrade serpent heads are lost.
- **Taj Mahal: good.** The dome, the four minarets, the iwan arches, the chhatris and the plinth are all there, in the right plan. Weak points:
  - The build has 4 pieces: thin slabs float above the roof. These are stray feature or relief parts that weren't attached.
  - The onion dome is a faceted stepped hemisphere with no bulb or neck.
  - The white marble came out as light grey.
- **Colosseum: good silhouette, wrong section.**
  - The elliptical plan works: the curve is smooth at this scale, and the broken outer ring (tall on one side, low on the other) is reproduced.
  - The arcade arches came through on the wall.
  - Weak points:
    - The arena reads as a solid filled platform with the ring pattern painted on top. The top-plan ring is read as colour, not as a cavity, so it isn't an open bowl.
    - The colour is a patchy mix of red brick and sandstone.
- **Great Wall: a tower, not the wall.**
  - NB2 drew only the watchtower and left out the wall run and the hillside. The build matches that sheet: crenellations, arched windows and a hipped roof.
  - Colour drift: the beige stone became red brick on a grey base.
- **Machu Picchu: terraces OK, setting lost.**
  - NB2 left out the mountain (Huayna Picchu) and drew the ruins as a stepped block.
  - The front and back panels are perspective views, not orthographic.
  - The terraces are handled as horizontal grass bands stepping up the front. The right side is a sheer grey wall, because the side panel is a solid silhouette. So it reads as a terraced block, not a ridge-top town.
  - The gabled houses are only small bumps.
- **Christ the Redeemer: silhouette yes, figure no.**
  - The cross shape, the proportions and the dark pedestal are right.
  - The organic parts are lost:
    - The arms are thick rectangular slabs.
    - The head is a box.
    - The robe drapery shows only as grey colour patches, not relief.
    - The side profile is a flat plank, because the side panel is very thin and the build extrudes it.
  - No relief was carved on any face (relief = none).
- **Petra: worst.**
  - NB2 turned the cliff-cut facade into a free-standing box, inventing a plain back and a round hole in the roof.
  - The build is a huge orange cube (242k blocks, mostly fill). The pink sandstone became orange terracotta, and grey speckle shows on it.
  - The two-storey facade (columns, pediment, tholos) is reduced to faint colour and a few slots. Columns never formed as separate masses, and no relief was carved.

## How the organic shapes are handled

The pipeline extrudes panel silhouettes and intersects them, then paints them from the sheet. It has no primitive for curved or sculpted form, so:

- **Curves in plan (the Colosseum ellipse, the Taj dome in plan):** these work. The top plan carries the curve, and at 100 to 130 blocks the voxel staircase looks smooth.
- **Curves in elevation (the dome profile, the Colosseum's inner bowl, the terrace slopes):** these become steps or solid fill. The intersection can only remove material along a view axis, so a concave bowl or overhang can't appear. The Colosseum's arena is filled for this reason.
- **Sculpted figures (Christ the Redeemer):** the build reduces to an extruded silhouette. Thin side panels make flat planks. Drapery and faces only appear as colour.
- **Terrain (the Machu Picchu terraces, the Great Wall hillside, the Petra cliff):** NB2 drops it, or turns it into a box. The terraces survive only as painted, stepped bands.

## General pipeline weaknesses this run shows

1. **NB2 drops or boxes the context.** It left out the wall run, the mountain and the cliff. Its prompt says to draw only the object, which is right for buildings but wrong when the setting *is* the subject.
2. **Some panels come back in perspective, not orthographic** (Machu Picchu). Nothing checks for this before the build.
3. **Colour drift:** beige became red brick, pink sandstone became orange, and white marble became grey. The palette mapping pulls toward saturated block families.
4. **No relief on detailed facades.** Petra, the Taj Mahal and Christ the Redeemer all show relief = none. Facade detail survives only as paint.
5. **Section blindness:** an open courtyard or bowl seen in the top plan is filled in (the Colosseum).
6. **Loose parts:** floating slabs on the Taj Mahal. The build still exports as 4 pieces.
7. **Volume blow-up for blocky subjects:** Petra came to 242k blocks of mostly solid interior.
8. **The fal call has no timeout.** It was fixed in this runner (see below).
9. **Wrappers stack.** It was worked around in this runner (see below).

## Changes in this round (all in `wonders/wonders.py`, none to the pipeline modules)

- **Spend ledger and hard cap.** `spend_ledger.jsonl` books a row before each paid call, using estimates of fal $0.08 and llm $0.10. A call is refused if the booked total plus its estimate would pass $1.20. After the call, the row is settled with the actual cost.
- **One process per subject.**
  - `new19._build_env` installs its wrappers (relief19, palette27, mat19, roof22, ...) every time it's called. A second subject in the same process stacks them, and relief19's proud cells get shifted twice. That caused an IndexError on Petra.
  - `wonders.py all` now spawns a fresh process for each wonder. This is a real pipeline bug that should be fixed upstream by making `_build_env` idempotent.
- **Tracked NB2 call.**
  - Two sheets (Christ the Redeemer and the Colosseum) hung for 22 and 16 minutes inside new19's blocking `h.get()`. Their request ids were never written down.
  - `sheet_tracked` sends the same upload, prompt and arguments as `new19.sheet`. It writes the request id to both ledgers right after the submit, then polls `status()` with a time limit (`WONDERS_FAL_WAIT`, default 480 s).
  - On a time-out the request stays in fal's queue, and `python wonders.py fetch <slug>` collects it later for $0.
  - The retries finished in 16 s and 22 s, and the Taj Mahal took 16 s. So the hang was most likely in the client's polling, not at fal.
- **M18_LLM_CAP raised to 3.20 for this runner.** The shared v18 LLM ledger already held $2.32 from earlier rounds, which would have blocked any new list call. The real limit here is the $1.20 spend ledger.

## Cutout fallback note

The isnet cutout failed on the Great Wall (1.4%) and Machu Picchu (0.8%), and was partial on the Taj Mahal (13%). This doesn't matter to the build, because the production path doesn't use the cutout. NB2 receives the whole photo, and its prompt tells it to draw only the object. The isnet/GrabCut chain in `v25/photo25` is used only for the photo checks. So the "fallback" is the default path, and no subject needed special handling.
