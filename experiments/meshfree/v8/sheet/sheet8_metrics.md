# v8 sheet parsing on the 11 existing sheets (no fal)

| Sheet | Views kept (v8) | v7 views kept | Route | LLM | Ghost % (with top / no top) | Match orig4 | Thin orig4 | IoU Tripo | Fullness | Clean | v7 sheet IoU Tripo / match |
|---|---|---|---|---|---|---|---|---|---|---|---|
| bus_try1 | front,right,back,top | front,right,back | building | no | 1.5 / 1.5 | 0.935 | 0.729 | 0.532 | 1.86 | 0.06 | 0.512 / 0.935 |
| bus_try2 | front,back,top,right | front,back,right | building | yes | 0.2 / 0.2 | 0.921 | 0.557 | 0.548 | 1.87 | 0.06 | 0.547 / 0.917 |
| castle_try1 | front,right,back,left,top | front,right,back | building | yes | 15.3 / 15.2 | 0.721 | 0.49 | 0.372 | 0.68 | 1.74 | 0.38 / 0.724 |
| castle_try2 | front,top,right | front,back,top,right,left | building | yes | 26.1 / 23.6 | 0.817 | 0.659 | 0.427 | 0.86 | 1.76 | 0.398 / 0.812 |
| clock_tower_try1 | front,right,top | front,right,back,left,top | building | no | 0.0 / 0.0 | 0.84 | 0.874 | 0.644 | 1.49 | 0.15 | 0.646 / 0.848 |
| cottage_try1 | front,right,top | front,right,back,top | building | no | 0.0 / 0.0 | 0.91 | 0.564 | 0.522 | 1.82 | 0.61 | 0.561 / 0.913 |
| fox_try1 | front,right,back,top | front,right,back | animal | yes | 0.0 / 0.0 | 0.846 | 0.462 | 0.494 | 1.19 | 4.34 | 0.491 / 0.849 |
| fox_try2 | front,back,right | front,back,top,right | animal | yes | 0.0 / n/a | 0.68 | 0.194 | 0.545 | 1.13 | 4.9 | 0.476 / 0.688 |
| panda_try1 | front,right,back,top | front,right,back,top | animal | yes | 0.0 / 0.0 | 0.922 | 0.392 | 0.589 | 1.36 | 3.77 | 0.593 / 0.924 |
| panda_try2 | front,back,right,left | front,back,right,left | animal | yes | 0.0 / n/a | 0.905 | 0.396 | 0.567 | 1.39 | 2.16 | 0.581 / 0.921 |
| tavern_try1 | front,right,back,left,top | front,right,back,left | building | yes | 0.0 / 0.0 | 0.753 | 0.677 | 0.505 | 1.94 | 0.47 | 0.537 / 0.746 |

v8 on the original 4 drawings (reference): fox IoU-T 0.52 match 0.932, panda IoU-T 0.565 match 0.921, castle IoU-T 0.544 match 0.832, tavern IoU-T 0.663 match 0.95, clock_tower IoU-T 0.675 match 0.907, bus IoU-T 0.536 match 0.948, cottage IoU-T 0.514 match 0.958

## Panel decisions

| Sheet | Cells | Kept | Dropped / notes |
|---|---|---|---|
| bus_try1 | widest empty runs; quality v7 gutters 0.67, widest empty runs 0.83 | front, right, back, top | left: copy of front (ncc 0.924, iou 0.965) |
| bus_try2 | v7 gutters; quality v7 gutters 1.00 | front, back, top, right | left: repeats the front outline (IoU 0.91) while the top footprint disagrees (2.26x); right: copy of front (ncc 0.987, iou 0.982) and top footprint is not square; right_restored: no other side panel survived -> kept (flagged low trust) |
| castle_try1 | v7 gutters; quality v7 gutters 1.00, widest empty runs 1.00 | front, right, back, left, top |  |
| castle_try2 | v7 gutters; quality v7 gutters 0.50 | front, top, right | back: copy of front (ncc 0.95, iou 0.97); left: copy of front (ncc 0.958, iou 0.968); right_note: similar to front but top footprint is square -> kept |
| clock_tower_try1 | v7 gutters; quality v7 gutters 1.00, widest empty runs 1.00 | front, right, top | back: copy of front (ncc 0.943, iou 0.981); left: copy of front (ncc 0.983, iou 0.959); right_note: similar to front but top footprint is square -> kept |
| cottage_try1 | v7 gutters; quality v7 gutters 1.00, widest empty runs 1.00 | front, right, top | left: copy of front (ncc 0.989, iou 0.974); back: is a side view, not the back (IoU vs mirrored front 0.71 < vs side 0.99) |
| fox_try1 | widest empty runs; quality v7 gutters 0.17, widest empty runs 1.00 | front, right, back, top | left: copy of front (ncc 0.995, iou 0.966) |
| fox_try2 | v7 gutters; quality v7 gutters 1.00, widest empty runs 1.00 | front, back, right | top: footprint aspect off (0.75x); left: not the mirror of right (IoU 0.42 vs front 0.53, aspect x1.00) |
| panda_try1 | v7 gutters; quality v7 gutters 0.83, widest empty runs 0.83 | front, right, back, top | left: copy of front (ncc 0.998, iou 0.983) |
| panda_try2 | v7 gutters; quality v7 gutters 0.50, widest empty runs 0.50 | front, back, right, left | top: looks like an elevation (front: IoU 0.99) |
| tavern_try1 | v7 gutters; quality v7 gutters 1.00, widest empty runs 1.00 | front, right, back, left, top |  |
