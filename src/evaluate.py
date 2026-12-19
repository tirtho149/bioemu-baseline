"""Score sampled ensembles with bioemu-benchmarks and collect one metrics file.

Uses the Python API rather than the CLI so that a benchmark with no usable
samples is reported instead of aborting the whole run.

    python src/evaluate.py --samples samples/ --out results/eval \
        --benchmarks md_emulation folding_free_energies
"""

from __future__ import annotations

import argparse
import json
import sys
import traceback
from pathlib import Path


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--samples", type=Path, default=Path("samples"))
    p.add_argument("--out", type=Path, default=Path("results/eval"))
    p.add_argument(
        "--benchmarks", nargs="+", default=["md_emulation", "folding_free_energies"]
    )
    p.add_argument(
        "--keep-unphysical",
        action="store_true",
        help="Skip the clash / chain-break filter (reports the raw model output).",
    )
    args = p.parse_args()

    from bioemu_benchmarks.benchmarks import Benchmark
    from bioemu_benchmarks.evaluator_utils import evaluator_from_benchmark
    from bioemu_benchmarks.samples import (
        IndexedSamples,
        filter_unphysical_samples,
        find_samples_in_dir,
    )

    args.out.mkdir(parents=True, exist_ok=True)
    sequence_samples = find_samples_in_dir(str(args.samples))
    print(f"found samples for {len(sequence_samples)} sequences in {args.samples}", flush=True)

    all_metrics: dict[str, dict] = {}
    for i, bname in enumerate(args.benchmarks, start=1):
        bench_out = args.out / bname
        bench_out.mkdir(parents=True, exist_ok=True)
        try:
            benchmark = Benchmark(bname)
            samples = IndexedSamples.from_benchmark(
                benchmark=benchmark, sequence_samples=sequence_samples
            )
            if not args.keep_unphysical:
                samples, stats = filter_unphysical_samples(samples)
                with (bench_out / "filter_stats.json").open("w") as fh:
                    json.dump(_jsonable(stats), fh, indent=2)

            evaluator = evaluator_from_benchmark(benchmark=benchmark)
            results = evaluator(samples)
            results.save_results(str(bench_out))
            try:
                results.plot(str(bench_out))
            except Exception:  # plotting is a nicety, not the result
                traceback.print_exc()
            metrics = _jsonable(results.get_aggregate_metrics())
            all_metrics[bname] = metrics
            print(f"PROGRESS {i}/{len(args.benchmarks)} {bname} ok: {metrics}", flush=True)
        except Exception as exc:
            all_metrics[bname] = {"error": f"{type(exc).__name__}: {exc}"}
            traceback.print_exc()
            print(f"PROGRESS {i}/{len(args.benchmarks)} {bname} failed", flush=True)

    out_file = args.out / "benchmark_metrics.json"
    with out_file.open("w") as fh:
        json.dump(all_metrics, fh, indent=2)
    print(f"wrote {out_file}", flush=True)
    return 0


def _jsonable(obj):
    """Make numpy / pandas values JSON-serialisable."""
    import numpy as np
    import pandas as pd

    if isinstance(obj, dict):
        return {str(k): _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_jsonable(v) for v in obj]
    if isinstance(obj, pd.DataFrame):
        return _jsonable(obj.to_dict(orient="list"))
    if isinstance(obj, pd.Series):
        return _jsonable(obj.to_dict())
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return float(obj)
    if isinstance(obj, np.ndarray):
        return _jsonable(obj.tolist())
    return obj


if __name__ == "__main__":
    sys.exit(main())
