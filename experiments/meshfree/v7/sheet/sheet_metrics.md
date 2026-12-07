# Six-view single-sheet test (v7)

fal: one fal-ai/nano-banana/edit call per sheet at $0.0398; ledger in fal_ledger.jsonl.

Metrics: pair IoU front/back and right/left of the INPUT views; ghost-grid % of base; drawing match vs the sheet's own views and vs the ORIGINAL 4 drawings; thin recall vs original drawings; IoU vs Tripo; fullness vs Tripo; 3/4 = silhouette IoU of the model render vs the sheet's 3/4 panel (best of 4 yaws).

| Subject | Input | Views used (after panel validation) | Route | LLM | Pair F/B | Pair R/L | Ghost % | Match own | Match orig4 | Thin orig4 | IoU Tripo | Fullness | 3/4 IoU |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| fox | orig4 | front,right,back,left | animal | yes | 0.839 | 1.0 | 0.2 | 0.931 | 0.931 | 0.917 | 0.514 | 1.18 | 0.704 |
| fox | fox_try1 | front,right,back | animal | yes | 0.756 | n/a | 0.0 | 0.9 | 0.849 | 0.462 | 0.491 | 1.2 | 0.713 |
| fox | fox_try2 | front,back,top,right | animal | yes | 0.723 | n/a | 0.0 | 0.892 | 0.688 | 0.213 | 0.476 | 0.94 | 0.656 |
| panda | orig4 | front,right,back,left | animal | yes | 0.926 | 0.995 | 0.0 | 0.933 | 0.933 | 0.662 | 0.566 | 1.32 | 0.764 |
| panda | panda_try1 | front,right,back,top | animal | yes | 0.974 | n/a | 0.0 | 0.978 | 0.924 | 0.425 | 0.593 | 1.32 | 0.798 |
| panda | panda_try2 | front,back,right,left | animal | yes | 0.96 | 0.987 | 0.0 | 0.974 | 0.921 | 0.446 | 0.581 | 1.33 | 0.78 |
| castle | orig4 | front,right,back,left | building | yes | 0.691 | 0.779 | 22.2 | 0.857 | 0.857 | 0.856 | 0.546 | 1.55 | 0.832 |
| castle | castle_try1 | front,right,back | building | yes | 0.907 | n/a | 17.7 | 0.959 | 0.724 | 0.457 | 0.38 | 0.97 | 0.805 |
| castle | castle_try2 | front,back,top,right,left | building | yes | 0.965 | 0.98 | 27.7 | 0.98 | 0.812 | 0.616 | 0.398 | 0.74 | 0.741 |
| tavern | orig4 | front,right,back,left | building | yes | 0.853 | 0.975 | 4.8 | 0.95 | 0.95 | 0.815 | 0.661 | 1.37 | 0.589 |
| tavern | tavern_try1 | front,right,back,left | building | yes | 0.125 | 0.721 | 0.0 | 0.708 | 0.746 | 0.668 | 0.537 | 1.83 | 0.546 |
| clock_tower | orig4 | front,right,back,left | building | yes | 0.972 | 0.681 | 0.0 | 0.907 | 0.907 | 0.914 | 0.675 | 1.36 | 0.869 |
| clock_tower | clock_tower_try1 | front,right,back,left,top | building | no | 0.977 | 0.963 | 0.0 | 0.936 | 0.848 | 0.852 | 0.646 | 1.4 | 0.875 |
| bus | orig4 | front,right,back,left | building | no | 0.865 | 0.993 | 1.2 | 0.948 | 0.948 | 0.775 | 0.536 | 1.84 | 0.659 |
| bus | bus_try1 | front,right,back | building | yes | 0.87 | n/a | 0.7 | 0.943 | 0.935 | 0.643 | 0.512 | 1.87 | 0.655 |
| bus | bus_try2 | front,back,right | building | no | 0.835 | n/a | 0.3 | 0.941 | 0.917 | 0.699 | 0.547 | 1.88 | 0.833 |
| cottage | orig4 | front,right,back,top | building | no | 0.944 | n/a | 0.0 | 0.958 | 0.958 | 0.668 | 0.514 | 1.81 | 0.667 |
| cottage | cottage_try1 | front,right,back,top | building | yes | 0.765 | n/a | 0.0 | 0.917 | 0.913 | 0.628 | 0.561 | 1.76 | 0.817 |

## Panel validation per sheet

| Sheet | Left kept? (IoU vs mirrored right / vs front / aspect) | Top kept? (IoU vs elevation / aspect) |
|---|---|---|
| fox_try1 | False (0.358 / 0.588 / 0.617) | False (0.639 / 0.52) |
| fox_try2 | False (0.392 / 0.544 / 1.0) | True (0.797 / 0.756) |
| panda_try1 | False (0.602 / 0.978 / 1.138) | True (0.606 / 0.862) |
| panda_try2 | True (0.965 / 0.528 / 0.983) | False (0.985 / 1.063) |
| castle_try1 | False (0.687 / 0.911 / 0.909) | False (0.712 / 1.379) |
| castle_try2 | True (0.966 / 0.917 / 0.998) | True (0.647 / 1.317) |
| tavern_try1 | True (0.767 / 0.68 / 0.998) | False (0.864 / 1.038) |
| clock_tower_try1 | True (0.977 / 0.977 / 1.009) | True (0.724 / 1.034) |
| bus_try1 | False (0.806 / 0.583 / 0.382) | False (0.619 / 0.482) |
| bus_try2 | False (0.866 / 0.868 / 0.867) | False (0.965 / 0.393) |
| cottage_try1 | False (0.71 / 0.977 / 1.098) | True (0.765 / 1.311) |
