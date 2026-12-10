#!/usr/bin/env python3
"""Run a paired policy/load matrix and derive compact validated evidence."""

import argparse
import csv
import json
from pathlib import Path
import statistics
import subprocess
import sys

from mixed_traffic_checkpoint import (
    DEFAULT_DRAIN,
    DEFAULT_SEED,
    PREDICTIVE_RAW_FILES,
    RUN_SCHEMA,
    experiment_configuration,
    experiment_source,
    read_json,
)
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


def verify_run(raw, label, policy, configuration, source):
    metadata_path = raw / "run-metadata.json"
    error = f"{raw} cannot be reused. Choose a new --raw-root"
    if not metadata_path.is_file():
        raise RuntimeError(f"{error}: missing run-metadata.json")
    expected = {
        "schema": RUN_SCHEMA,
        "run_id": label,
        "scheduler": policy,
        "status": "PASSED",
        "returncode": 0,
        "configuration": configuration,
        "source": source,
    }
    try:
        metadata = read_json(metadata_path)
    except (OSError, ValueError) as exc:
        raise RuntimeError(f"{error}: invalid run metadata") from exc
    if not isinstance(metadata, dict):
        raise RuntimeError(f"{error}: invalid run metadata")
    for key, value in expected.items():
        if metadata.get(key) != value:
            raise RuntimeError(f"{error}: mismatched {key}")
    recorded = metadata.get("checksums")
    if not isinstance(recorded, dict):
        raise RuntimeError(f"{error}: missing trace checksums")
    checksums = {}
    for name in PREDICTIVE_RAW_FILES:
        path = raw / name
        if not path.is_file():
            raise RuntimeError(f"{error}: missing raw trace {name}")
        actual = sha256(path)
        if recorded.get(name) != actual:
            raise RuntimeError(f"{error}: modified raw trace {name}")
        checksums[name] = actual
    checksums["run-metadata.json"] = sha256(metadata_path)
    return checksums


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
    source = experiment_source()
    args.raw_root = args.raw_root.resolve()
    args.raw_root.mkdir(parents=True, exist_ok=True)
    rows = []
    checksums = {}
    for load in args.loads:
        for run in args.runs:
            for policy in args.policies:
                label = f"be{load}-run{run}-{policy}"
                raw = args.raw_root / label
                run_args = argparse.Namespace(
                    be_rate=f"{load}Mbps", duration=args.duration,
                    drain_time=DEFAULT_DRAIN, seed=DEFAULT_SEED, rng_run=run,
                    deadline_ms=args.deadline_ms, be_target_ratio=args.be_target_ratio,
                    conditional_history=args.conditional_history,
                )
                if not raw.exists() or (raw.is_dir() and not any(raw.iterdir())):
                    command = [sys.executable, str(ROOT / "scripts" / "mixed_traffic_checkpoint.py"),
                               "run", "--scheduler", policy, "--run-id", label,
                               "--output", str(raw), "--duration", args.duration,
                               "--be-rate", run_args.be_rate, "--rng-run", str(run),
                               "--drain-time", run_args.drain_time, "--seed", str(run_args.seed),
                               "--deadline-ms", str(args.deadline_ms),
                               "--be-target-ratio", str(args.be_target_ratio)]
                    if args.conditional_history:
                        command.append("--conditional-history")
                    print(label, flush=True)
                    subprocess.run(command, cwd=ROOT, check=True)
                checksums[label] = verify_run(
                    raw, label, policy, experiment_configuration(run_args), source
                )
                row = analyze_run(raw, args.deadline_ms, expected_policy=policy)
                if row["run_id"] != label or row["be_load_mbps_per_flow"] != load:
                    raise RuntimeError(f"Trace identity does not match the requested run: {raw}")
                row.pop("calibration_bins")
                row["rng_run"] = run
                rows.append(row)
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
        "schema": "predictive-ofdma-matrix-v2", "policies": args.policies,
        "loads_mbps_per_flow": args.loads, "rng_runs": args.runs,
        "duration": args.duration, "deadline_ms": args.deadline_ms,
        "be_target_ratio": args.be_target_ratio, "raw_root": str(args.raw_root),
        "conditional_history": args.conditional_history,
        "seed": DEFAULT_SEED, "drain_time": DEFAULT_DRAIN, "simulation_source": source,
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
