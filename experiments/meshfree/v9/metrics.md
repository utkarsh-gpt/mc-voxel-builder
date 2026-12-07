# Round 9 — paid view generation, 4 options × 4 subjects (castle, tavern, fox, bus)

Subjects: castle, tavern, fox, bus (2 buildings, 1 animal, 1 vehicle). All builds use the v8 pipeline unchanged with cached Sonnet parts (no new LLM calls).
Drawing match and thin recall are measured against the **original** 4 drawings, so they show how consistent each option is with the user's input.

## v8 baseline (original 4 drawings)

| subject | IoU vs Tripo | drawing match | thin recall | fullness | clean |
|---|---|---|---|---|---|
| fox | 0.52 | 0.932 | 0.861 | 1.19 | 3.94 |
| castle | 0.544 | 0.832 | 0.787 | 1.56 | 0.06 |
| tavern | 0.663 | 0.95 | 0.815 | 1.38 | 2.04 |
| bus | 0.536 | 0.948 | 0.775 | 1.84 | 0.2 |

## Option × subject

| input | views kept (split8) | dropped by split8 | route | ghost % | pair IoU f/b | pair IoU r/l | match | thin | IoU Tripo | full | clean | dims |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| o1_castle | front,right,back,top |  | building | 14.0 | 0.909 | None | 0.734 | 0.711 | 0.324 | 0.73 | 7.51 | [40, 35, 37] |
| o1_castle (no top) | front,right,back | (top removed) | building | 15.8 | 0.909 | None | 0.739 | 0.711 | 0.348 | 1.03 | 7.39 | [40, 35, 37] |
| o1_tavern | front,right,back | top: looks like an elevation (front: IoU 0.83) | building | 0.0 | 0.926 | None | 0.834 | 0.318 | 0.561 | 1.32 | 0.01 | [40, 38, 28] |
| o1_fox | front,right,back,top |  | animal | 0.0 | 0.943 | None | 0.843 | 0.677 | 0.496 | 1.13 | 6.92 | [28, 44, 25] |
| o1_fox (no top) | front,right,back | (top removed) | animal | 0.1 | 0.943 | None | 0.849 | 0.659 | 0.512 | 1.2 | 5.9 | [28, 44, 25] |
| o1_bus | front,right,back | top: looks like an elevation (front: IoU 0.71) | building | 0.6 | 0.912 | None | 0.937 | 0.626 | 0.533 | 1.88 | 0.1 | [20, 31, 40] |
| o2_castle | front,back,right,top | right_note: similar to front but top footprint is square -> kept; left: not the mirror of right (IoU 0.77 vs front 0.80, aspect x1.08) | building | 14.4 | 0.78 | None | 0.732 | 0.375 | 0.679 | 1.13 | 4.08 | [37, 28, 40] |
| o2_castle (no top) | front,back,right | (top removed) | building | 14.9 | 0.78 | None | 0.732 | 0.423 | 0.623 | 1.34 | 0.91 | [37, 28, 40] |
| o2_tavern | front,right,left,top | back: is a side view, not the back (IoU vs mirrored front 0.72 < vs side 0.98) | building | 0.0 | None | 0.908 | 0.802 | 0.3 | 0.654 | 1.49 | 0.03 | [40, 41, 33] |
| o2_tavern (no top) | front,right,left | (top removed) | building | 0.0 | None | 0.908 | 0.802 | 0.3 | 0.628 | 1.58 | -0.02 | [40, 41, 33] |
| o2_fox | front,right | back: is a side view, not the back (IoU vs mirrored front 0.01 < vs side 0.23); top: footprint aspect off (2.12x); left: not the mirror of right (IoU 0.43 vs front 0.30, aspect x1.06) | building | 0.0 | None | None | 0.669 | 0.347 | 0.262 | 0.81 | 0.77 | [40, 30, 24] |
| o2_bus | front,back,top,right | left: copy of back (ncc 0.942, iou 0.988); right: copy of front (ncc 0.986, iou 0.987) and top footprint is not square; right_restored: no other side panel survived -> kept (flagged low trust) | building | 0.7 | 0.877 | None | 0.891 | 0.679 | 0.6 | 1.7 | -0.12 | [39, 59, 40] |
| o2_bus (no top) | front,back,right | (top removed) | building | 0.7 | 0.877 | None | 0.891 | 0.679 | 0.6 | 1.71 | 0.39 | [39, 59, 40] |
| o3_castle | front,back,right,left | top: looks like an elevation (front: IoU 0.86) | building | 0.0 | 0.792 | 0.898 | 0.777 | 0.674 | 0.34 | 1.13 | 5.39 | [40, 40, 40] |
| o3_tavern | front,top,right,left | back: is a side view, not the back (IoU vs mirrored front 0.44 < vs side 0.66) | building | 0.0 | None | 0.955 | 0.518 | 0.548 | 0.184 | 0.9 | -0.15 | [40, 36, 37] |
| o3_tavern (no top) | front,right,left | (top removed) | building | 0.0 | None | 0.955 | 0.556 | 0.353 | 0.174 | 0.99 | 0.1 | [40, 36, 37] |
| o3_fox | front,back,top,right | left: not the mirror of right (IoU 0.43 vs front 0.56, aspect x1.25) | animal | 0.0 | 0.856 | None | 0.772 | 0.481 | 0.403 | 0.94 | 6.2 | [18, 44, 32] |
| o3_fox (no top) | front,back,right | (top removed) | animal | 0.0 | 0.856 | None | 0.781 | 0.501 | 0.433 | 1.12 | 6.88 | [18, 44, 32] |
| o3_bus | front,back,top,right | left: not the mirror of right (IoU 0.26 vs front 0.42, aspect x5.91) | building | 0.0 | 0.953 | None | 0.892 | 0.484 | 0.545 | 1.76 | 0.14 | [16, 24, 40] |
| o3_bus (no top) | front,back,right | (top removed) | building | 0.0 | 0.953 | None | 0.891 | 0.484 | 0.511 | 1.83 | 0.12 | [16, 24, 40] |
| o4_castle | front,top,right,left | back: copy of front (ncc 0.955, iou 0.926) | building | 19.5 | None | 0.996 | 0.722 | 0.355 | 0.687 | 1.13 | 0.54 | [32, 31, 40] |
| o4_castle (no top) | front,right,left | (top removed) | building | 18.2 | None | 0.996 | 0.726 | 0.356 | 0.6 | 1.31 | 0.52 | [32, 31, 40] |
| o4_tavern | front,back,top,right | left: not the mirror of right (IoU 0.60 vs front 0.88, aspect x1.12) | building | 0.0 | 0.991 | None | 0.76 | 0.263 | 0.585 | 1.69 | 1.49 | [40, 46, 38] |
| o4_tavern (no top) | front,back,right | (top removed) | building | 0.0 | 0.991 | None | 0.76 | 0.263 | 0.565 | 1.79 | 1.75 | [40, 46, 38] |
| o4_fox | front,back,top,right,left |  | animal | 0.9 | 0.976 | 0.993 | 0.736 | 0.72 | 0.412 | 1.01 | 4.0 | [17, 27, 32] |
| o4_fox (no top) | front,back,right,left | (top removed) | animal | 0.9 | 0.976 | 0.993 | 0.738 | 0.711 | 0.406 | 1.04 | 3.67 | [17, 27, 32] |
| o4_bus | front,back,top,right,left |  | building | 0.3 | 0.887 | 0.96 | 0.93 | 0.769 | 0.553 | 1.83 | 0.18 | [15, 26, 40] |
| o4_bus (no top) | front,back,right,left | (top removed) | building | 0.3 | 0.887 | 0.96 | 0.93 | 0.769 | 0.545 | 1.84 | 0.13 | [15, 26, 40] |
| o4r_castle | front,top,right | back: copy of front (ncc 0.929, iou 0.989); left: not the mirror of right (IoU 0.57 vs front 0.74, aspect x1.30) | building | 24.2 | None | None | 0.764 | 0.414 | 0.714 | 1.23 | 0.48 | [39, 31, 40] |
| o4r_castle (no top) | front,right | (top removed) | building | 23.0 | None | None | 0.764 | 0.414 | 0.613 | 1.45 | 0.67 | [39, 31, 40] |
| o4r_tavern | front,top,right | back: is a side view, not the back (IoU vs mirrored front 0.77 < vs side 0.98); left: not the mirror of right (IoU 0.62 vs front 0.79, aspect x1.14) | building | 0.0 | None | None | 0.764 | 0.224 | 0.598 | 1.73 | -0.19 | [39, 50, 40] |
| o4r_tavern (no top) | front,right | (top removed) | building | 0.0 | None | None | 0.764 | 0.224 | 0.588 | 1.75 | 0.04 | [39, 50, 40] |

## fal ledger

| # | time (EST) | tag | model | USD | cumulative |
|---|---|---|---|---|---|
| 1 | 2026-12-06 13:01:22 EST | o1_castle_right | fal-ai/qwen-image-edit-2511-multiple-angles | 0.0367 | 0.0367 |
| 2 | 2026-12-06 13:01:43 EST | o1_castle_back | fal-ai/qwen-image-edit-2511-multiple-angles | 0.0367 | 0.0734 |
| 3 | 2026-12-06 13:01:56 EST | o1_castle_top | fal-ai/qwen-image-edit-2511-multiple-angles | 0.0367 | 0.1101 |
| 4 | 2026-12-06 13:02:28 EST | o1_tavern_right | fal-ai/qwen-image-edit-2511-multiple-angles | 0.0367 | 0.1468 |
| 5 | 2026-12-06 13:02:47 EST | o1_tavern_back | fal-ai/qwen-image-edit-2511-multiple-angles | 0.0367 | 0.1835 |
| 6 | 2026-12-06 13:02:58 EST | o1_tavern_top | fal-ai/qwen-image-edit-2511-multiple-angles | 0.0367 | 0.2202 |
| 7 | 2026-12-06 13:03:11 EST | o1_fox_right | fal-ai/qwen-image-edit-2511-multiple-angles | 0.0367 | 0.2569 |
| 8 | 2026-12-06 13:03:26 EST | o1_fox_back | fal-ai/qwen-image-edit-2511-multiple-angles | 0.0367 | 0.2936 |
| 9 | 2026-12-06 13:03:36 EST | o1_fox_top | fal-ai/qwen-image-edit-2511-multiple-angles | 0.0367 | 0.3303 |
| 10 | 2026-12-06 13:03:48 EST | o1_bus_right | fal-ai/qwen-image-edit-2511-multiple-angles | 0.0367 | 0.367 |
| 11 | 2026-12-06 13:04:04 EST | o1_bus_back | fal-ai/qwen-image-edit-2511-multiple-angles | 0.0367 | 0.4037 |
| 12 | 2026-12-06 13:04:15 EST | o1_bus_top | fal-ai/qwen-image-edit-2511-multiple-angles | 0.0367 | 0.4404 |
| 13 | 2026-12-06 13:04:26 EST | o2_castle_A | fal-ai/nano-banana/edit | 0.0398 | 0.4802 |
| 14 | 2026-12-06 13:04:39 EST | o2_castle_B | fal-ai/nano-banana/edit | 0.0398 | 0.52 |
| 15 | 2026-12-06 13:04:56 EST | o2_tavern_A | fal-ai/nano-banana/edit | 0.0398 | 0.5598 |
| 16 | 2026-12-06 13:05:09 EST | o2_tavern_B | fal-ai/nano-banana/edit | 0.0398 | 0.5996 |
| 17 | 2026-12-06 13:05:26 EST | o2_fox_A | fal-ai/nano-banana/edit | 0.0398 | 0.6394 |
| 18 | 2026-12-06 13:05:39 EST | o2_fox_B | fal-ai/nano-banana/edit | 0.0398 | 0.6792 |
| 19 | 2026-12-06 13:05:52 EST | o2_bus_A | fal-ai/nano-banana/edit | 0.0398 | 0.719 |
| 20 | 2026-12-06 13:06:07 EST | o2_bus_B | fal-ai/nano-banana/edit | 0.0398 | 0.7588 |
| 21 | 2026-12-06 13:06:25 EST | o3_castle | fal-ai/bytedance/seedream/v4.5/edit | 0.04 | 0.7988 |
| 22 | 2026-12-06 13:07:03 EST | o3_tavern | fal-ai/bytedance/seedream/v4.5/edit | 0.04 | 0.8388 |
| 23 | 2026-12-06 13:07:42 EST | o3_fox | fal-ai/bytedance/seedream/v4.5/edit | 0.04 | 0.8788 |
| 24 | 2026-12-06 13:08:22 EST | o3_bus | fal-ai/bytedance/seedream/v4.5/edit | 0.04 | 0.9188 |
| 25 | 2026-12-06 13:09:08 EST | o4_castle | fal-ai/nano-banana-2/edit | 0.08 | 0.9988 |
| 26 | 2026-12-06 13:09:24 EST | o4_tavern | fal-ai/nano-banana-2/edit | 0.08 | 1.0788 |
| 27 | 2026-12-06 13:09:37 EST | o4_fox | fal-ai/nano-banana-2/edit | 0.08 | 1.1588 |
| 28 | 2026-12-06 13:09:54 EST | o4_bus | fal-ai/nano-banana-2/edit | 0.08 | 1.2388 |
| 29 | 2026-12-06 13:14:31 EST | o4r_castle | fal-ai/nano-banana-2/edit | 0.08 | 1.3188 |
| 30 | 2026-12-06 13:14:46 EST | o4r_tavern | fal-ai/nano-banana-2/edit | 0.08 | 1.3988 |

**Total: 30 calls, $1.3988** (cap $1.40). Unit prices come from the fal pricing API: qwen multiple-angles $0.035/MP (1024² = $0.0367), nano-banana/edit $0.0398 per image, seedream v4.5 edit $0.04 per image, nano-banana-2/edit $0.08 per image at 1K. The usage/billing API refuses this key ('not permitted'), so actual billed amounts could not be read back. The ledger is pricing-API unit price × outputs.