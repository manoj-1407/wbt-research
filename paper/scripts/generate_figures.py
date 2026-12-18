#!/usr/bin/env python3
import csv
from pathlib import Path
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "paired-results.csv"
OUT = ROOT / "figures"
OUT.mkdir(parents=True, exist_ok=True)

rows = list(csv.DictReader(DATA.open(encoding="utf-8")))
pairs = [int(r["pair"]) for r in rows]
baseline = [float(r["baseline_mean_of_reader_p99_us"]) for r in rows]
modified = [float(r["modified_mean_of_reader_p99_us"]) for r in rows]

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

labels = ["LAT_UNKNOWN", "LAT_UNKNOWN_WRITES", "LAT_EXCEEDED"]
baseline_counts = [50, 958, 1]
modified_counts = [634, 21, 1]
totals = [sum(baseline_counts), sum(modified_counts)]
fig, ax = plt.subplots(figsize=(7.2, 3.6))
left = [0.0, 0.0]
for idx, label in enumerate(labels):
    values = [baseline_counts[idx] / totals[0], modified_counts[idx] / totals[1]]
    ax.barh(["Baseline", "Modified"], values, left=left, label=label)
    left = [left[i] + values[i] for i in range(2)]
ax.set_xlim(0, 1)
ax.set_xlabel("Share of observed WBT timer callbacks")
ax.legend(frameon=False, ncol=3, loc="lower center", bbox_to_anchor=(0.5, -0.42))
fig.tight_layout()
fig.savefig(OUT / "wbt-classification-share.pdf", bbox_inches="tight")
fig.savefig(OUT / "wbt-classification-share.png", dpi=300, bbox_inches="tight")
plt.close(fig)
