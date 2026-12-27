#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
umask 077
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
mkdir -p logs
log=$(mktemp logs/metro.XXXXXXXX)
exec > >(tee -a "$log") 2>&1
date -u
hostname
df -h .
free -h
nvidia-smi
python3 --version
sha256sum *.py launch.sh array-hashes.json inputs/*
python3 -c "import numpy as np; print(np.__version__)"
python3 experiment.py
mode=(--train)
out=results
if [[ $# -eq 1 ]]; then
  mode=(--observed "$1")
  out=results-hazard
elif [[ $# -ne 0 ]]; then
  exit 2
fi
timeout --kill-after=10s 180s nice -n 15 ionice -c 3 python3 -u experiment.py "${mode[@]}"
nvidia-smi
sha256sum "$out"/*
date -u
