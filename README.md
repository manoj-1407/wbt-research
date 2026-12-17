# WBT Sparse-Write Investigation — Validated Research Record

**Subsystem:** Linux Block Layer / Writeback Throttling (`block/blk-wbt.c`)
**Kernel version:** Microsoft WSL2 Linux kernel `6.6.123.2-microsoft-standard-WSL2`
(base commit `a07f9ea8a99139913acbcc1c160b132cb2a49c81`). A prior source comparison reported matching controller logic in Linux mainline; the exact upstream commit and permalink still need to be recorded before this is used as a publication claim.
**Result:** Negative. The proposed reclassification worsened reader P99 latency in the tested workload.

> [!NOTE]
> This branch (`research/validated-wbt-study`) is the primary research record.
> It contains the documentation, 10 raw benchmark logs, independent recalculation
> scripts, and the experimental candidate patch (`0005-*.patch`). The
> `experiment/v5-reclassification` branch preserves the early prototype history.
> Neither branch represents a recommended kernel change. The investigation produced a negative result.

---

## 1. What Was Investigated

Linux WBT controls selected writeback I/O queue depth to protect read latency.
It accumulates read and write completion statistics over monitoring windows.
At each window boundary, `wb_timer_fn()` calls `latency_exceeded()` to decide
whether to scale write depth up, down, or move toward the default state.

The specific behavior:

1. `stat_sample_valid()` requires at least one read completion and at least
   three write completions (`RWB_MIN_WRITE_SAMPLES`).
2. If the mixed-window statistics are invalid, the baseline fallback can return
   `LAT_UNKNOWN_WRITES` when write samples, a recent dirty-page wait, or
   WBT-accounted in-flight requests are present. This fallback does not require
   the read-sample count to be zero.
3. `wb_timer_fn()` handles `LAT_UNKNOWN_WRITES` by calling `scale_up(rwb)`,
   which moves the scale step in the direction that permits a larger write depth.
4. In ordinary invalid mixed windows, this fallback bypasses the normal
   read-minimum-latency check. There are earlier synchronous-read age checks,
   however, that can return `LAT_EXCEEDED` before sample validation.

**Hypothesis tested:** Reclassifying invalid windows that contain read samples
as `LAT_UNKNOWN` would avoid the baseline's immediate scale-up response and
improve concurrent reader latency. `LAT_UNKNOWN` is not a permanent hold:
after five consecutive unknown windows, WBT can move a nonzero scale step
toward zero.

---

## 2. What Was Found

The hypothesis was not supported.

A controlled QEMU/KVM benchmark ran six direct-I/O readers alongside one sparse
buffered writer. Five paired runs compared the unmodified kernel (baseline)
against the reclassified kernel (v5 patch).

| Metric | Baseline | v5 (patch) | Observation |
|---|---|---|---|
| Reader P99 latency | lower | higher in all 5 pairs | Directionally worse under v5 |
| Reader P50/P90 latency | — | broadly similar | Little separation |
| Writer throughput (OPS) | — | broadly similar | Little separation |
| Dominant active-window step | −3 | 0 (with five step-1 windows in v5_rep5) | Different controller state |

**Mean paired P99 increase under v5: approximately +1.76 ms.**
Two-sided exact sign test: p = 0.0625 (n = 5). This does not reach the
conventional 5% significance threshold. The result is directionally consistent
across all five pairs, but the sample is small and the experiment is limited to
one virtualized workload configuration.

The post-reader delayed-writeback-burst hypothesis was tested and falsified
using the available timing evidence. See `docs/p99-causation-analysis.md` and
`docs/raw-log-audit-2026-12-13.md`.

**Root cause remains unresolved.** Synchronization stalls, dirty-page behavior,
request contention and virtualization effects remain hypotheses unless supported
by new measurements. The existing trace data does not establish actual device
queue depth or prove that the controller's configured depth ceiling was reached.

---

## 3. Repository Structure

```
docs/
  FINAL-INVESTIGATION-SUMMARY.md
  research-status-2026-12-17.md
  source-level-controller-analysis.md
  preliminary-related-work-review.md
  diagnostic-instrumentation-specification.md
  raw-log-audit-2026-12-13.md
  evidence-map-publication.md
  publication-execution-plan.md
  reproducibility-guide.md
  controlled-benchmark-results.md
  independent-benchmark-validation.md
  p99-root-cause-evidence-review.md
  maintainer-inquiry-reassessment.md
  upstream-rfc-inquiry.md
  methodology.md
  limitations.md
  final-decision.md

results/
  controlled_benchmark/              # 10 raw logs: 5 baseline, 5 v5
  independent_audit/
  comparison/
  baseline/
  patched/
  reps/

scripts/
  independent_benchmark_audit.py
  analyze_controlled.py
  causation_analysis.py
  recalculate_all_runs.py

0005-blk-wbt-reclassify-sparse-writes-with-active-reads.patch
```

---

## 4. Reproducing the Recorded-Log Audit

The independent benchmark audit recalculates paired metrics directly from the
raw logs using an independent parsing implementation. This verifies the
mathematical reproducibility of the recorded data; it is not an external
hardware re-run or a binary-provenance check.

```bash
python3 scripts/independent_benchmark_audit.py
```

See `docs/raw-log-audit-2026-12-13.md` for the raw-log recalculation, trace
review and identified script limitations. See `docs/reproducibility-guide.md`
for the historical reproduction procedure and its provenance limitations.

The historical kernel worktrees and build artifacts are no longer available.
The logs preserve the kernel version/build string but do not authenticate the
exact benchmark binaries or prove their exact source-to-binary correspondence.

---

## 5. Branch Guide

| Branch | Contents |
|---|---|
| `main` | Original development history and earlier experiments |
| `research/validated-wbt-study` | Primary research record, documentation, raw logs and v5 patch |
| `experiment/v5-reclassification` | Early v5 prototype and benchmark iteration |
| `exp/hold-depth-wbt-guard` | Separate earlier guard experiment |
| `exp/qemu-guard-audit` | Separate QEMU validation experiment |
| `audit/upstream-readiness-2026-10-25` | Historical audit branch |

---

## 6. Statistical Caveats

- The reported run-level P50/P90/P99 values are unweighted arithmetic means of
  six individual reader percentiles, not pooled request-level percentiles.
- The sign test is two-sided, p = 0.0625. The one-sided value is not used.
- The result is not described as statistically significant at the conventional
  5% level.
- Five paired runs are insufficient to establish a broad performance effect.
- The observed difference is an association under one virtualized workload;
  its causal mechanism is unresolved.

---

## 7. What This Is Not

- Not a confirmed kernel bug report.
- Not a proposed upstream patch. The v5 patch is an experimental candidate
  that was tested and rejected as an optimization for this workload.
- Not a performance improvement claim.
- Not proof of a general WBT regression.
- Not a claim that the historical binaries have been independently
  authenticated to the source and patch recorded here.

---

## 8. Maintainer Inquiry & Author

**Author:** G Manoj Kumar (`manojkumar148700@gmail.com`)
**Repository:** `https://github.com/manoj-1407/wbt-research`
**Maintainer inquiry status:** Gmail Sent contains two copies addressed to
`linux-block@vger.kernel.org` (CC: `axboe@kernel.dk`). Whether either copy was
accepted and distributed by the mailing list is unconfirmed; no maintainer
response is recorded. The inquiry is archived in
`docs/maintainer-inquiry-reassessment.md`.
