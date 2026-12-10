# Round 27 PROGRESS (implementation of v27/PLAN.md; approved pt47u 2026-12-09 23:57 EST: "try em all and show me comparisons")
Rules: base A2 env (cycle25: N23_A=1 N24_STATE=1 N19_PROUD=1 M18_LLM_CAP=2.6 M18_OFFLINE=1), $0 fal, no list/LLM calls, switches N27_* off by
default, docstrings before scores, every build rebuilt per cycle, crops by eye, local commit only. E (list-prompt tweak) NOT approved.
Variant grid asked: LEAK alone; LEAK+PAINT x A(calm/mottled) x B(single ramp/two materials); best (or all) with D (flat/stairs) on/off.

## Log (America/Toronto)
- 23:58 start. Step 1 = Stage 0 table27.
- 00:02 Stage 0 done: v27/table27.py -> cache/blocks27.json (374 blocks; agreement with blocks.json side OKLab 347/357 = 0.972, PASS >= 0.95; mismatches are faces_differ blocks). score27.py written (rules in docstring), calibration PASS: P1 cathedral BI B1 .182 < A2 .209, P2 st_james A2 .121 < B1 .196, valid19 colour guard wrong on P1 (B1 .530 < A2 .726); P3 UC N/A. A2 scored (runs/A2/score27.json).
- 00:03-00:08 Stage 1 code: palette27.py (rules R1-R7, P1-P5, leak rules in the docstring; R7 amended after a DRY plan printout of the 5 large builds, BEFORE any build or score: bases first, no chiseled/cracked/mossy/moss in ramps). Hooks: one line each in v19/new19.py and v19/old20.py (N27_PLAN/LEAK/PAINT; off = A2). cycle27.sh, render27.py. score27 plan_of uses runs/<tag>/plans (plumbing amendment, no rule change). Erratum added to PALETTE_PROPOSAL.md -> PLAN section 0.
- 00:08 cycle PLAN (N27_PLAN=1, report only) started; must be byte-identical to A2.
- 00:12 PLAN cycle done: all 14 models byte-identical to v26 A2 (sha), ledgers unchanged; plans + swatches for 10 subjects with materials (fox/bus/panda have no material list -> no plan, untouched).
- 00:22 LEAK v1 scored (residual leaks = slab cells from mass18's writer + mass rule bug) -> L-amendment documented in palette27 docstring; P_calm_two v1 (pre-amendment) kept as runs/P_calm_two_v1. LEAK2 cycle started.
- 00:26 LEAK2 scored: leaks ~0 but St James colour guard .905->.558 (roof masses took packed_mud: PLAN's 'roof masses -> roof ramp' rule had been left out of the code). Implemented (documented in palette27 docstring); queue killed and restarted: LEAK3 then the 8 PAINT/D cycles.
- 00:41 P_calm_two / LEAK3 by eye: cathedral stone spires (cone masses) turned slate. PLAN step 1 maps a mass to a material by its M colour; implemented (docstring). Queue killed and restarted: LEAK4 + 8 PAINT/D cycles. Earlier tries kept as runs/LEAK, LEAK2, LEAK3, P_calm_two_v1, P_calm_two_v2, P_calm_single_v2.
- 00:48 LEAK4 (final LEAK) scored: leaks 0-0.003 on all 5; ids/elevation A2->LEAK4: st_james 27->11, UC 16->10, robarts 18->5, miss 16->4, cathedral 10->4; guards: st_james colour .905->.558 (top view: polished_basalt full roof cells replace cobbled_deepslate slabs), robarts colour -.039, cathedral colour -.028; miss detail .32->.384. Queue running P_calm_two (started 00:45).
- 00:57 P_calm_two, P_calm_single done + scored (colour guard drops large: named blocks lighter than the drawing, as B1 in r26; single on Mississauga merges brick into the main 'penthouse' wall group -> colour .279). Queue on P_mot_two.
- 01:09 P_mot_two done + scored; queue on P_mot_single.
- 01:32 queue done: all 9 cycles (LEAK4, P_calm/mot x two/single, D_ x same) built with no traceback, ledger shas unchanged in every cycle; all scored.
- 01:33 renders started (swatches, cmp, crops, overview, small); D runs use flat blocks on Robarts (15k cells), Mississauga (20k), castle/onion/santorini/tavern, none on St James/cathedral (their trim/roof picks stay textured), frame24 stairs on UC/Miss.
- 01:34 exports: export27/<s>_<tag>.{litematic,schem} for A2, LEAK4, P_calm_two, P_mot_two, P_mot_single, D_mot_two (30 pairs), all read back exact 1.0 (state24, N24_STATE=1). Not committed.
- 01:47 wrap-up: renders/overview27.png (5 large x photo|A2|LEAK4|P_calm_two|P_mot_two|P_calm_single|D_mot_two, aligned, big headers; v27/over27.py composes it from cmp_<s>.png). RESULTS.md written (tables from score27.json, calibration, variant meanings, criteria, by-eye notes, recommendations). NOTES round 27 added. No builds, $0.
