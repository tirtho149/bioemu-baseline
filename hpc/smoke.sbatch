#!/bin/bash
# Smoke test: sample chignolin (10 residues) and export the web bundle.
# Minutes, one GPU. Run this before the array job.
#SBATCH --job-name=bioemu-smoke
#SBATCH --account=mech-ai
#SBATCH --partition=nova
#SBATCH --qos=normal
#SBATCH --nodes=1
#SBATCH --gres=gpu:a100:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=48G
#SBATCH --time=01:00:00
#SBATCH --output=logs/%x_%j.out
#SBATCH --error=logs/%x_%j.out
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
mkdir -p logs results samples web/data
echo "== $(date -u +%FT%TZ) job ${SLURM_JOB_ID:-local} on $(hostname)"
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader || true

module load python/3.11.11-dnlm5qp
source .venv-sample/bin/activate
export HF_HOME=/work/mech-ai-scratch/tirtho/.hf_cache
export COLABFOLD_CACHE=/work/mech-ai-scratch/tirtho/.colabfold_cache
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

echo "PROGRESS 1/3 sampling chignolin"
python -m bioemu.sample \
    --sequence GYDPETGTWG \
    --num_samples "${SMOKE_SAMPLES:-200}" \
    --output_dir samples/chignolin

echo "PROGRESS 2/3 exporting web bundle (mdtraj lives in the eval env)"
.venv-eval/bin/python src/export_web.py --samples samples --name chignolin \
    --out web/data --label "Chignolin (CLN025 sequence, 10 residues)"

echo "PROGRESS 3/3 copying bundle into results for the light pull"
mkdir -p results/web
cp web/data/chignolin_ensemble.* results/web/
ls -la results/web

echo "== done $(date -u +%FT%TZ)"
