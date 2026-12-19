# BioEmu-1 baseline

Benchmarking BioEmu-1: establishing a baseline for protein structural ensemble
prediction. A rebuilt, runnable harness for the AIChE 2025 poster (paper 389bm,
Annual Meeting, Boston), which no longer has a recoverable codebase.

The harness samples equilibrium ensembles with
[BioEmu](https://github.com/microsoft/bioemu) and scores them with
[bioemu-benchmarks](https://github.com/microsoft/bioemu-benchmarks), the
evaluation code published with the Science paper. Nothing here reimplements the
model: the point of a baseline is that it is the authors' own code, run on our
hardware, with every version and every number recorded.

## Layout

```
src/specs.py       work list: which protein, which sequence, how many samples
src/sample.py      sampling, shardable across a Slurm array, resumable
src/evaluate.py    scoring; one benchmark failing does not sink the rest
src/report.py      baseline table (CSV + Markdown) and the run summary
src/export_web.py  one ensemble -> multi-model PDB + JSON for the website
hpc/*.sbatch       Nova jobs: smoke test, sampling array, scoring
reproduce.sh       the whole thing, step by step
```

## Two environments, on purpose

`bioemu-benchmarks` pins `numpy<2` and `mdtraj==1.9.9`; `bioemu` needs the newer
jax/tensorflow stack. They cannot share an interpreter, so `reproduce.sh setup`
builds `.venv-sample` (GPU, sampling) and `.venv-eval` (CPU, scoring, plus the
mdtraj work in `export_web.py`). Both run on Python 3.11.

`bioemu` ships Linux wheels only, so sampling cannot run on the laptop. Scoring
and the web export can.

## Running it

On Nova (`module load python/3.11.11-dnlm5qp`):

```bash
./reproduce.sh setup                 # both virtualenvs, versions frozen to results/
sbatch hpc/smoke.sbatch              # chignolin, minutes: proves the stack works
./reproduce.sh specs                 # writes results/specs.csv
sbatch --array=0-15 hpc/sample.sbatch
sbatch hpc/eval.sbatch               # after the array finishes
```

From the laptop the same thing is one command per stage through the `nova` tool:

```bash
NOVA=~/Desktop/Research/hpc/nova/nova
$NOVA job ~/Desktop/Research/code/bioemu-baseline bioemu-baseline hpc/smoke.sbatch "bioemu smoke"
```

Scale knobs, for a first run that costs hours instead of days:

```bash
MAX_LENGTH=150 NUM_SAMPLES=100 ./reproduce.sh specs
```

## What it reports

`results/baseline_table.md` carries the headline metrics:

| benchmark | metrics |
| --- | --- |
| `md_emulation` | free-energy MAE and RMSE against the reference MD free-energy surfaces, and coverage of the MD distribution |
| `folding_free_energies` | MAE and Pearson correlation for ΔG and ΔΔG |

`results/all_metrics.csv` keeps everything the evaluators returned, so a metric
we did not promote to the table is still there. `results/sampling_status.csv`
records per-protein wall time, which is the cost side of the baseline.

Two more benchmarks (`multiconf_ood60`, `multiconf_domainmotion`) are available
through `BENCHMARKS=...`; they need far more sampling, so they are off by default.

## Reproducibility

- Exact versions land in `results/pip-freeze-sample.txt` and
  `results/pip-freeze-eval.txt` at setup, not at write-up time.
- `bioemu-benchmarks` is pinned to `0.0.2.post1`, the release whose dependency
  pins match the published numbers. Its v1.0.0 unpinned `mdtraj`, which changes
  the computed metrics; numbers across those versions are not comparable.
- Sampling is resumable and idempotent: a protein with both `samples.xtc` and
  `topology.pdb` is skipped, so requeued or preempted tasks never double-count.
- The model checkpoint defaults to whatever `bioemu` ships as current; record it
  from the log, because `v1.0`, `v1.1` and `v1.2` give different numbers.

## Website

`src/export_web.py` turns one sampled ensemble into a small bundle (a 40-model
PDB plus a JSON of per-frame PCA coordinates, radius of gyration, RMSD and a
free-energy surface). That bundle is the interactive qualitative example on the
project site in `websites/bioemu-baseline/`.
