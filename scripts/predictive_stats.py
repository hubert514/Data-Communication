#!/usr/bin/env python3
"""Paired run-level differences with a fixed-seed bootstrap interval."""

import argparse
import csv
import random
import statistics
from pathlib import Path


PAIRS = (("rr", "queue-age"), ("rr", "edf"), ("rr", "dabs-batch"),
         ("rr", "rap-batch"), ("edf", "dabs-batch"),
         ("dabs-greedy", "dabs-batch"), ("dabs-batch", "dabs-fair"),
         ("dabs-batch", "rap-batch"), ("dabs-fair", "rap-fair"))
METRICS = ("ll_deadline_miss_ratio", "ll_p95_delay_ms", "be_goodput_mbps",
           "be_jain_goodput", "be_service_gap_p95_ms")


def interval(differences, rng, draws=10000):
    if len(differences) < 3:
        return None, None
    values = sorted(statistics.mean(rng.choices(differences, k=len(differences)))
                    for _ in range(draws))
    return values[int(0.025 * draws)], values[int(0.975 * draws) - 1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with args.input.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    keyed = {(float(row["be_load_mbps_per_flow"]), int(row["rng_run"]), row["policy"]): row
             for row in rows}
    output = []
    rng = random.Random(20261209)
    for load in sorted({float(row["be_load_mbps_per_flow"]) for row in rows}):
        for baseline, treatment in PAIRS:
            pairs = [(keyed[(load, run, baseline)], keyed[(load, run, treatment)])
                     for run in sorted({int(row["rng_run"]) for row in rows})
                     if (load, run, baseline) in keyed and (load, run, treatment) in keyed]
            if not pairs:
                continue
            for metric in METRICS:
                differences = [float(right[metric]) - float(left[metric])
                               for left, right in pairs]
                low, high = interval(differences, rng)
                output.append({"be_load_mbps_per_flow": load, "baseline": baseline,
                               "treatment": treatment, "metric": metric, "paired_runs": len(pairs),
                               "mean_delta": statistics.mean(differences),
                               "sd_delta": statistics.stdev(differences)
                               if len(differences) > 1 else None,
                               "bootstrap_95_low": low, "bootstrap_95_high": high})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(output[0]))
        writer.writeheader()
        writer.writerows(output)


if __name__ == "__main__":
    main()
