#!/usr/bin/env bash
# Resumable repaired-Eval-B scoring for Lambda Cloud (or any Linux GPU host).
#
# Usage:
#   REPO_ROOT=/path/to/research/checkout ./run_scores.sh [extra score-registry flags]
#
# Examples:
#   ./run_scores.sh --dry-run                  # plan only, no model load
#   ./run_scores.sh                           # primary final checkpoints
#   ./run_scores.sh --all-checkpoints         # full seed-1 trajectory too
#   ./run_scores.sh --token-match             # length sensitivity pass
#   ./run_scores.sh --continuation-mode ending
#
# Prerequisites:
#   - bank/frozen_bank.jsonl exists (blind review resolved, freeze-bank run);
#   - checkpoint weights are staged at <registry path>/model;
#   - the branch code is importable (this script adds its checkout root).
#
# Every completed output file is skipped on rerun, so an interrupted or
# preempted Lambda job can simply be restarted with the same command.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="${REPO_ROOT:-$(pwd)}"
BANK="${BANK:-$HERE/bank/frozen_bank.jsonl}"
OUT="${OUT:-$HERE/scores}"
LOG_DIR="${LOG_DIR:-$OUT/logs}"

export PYTHONPATH="$HERE/../..:${PYTHONPATH:-}"

if [[ ! -f "$BANK" ]]; then
  echo "[eval-b] missing bank: $BANK" >&2
  echo "[eval-b] run blind review and freeze-bank first (see RUN_PLAN.md)" >&2
  exit 2
fi

mkdir -p "$OUT" "$LOG_DIR"
echo "[eval-b] repo_root=$REPO_ROOT" | tee -a "$LOG_DIR/driver.log"
echo "[eval-b] bank=$BANK" | tee -a "$LOG_DIR/driver.log"
echo "[eval-b] out=$OUT" | tee -a "$LOG_DIR/driver.log"

python -m llm_cooperation.eval_b_repair.cli score-registry \
  --registry "$HERE/checkpoint_registry.json" \
  --bank "$BANK" \
  --output-dir "$OUT" \
  --repo-root "$REPO_ROOT" \
  --resume "$@" 2>&1 | tee -a "$LOG_DIR/driver.log"
