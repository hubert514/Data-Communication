#!/usr/bin/env python3
"""Recompute deadline and fairness evidence from real checkpoint CSV traces."""

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import statistics

from mixed_traffic_checkpoint import analyze as validate_existing


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def percentile(values, q):
    values = sorted(values)
    return values[max(0, math.ceil(q * len(values)) - 1)] if values else math.nan


def jain(values):
    return sum(values) ** 2 / (len(values) * sum(x * x for x in values)) if any(values) else math.nan


def analyze_run(path, deadline_ms=10.0, drain_ms=200.0, *, expected_policy=None):
    path = Path(path)
    report = validate_existing(path, write_outputs=False)
    if report["validation"]["status"] != "PASSED":
        raise RuntimeError(f"Existing acceptance checks failed: {path}")
    mapping = read_csv(path / "mapping.csv")
    events = read_csv(path / "packet-events.csv")
    schedule = read_csv(path / "scheduler.csv")
    predictive_file = path / "predictive.csv"
    predictive = read_csv(predictive_file) if predictive_file.exists() else []
    predictions_file = path / "predictions.csv"
    predictions = read_csv(predictions_file) if predictions_file.exists() else []
    debt_file = path / "debt.csv"
    debt = read_csv(debt_file) if debt_file.exists() else []
    app_start = int(mapping[0]["app_start_ns"])
    app_stop = int(mapping[0]["app_stop_ns"])
    duration_s = (app_stop - app_start) / 1e9
    deadline_ns = round(deadline_ms * 1e6)
    if drain_ms * 1e6 < deadline_ns:
        raise ValueError("Drain is shorter than the LL deadline; right censoring is possible")
    by_packet = {}
    for event in events:
        key = (event["flow_id"], event["seq"])
        record = by_packet.setdefault(key, {})
        if event["event"] in record:
            raise ValueError(f"Duplicate packet event: {key}")
        record[event["event"]] = event
    tx_ll = timely = late = lost = be_sent = be_delivered = 0
    delivered_delays_ms = []
    timely_bytes = 0
    be_rx_bytes = {row["flow_id"]: 0 for row in mapping if row["traffic_class"] == "BE"}
    be_final_bytes = dict(be_rx_bytes)
    for pair in by_packet.values():
        tx = pair.get("tx")
        rx = pair.get("rx")
        if tx is None:
            raise ValueError("RX without a TX event")
        if tx["traffic_class"] == "LL":
            tx_ll += 1
            if rx is None:
                lost += 1
            else:
                delay_ns = int(rx["time_ns"]) - int(tx["source_timestamp_ns"])
                if delay_ns < 0:
                    raise ValueError("Negative application delay")
                delivered_delays_ms.append(delay_ns / 1e6)
                if delay_ns <= deadline_ns:
                    timely += 1
                    timely_bytes += int(rx["bytes"])
                else:
                    late += 1
        else:
            be_sent += 1
            if rx is not None:
                be_delivered += 1
                be_final_bytes[tx["flow_id"]] += int(rx["bytes"])
                if int(rx["time_ns"]) <= app_stop:
                    be_rx_bytes[tx["flow_id"]] += int(rx["bytes"])
    if timely + late + lost != tx_ll:
        raise ValueError("LL packet accounting does not reconcile")
    be_rates = [8 * amount / duration_s / 1e6 for amount in be_rx_bytes.values()]
    be_final_rates = [8 * amount / duration_s / 1e6 for amount in be_final_bytes.values()]
    be_aids = {row["aid"] for row in mapping if row["traffic_class"] == "BE"}
    service_times = {aid: [] for aid in be_aids}
    for row in schedule:
        if (row["phase"] == "final" and row["aid"] in service_times and
                app_start <= int(row["time_ns"]) <= app_stop):
            service_times[row["aid"]].append(int(row["time_ns"]))
    gaps_ms = []
    for aid in be_aids:
        points = [app_start] + sorted(service_times[aid]) + [app_stop]
        gaps_ms.extend(max(0, right - left) / 1e6 for left, right in zip(points, points[1:]))
    planned = [row for row in predictive if row["phase"] == "planned"]
    planned_by_id = {row["decision_id"]: row for row in planned}
    executed = {row["decision_id"]: row for row in predictive if row["phase"] == "executed"}
    if expected_policy is not None:
        if any(row["policy"] != expected_policy for row in predictive):
            raise RuntimeError(f"Predictive trace policy differs from {expected_policy}: {path}")
        for decision, plan in planned_by_id.items():
            execution = executed.get(decision)
            if execution is None or not plan["aids"]:
                continue
            if set(execution["aids"].split(";")) - set(plan["aids"].split(";")):
                raise RuntimeError(f"Execution added an unplanned station in decision {decision}: {path}")
    ll_by_generation = {}
    for pair in by_packet.values():
        tx = pair.get("tx")
        if tx and tx["traffic_class"] == "LL":
            key = (tx["aid"], int(tx["source_timestamp_ns"]))
            if key in ll_by_generation:
                raise ValueError(f"Ambiguous LL generation timestamp: {key}")
            ll_by_generation[key] = pair
    calibration = []
    for row in predictions:
        execution = executed.get(row["decision_id"])
        planning = planned_by_id.get(row["decision_id"])
        if (execution is None or planning is None or
                planning["aids"] != execution["aids"] or
                row["aid"] not in execution["aids"].split(";")):
            continue  # no observed outcome for an unexecuted action
        pair = ll_by_generation.get((row["aid"], int(row["application_generation_ns"])))
        if pair is None:
            continue
        rx = pair.get("rx")
        outcome = int(rx is not None and
                      int(rx["time_ns"]) - int(pair["tx"]["source_timestamp_ns"]) <=
                      deadline_ns)
        probability = float(row["p_on_time_if_served"])
        if not 0.0 <= probability <= 1.0:
            raise ValueError("Predicted probability outside [0, 1]")
        calibration.append((probability, outcome))
    brier = statistics.mean((probability - outcome) ** 2
                            for probability, outcome in calibration) if calibration else None
    bins = []
    for index in range(10):
        items = [(probability, outcome) for probability, outcome in calibration
                 if min(9, int(probability * 10)) == index]
        if items:
            bins.append({"bin": index, "count": len(items),
                         "predicted": statistics.mean(item[0] for item in items),
                         "observed": statistics.mean(item[1] for item in items)})
    ece = sum(item["count"] * abs(item["predicted"] - item["observed"])
              for item in bins) / len(calibration) if len(calibration) >= 50 else None
    mismatches = sum(row["aids"] != executed.get(row["decision_id"], {}).get("aids")
                     for row in planned)
    service_errors = [abs(float(row["predicted_service_ns"]) -
                          float(executed[row["decision_id"]]["actual_service_ns"])) / 1e6
                      for row in planned if row["decision_id"] in executed]
    be_load = sum(int(row["offered_rate_bps"]) for row in mapping
                  if row["traffic_class"] == "BE") / len(be_aids) / 1e6
    result = {
        "run_id": events[0]["run_id"],
        "policy": expected_policy or (planned[0]["policy"] if planned else
                                     ("queue-age" if "queue-age" in path.name else "rr")),
        "be_load_mbps_per_flow": be_load,
        "deadline_ms": deadline_ms,
        "ll_sent": tx_ll,
        "ll_timely": timely,
        "ll_late": late,
        "ll_lost": lost,
        "ll_deadline_miss_ratio": (late + lost) / tx_ll,
        "ll_packet_delivery_ratio": (timely + late) / tx_ll,
        "ll_timely_goodput_mbps": 8 * timely_bytes / duration_s / 1e6,
        "ll_mean_delay_ms": statistics.mean(delivered_delays_ms),
        "ll_median_delay_ms": statistics.median(delivered_delays_ms),
        "ll_p95_delay_ms": percentile(delivered_delays_ms, 0.95),
        "ll_p99_delay_ms": percentile(delivered_delays_ms, 0.99),
        "be_goodput_mbps": sum(be_rates),
        "be_min_flow_goodput_mbps": min(be_rates),
        "be_max_flow_goodput_mbps": max(be_rates),
        "be_packet_delivery_ratio": be_delivered / be_sent,
        "be_final_delivery_mbps": sum(be_final_rates),
        "be_jain_goodput": jain(be_rates),
        "be_service_gap_mean_ms": statistics.mean(gaps_ms),
        "be_service_gap_p95_ms": percentile(gaps_ms, 0.95),
        "be_service_gap_max_ms": max(gaps_ms),
        "be_service_gap_over_10ms_fraction": sum(gap > 10.0 for gap in gaps_ms) /
                                                len(gaps_ms),
        "aggregate_goodput_mbps": sum(be_rates) + 8 * timely_bytes / duration_s / 1e6,
        "dl_mu_transmissions": report["validation"]["counts"]["dl_he_mu_transmissions"],
        "mu_slot_occupancy": sum(row["phase"] == "final" for row in schedule) /
                             (4 * report["validation"]["counts"]["dl_he_mu_transmissions"]),
        "planned_decisions": len(planned),
        "search_evaluations_mean": statistics.mean(int(row["evaluated"]) for row in planned)
                                   if planned else 0,
        "decision_runtime_us_mean": statistics.mean(
            int(row["decision_runtime_ns"]) / 1000 for row in planned)
            if planned and "decision_runtime_ns" in planned[0] else None,
        "decision_runtime_us_max": max(
            int(row["decision_runtime_ns"]) / 1000 for row in planned)
            if planned and "decision_runtime_ns" in planned[0] else None,
        "risk_fallback_fraction": sum(row["risk_fallback"] == "1" for row in planned) /
                                  len(planned) if planned else 0,
        "be_debt_bytes_mean": statistics.mean(float(row["debt_bytes"]) for row in debt)
                              if debt else None,
        "be_debt_bytes_max": max(float(row["debt_bytes"]) for row in debt)
                             if debt else None,
        "prediction_to_execution_mismatch_fraction": mismatches / len(planned)
                                                      if planned else 0,
        "service_prediction_mae_ms": statistics.mean(service_errors)
                                     if service_errors else None,
        "app_timestamp_tag_all_available": all(
            row["application_timestamp_available"] == "1" for row in planned),
        "realized_prediction_observations": len(calibration),
        "prediction_observations_logged": len(predictions),
        "realized_action_brier_score": brier,
        "realized_action_ece_10_bins": ece,
        "calibration_bins": bins,
        "validation_status": "PASSED",
    }
    return result


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--deadline-ms", type=float, default=10.0)
    parser.add_argument("--drain-ms", type=float, default=200.0)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    rows = [analyze_run(path, args.deadline_ms, args.drain_ms) for path in args.paths]
    if args.output:
        flat_rows = [{key: value for key, value in row.items() if key != "calibration_bins"}
                     for row in rows]
        write_csv(args.output, flat_rows)
        bins = [{"run_id": row["run_id"], "policy": row["policy"], **item}
                for row in rows for item in row["calibration_bins"]]
        if bins:
            write_csv(args.output.with_name(args.output.stem + "-calibration.csv"), bins)
        manifest = {"schema": "predictive-analysis-v1",
                    "runs": len(rows), "analysis": "scripts/predictive_analysis.py",
                    "raw_checksums": {str(path): {name: sha256(path / name) for name in
                                      ("mapping.csv", "packet-events.csv", "scheduler.csv",
                                       "phy.csv", "predictive.csv", "predictions.csv", "debt.csv")
                                      if (path / name).exists()}
                                      for path in args.paths}}
        args.output.with_suffix(".json").write_text(json.dumps(manifest, indent=2) + "\n")
    else:
        print(json.dumps(rows, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
