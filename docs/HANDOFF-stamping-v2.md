# Handoff: stamping v2 + Tier-1 templates

Branch `stamping-v2-templates`, on top of `origin/feature-detect` (`bacfb4b`). Local commits only were made during the work; this branch is the first push of that series. No merge, no PR, no deploy.

## Goal and context

Build a general (not per-subject) stamping path for photo-to-Minecraft buildings: a parts list with materials and a size estimate, a materials lexicon, a v2 stencil canvas, and a catalog of templates that refit roofs, openings, trims and ornaments. Acceptance checks (D3–D8) decide which templates are on by default. Four regression subjects: `cathedral_l96`, `mosque`, `rapunzel_tower_v2`, `cn_tower`.

## Architecture

- **Parts list v2** (`pipeline/parts_list.py`, steps 1–2 of `specs/detailed-parts.md`). `run_v2.py` runs this first: `parts_list.ensure` writes `art/final/meta/NAME_parts.json` from the reference photo when it is missing; `gen_sheet` injects `parts_list.prompt_block` into the ortho sheet. Hand-written parts files are left untouched. The list carries `type` / `level` / `material` / `faces` / `photo_box` / `built_as`, and a `size_estimate {height_m, width_m, depth_m?, cues, confidence}`.
- **Materials lexicon** (`pipeline/materials.py`, `pipeline/materials_lexicon.json`). Head-noun + colour-word lookup; part-material colours are clamped and class-guarded in `mc_map` / `auto_cfg`.
- **Stamper** (`pipeline/stamp_v2.py`, wired from `run_combined.py`). Per-template cell journal (`v2_cells` sidecar), opening narrowing (an overlapping neighbour box is narrowed once at its edge columns instead of skipped), orphan drop (never finial rods / crosses), mast-gap bridge (mast-like pieces: ≥ 3 tall, ≤ 3×3, gap ≤ 8).
- **Stencil format** (`pipeline/stencil.py`). Layers: massing 0, refit 10, artic 20, open 30, trim 40, addon 50. Roles, protect, backing, journal + connectivity guard. Legacy opening adapter `from_legacy` (the cut never goes through the wall; one clamped depth per pane / door set). Template glass is registered per (face, plane). Soft roof refits yield to `shape_fit`'s own shapes.
- **Templates** (`pipeline/templates_v2.py` + `pipeline/templates_v2b.py`). Registry + `FLAGGED` + `enabled()`. Second batch lives in `templates_v2b.py` and is merged into the registry at import.
- **Acceptance** (`pipeline/accept_checks.py`). Reads `out/combined/{n}_combined_v2_cells.json` (and the report / blocks) and writes `out/combined/{n}_combined_accept.json`.
  - **D3** `|docc|` ≤ 3% of the subject's blocks.
  - **D4** facing conversions on stairs the template actually applied (the shape that reached the model) < 1%. Soft stairs overridden by `shape_fit` are not counted.
  - **D5** hit / tried ≥ 80%. When the template reports `resolvable`, only those hosts count.
  - **D6** bbox-centre mirror, 1-cell tolerance, ≥ 100 cells; mismatch minus a baseline ≤ 5 points. Baseline is the subject's own mismatch; `window_grid` uses rings only (strips excluded); `opening_trim` uses the max of opening glass and the openings' sill / head / jamb lines, each line weighted by the share of trim cells lining it.
  - **D7** coverage: `roof_skin` ≥ 0.7, `roof_revolve` / `dome` ≥ 0.8 (a cell is covered if the final block is shaped, or the family has no such variant — reported as `material_limited`); `window_grid` band glass ≥ 60% of the ring; `opening_trim` openings stamped (v2, legacy or overlap).
  - **D8** is not in `accept_checks.py`. `tools/d8.sh` (in the workdir, not this repo) runs `STENCIL_V1=1` once and v2 twice, checks that the two v2 `mc_blocks` sha1 values match, and reports wall-time overhead vs the v1 path. Measured on all four subjects: hashes matched, overhead −2% … +1%.
- **Template catalog** (`pipeline/template_catalog.json`, version 1). 36 part types and 36 templates (tier 1: 20, tier 2: 12, tier 3: 4) with `style` / `head` / `infill` / `profile` (plus `accent_material`, `symmetric`, `storeys`). v1 type names are kept as aliases; catalog keywords feed inference (`7cbe0d0`).

## Scale rule (`shape_fit.load_scale`)

1 block = 1 m at `bpm` 1. Order:

1. `art/final/meta/NAME_scale.json {"length_m"}` → `explicit`. Only the hard ceilings clamp it.
2. Haiku `size_estimate` with confidence ≥ 0.4 (`HAIKU_MIN_CONF`). Height (`s_h = h/V`) is preferred; if width is also given and `s_w = w/X` differs by more than 1.5×, the one nearer the default rule wins. Width alone only when the subject is wider than tall (or has no height).
3. Default rule (`s = min(40/H, 64/V)`, floor `min(56/H, 24/V)` when under 24 tall). Confidence < 0.4 falls here (`+haiku_low_conf`).

Then, for (2) and (3): a min-feature floor (thinnest constant-width shaft ≥ `SCALE_MIN_FEATURE`, default 2; at most 2× the scale; spires / masts / antennas / needles / chimneys / finials / columns excluded) and four ceilings, `s = min(s_floor, s_H, s_F, s_B, s_N)`:

| Ceiling | Default | Env |
|---|---|---|
| World height `s_H` | `H_WORLD = min(320, 319 - MC_BASE_Y - 2)` → 320 at `MC_BASE_Y=-60` | `SCALE_MAX_H`, `MC_BASE_Y` |
| Footprint `s_F` | 128 / max(x, z) | `SCALE_MAX_FOOT` |
| Bbox cells `s_B` | cbrt(1.5e6 / XYZ) | `SCALE_MAX_CELLS` |
| Filled cells `s_N` | cbrt(3e5 / (f·XYZ)), `f = fill_fraction` | `SCALE_MAX_FILLED` |

Hard ceilings (explicit scales): height is the world limit itself; the others × `SCALE_HARD` (1.5). If the fitted model is over 1.25× the filled budget, shape_fit refits once with the measured fill. CN Tower (Haiku height binds): 35×320×35.

## Memory fixes ported (from the bloxy-backend memfix)

In this repo the names are **not** `BLOXY_*`. Verified in `shape_fit.py` / `ortho_carve.py`:

- **Adaptive R:** `adaptive_R` halves sub-voxel resolution 8 → 4 → 2 until `W*H*D*R³ ≤ SHAPE_SUBVOXEL_BUDGET` (env `SHAPE_SUBVOXEL_BUDGET`, default `4e7`). Subjects under the budget keep R=8.
- **Trim of temporaries:** `regularise` uses int32 / float32 band arrays and `del`s them before the full-grid label; `drop_small_components` is chunked so `np.bincount` does not copy a full int64 grid.
- **Rembg:** `ortho_carve.py` caches an `isnet-general-use` session in a process-global `SESSION` and caches masks on disk. There is **no** `BLOXY_RELEASE_REMBG` (or other rembg-release) env flag in this repo, and the session is not explicitly released.

## Env vars and flags (names as in this repo)

| Var | Default | Role |
|---|---|---|
| `STENCIL_TEMPLATES` | `default` | `default` = registry minus `FLAGGED`; `all` = every template; or a comma-separated list of names (a token `default` in the list includes the default set) |
| `STENCIL_V1` | unset | `1` restores the pre-v2 stencil path |
| `STENCIL_SKIP` | empty | comma-separated template names to leave out (debug) |
| `STAMP_V1` | `0` | `1` forces the legacy stamper even when a parts list is present |
| `SHAPE_SUBVOXEL_BUDGET` | `4e7` | adaptive-R cell budget |
| `SCALE_MAX_H` | `H_WORLD` (~320) | height ceiling in blocks |
| `SCALE_MAX_FOOT` | `128` | longest horizontal side |
| `SCALE_MAX_CELLS` | `1.5e6` | bbox X·Y·Z |
| `SCALE_MAX_FILLED` | `3e5` | estimated filled cells |
| `SCALE_HARD` | `1.5` | hard / soft for footprint, bbox, filled |
| `SCALE_MIN_FEATURE` | `2` | min width of a constant-width shaft, in blocks |
| `MC_BASE_Y` | `-60` | paste height of y=0 (superflat) |
| `MC_GLASS` | `windows` in `run_v2` / forced in `run_combined` | window-only glass |
| `V2_FROM` | `prep` | start stage for `run_v2.py NAME all` (use `combined` to rerun stamping only) |
| `V2_NO_LLM` | unset | see pipeline rules — do not set this for ordinary reruns |
| `GALLERY_KEEP_JSON` | unset | keep per-tile block JSON from the gallery |

`BLOXY_MAX_HEIGHT_M`, `BLOXY_SUBVOXEL_BUDGET` and `BLOXY_RELEASE_REMBG` are **not** read in this repo.

## Default vs flagged templates

`TV.enabled()` in `templates_v2.py`. Verdicts: Opus q4, q5, q6 (workdir `fd-work/templates-impl/opus/`, not in this repo).

**Default (pass D3–D7 on every subject they stamp):** `window_grid`, `dome`, `finial`.

**Flagged, and why:**

| Template | Why flagged |
|---|---|
| `opening_trim` | Cathedral D6 is +19 pts over the per-line opening baseline. Aisle detections themselves differ per side (sills at y=8 vs y=6, bays offset). Opus q5: keep measuring like-with-like; flag if it still fails. |
| `plinth` | Mosque D6 17.0 (asymmetric minaret / wing footprint). |
| `roof_revolve` | Rapunzel D6 19.2 (90 of 125 cells material-limited: terracotta has no stairs); cathedral D6 11.0 (one of the twin towers gets a ring at a different height because the meshes differ). |
| `roof_skin` | Passes on all four when `roof_revolve` also runs. With revolve flagged, it takes the mosque's round roofs (116 cells) and fails D6 there (8.9). Opus q6: flag it until it leaves revolve-candidate (round-footprint) roofs alone. |
| `cornice`, `chimney`, `wall_pattern` | Never triggered on these four subjects (no D5 / D7 evidence). |
| `arcade_trim` | Mosque D5 2/3. |
| `buttress_caps` | Cathedral D5 0/2 (legacy piers already shaped). |
| `gable_trim` | Cathedral D5 0/1. |
| `parapet_trim`, `balcony_ring` | They pass where they fire (mosque 10 / 24 cells, cathedral parapet 3) — too little evidence. |
| `pilaster`, `column`, `dormer` | Did not trigger on these four; covered only by the gallery and `tests/test_templates_v2b.py`. |

## Results (final default run)

72 tests collected, 72 passed (`python -m pytest -q tests` in `pipeline/`). Combined reruns used `V2_FROM=combined` under the default template set. Peak RSS is the largest process in the tree (`rss.py` / `run1.sh` in the workdir). CN “old” is a fair legacy baseline: `STENCIL_V1=1` under the new height rule (44,286 blocks, 0 glass, 0 part checks) — not the pre-rule 15×129×15 model (2,825 blocks).

| Subject | Dims (X×Y×Z) | Blocks old → new | Glass | Parts | Conflicts | Peak RSS |
|---|---|---|---|---|---|---|
| cathedral_l96 | 56×102×99 | 173,986 → 174,235 | 1,863 → 1,863 | 11/11 | 0 | 638 MB |
| mosque | 44×36×42 | 15,516 → 15,525 | 61 → 63 | 10/10 | 2 | 186 MB |
| rapunzel_tower_v2 | 35×65×26 | 3,949 → 3,949 | 21 → 21 | 3/3 | 0 | 166 MB |
| cn_tower | 35×320×35 | 44,286 → 43,858 | 0 → 456 | 0 → 2/2 | 0 | 336 MB |

Stray glass 0 and `creaking_heart` 0 on all four. Mosque glass 61 → 63 is from narrowing a body-window box that used to be skipped as overlapping the slits. Mosque's 2 canvas conflicts are `arcade` vs `_unlisted:opening.lancet` at layer 30 (legacy arcade, not the flagged `arcade_trim` template).

Stamped cells on the default set: mosque dome 34 + finial 3; rapunzel finial 3; CN `window_grid` 1,031 + finial 39; cathedral finial 77.

## How to run

From `pipeline/`, with the same Python the tests use:

```bash
# tests
python -m pytest -q tests

# gallery (the script itself sets STENCIL_TEMPLATES=all so flagged templates appear)
python template_gallery.py /tmp/gallery --sizes 24,48,96
python template_gallery.py /tmp/gallery_terracotta --palette terracotta

# one subject, stamping only (combined stage), default templates
V2_FROM=combined python run_v2.py mosque all
python accept_checks.py mosque

# every template (flagged included)
STENCIL_TEMPLATES=all V2_FROM=combined python run_v2.py mosque all
```

`run_v2.py NAME all` starts at `V2_FROM` or `prep`. Stages include `parts`, `sheets`, `mesh`, `paint`, `shape`, `carve`, `colour`, `map`, `combined`. A full run from `prep` can spend fal (ledger `V2_LEDGER`, cap `V2_CAP`); combined-only reruns do not.

## Pipeline rules

- Glass is window-only (`MC_GLASS=windows`; `run_combined` forces it). Stray glass (glass outside stamped openings) must stay 0.
- `creaking_heart` is banned in `mc_map` (mob-spawner log, never a building block) and must stay 0 in the audit.
- `parts_list` runs at steps 1–2, before the sheet / mesh / stamp.
- Do **not** set `V2_NO_LLM=1` for offline reruns when the geometry is unchanged. The feature-detect Haiku calls then hit the cache at $0, while `--no-llm` switches to the image-only detector and drops windows (CN pod glazing was 58 → 1 glass when this was tried).

## Open next steps

- **Symmetry fixes**, then a full D3–D8 rerun, before promoting flagged templates: `roof_skin` should leave revolve-candidate (round-footprint) roofs alone even when revolve is off; `roof_revolve` should skip materials with no stair variant and stamp mirrored twin towers together or not at all; `plinth` should skip or symmetrise when footprint symmetry is below a fixed threshold; `opening_trim` needs the window detections themselves to be side-symmetric (the remaining D6 is inherited from detection).
- **New-subject testing** (not run here): e.g. a capitol / Victorian house, plus more evidence for the second-batch templates on subjects that actually trigger them.
- **Port to bloxy-backend as a separate PR.** This repo is `mc-voxel-builder` only. A bloxy-backend memory-fix PR was referred to in this work as still open; its current status was not verified from this checkout (no `bloxy-backend` repository is visible under the `utkarsh-gpt` GitHub account used here).

Workdir artifacts (not in this repo): old-vs-new renders and the combined grid under `fd-work/templates-impl/renders/`, galleries under `fd-work/templates-impl/gallery/` and `gallery_terracotta/`, CN new-scale baseline under `fd-work/templates-impl/old_v1_newscale/`, metrics in `fd-work/templates-impl/metrics.json`.
