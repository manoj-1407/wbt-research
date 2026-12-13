# Raw Benchmark Log Audit — 2026-12-13

**Branch:** `research/validated-wbt-study`  
**Dataset:** `results/controlled_benchmark/`  
**Scope:** Direct retrieval and parsing of the ten committed raw logs; cross-check of the committed independent-audit implementation and trace-derived controller state.  
**Important limitation:** This pass retrieved the raw logs from GitHub and independently recalculated the reported aggregates in a separate parser. It did not execute the repository's Python script in a clean local checkout because the runtime could not clone the repository. Do not describe this pass as a clean-environment execution of that script.

## 1. Dataset integrity and run metadata

All ten expected files exist on the audited branch. Each file contains:
- Exactly six `[PROBE_RESULT]` records.
- Exactly one `[WRITER_RESULT]` record.
- A matching `LABEL`, `REP`, `DEV=sda`, and `WBT_LAT=150` header.
- Zero writer errors and zero fsync errors.
- No `Kernel panic` or `Oops` marker.

The Git blob IDs below identify the committed file objects. They are **not** SHA-256 digests of the raw file bytes.

| Log | Git blob ID | Reader samples | Mean of six P50 (µs) | Mean of six P90 (µs) | Mean of six P99 (µs) | Writer ops | status 2 | status 3 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| baseline_rep1 | `434a2648fa9469c49eb0898ec15f4bcc842b1e10` | 32,425 | 1,569.0 | 3,214.0 | 6,576.3 | 228 | 10 | 192 |
| baseline_rep2 | `2882d15e898c351d9ceecec4832166c7d01b85c8` | 29,935 | 1,623.0 | 3,628.8 | 10,053.3 | 225 | 10 | 192 |
| baseline_rep3 | `ff9ef6640433ade7744c8525a46df7060d28013d` | 32,673 | 1,564.5 | 3,184.8 | 7,962.2 | 228 | 10 | 192 |
| baseline_rep4 | `0f6443f320ea95b63b1c90d56d42538cde29af6e` | 31,314 | 1,614.0 | 3,324.8 | 8,236.7 | 226 | 10 | 190 |
| baseline_rep5 | `307a3c58320dc2fb52120db932757bd6c88ea080` | 32,368 | 1,539.5 | 3,094.0 | 7,194.3 | 228 | 10 | 192 |
| v5_rep1 | `cad5d5ce2dc94120856dc1e1a178bd06711c5c32` | 31,240 | 1,571.5 | 3,345.3 | 8,022.3 | 230 | 122 | 5 |
| v5_rep2 | `dc4393061e5a1a3df5f9f4aa35b29c7671d52541` | 31,210 | 1,516.5 | 3,348.2 | 10,144.2 | 223 | 128 | 5 |
| v5_rep3 | `3d16894560f694323e888198e04e403c196ccb95` | 30,767 | 1,602.0 | 3,516.8 | 10,127.3 | 224 | 129 | 2 |
| v5_rep4 | `7d943999b93e9a34a40d021a830103b55bbb3e3c` | 31,544 | 1,543.3 | 3,276.7 | 8,867.2 | 226 | 125 | 6 |
| v5_rep5 | `05207f35591e41af3359865b30220e1ce8b71c14` | 28,394 | 1,668.5 | 3,763.7 | 11,679.2 | 219 | 130 | 3 |

## 2. Recalculated paired results

Run-level P50/P90/P99 values are the unweighted arithmetic mean of the six individual reader percentiles. The paired delta is `v5 - baseline`.

| Pair | P50 delta (µs) | P90 delta (µs) | P99 delta (µs) | Writer ops delta |
|---:|---:|---:|---:|---:|
| 1 | +2.500 | +131.333 | +1,446.000 | +2 |
| 2 | −106.500 | −280.667 | +90.833 | −2 |
| 3 | +37.500 | +332.000 | +2,165.167 | −4 |
| 4 | −70.667 | −48.167 | +630.500 | 0 |
| 5 | +129.000 | +669.667 | +4,484.833 | −9 |

P99 paired-delta summary:
- Mean: **+1,763.467 µs**
- Median: **+1,446.000 µs**
- Sample standard deviation: **1,713.863 µs**
- Range: **+90.833 to +4,484.833 µs**
- Two-sided exact sign-test p-value: **0.0625** (five positive, zero negative, no ties)
- Two-sided Student t interval with df=4 and t critical value 2.776445: **[−364.575, +3,891.508] µs**

The arithmetic reproduces the figures in the committed summary documents. The sign-test value is calculated from the five observed signs; the committed Python script does not itself calculate or export this p-value.

## 3. Controller trace observations during reader activity

For a consistent trace comparison, this pass counted `wbt_timer` events with timestamps from 3.7 through 20.0 seconds inclusive. This is an approximate common reader-active interval; individual run start/end times differ slightly.

| Run | Active-window timer events | Step −3 | Step 0 | Step 1 | Active-window step transitions |
|---|---:|---:|---:|---:|---|
| baseline_rep1 | 157 | 154 | 1 | 0 | 0 → −1 → −2 → −3 |
| baseline_rep2 | 156 | 154 | 0 | 0 | −1 → −2 → −3 |
| baseline_rep3 | 155 | 152 | 1 | 0 | 0 → −1 → −2 → −3 |
| baseline_rep4 | 156 | 150 | 2 | 0 | 0 → −1 → −2 → −3; brief return to 0, then back to −3 |
| baseline_rep5 | 152 | 149 | 1 | 0 | 0 → −1 → −2 → −3 |
| v5_rep1 | 94 | 0 | 94 | 0 | No transition |
| v5_rep2 | 99 | 0 | 99 | 0 | No transition |
| v5_rep3 | 98 | 0 | 98 | 0 | No transition |
| v5_rep4 | 96 | 0 | 96 | 0 | No transition |
| v5_rep5 | 102 | 0 | 97 | 5 | 0 → 1 at 17.681531 s; 1 → 0 at 18.066002 s |

Across the active-window timer events:
- Baseline: step −3 in 759/776 events (97.8%).
- v5: step 0 in 484/489 events (99.0%); step 1 in 5/489 events (1.0%).

This corrects the over-broad statement that v5 stayed at step 0 throughout every active-reader interval. Four runs did; v5_rep5 briefly moved to step 1 after a large latency event, then returned to step 0. Baseline_rep4 also briefly moved back toward step 0 before returning to step −3.

The observed tracepoint `inflight` field never exceeded 1 in the sampled timer events in this interval. This is not a per-request queue-depth trace and must not be presented as proof that the device queue was never busy.

## 4. Per-reader P99 distribution caveat

The six probe records in each log do not carry a stable reader identifier. Their output order cannot safely be treated as a persistent reader identity across runs.

After sorting the six P99 values within each run and comparing rank by rank, v5 values exceed baseline values in 28 of 30 rank comparisons. Pair 2 has two lower v5 ranks; pairs 1, 3, and 5 have all six higher; pair 4 has all six higher by rank. These are distributional rank comparisons, not paired-reader tests.

In pair 1, every v5 reader P99 (minimum 7,653 µs) exceeds every baseline reader P99 (maximum 7,107 µs). This specific observation must not be generalized to every pair.

Remove the existing claim that all six reader threads in every v5 run exhibited higher P99 than baseline. The logs do not support that universal statement.

## 5. Patch review

The archived patch changes the invalid-write-sample branch to return `LAT_UNKNOWN_WRITES` only when there are no read samples in the window. The diff is a two-line addition and one-line removal in `latency_exceeded()`. The parenthesized condition in the patch is syntactically balanced.

The patch's behavioral effect is consistent with the trace counts: baseline has 958 `LAT_UNKNOWN_WRITES` events and 50 `LAT_UNKNOWN` events; v5 has 21 `LAT_UNKNOWN_WRITES` events and 634 `LAT_UNKNOWN` events across the five runs.

This establishes a changed classification distribution in this workload. It does not establish that the patch improves performance; the measured P99 result is directionally worse.

## 6. Audit-script review

The committed `scripts/independent_benchmark_audit.py` independently parses raw logs and recomputes the means, paired deltas, confidence intervals, and tracepoint counts. The core P99 aggregation and paired-delta arithmetic agree with this separate parser.

However, the script's validation is narrower than its current "all logs valid" label may suggest:

1. It checks six probe records, one writer record, writer/fsync errors, and panic/Oops markers.
2. It does not validate that `LABEL` and `REP` match the filename or that the ten (label, repetition) keys are unique before inserting them into a dictionary.
3. It does not verify `DEV`, `WBT_LAT`, expected sample-count ranges, expected tracepoint presence, or the complete benchmark configuration.
4. It does not preserve reader identifiers, so reader-level comparisons cannot be paired across runs.
5. It does not calculate the exact sign-test p-value; that value is documented separately.
6. Its JSON `audit_timestamp_iso` is hard-coded to `2026-11-01T23:00:00Z`, so it is not a valid timestamp for a future rerun.
7. Its confidence-interval helper accepts a `confidence` argument but uses a fixed 95% t critical value. The implementation is correct only for the stated 95% case.
8. It computes a SHA-256 for each log when run locally, but the Git blob IDs in this report are not those file-byte SHA-256 values.

The script should be hardened before its output is treated as a complete integrity gate. This audit report does not silently change or claim to have executed the script.

## 7. Corrected publication-safe conclusion

In five matched QEMU/KVM virtio-SCSI runs, the experimental reclassification substantially changed the distribution of WBT classification states and largely prevented the baseline's early move to step −3 during the active-reader interval. The mean of the six per-reader P99 values was higher under v5 in all five matched pairs, with a mean paired increase of approximately 1.76 ms. With only five pairs, the two-sided exact sign test is p = 0.0625 and the reported parametric 95% interval crosses zero. The result is limited to this virtualized workload. The mechanism behind the observed P99 difference remains unresolved.

The delayed post-reader burst hypothesis is falsified by the available timing evidence. Dirty-page accumulation, synchronization stalls, queue contention, and virtualization effects remain possible explanations, not established causes.

## 8. Required follow-up

- [ ] Run the Python audit script in a clean local checkout and retain the exact command/output.
- [ ] Harden its metadata, uniqueness, tracepoint, and timestamp validation.
- [ ] Add stable reader IDs to any future benchmark harness; do not retrofit identities into existing logs.
- [ ] Correct the stale controller-state and reader-distribution claims in the older narrative documents.
- [ ] Do not submit a performance-improvement patch based on this result.
