#!/bin/bash
# usage: batch.sh variant slug...   (run from anywhere; PYTHON=... to override the interpreter)
cd "$(dirname "$0")/.."; v=$1; shift; mkdir -p runs
for s in "$@"; do "${PYTHON:-python3}" scripts/run_exp.py $s $v > runs/${s}__$v.log 2>&1; echo "$(tail -1 runs/${s}__$v.log)"; done
