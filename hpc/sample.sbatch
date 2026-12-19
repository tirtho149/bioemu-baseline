#!/bin/bash
# Array job: each task samples its shard of results/specs.csv.
# Submit with the array size you want, e.g.
#   sbatch --array=0-15 hpc/sample.sbatch
# Tasks are resumable: a protein already on disk is skipped.
#SBATCH --job-name=bioemu-sample
#SBATCH --account=mech-ai
#SBATCH --partition=nova
#SBATCH --qos=normal
#SBATCH --nodes=1
#SBATCH --gres=gpu:a100:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=12:00:00
#SBATCH --output=logs/%x_%A_%a.out
#SBATCH --error=logs/%x_%A_%a.out
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
mkdir -p logs results samples
echo "== $(date -u +%FT%TZ) job ${SLURM_JOB_ID} task ${SLURM_ARRAY_TASK_ID} on $(hostname)"
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader || true

module load python/3.11.11-dnlm5qp
source .venv-sample/bin/activate
export HF_HOME=/work/mech-ai-scratch/tirtho/.hf_cache
export COLABFOLD_CACHE=/work/mech-ai-scratch/tirtho/.colabfold_cache
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

python src/sample.py \
    --specs results/specs.csv \
    --out samples \
    --batch-size-100 "${BATCH_SIZE_100:-20}"

echo "== done $(date -u +%FT%TZ)"
