#!/usr/bin/env bash
# Reproduce the BioEmu-1 baseline from a clean checkout, on a Linux GPU machine
# (Nova). Every step is skippable and resumable: rerunning picks up where it
# stopped instead of repeating finished work.
#
#   ./reproduce.sh setup     build both virtualenvs
#   ./reproduce.sh smoke     chignolin, a few minutes, proves the stack works
#   ./reproduce.sh specs     write the sampling work list
#   ./reproduce.sh sample    sample every protein in the work list
#   ./reproduce.sh eval      score the ensembles and write the baseline table
#   ./reproduce.sh web       export the interactive example for the website
#   ./reproduce.sh all       specs -> sample -> eval -> web
#
# Environment knobs: SMOKE_SAMPLES, NUM_SAMPLES, MAX_LENGTH, BENCHMARKS,
# BATCH_SIZE_100, PYTHON.
set -euo pipefail
cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3.11}"   # Nova: module load python/3.11.11-dnlm5qp
BENCHMARKS="${BENCHMARKS:-md_emulation folding_free_energies}"
WEB_CASE="${WEB_CASE:-chignolin}"

log() { echo "== $(date -u +%FT%TZ) $*"; }

setup() {
  log "building .venv-sample (bioemu, GPU)"
  [ -d .venv-sample ] || "$PYTHON" -m venv .venv-sample
  .venv-sample/bin/pip install --upgrade pip
  .venv-sample/bin/pip install -r requirements-sample.txt

  log "building .venv-eval (bioemu-benchmarks, CPU)"
  [ -d .venv-eval ] || "$PYTHON" -m venv .venv-eval
  .venv-eval/bin/pip install --upgrade pip
  .venv-eval/bin/pip install -r requirements-eval.txt

  mkdir -p logs results samples web/data
  .venv-sample/bin/pip freeze > results/pip-freeze-sample.txt
  .venv-eval/bin/pip freeze > results/pip-freeze-eval.txt
  log "setup done; exact versions recorded in results/pip-freeze-*.txt"
}

smoke() {
  log "sampling chignolin (${SMOKE_SAMPLES:-200} samples)"
  .venv-sample/bin/python -m bioemu.sample \
    --sequence GYDPETGTWG \
    --num_samples "${SMOKE_SAMPLES:-200}" \
    --output_dir samples/chignolin
  .venv-eval/bin/python src/export_web.py --samples samples --name chignolin \
    --out web/data --label "Chignolin (CLN025 sequence, 10 residues)"
  log "smoke test done"
}

specs() {
  .venv-eval/bin/python src/specs.py \
    --benchmarks $BENCHMARKS \
    --out results/specs.csv \
    ${NUM_SAMPLES:+--num-samples "$NUM_SAMPLES"} \
    ${MAX_LENGTH:+--max-length "$MAX_LENGTH"}
}

sample() {
  log "sampling every protein in results/specs.csv on this machine"
  log "on Nova, submit hpc/sample.sbatch as an array instead"
  .venv-sample/bin/python src/sample.py \
    --specs results/specs.csv --out samples \
    --batch-size-100 "${BATCH_SIZE_100:-20}"
}

evaluate() {
  MPLBACKEND=Agg .venv-eval/bin/python src/evaluate.py \
    --samples samples --out results/eval --benchmarks $BENCHMARKS
  .venv-eval/bin/python src/report.py \
    --eval results/eval --samples samples --out results
}

web() {
  .venv-eval/bin/python src/export_web.py \
    --samples samples --name "$WEB_CASE" --out web/data
  log "copy web/data into the site at websites/bioemu-baseline/data/"
}

case "${1:-all}" in
  setup) setup ;;
  smoke) smoke ;;
  specs) specs ;;
  sample) sample ;;
  eval) evaluate ;;
  web) web ;;
  all) specs; sample; evaluate; web ;;
  *) echo "unknown step: $1"; sed -n '2,18p' "$0"; exit 2 ;;
esac
