# Round 14 pre-registration (written BEFORE any P14 build was scored) — Dec 6, 2026 4:33 PM Toronto (EST)

Scope: FREE only. No fal calls, no Qwen input anywhere (no depth votes, no panels), no new LLM spend (cached parts via PARTS_ALIAS only, never V2_NO_LLM=1).
Pool = existing NB2 sheets only: o5 (r11 pasted-front sheet / r13 sheets), o4 and o4r (r9 NB2 sheets, where they exist). o1 (Qwen) is excluded.
Variants:
- P14a (ablation) = P12Ln machinery with o1 removed from the pool, UNCHANGED round-12 consensus (no guard).
- P14 (final, the pre-registered design) = P14a + guard G14 below.
Both carve front + right + back (if it agrees) only: no top carve, no left carve. Low-trust front rule (castle) kept.
Honesty note: I knew from rounds 9-13 that single-sheet side extents can be contaminated (fox tail stretch, santorini bell tower). The guard was designed from that knowledge and from principles, before computing any P14 metric. Rule is frozen; no retuning after scoring.

## G14: robust depth from NB2-only evidence (general, no per-subject constants)
Per sheet (source) up to THREE depth estimators of rho = D/W:
 E1 side extent (as round 12: width-anchored vs the sheet's scale reference, height-anchored if fit-to-cell; flat12>=.5 else rejected), weight as round 12.
 E2 top footprint (both orientations; the orientation closest to the median of the sheet's other estimators is used), weight .8*trust.
 E3 NEW row-profile ratio (guards against appendages that inflate the side extent): height-normalise the sheet's own front mask and side mask to 100 rows; rho_prof = median over core rows (front row width >= 40% of its max) of side_row_extent / front_row_extent. Weight .8*trust.
Combination:
 1. Weighted median (log space) over all estimators of all NB2 sheets = centre.
 2. rho = weighted geometric mean of the estimators within +-15% (ln) of the centre (single outliers, e.g. a stretched tail, cannot move it).
 3. 'Supported' is reported as before (>=2 sources); with a single sheet it is explicitly marked single-sheet (shared-bias caveat: NB2 sheets from the same model/prompt may share a bias, so agreement between them is weaker evidence than a second family).
 4. Carving side panel = the side candidate whose own extent rho is closest to the final rho (tie: higher weight). If its extent is >25% off the final rho it is flagged 'contaminated' in the selection log; it is still carved but resized into the consensus depth (no per-subject trimming).
 5. Back panel rule unchanged (IoU vs mirrored user front >= .85, flat12>=.5).
Animal-pose depth cap: NOT used (the median guard replaces it; a hard cap would be a magic number).

## Bar (unchanged): dims err <=15% vs v8 dims, match >= v8-.08, IoU vs Tripo >= v8-.05, no wrong pose; plus visual cleanliness read by eye (Utkarsh judges by eye).
