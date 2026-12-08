#!/usr/bin/env python3
"""Run a paired policy/load matrix and derive compact validated evidence."""

import argparse
import csv
import json
from pathlib import Path
import statistics
import subprocess
import sys

from predictive_analysis import analyze_run, sha256


POLICIES = ("rr", "queue-age", "edf", "ll-aware", "ll-aware-fairness",
            "dabs-greedy", "dabs-batch", "dabs-fair", "rap-greedy",
            "rap-batch", "rap-fair")
ROOT = Path(__file__).resolve().parents[1]


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--policies", nargs="+", choices=POLICIES, default=POLICIES)
    parser.add_argument("--loads", nargs="+", type=int, default=(4, 8, 12))
    parser.add_argument("--runs", nargs="+", type=int, default=(1, 2, 3))
    parser.add_argument("--duration", default="5s")
    parser.add_argument("--deadline-ms", type=float, default=10.0)
    parser.add_argument("--be-target-ratio", type=float, default=0.9)
    parser.add_argument("--conditional-history", action="store_true")
    parser.add_argument("--raw-root", type=Path, default=ROOT / ".local" / "predictive-matrix")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence" / "predictive-ofdma")
    args = parser.parse_args()
    args.raw_root.mkdir(parents=True, exist_ok=True)
    rows = []
    checksums = {}
    for load in args.loads:
        for run in args.runs:
            for policy in args.policies:
                label = f"be{load}-run{run}-{policy}"
                raw = args.raw_root / label
                if not (raw / "validation.json").exists():
                    command = [sys.executable, str(ROOT / "scripts" / "mixed_traffic_checkpoint.py"),
                               "run", "--scheduler", policy, "--run-id", label,
                               "--output", str(raw), "--duration", args.duration,
                               "--be-rate", f"{load}Mbps", "--rng-run", str(run),
                               "--deadline-ms", str(args.deadline_ms),
                               "--be-target-ratio", str(args.be_target_ratio)]
                    if args.conditional_history:
                        command.append("--conditional-history")
                    print(label, flush=True)
                    subprocess.run(command, cwd=ROOT, check=True)
                row = analyze_run(raw, args.deadline_ms)
                row.pop("calibration_bins")
                row["rng_run"] = run
                rows.append(row)
                checksums[label] = {name: sha256(raw / name) for name in
                                    ("mapping.csv", "packet-events.csv", "scheduler.csv",
                                     "phy.csv", "predictive.csv", "predictions.csv", "debt.csv")
                                    if (raw / name).exists()}
    write_csv(args.output / "per-run.csv", rows)
    keys = ("ll_deadline_miss_ratio", "ll_packet_delivery_ratio",
            "ll_mean_delay_ms", "ll_median_delay_ms", "ll_p95_delay_ms",
            "ll_p99_delay_ms", "ll_timely_goodput_mbps", "be_goodput_mbps",
            "be_packet_delivery_ratio", "be_jain_goodput", "be_service_gap_p95_ms",
            "be_service_gap_over_10ms_fraction", "mu_slot_occupancy",
            "decision_runtime_us_mean", "be_debt_bytes_mean", "be_debt_bytes_max",
            "prediction_to_execution_mismatch_fraction",
            "realized_action_brier_score")
    summary = []
    for load in args.loads:
        for policy in args.policies:
            group = [row for row in rows if row["be_load_mbps_per_flow"] == load and
                     row["policy"] == policy]
            entry = {"be_load_mbps_per_flow": load, "policy": policy, "runs": len(group)}
            for key in keys:
                values = [row[key] for row in group if row[key] is not None]
                entry[key + "_mean"] = statistics.mean(values) if values else None
                entry[key + "_sd"] = statistics.stdev(values) if len(values) > 1 else None
            summary.append(entry)
    write_csv(args.output / "summary.csv", summary)
    (args.output / "manifest.json").write_text(json.dumps({
        "schema": "predictive-ofdma-matrix-v1", "policies": args.policies,
        "loads_mbps_per_flow": args.loads, "rng_runs": args.runs,
        "duration": args.duration, "deadline_ms": args.deadline_ms,
        "be_target_ratio": args.be_target_ratio, "raw_root": str(args.raw_root),
        "conditional_history": args.conditional_history,
        "checksums": checksums,
        "source_checksums": {str(path.relative_to(ROOT)): sha256(path) for path in
                             (ROOT / "patches/004-predictive-ofdma.patch",
                              ROOT / "scheduler/predictive-policy.h",
                              ROOT / "scripts/mixed_traffic_checkpoint.py",
                              ROOT / "scripts/predictive_analysis.py",
                              ROOT / "scripts/predictive_matrix.py")}},
        indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
