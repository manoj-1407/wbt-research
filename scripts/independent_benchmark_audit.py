#!/usr/bin/env python3
"""Independent validation of the committed Linux WBT benchmark logs."""

import hashlib
import json
import math
import os
import re
import statistics
import sys
from datetime import datetime, timezone

PAIRS = (1, 2, 3, 4, 5)
LOG_FILES = tuple(
    [f"baseline_rep{i}.log" for i in PAIRS]
    + [f"v5_rep{i}.log" for i in PAIRS]
)

PROBE_RE = re.compile(
    r"\[PROBE_RESULT\] SAMPLES=(\d+)\s+MIN_US=(\d+)\s+P50_US=(\d+)\s+P90_US=(\d+)\s+P99_US=(\d+)\s+MAX_US=(\d+)\s+MEAN_US=([\d.]+)"
)
WRITER_RE = re.compile(
    r"\[WRITER_RESULT\] OPS=(\d+)\s+BYTES=(\d+)\s+ITERS=(\d+)\s+ERR=(\d+)\s+FSYNC_ERR=(\d+)"
)
TIMER_RE = re.compile(
    r"wbt_timer:\s+\d+:\d+:\s+status=(\d+),\s+step=(-?\d+),\s+inflight=(\d+)"
)
STEP_RE = re.compile(
    r"wbt_step:\s+\d+:\d+:\s+scale\s+(up|down):\s+step=(-?\d+),\s+window=(\d+)us,\s+background=(\d+),\s+normal=(\d+),\s+max=(\d+)"
)
LABEL_RE = re.compile(r"^LABEL=(\S+)", re.MULTILINE)
REP_RE = re.compile(r"^REP=(\d+)", re.MULTILINE)
DEV_RE = re.compile(r"^DEV=(\S+)", re.MULTILINE)
LAT_RE = re.compile(r"^WBT_LAT=(\d+)", re.MULTILINE)


def one_match(pattern, content):
    match = pattern.search(content)
    return match.group(1) if match else None


def audit_log(path):
    filename = os.path.basename(path)
    with open(path, "rb") as stream:
        raw = stream.read()
    content = raw.decode("utf-8", errors="replace")
    issues = []

    label = one_match(LABEL_RE, content)
    rep_text = one_match(REP_RE, content)
    dev = one_match(DEV_RE, content)
    lat_text = one_match(LAT_RE, content)
    rep = int(rep_text) if rep_text else None
    latency_target = int(lat_text) if lat_text else None

    expected_label = "baseline" if filename.startswith("baseline_") else "v5"
    rep_match = re.fullmatch(r"(baseline|v5)_rep([1-5])\.log", filename)
    expected_rep = int(rep_match.group(2)) if rep_match else None

    if not rep_match:
        issues.append("Filename does not match the expected run naming convention")
    if label != expected_label or rep != expected_rep:
        issues.append(
            f"Filename/metadata mismatch: expected {expected_label}_rep{expected_rep}, "
            f"found {label}_rep{rep}"
        )
    if dev != "sda":
        issues.append(f"Expected DEV=sda, found {dev}")
    if latency_target != 150:
        issues.append(f"Expected WBT_LAT=150, found {latency_target}")

    probes = []
    for match in PROBE_RE.finditer(content):
        values = {
            "samples": int(match.group(1)),
            "min_us": int(match.group(2)),
            "p50_us": int(match.group(3)),
            "p90_us": int(match.group(4)),
            "p99_us": int(match.group(5)),
            "max_us": int(match.group(6)),
            "mean_us": float(match.group(7)),
        }
        if not (
            values["samples"] > 0
            and values["min_us"] <= values["p50_us"] <= values["p90_us"]
            <= values["p99_us"] <= values["max_us"]
            and values["mean_us"] >= 0
        ):
            issues.append(f"Invalid probe quantiles or sample count in probe {len(probes) + 1}")
        probes.append(values)

    if len(probes) != 6:
        issues.append(f"Expected 6 reader probes, found {len(probes)}")

    writers = [
        {
            "ops": int(m.group(1)),
            "bytes": int(m.group(2)),
            "iters": int(m.group(3)),
            "err": int(m.group(4)),
            "fsync_err": int(m.group(5)),
        }
        for m in WRITER_RE.finditer(content)
    ]
    if len(writers) != 1:
        issues.append(f"Expected 1 writer result, found {len(writers)}")
    elif writers[0]["err"] != 0 or writers[0]["fsync_err"] != 0:
        issues.append(
            f"Writer errors: err={writers[0]['err']}, fsync_err={writers[0]['fsync_err']}"
        )

    timers = [
        (int(m.group(1)), int(m.group(2)), int(m.group(3)))
        for m in TIMER_RE.finditer(content)
    ]
    if not timers:
        issues.append("No WBT timer trace events found")

    steps = [
        {
            "direction": m.group(1),
            "step": int(m.group(2)),
            "window_us": int(m.group(3)),
            "background": int(m.group(4)),
            "normal": int(m.group(5)),
            "max": int(m.group(6)),
        }
        for m in STEP_RE.finditer(content)
    ]

    if "Kernel panic" in content or re.search(r"\bBUG:\s+Oops\b", content):
        issues.append("Kernel panic or Oops detected")

    status_counts = {}
    for status, _, _ in timers:
        status_counts[str(status)] = status_counts.get(str(status), 0) + 1

    n = len(probes)
    return {
        "filename": filename,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "size_bytes": len(raw),
        "label": label,
        "rep": rep,
        "device": dev,
        "wbt_latency_target": latency_target,
        "probe_count": n,
        "total_reader_samples": sum(p["samples"] for p in probes),
        "mean_reader_p50_us": statistics.mean(p["p50_us"] for p in probes) if n else None,
        "mean_reader_p90_us": statistics.mean(p["p90_us"] for p in probes) if n else None,
        "mean_reader_p99_us": statistics.mean(p["p99_us"] for p in probes) if n else None,
        "min_reader_p99_us": min((p["p99_us"] for p in probes), default=None),
        "max_reader_p99_us": max((p["p99_us"] for p in probes), default=None),
        "writer": writers[0] if len(writers) == 1 else None,
        "timer_event_count": len(timers),
        "timer_status_counts": status_counts,
        "step_events": steps,
        "checks_passed": not issues,
        "issues": issues,
        "probes": probes,
    }


def t_interval_95(values):
    if len(values) != 5:
        raise ValueError(f"Expected exactly 5 paired observations, found {len(values)}")
    mean = statistics.mean(values)
    sd = statistics.stdev(values)
    margin = 2.776445 * sd / math.sqrt(len(values))
    return [mean - margin, mean + margin]


def exact_two_sided_sign_test(values):
    nonzero = [value for value in values if value != 0]
    n = len(nonzero)
    if n == 0:
        return 1.0
    tail = max(sum(value > 0 for value in nonzero), sum(value < 0 for value in nonzero))
    probability = sum(math.comb(n, k) for k in range(tail, n + 1)) / (2 ** n)
    return min(1.0, 2.0 * probability)


def main():
    logdir = sys.argv[1] if len(sys.argv) > 1 else "results/controlled_benchmark"
    outdir = sys.argv[2] if len(sys.argv) > 2 else "results/independent_audit"
    os.makedirs(outdir, exist_ok=True)

    runs = {}
    failures = []
    for filename in LOG_FILES:
        path = os.path.join(logdir, filename)
        if not os.path.isfile(path):
            failures.append(f"Missing required log: {path}")
            continue
        result = audit_log(path)
        key = (result["label"], result["rep"])
        if key in runs:
            result["checks_passed"] = False
            result["issues"].append(f"Duplicate run key: {key}")
            failures.append(f"Duplicate run key: {key}")
        runs[key] = result
        if not result["checks_passed"]:
            failures.extend(f"{filename}: {issue}" for issue in result["issues"])

    expected_keys = {(label, rep) for label in ("baseline", "v5") for rep in PAIRS}
    actual_keys = set(runs)
    if actual_keys != expected_keys:
        failures.append(
            f"Run key set mismatch: missing={sorted(expected_keys - actual_keys)}, "
            f"unexpected={sorted(actual_keys - expected_keys, key=str)}"
        )

    can_compare = (
        actual_keys == expected_keys
        and all(
            run["checks_passed"]
            and run["probe_count"] == 6
            and run["writer"] is not None
            and run["mean_reader_p50_us"] is not None
            and run["mean_reader_p90_us"] is not None
            and run["mean_reader_p99_us"] is not None
            for run in runs.values()
        )
    )

    paired = []
    if can_compare:
        for rep in PAIRS:
            baseline = runs[("baseline", rep)]
            variant = runs[("v5", rep)]
            deltas = {
                "p50_us": variant["mean_reader_p50_us"] - baseline["mean_reader_p50_us"],
                "p90_us": variant["mean_reader_p90_us"] - baseline["mean_reader_p90_us"],
                "p99_us": variant["mean_reader_p99_us"] - baseline["mean_reader_p99_us"],
                "writer_ops": variant["writer"]["ops"] - baseline["writer"]["ops"],
            }
            paired.append({"rep": rep, "deltas": deltas})

    p99 = [item["deltas"]["p99_us"] for item in paired]
    stats = {}
    if len(p99) == 5:
        stats = {
            "mean_p99_delta_us": statistics.mean(p99),
            "median_p99_delta_us": statistics.median(p99),
            "sample_sd_p99_delta_us": statistics.stdev(p99),
            "parametric_95_percent_t_interval_us": t_interval_95(p99),
            "two_sided_exact_sign_test_p": exact_two_sided_sign_test(p99),
            "positive_pairs": sum(value > 0 for value in p99),
            "negative_pairs": sum(value < 0 for value in p99),
            "ties": sum(value == 0 for value in p99),
        }

    payload = {
        "audit_timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "audit_version": 2,
        "log_directory": logdir,
        "expected_log_files": list(LOG_FILES),
        "all_logs_valid": not failures and len(runs) == len(LOG_FILES),
        "failures": failures,
        "runs": {f"{label}_rep{rep}": value for (label, rep), value in sorted(runs.items(), key=lambda x: (str(x[0][0]), str(x[0][1])))},
        "paired_comparisons": paired,
        "p99_statistics": stats,
        "aggregation_definition": (
            "Unweighted arithmetic mean of six per-reader P99 values within each run; "
            "paired delta is v5 minus baseline. This is not a pooled request-level P99."
        ),
    }

    output_path = os.path.join(outdir, "independent_audit_summary.json")
    with open(output_path, "w", encoding="utf-8") as stream:
        json.dump(payload, stream, indent=2, sort_keys=True)
        stream.write("\n")

    print(json.dumps({
        "all_logs_valid": payload["all_logs_valid"],
        "run_count": len(runs),
        "paired_comparison_count": len(paired),
        "p99_statistics": stats,
        "output": output_path,
        "failures": failures,
    }, indent=2))

    if not payload["all_logs_valid"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
