#!/usr/bin/env python3
import csv
import json
import math
import re
from pathlib import Path
from statistics import mean

PAPER = Path(__file__).resolve().parents[1]
REPO = PAPER.parent
LOG_DIR = REPO / "results" / "controlled_benchmark"

PROBE = re.compile(
    r"\[PROBE_RESULT\] SAMPLES=(\d+) MIN_US=(\d+) P50_US=(\d+) P90_US=(\d+) P99_US=(\d+) MAX_US=(\d+) MEAN_US=([\d.]+)"
)
WRITER = re.compile(
    r"\[WRITER_RESULT\] OPS=(\d+) BYTES=(\d+) ITERS=(\d+) ERR=(\d+) FSYNC_ERR=(\d+)"
)
TIMER = re.compile(r"wbt_timer:\s+\d+:\d+:\s+status=(\d+),\s+step=(-?\d+),\s+inflight=(\d+)")


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def close(actual, expected, tolerance=0.00051):
    return math.isclose(actual, expected, rel_tol=0.0, abs_tol=tolerance)


def main():
    failures = []
    runs = {}
    for config in ("baseline", "v5"):
        for rep in range(1, 6):
            path = LOG_DIR / f"{config}_rep{rep}.log"
            if not path.is_file():
                failures.append(f"Missing log: {path}")
                continue
            content = path.read_text(encoding="utf-8", errors="replace")
            probes = [tuple(m.groups()) for m in PROBE.finditer(content)]
            writers = [tuple(m.groups()) for m in WRITER.finditer(content)]
            statuses = [int(m.group(1)) for m in TIMER.finditer(content)]
            if len(probes) != 6:
                failures.append(f"{path.name}: expected six reader probes, found {len(probes)}")
            if len(writers) != 1:
                failures.append(f"{path.name}: expected one writer result, found {len(writers)}")
            elif int(writers[0][3]) or int(writers[0][4]):
                failures.append(f"{path.name}: writer or fsync errors are nonzero")
            if not statuses:
                failures.append(f"{path.name}: no WBT timer events")
            if len(probes) == 6 and len(writers) == 1:
                runs[(config, rep)] = {
                    "p50": mean(int(p[2]) for p in probes),
                    "p90": mean(int(p[3]) for p in probes),
                    "p99": mean(int(p[4]) for p in probes),
                    "writer_ops": int(writers[0][0]),
                    "statuses": statuses,
                }

    paired_rows = read_csv(PAPER / "data" / "paired-results.csv")
    if len(paired_rows) != 5:
        failures.append(f"Expected five paired CSV rows, found {len(paired_rows)}")
    for row in paired_rows:
        rep = int(row["pair"])
        if ("baseline", rep) not in runs or ("v5", rep) not in runs:
            failures.append(f"Pair {rep}: one or both raw runs are unavailable")
            continue
        b, v = runs[("baseline", rep)], runs[("v5", rep)]
        values = {
            "baseline_mean_p50_us": b["p50"],
            "modified_mean_p50_us": v["p50"],
            "p50_difference_us": v["p50"] - b["p50"],
            "baseline_mean_p90_us": b["p90"],
            "modified_mean_p90_us": v["p90"],
            "p90_difference_us": v["p90"] - b["p90"],
            "baseline_mean_p99_us": b["p99"],
            "modified_mean_p99_us": v["p99"],
            "p99_difference_us": v["p99"] - b["p99"],
            "baseline_writer_ops": b["writer_ops"],
            "modified_writer_ops": v["writer_ops"],
            "writer_ops_difference": v["writer_ops"] - b["writer_ops"],
        }
        for key, actual in values.items():
            if not close(float(row[key]), float(actual)):
                failures.append(f"Pair {rep} {key}: CSV={row[key]} raw_logs={actual}")

    names = {2: "LAT_UNKNOWN", 3: "LAT_UNKNOWN_WRITES", 4: "LAT_EXCEEDED"}
    count_rows = read_csv(PAPER / "data" / "classification-counts.csv")
    for config, log_config in (("baseline", "baseline"), ("modified", "v5")):
        combined = [status for (label, _), run in runs.items() if label == log_config for status in run["statuses"]]
        total = len(combined)
        for code, name in names.items():
            row = next((r for r in count_rows if r["configuration"] == config and r["status"] == name), None)
            count = combined.count(code)
            if row is None:
                failures.append(f"Missing classification CSV row: {config} {name}")
                continue
            if int(row["count"]) != count or int(row["total"]) != total:
                failures.append(f"{config} {name}: CSV count/total does not match raw traces")
            if not close(float(row["share"]), count / total, tolerance=0.000001):
                failures.append(f"{config} {name}: CSV share does not match raw traces")

    result = {
        "raw_run_count": len(runs),
        "paired_rows": len(paired_rows),
        "classification_rows": len(count_rows),
        "all_checks_passed": not failures,
        "failures": failures,
    }
    print(json.dumps(result, indent=2))
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
