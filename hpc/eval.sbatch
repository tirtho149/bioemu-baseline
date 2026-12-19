#!/bin/bash
# Score every sampled ensemble and write the baseline table. CPU only.
#SBATCH --job-name=bioemu-eval
#SBATCH --account=mech-ai
#SBATCH --partition=nova
#SBATCH --qos=normal
#SBATCH --nodes=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=64G
#SBATCH --time=04:00:00
#SBATCH --output=logs/%x_%j.out
#SBATCH --error=logs/%x_%j.out
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
mkdir -p logs results
echo "== $(date -u +%FT%TZ) job ${SLURM_JOB_ID:-local} on $(hostname)"

module load python/3.11.11-dnlm5qp
source .venv-eval/bin/activate
export MPLBACKEND=Agg

echo "PROGRESS 1/2 evaluating"
python src/evaluate.py --samples samples --out results/eval \
    --benchmarks ${BENCHMARKS:-md_emulation folding_free_energies}

echo "PROGRESS 2/2 reporting"
python src/report.py --eval results/eval --samples samples --out results

echo "== done $(date -u +%FT%TZ)"
