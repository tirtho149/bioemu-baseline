"""Sample structural ensembles with BioEmu for the proteins listed in specs.csv.

Writes the layout bioemu-benchmarks expects:

    samples/<name>/samples.xtc
    samples/<name>/topology.pdb

Resumable: a protein whose output directory already holds both files is skipped,
so a requeued or preempted array task picks up where it stopped.

    python src/sample.py --specs results/specs.csv --out samples/
    python src/sample.py --specs results/specs.csv --out samples/ --shard 3 --num-shards 16
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import traceback
from pathlib import Path

import pandas as pd


def is_done(d: Path) -> bool:
    return (d / "samples.xtc").is_file() and (d / "topology.pdb").is_file()


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--specs", type=Path, default=Path("results/specs.csv"))
    p.add_argument("--out", type=Path, default=Path("samples"))
    p.add_argument("--shard", type=int, default=0, help="This task's index (0-based).")
    p.add_argument("--num-shards", type=int, default=1)
    p.add_argument("--num-samples", type=int, default=None, help="Override specs.csv.")
    p.add_argument("--batch-size-100", type=int, default=20)
    p.add_argument(
        "--denoiser-config",
        type=str,
        default=None,
        help="Steering YAML, e.g. the packaged physical_steering.yaml. Off by default.",
    )
    p.add_argument("--filter-samples", action="store_true", default=True)
    p.add_argument("--no-filter-samples", dest="filter_samples", action="store_false")
    args = p.parse_args()

    # Slurm array tasks set the shard for us when --shard is left at 0.
    env_id = os.environ.get("SLURM_ARRAY_TASK_ID")
    env_n = os.environ.get("SLURM_ARRAY_TASK_COUNT")
    if env_id is not None and args.shard == 0:
        args.shard = int(env_id)
    if env_n is not None and args.num_shards == 1:
        args.num_shards = int(env_n)

    specs = pd.read_csv(args.specs)
    mine = specs.iloc[args.shard :: args.num_shards].reset_index(drop=True)
    total = len(mine)
    print(f"shard {args.shard}/{args.num_shards}: {total} of {len(specs)} proteins", flush=True)

    from bioemu.sample import main as bioemu_sample

    args.out.mkdir(parents=True, exist_ok=True)
    status_path = args.out / f"_status_shard{args.shard:03d}.jsonl"
    failures = 0

    for k, row in mine.iterrows():
        name = str(row["name"])
        outdir = args.out / name
        n = int(args.num_samples or row["num_samples"])

        if is_done(outdir):
            print(f"PROGRESS {k + 1}/{total} skip {name} (already sampled)", flush=True)
            continue

        t0 = time.time()
        record = {"name": name, "length": int(row["length"]), "num_samples": n}
        try:
            kwargs = dict(
                sequence=str(row["sequence"]),
                num_samples=n,
                output_dir=str(outdir),
                batch_size_100=args.batch_size_100,
                filter_samples=args.filter_samples,
            )
            if args.denoiser_config:
                kwargs["denoiser_config"] = args.denoiser_config
            bioemu_sample(**kwargs)
            record["status"] = "ok" if is_done(outdir) else "no_output"
        except Exception as exc:  # keep the array task alive for the rest of its shard
            failures += 1
            record["status"] = "error"
            record["error"] = f"{type(exc).__name__}: {exc}"
            traceback.print_exc()

        record["seconds"] = round(time.time() - t0, 1)
        with status_path.open("a") as fh:
            fh.write(json.dumps(record) + "\n")
        print(
            f"PROGRESS {k + 1}/{total} {name} len={record['length']} "
            f"{record['status']} {record['seconds']}s",
            flush=True,
        )

    print(f"shard {args.shard} done, {failures} failures", flush=True)
    return 1 if failures and failures == total else 0


if __name__ == "__main__":
    sys.exit(main())
