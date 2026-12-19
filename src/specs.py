"""Write the sampling work list for a set of bioemu-benchmarks benchmarks.

Each row is one protein to sample: benchmark, test case name, sequence, number of
samples. `sample.py` consumes this file, one row per array task.

    python src/specs.py --benchmarks md_emulation folding_free_energies \
        --out results/specs.csv
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

# Benchmarks we run for the baseline, cheapest first. Names match the CLI names
# used by bioemu-bench and the Benchmark enum values.
DEFAULT_BENCHMARKS = ["md_emulation", "folding_free_energies"]

# Columns that hold the sequence / name / sample count differ slightly between
# benchmark metadata tables, so we look for the first that exists.
SEQ_COLS = ["sequence", "seq", "fasta"]
NAME_COLS = ["test_case", "name", "system", "pdb_id", "case"]
NUM_COLS = ["num_samples", "n_samples", "recommended_num_samples"]


def _first(df: pd.DataFrame, candidates: list[str]) -> str | None:
    for c in candidates:
        if c in df.columns:
            return c
    return None


def collect(benchmarks: list[str], num_samples: int | None) -> pd.DataFrame:
    from bioemu_benchmarks.benchmarks import Benchmark

    rows = []
    for bname in benchmarks:
        benchmark = Benchmark(bname)
        meta = benchmark.metadata
        seq_col = _first(meta, SEQ_COLS)
        if seq_col is None:
            raise SystemExit(
                f"{bname}: no sequence column in metadata; columns are {list(meta.columns)}"
            )
        name_col = _first(meta, NAME_COLS)
        num_col = _first(meta, NUM_COLS)

        for i, row in meta.reset_index(drop=False).iterrows():
            name = str(row[name_col]) if name_col else f"{bname}_{i:04d}"
            if num_samples is not None:
                n = num_samples
            elif num_col and not pd.isna(row[num_col]):
                n = int(row[num_col])
            else:
                n = 1000
            rows.append(
                {
                    "benchmark": bname,
                    "name": name,
                    "sequence": str(row[seq_col]).strip().upper(),
                    "num_samples": n,
                }
            )

    out = pd.DataFrame(rows)
    # One sampling run per unique sequence: several benchmarks reuse proteins, and
    # sampling is the expensive step. Keep the largest requested sample count.
    out = (
        out.sort_values("num_samples", ascending=False)
        .drop_duplicates(subset=["sequence"], keep="first")
        .sort_values(["benchmark", "name"])
        .reset_index(drop=True)
    )
    out["length"] = out["sequence"].str.len()
    return out


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--benchmarks", nargs="+", default=DEFAULT_BENCHMARKS)
    p.add_argument("--out", type=Path, default=Path("results/specs.csv"))
    p.add_argument(
        "--num-samples",
        type=int,
        default=None,
        help="Override the per-protein sample count (use a small value for smoke tests).",
    )
    p.add_argument(
        "--max-length",
        type=int,
        default=None,
        help="Skip proteins longer than this, to keep a first run affordable.",
    )
    args = p.parse_args()

    df = collect(args.benchmarks, args.num_samples)
    if args.max_length:
        before = len(df)
        df = df[df["length"] <= args.max_length].reset_index(drop=True)
        print(f"length filter <= {args.max_length}: kept {len(df)} of {before}")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.out, index=False)
    print(f"wrote {args.out} with {len(df)} proteins")
    print(df.groupby("benchmark").agg(n=("name", "size"), total_samples=("num_samples", "sum")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
