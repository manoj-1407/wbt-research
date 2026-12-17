# Research Status and Evidence Boundaries — 2026-12-17

## Scope

This document records the current evidence boundary for the primary v5 reclassification study. It supersedes older planning statements that say the raw-log audit is still pending. It does not replace the raw logs, patch, or earlier dated audit records.

The primary study is the five-pair QEMU/KVM virtio-SCSI experiment using:
- Base source reference: Microsoft WSL2 Linux commit `a07f9ea8a99139913acbcc1c160b132cb2a49c81`
- Experimental patch: `0005-blk-wbt-reclassify-sparse-writes-with-active-reads.patch`
- Ten raw logs: `results/controlled_benchmark/`
- Independent parser: `scripts/independent_benchmark_audit.py`

The older `wbt_guard` / QEMU TCG experiment documented in `docs/methodology.md` and `docs/final-decision.md` is a separate research track. Its runs, patch, tracepoints, and statistics must not be pooled with this v5 dataset.

## Audit status

The author reports a successful clean-checkout execution of `scripts/independent_benchmark_audit.py` on 2026-12-13 at commit `154c958`. The recorded output reported:
- `all_logs_valid: true`
- 10 runs and 5 paired comparisons
- No failures
- Five positive paired P99 deltas

The separate raw-log review in `docs/raw-log-audit-2026-12-13.md` also records direct retrieval of all ten committed logs and an independent recalculation of the aggregates. That review explicitly says it did not execute the repository script in its own clean runtime. These are two different checks; neither is an independent hardware rerun.

The raw-log review identifies each committed Git blob and recalculates the paired metrics. The author-run clean-checkout audit checks the repository parser. Neither can establish that the original logs were unaltered before they entered the repository or that the original guest ran the exact source and binary claimed.

## Primary quantitative result

Run-level percentiles are the unweighted arithmetic means of six per-reader percentiles. They are not pooled request-level percentiles. Pair deltas are v5 minus baseline.

| Pair | P50 delta (µs) | P90 delta (µs) | P99 delta (µs) | Writer OPS delta |
|---:|---:|---:|---:|---:|
| 1 | +2.500 | +131.333 | +1,446.000 | +2 |
| 2 | −106.500 | −280.667 | +90.833 | −2 |
| 3 | +37.500 | +332.000 | +2,165.167 | −4 |
| 4 | −70.667 | −48.167 | +630.500 | 0 |
| 5 | +129.000 | +669.667 | +4,484.833 | −9 |

P99 paired-delta summary:
- Mean: +1,763.467 µs
- Median: +1,446.000 µs
- Sample standard deviation: 1,713.863 µs
- Range: +90.833 to +4,484.833 µs
- Two-sided exact sign-test p-value: 0.0625 (five positive, no negative, no ties)
- Reported two-sided Student t 95% interval: [−364.575, +3,891.508] µs

The sample is five pairs. The result is directionally consistent in this dataset, but the sign test does not cross the conventional 0.05 threshold and the reported parametric interval crosses zero. Do not call this statistically significant.

## Mechanism observation

The patch adds a read-sample guard to the existing `LAT_UNKNOWN_WRITES` classification predicate. In the audited workload, the status counts changed substantially:
- Baseline logs: approximately 190–192 `LAT_UNKNOWN_WRITES` events and 10 `LAT_UNKNOWN` events per run.
- v5 logs: approximately 2–6 `LAT_UNKNOWN_WRITES` events and 122–130 `LAT_UNKNOWN` events per run.

During the sampled reader-active interval, baseline traces were predominantly at scale step −3; v5 traces were predominantly at step 0, with a brief step-1 excursion in five sampled windows of `v5_rep5`. These are controller-state observations, not per-request queue-depth measurements.

The patch avoids the immediate write-only `scale_up()` action for mixed windows classified as unknown. It does not actively throttle writes, and it does not freeze the controller indefinitely: the existing unknown-state recovery path can move a nonzero step back toward zero after consecutive unknown windows.

## Causal status

The delayed post-reader writeback-burst explanation is not supported: estimated reader completion precedes the later scale-up period, and the recorded timer trace shows no in-flight requests during that later period. Reader completion times are estimates derived from pacing and sample counts, not per-request timestamps.

The P99 difference was already reflected in reader measurements during the active workload. The available logs do not identify why. Dirty-page accumulation, transient writeback effects, fsync synchronization stalls, request contention, and virtualization effects remain possible explanations or contributors. None is established as the root cause.

## Provenance boundary

The base source commit and relevant source-level control flow have been documented. The experimental patch is preserved. However, the original local kernel source trees and build artifacts are no longer available after the author's laptop reset. The historical benchmark logs therefore cannot currently be cryptographically tied to the exact original `bzImage` and `vmlinux` binaries.

A newly rebuilt kernel would improve future reproducibility but would not retroactively prove which binary produced the historical measurements. Do not claim exact historical binary provenance.

The older build workflow and hashes in `docs/methodology.md` / `docs/final-decision.md` belong to the separate `wbt_guard` experiment, not this v5 patch.

## Publication position

The defensible claim is narrow:

> In five matched QEMU/KVM virtio-SCSI runs of a sparse-write mixed-I/O workload, the v5 reclassification changed WBT's classification and observed controller-state behavior as intended. The mean of six per-reader P99 values was higher under v5 in all five pairs, with a mean paired increase of approximately 1.76 ms. The two-sided exact sign-test p-value was 0.0625, and the reported parametric 95% interval crossed zero. The experiment does not establish a general Linux regression or identify the cause of the latency difference.

This is not yet enough by itself to establish a broad HotOS contribution. The next research work must determine whether the source-level policy question generalizes and whether a more diagnostic experiment can distinguish the competing mechanisms.

## Next work

1. Finish reconciling stale narrative claims in the dated documents without deleting historical records.
2. Formulate the broader systems question around controller decisions under incomplete workload evidence.
3. Review related work on writeback throttling, latency control, and feedback controllers.
4. Design the minimum additional instrumentation needed: per-request timestamps, per-window read/write sample counts and classifications, queue/in-flight observations at appropriate layers, dirty/writeback counters, and fsync timing.
5. Reassess HotOS fit only after the broader contribution is supported. Do not force a venue fit from the current five-pair result alone.
