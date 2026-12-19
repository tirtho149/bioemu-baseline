"""Turn benchmark metrics into the baseline table the paper and site report.

Reads results/eval/benchmark_metrics.json plus the sampling status files and
writes results/baseline_table.csv and results/baseline_table.md.

    python src/report.py --eval results/eval --samples samples/ --out results/
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

# Metrics we lift into the headline table, in the order they should appear.
HEADLINE = [
    ("md_emulation", "free energy MAE (kcal/mol)", ["free_energy_mae", "fe_mae", "mae"]),
    ("md_emulation", "free energy RMSE (kcal/mol)", ["free_energy_rmse", "fe_rmse", "rmse"]),
    ("md_emulation", "coverage", ["coverage", "mean_coverage"]),
    ("folding_free_energies", "dG MAE (kcal/mol)", ["dG_mae", "mae_dg", "dg_mae"]),
    ("folding_free_energies", "ddG MAE (kcal/mol)", ["ddG_mae", "mae_ddg", "ddg_mae"]),
    ("folding_free_energies", "dG Pearson r", ["dG_pearson", "pearson_dg", "dg_pearson_r"]),
    ("folding_free_energies", "ddG Pearson r", ["ddG_pearson", "pearson_ddg", "ddg_pearson_r"]),
]


def _flatten(d: dict, prefix: str = "") -> dict:
    out = {}
    for k, v in d.items():
        key = f"{prefix}{k}"
        if isinstance(v, dict):
            out.update(_flatten(v, f"{key}."))
        elif isinstance(v, (int, float, str)) or v is None:
            out[key] = v
    return out


def _pick(flat: dict, candidates: list[str]):
    lower = {k.lower(): v for k, v in flat.items()}
    for c in candidates:
        for k, v in lower.items():
            if k == c or k.endswith("." + c):
                return v
    return None


def sampling_summary(samples_dir: Path) -> pd.DataFrame:
    rows = []
    for f in sorted(samples_dir.glob("_status_shard*.jsonl")):
        for line in f.read_text().splitlines():
            if line.strip():
                rows.append(json.loads(line))
    return pd.DataFrame(rows)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--eval", type=Path, default=Path("results/eval"))
    p.add_argument("--samples", type=Path, default=Path("samples"))
    p.add_argument("--out", type=Path, default=Path("results"))
    p.add_argument("--label", default="BioEmu-1 (this run)")
    args = p.parse_args()

    metrics_file = args.eval / "benchmark_metrics.json"
    if not metrics_file.is_file():
        raise SystemExit(f"missing {metrics_file}; run src/evaluate.py first")
    metrics = json.loads(metrics_file.read_text())

    rows = []
    for bench, label, candidates in HEADLINE:
        block = metrics.get(bench)
        if not isinstance(block, dict) or "error" in block:
            value = None
            note = block.get("error", "not run") if isinstance(block, dict) else "not run"
        else:
            value = _pick(_flatten(block), candidates)
            note = "" if value is not None else "metric absent in this version"
        rows.append({"benchmark": bench, "metric": label, args.label: value, "note": note})

    table = pd.DataFrame(rows)
    args.out.mkdir(parents=True, exist_ok=True)
    table.to_csv(args.out / "baseline_table.csv", index=False)

    status = sampling_summary(args.samples)
    lines = ["# BioEmu-1 baseline", "", table.to_markdown(index=False), ""]
    if not status.empty:
        ok = int((status["status"] == "ok").sum())
        lines += [
            "## Sampling",
            "",
            f"- proteins attempted: {len(status)}",
            f"- sampled successfully: {ok}",
            f"- total GPU time: {status['seconds'].sum() / 3600:.2f} h",
            f"- median time per protein: {status['seconds'].median():.0f} s",
            "",
        ]
        status.to_csv(args.out / "sampling_status.csv", index=False)

    # Everything the evaluator produced, flattened, so nothing is lost.
    flat = {f"{b}.{k}": v for b, m in metrics.items() if isinstance(m, dict) for k, v in _flatten(m).items()}
    pd.DataFrame(sorted(flat.items()), columns=["metric", "value"]).to_csv(
        args.out / "all_metrics.csv", index=False
    )

    (args.out / "baseline_table.md").write_text("\n".join(lines))
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
