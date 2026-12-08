#!/usr/bin/env python3
"""Compare PR17 and predictive-branch raw traces by exact common CSV fields."""

import argparse
import csv
import hashlib
import json
from pathlib import Path


FILES = ("mapping.csv", "packet-events.csv", "scheduler.csv", "phy.csv")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(path):
    with path.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        return reader.fieldnames, list(reader)


def compare(baseline, candidate):
    result = {}
    for name in FILES:
        left_headers, left = rows(baseline / name)
        right_headers, right = rows(candidate / name)
        left_fields = set(left_headers) - {"run_id", "mpdu_count"}
        right_fields = set(right_headers) - {"run_id", "mpdu_count"}
        if left_fields != right_fields:
            raise ValueError(f"Unexpected schema difference in {name}")
        if len(left) != len(right):
            raise ValueError(f"Row count mismatch in {name}: {len(left)} vs {len(right)}")
        fields = sorted(left_fields)
        for index, (a, b) in enumerate(zip(left, right)):
            if tuple(a[field] for field in fields) != tuple(b[field] for field in fields):
                raise ValueError(f"Content mismatch in {name} at row {index + 1}")
        result[name] = {"rows": len(left), "common_fields_exact": True,
                        "baseline_sha256": digest(baseline / name),
                        "candidate_sha256": digest(candidate / name),
                        "ignored_fields": sorted((set(left_headers) | set(right_headers)) -
                                                 left_fields)}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    summary = {"schema": "predictive-exact-nonregression-v1",
               "baseline_label": args.baseline.name,
               "candidate_label": args.candidate.name,
               "files": compare(args.baseline, args.candidate)}
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    else:
        print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
