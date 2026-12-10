#!/bin/bash
# round 24 step 2: frame24 with all rules, then each rule alone (base A = runs/A, already built)
cd "$(dirname "$0")"
N24_FRAME=1 bash cycle24.sh F
for r in sill lintel cornice buttress parapet column steps; do N24_FRAME=1 N24_FRAME_RULES=$r bash cycle24.sh F_$r; done
