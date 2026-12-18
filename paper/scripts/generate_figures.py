#!/usr/bin/env python3
import csv
from pathlib import Path
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "figures"
OUT.mkdir(parents=True, exist_ok=True)

with (ROOT / "data" / "paired-results.csv").open(encoding="utf-8") as stream:
    rows = list(csv.DictReader(stream))

pairs = [int(row["pair"]) for row in rows]
baseline = [float(row["baseline_mean_of_reader_p99_us"]) for row in rows]
modified = [float(row["modified_mean_of_reader_p99_us"]) for row in rows]

fig, ax = plt.subplots(figsize=(7.2, 4.2))
ax.plot(pairs, baseline, marker="o", linewidth=1.8, label="Baseline")
ax.plot(pairs, modified, marker="s", linestyle="--", linewidth=1.8, label="Modified")
ax.set_xlabel("Matched pair")
ax.set_ylabel("Mean of six per-reader P99 values (µs)")
ax.set_xticks(pairs)
ax.grid(axis="y", alpha=0.3)
ax.legend(frameon=False)
fig.tight_layout()
fig.savefig(OUT / "reader-p99-paired.pdf", bbox_inches="tight")
fig.savefig(OUT / "reader-p99-paired.png", dpi=300, bbox_inches="tight")
plt.close(fig)

with (ROOT / "data" / "classification-counts.csv").open(encoding="utf-8") as stream:
    rows = list(csv.DictReader(stream))

configurations = ["baseline", "modified"]
statuses = ["LAT_UNKNOWN", "LAT_UNKNOWN_WRITES", "LAT_EXCEEDED"]
fig, ax = plt.subplots(figsize=(7.2, 3.6))
for config in configurations:
    selected = {row["status"]: float(row["share"]) for row in rows if row["configuration"] == config}
    left = 0.0
    for status in statuses:
        value = selected[status]
        ax.barh([config.title()], [value], left=left, label=status if config == "baseline" else None)
        left += value
ax.set_xlim(0, 1)
ax.set_xlabel("Share of observed WBT timer callbacks")
ax.legend(frameon=False, ncol=3, loc="lower center", bbox_to_anchor=(0.5, -0.42))
fig.tight_layout()
fig.savefig(OUT / "wbt-classification-share.pdf", bbox_inches="tight")
fig.savefig(OUT / "wbt-classification-share.png", dpi=300, bbox_inches="tight")
plt.close(fig)
