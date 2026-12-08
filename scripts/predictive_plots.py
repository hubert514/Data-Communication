#!/usr/bin/env python3
"""Render observed per-run metrics as dependency-free SVG figures."""

import argparse
import csv
from html import escape
from pathlib import Path
import statistics


POLICIES = ("rr", "queue-age", "edf", "dabs-batch", "dabs-fair",
            "rap-batch", "rap-fair")
COLORS = ("#1f2937", "#dc2626", "#2563eb", "#059669", "#84cc16",
          "#7c3aed", "#ec4899")
METRICS = {
    "ll_mean_delay_ms": ("LL mean delay vs BE load", "Delay (ms)"),
    "ll_p95_delay_ms": ("LL P95 delay vs BE load", "Delay (ms)"),
    "ll_p99_delay_ms": ("LL P99 delay vs BE load", "Delay (ms)"),
    "ll_deadline_miss_ratio": ("LL deadline miss vs BE load", "Miss ratio"),
    "ll_timely_goodput_mbps": ("LL timely goodput vs BE load", "Mbps"),
    "be_goodput_mbps": ("BE goodput vs BE load", "Mbps"),
    "be_jain_goodput": ("BE Jain fairness vs BE load", "Jain index"),
    "be_service_gap_p95_ms": ("BE service gap P95 vs BE load", "Gap (ms)"),
    "decision_runtime_us_mean": ("Decision runtime vs BE load", "Wall time (µs)"),
}


def write_chart(path, title, y_label, series, x_label="BE offered load per flow (Mbps)",
                x_domain=None, y_domain=None):
    values = [(x, y) for points in series.values() for x, y in points]
    if not values:
        return
    xmin, xmax = x_domain or (min(x for x, _ in values), max(x for x, _ in values))
    ymin, ymax = y_domain or (0.0, max(y for _, y in values) * 1.08)
    if ymax == 0:
        ymax = 1.0
    left, right, top, bottom = 78, 710, 55, 395
    px = lambda x: (left + right) / 2 if xmin == xmax else left + (x - xmin) * (right - left) / (xmax - xmin)
    py = lambda y: bottom - (y - ymin) * (bottom - top) / (ymax - ymin)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="900" height="500" viewBox="0 0 900 500">',
             '<rect width="900" height="500" fill="white"/>',
             f'<text x="450" y="30" text-anchor="middle" font-size="20" font-family="sans-serif">{escape(title)}</text>',
             f'<text x="394" y="475" text-anchor="middle" font-size="15" font-family="sans-serif">{escape(x_label)}</text>',
             f'<text x="20" y="225" transform="rotate(-90 20 225)" text-anchor="middle" font-size="15" font-family="sans-serif">{escape(y_label)}</text>']
    for j in range(6):
        value = ymin + j * (ymax - ymin) / 5
        y = py(value)
        parts += [f'<line x1="{left}" y1="{y:.1f}" x2="{right}" y2="{y:.1f}" stroke="#e5e7eb"/>',
                  f'<text x="{left-8}" y="{y+4:.1f}" text-anchor="end" font-size="12" font-family="sans-serif">{value:.2f}</text>']
    observed_x = sorted({x for x, _ in values})
    tick_x = observed_x if len(observed_x) <= 6 else [xmin + j * (xmax - xmin) / 5
                                                       for j in range(6)]
    for x in tick_x:
        parts.append(f'<text x="{px(x):.1f}" y="{bottom+23}" text-anchor="middle" font-size="12" font-family="sans-serif">{x:.2f}</text>')
    for index, (policy, points) in enumerate(series.items()):
        color = COLORS[index % len(COLORS)]
        point_text = " ".join(f"{px(x):.1f},{py(y):.1f}" for x, y in sorted(points))
        parts.append(f'<polyline points="{point_text}" fill="none" stroke="{color}" stroke-width="2.5"/>')
        for x, y in points:
            parts.append(f'<circle cx="{px(x):.1f}" cy="{py(y):.1f}" r="4" fill="{color}"/>')
        parts.append(f'<text x="730" y="{top+index*28}" fill="{color}" font-size="13" font-family="sans-serif">{escape(policy)}</text>')
    parts.append('</svg>')
    path.write_text("\n".join(parts) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--raw-root", type=Path)
    parser.add_argument("--load", type=int, default=12)
    parser.add_argument("--run", type=int, default=1)
    args = parser.parse_args()
    with args.input.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for metric, (title, y_label) in METRICS.items():
        series = {}
        for policy in POLICIES:
            by_load = {}
            for row in rows:
                if row["policy"] == policy and row[metric]:
                    by_load.setdefault(float(row["be_load_mbps_per_flow"]), []).append(float(row[metric]))
            if by_load:
                series[policy] = [(load, statistics.mean(values))
                                  for load, values in sorted(by_load.items())]
        write_chart(args.output_dir / f"{metric}.svg", title, y_label, series)
    for title, metric, policies, filename in (
            ("DABS versus RAP deadline miss", "ll_deadline_miss_ratio",
             ("dabs-batch", "rap-batch"), "dabs_vs_rap.svg"),
            ("Greedy versus batch deadline miss", "ll_deadline_miss_ratio",
             ("dabs-greedy", "dabs-batch", "rap-greedy", "rap-batch"),
             "greedy_vs_batch.svg"),
            ("Virtual queue ablation: BE goodput", "be_goodput_mbps",
             ("dabs-batch", "dabs-fair", "rap-batch", "rap-fair"),
             "virtual_queue_ablation.svg")):
        series = {}
        for policy in policies:
            by_load = {}
            for row in rows:
                if row["policy"] == policy and row[metric]:
                    by_load.setdefault(float(row["be_load_mbps_per_flow"]), []).append(float(row[metric]))
            if by_load:
                series[policy] = [(load, statistics.mean(values))
                                  for load, values in sorted(by_load.items())]
        write_chart(args.output_dir / filename, title, METRICS[metric][1], series)
    pareto_values = {}
    for row in rows:
        if float(row["be_load_mbps_per_flow"]) == args.load:
            pareto_values.setdefault(row["policy"], []).append(
                (float(row["be_goodput_mbps"]), float(row["ll_deadline_miss_ratio"])))
    pareto = {policy: [(statistics.mean(x for x, _ in values),
                       statistics.mean(y for _, y in values))]
              for policy, values in pareto_values.items()}
    write_chart(args.output_dir / "latency_throughput_scatter.svg",
                f"Observed latency-throughput points, BE {args.load} Mbps",
                "LL deadline miss ratio", pareto, "BE goodput (Mbps)")
    if args.raw_root:
        from predictive_analysis import analyze_run, read_csv
        delay_cdf = {}
        gap_cdf = {}
        for policy in ("rr", "queue-age", "dabs-batch", "rap-batch"):
            raw = args.raw_root / f"be{args.load}-run{args.run}-{policy}"
            if not raw.is_dir():
                continue
            events = read_csv(raw / "packet-events.csv")
            delays = sorted(int(row["delay_ns"]) / 1e6 for row in events
                            if row["event"] == "rx" and row["traffic_class"] == "LL")
            if delays:
                step = max(1, len(delays) // 100)
                delay_cdf[policy] = [(delays[index], (index + 1) / len(delays))
                                     for index in range(0, len(delays), step)]
                delay_cdf[policy].append((delays[-1], 1.0))
            mapping = read_csv(raw / "mapping.csv")
            schedule = read_csv(raw / "scheduler.csv")
            start, stop = int(mapping[0]["app_start_ns"]), int(mapping[0]["app_stop_ns"])
            gaps = []
            for aid in (row["aid"] for row in mapping if row["traffic_class"] == "BE"):
                points = [start] + sorted(int(row["time_ns"]) for row in schedule
                                          if row["phase"] == "final" and row["aid"] == aid and
                                          start <= int(row["time_ns"]) <= stop) + [stop]
                gaps.extend(max(0, b - a) / 1e6 for a, b in zip(points, points[1:]))
            gaps.sort()
            if gaps:
                step = max(1, len(gaps) // 100)
                gap_cdf[policy] = [(gaps[index], (index + 1) / len(gaps))
                                   for index in range(0, len(gaps), step)]
                gap_cdf[policy].append((gaps[-1], 1.0))
        write_chart(args.output_dir / "ll_latency_cdf.svg",
                    "Delivered LL latency CDF", "Fraction of delivered packets", delay_cdf,
                    "Delivered LL latency (ms)", y_domain=(0, 1))
        write_chart(args.output_dir / "be_service_gap_cdf.svg",
                    "BE scheduler service-gap CDF", "Fraction of gaps", gap_cdf,
                    "Service gap (ms)", y_domain=(0, 1))
        risk_raw = args.raw_root / f"be{args.load}-run{args.run}-rap-batch"
        if risk_raw.is_dir():
            bins = analyze_run(risk_raw)["calibration_bins"]
            calibration = {"ideal": [(0, 0), (1, 1)]}
            if bins:
                calibration["RAP-batch"] = [(item["predicted"], item["observed"])
                                            for item in bins]
            write_chart(args.output_dir / "risk_calibration.svg",
                        "Selected-batch risk calibration", "Observed timely fraction",
                        calibration, "Predicted timely probability",
                        x_domain=(0, 1), y_domain=(0, 1))
            mapping = read_csv(risk_raw / "mapping.csv")
            start = int(mapping[0]["app_start_ns"]) + 400_000_000
            stop = start + 100_000_000
            schedule = [row for row in read_csv(risk_raw / "scheduler.csv")
                        if row["phase"] == "final" and start <= int(row["time_ns"]) <= stop]
            events = read_csv(risk_raw / "packet-events.csv")
            x_at = lambda ns: 80 + 720 * (ns - start) / (stop - start)
            y_at = lambda aid: 65 + (int(aid) - 1) * 43
            svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="900" height="500" viewBox="0 0 900 500">',
                   '<rect width="900" height="500" fill="white"/>',
                   '<text x="450" y="30" text-anchor="middle" font-size="20" font-family="sans-serif">RAP-batch scheduler timeline, 100 ms</text>']
            for aid in range(1, 9):
                y = y_at(aid)
                svg += [f'<line x1="80" y1="{y}" x2="800" y2="{y}" stroke="#e5e7eb"/>',
                        f'<text x="70" y="{y+4}" text-anchor="end" font-size="12" font-family="sans-serif">AID {aid}</text>']
            for row in schedule:
                color = "#2563eb" if row["traffic_class"] == "LL" else "#6b7280"
                svg.append(f'<circle cx="{x_at(int(row["time_ns"])):.1f}" cy="{y_at(row["aid"])}" r="3" fill="{color}"/>')
            misses = set()
            for row in events:
                if row["traffic_class"] != "LL":
                    continue
                if row["event"] == "rx" and int(row["delay_ns"]) <= 10_000_000:
                    misses.add((row["aid"], row["seq"]))
            for row in events:
                if row["event"] != "tx" or row["traffic_class"] != "LL" or \
                        (row["aid"], row["seq"]) in misses or \
                        not start <= int(row["time_ns"]) <= stop:
                    continue
                x, y = x_at(int(row["time_ns"])), y_at(row["aid"])
                svg += [f'<line x1="{x-4:.1f}" y1="{y-4}" x2="{x+4:.1f}" y2="{y+4}" stroke="#dc2626" stroke-width="2"/>',
                        f'<line x1="{x-4:.1f}" y1="{y+4}" x2="{x+4:.1f}" y2="{y-4}" stroke="#dc2626" stroke-width="2"/>']
            for ms in (0, 25, 50, 75, 100):
                x = x_at(start + ms * 1_000_000)
                svg.append(f'<text x="{x:.1f}" y="430" text-anchor="middle" font-size="12" font-family="sans-serif">{ms}</text>')
            svg += ['<text x="440" y="460" text-anchor="middle" font-size="14" font-family="sans-serif">Time since window start (ms); blue=LL allocation, gray=BE allocation, red X=LL deadline miss at generation</text>',
                    '</svg>']
            (args.output_dir / "scheduler_timeline.svg").write_text("\n".join(svg) + "\n",
                                                                  encoding="utf-8")


if __name__ == "__main__":
    main()
