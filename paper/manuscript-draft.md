# Characterizing Linux Writeback Throttling Under Sparse Buffered Writes and Concurrent Reads

**Manuscript status:** First complete research draft; not yet submitted or peer reviewed  
**Author:** G. Manoj Kumar  
**Affiliation:** Independent undergraduate researcher, Hyderabad, India  
**Code and data:** https://github.com/manoj-1407/wbt-research

## Abstract

Linux block-layer writeback throttling (WBT) regulates selected writeback I/O using read-latency observations. Its controller operates on finite monitoring windows and includes fallback behavior when a window does not contain enough samples for mixed read/write analysis. This study examines one such case: windows containing read completions but fewer than the three write completions required by the examined implementation's mixed-sample validity predicate.

We evaluate a narrowly scoped modification to the invalid-window fallback in a Microsoft WSL2 Linux 6.6 kernel source tree. The modification prevents such windows from taking the baseline `LAT_UNKNOWN_WRITES` fallback when read samples are present; they instead follow the existing `LAT_UNKNOWN` handling path. We compare baseline and modified kernels in five matched QEMU/KVM runs of a workload containing six paced direct-I/O readers and one sparse buffered writer performing 4 KiB writes followed by `fsync()`.

The modification substantially changes the observed distribution of WBT classification states. However, the application-level reader P99 metric is higher in all five modified-kernel runs. The mean paired difference in run-level P99 is +1,763.47 µs. The two-sided exact sign-test p-value is 0.0625, and the reported paired t-based 95% confidence interval is [−364.57, +3,891.51] µs. These results are directionally consistent in this small dataset but do not meet the conventional 5% significance threshold and do not establish a general performance regression.

Source-level analysis shows that the modified fallback changes a controller decision, not the device's actual queue occupancy, and does not actively throttle writes. The available measurements do not establish why P99 is higher. We document the implementation path, benchmark evidence, statistical limitations, provenance constraints, and a diagnostic instrumentation design intended to distinguish controller policy from writeback and virtualization effects.

**Keywords:** Linux kernel; block layer; writeback throttling; storage QoS; tail latency; mixed I/O; feedback control; buffered writes.

---

## 1. Introduction

Storage systems commonly execute foreground reads alongside background or buffered writes. When these operations share a device and its software stack, writeback activity can affect read responsiveness. Linux includes block-layer writeback throttling (WBT) to limit selected writeback submissions using observed request latency. The mechanism adjusts write-depth limits over time rather than treating the block device as an unconstrained queue.

Feedback controllers depend on the observations available in each control interval. A monitoring window may contain too few samples to support the controller's ordinary mixed-workload analysis. The examined WBT implementation requires at least one read sample and at least three write samples before treating a window as a valid mixed read/write sample. When this condition is not met, a fallback classification determines how the controller evolves.

This study investigates one narrow question:

> How does the WBT controller behave when read completions are observed but the write-completion count is below the threshold required for a valid mixed read/write window, and what happens to reader latency when the invalid-window fallback is changed?

The experimental change is deliberately small. In the baseline implementation, the invalid-window fallback can classify a window as `LAT_UNKNOWN_WRITES` when write samples, a recent dirty-page wait, or WBT-accounted in-flight requests are present. That condition does not require the read-sample count to be zero. The timer handler responds to `LAT_UNKNOWN_WRITES` with `scale_up()`, which moves the scale step in the direction that permits a larger write-depth limit.

The experimental patch adds a condition requiring the absence of read samples before this fallback can return `LAT_UNKNOWN_WRITES`. Consequently, an invalid window with read samples and fewer than three write samples follows the existing `LAT_UNKNOWN` path. This avoids the immediate write-only scale-up action for that class of window. It does not introduce an active read-latency throttle, and it does not freeze the controller indefinitely.

The motivating hypothesis was that avoiding this immediate scale-up response would improve reader latency under sparse buffered writes. The benchmark does not support that performance hypothesis: reader P99 is higher under the modified kernel in all five matched pairs. This negative result motivates a more careful examination of the interaction between classification, effective write-admission limits, and the surrounding writeback system.

### Contributions

This paper makes four bounded contributions:

1. It describes the exact WBT fallback behavior relevant to invalid mixed read/write windows in the pinned source revision.
2. It reports a five-pair baseline-versus-modified benchmark with ten archived raw logs and an independently recalculated analysis.
3. It separates the observed controller-state change from application-level latency outcomes and documents why the available evidence does not establish causation.
4. It presents a diagnostic measurement design for future experiments, including the WBT write-admission and completion paths.

We do not claim a new general storage-QoS algorithm, a confirmed Linux kernel defect, or a performance improvement.

## 2. Background and Implementation Context

### 2.1 WBT control loop

WBT tracks selected block-layer I/O and maintains latency statistics over monitoring windows. Its timer callback evaluates those observations and adjusts write-depth limits. The controller's scale step determines the direction and magnitude of the depth adjustment. Negative steps permit a larger write-depth ceiling than the default state; positive steps reduce the permitted depth.

The ordinary valid-window path uses read latency information to decide whether writeback should be constrained. The relevant implementation also has early checks for outstanding synchronous-read issue age. These checks occur before mixed-sample validation and can return `LAT_EXCEEDED` independently of the later fallback.

### 2.2 Mixed-window sample validity

In the examined source revision, `stat_sample_valid()` requires:

- at least one read completion sample; and
- at least three write completion samples.

The minimum write-sample requirement is represented by `RWB_MIN_WRITE_SAMPLES`. The source comment explains that some write samples are needed to infer whether writes are affecting reads, rather than reacting to an isolated read on a low-power device. The source does not provide a statistical derivation for the value three. This paper treats it as an implementation heuristic, not as a statistically validated threshold.

### 2.3 Invalid-window fallback

If the mixed-window statistics are invalid, the baseline fallback returns `LAT_UNKNOWN_WRITES` when any of the following is true: write samples exist, a recent `balance_dirty_pages()` wait is recorded, or WBT-accounted requests remain in flight. Otherwise it returns `LAT_UNKNOWN`.

The fallback is broader than a pure “no read/write mix” test: it can return `LAT_UNKNOWN_WRITES` even when read samples exist but the write count is below the validity threshold.

The timer handler treats the statuses differently:

- `LAT_EXCEEDED` invokes `scale_down()`;
- `LAT_OK` invokes `scale_up()`;
- `LAT_UNKNOWN_WRITES` invokes `scale_up()`;
- `LAT_UNKNOWN` increments an unknown counter and, after consecutive unknown windows, can move a nonzero scale step back toward zero.

Thus, `LAT_UNKNOWN` is not a permanent hold. The patch prevents the immediate `LAT_UNKNOWN_WRITES`-triggered scale-up for the targeted invalid windows, but the existing unknown-state recovery behavior remains active.

### 2.4 WBT accounting is not device queue occupancy

WBT tracks requests that pass through its own accounting and throttling path. Its in-flight counter is not a measurement of total device queue occupancy. Reads are observed for latency statistics but are not throttled by WBT. Some write paths, including special synchronous/direct-I/O cases, can bypass ordinary WBT throttling.

The selected write-admission limit also depends on request flags and runtime conditions. In the examined implementation, `get_limit()` can select `max_depth` for high-priority requests, recent dirty-page waits, or `kswapd`; other paths can select background or normal limits. A selected ceiling does not prove that the counter reached it. The historical benchmark does not record the selected limit for each admission attempt, so it cannot establish which limit governed every writeback bio.

## 3. Experimental Change

The candidate patch modifies only the invalid-window fallback in `latency_exceeded()`.

Baseline:

```c
if (stat[WRITE].nr_samples || wb_recent_wait(rwb) ||
    wbt_inflight(rwb))
        return LAT_UNKNOWN_WRITES;
```

Experimental version:

```c
if (!stat[READ].nr_samples &&
    (stat[WRITE].nr_samples || wb_recent_wait(rwb) ||
     wbt_inflight(rwb)))
        return LAT_UNKNOWN_WRITES;
```

The intended semantic effect is limited to invalid windows:

| Window contents | Baseline | Experimental patch |
|---|---|---|
| No read samples, write evidence present | `LAT_UNKNOWN_WRITES` | `LAT_UNKNOWN_WRITES` |
| Read samples present, fewer than three write samples | May return `LAT_UNKNOWN_WRITES` | `LAT_UNKNOWN` |
| At least one read and at least three writes | Normal mixed-window path | Unchanged |
| Earlier synchronous-read age check exceeded | `LAT_EXCEEDED` | Unchanged |

This is a reclassification experiment, not a new active protection policy. It tests whether avoiding an immediate write-depth expansion in this subset of windows changes observed behavior.

## 4. Experimental Methodology

### 4.1 Source and kernel environment

The documented base source revision is Microsoft WSL2 Linux commit:

`a07f9ea8a99139913acbcc1c160b132cb2a49c81`

The historical kernel version string in the benchmark logs is:

`6.6.123.2-microsoft-standard-WSL2+`

The experimental source change is preserved in:

`0005-blk-wbt-reclassify-sparse-writes-with-active-reads.patch`

The original local kernel worktrees and compiled artifacts were lost after a laptop reset. The archived logs preserve the kernel version/build string and the repository preserves the source patch and base revision, but the original benchmark binaries cannot now be cryptographically authenticated against that exact source-to-binary mapping. Accordingly, we report the documented source and version information without claiming independently verified historical binary provenance.

### 4.2 Virtual machine and storage device

The benchmark used QEMU 8.2.2 with KVM acceleration, a 1,024 MiB guest, and a single-queue virtio-SCSI device. Each run used a fresh 128 MiB raw disk image. The WBT latency target was configured to 150 µs.

The workload ran for approximately 20 seconds. The baseline and experimental kernels were evaluated in five matched pairs, with run order alternated across the sequence. The complete run logs are preserved in `results/controlled_benchmark/`.

### 4.3 Workload

Each run consisted of:

- six concurrent paced readers;
- one buffered writer;
- 4 KiB writer operations followed by `fsync()`;
- an 80 ms writer pacing interval;
- direct-I/O reader operations over 4 KiB blocks;
- a 1,000 µs reader pacing interval.

The writer used buffered I/O intentionally so that writeback could enter the WBT-controlled path. The readers used direct I/O so their reads reached the block layer rather than being served from the page cache. WBT observes read completions for its latency feedback but does not throttle the reads themselves.

### 4.4 Measurements

The reader probe reports per-process sample count, minimum, P50, P90, P99, maximum, and mean latency. The writer reports operation count, bytes, iterations, write errors, and synchronization errors. WBT trace records provide status and controller-step observations.

For each run, the reported run-level reader P50, P90, and P99 are the unweighted arithmetic means of the six individual reader percentiles. They are not pooled request-level percentiles. The paired effect is calculated as experimental minus baseline for each matched repetition.

### 4.5 Independent audit

The repository contains ten raw logs and an independent audit implementation:

`scripts/independent_benchmark_audit.py`

The author reports executing the script from a clean checkout. The recorded output reports that all ten logs were valid, all five paired comparisons were produced, and no failures were found. A separate raw-log review recalculated the aggregate statistics from the committed logs. These checks validate the reproducibility of the recorded analysis; they are not an independent hardware rerun and do not authenticate the historical binaries.

## 5. Results

### 5.1 Reader latency and writer operations

The paired deltas below are experimental minus baseline.

| Pair | P50 Δ (µs) | P90 Δ (µs) | P99 Δ (µs) | Writer OPS Δ |
|---:|---:|---:|---:|---:|
| 1 | +2.500 | +131.333 | +1,446.000 | +2 |
| 2 | −106.500 | −280.667 | +90.833 | −2 |
| 3 | +37.500 | +332.000 | +2,165.167 | −4 |
| 4 | −70.667 | −48.167 | +630.500 | 0 |
| 5 | +129.000 | +669.667 | +4,484.833 | −9 |

The mean paired P99 difference is +1,763.467 µs; the median is +1,446.000 µs; the sample standard deviation is 1,713.863 µs; and the range is +90.833 to +4,484.833 µs. All five paired P99 differences are positive.

The mean P50 difference is approximately −1.6 µs, with mixed direction across pairs. P90 differences are also mixed in magnitude and direction less consistently than P99. Writer operation-count differences are small relative to the observed counts.

### 5.2 Statistical analysis

For the five paired P99 differences:

- positive pairs: 5;
- negative pairs: 0;
- ties: 0;
- two-sided exact sign-test p-value: 0.0625;
- reported paired Student t 95% confidence interval: [−364.575, +3,891.508] µs.

The direction is consistent in this dataset, but the exact sign test does not cross the conventional 0.05 threshold. The reported parametric interval includes zero. With only five pairs, the study is underpowered to support a broad inference. We therefore do not describe the observed P99 difference as statistically significant.

### 5.3 WBT classification behavior

The raw logs show a substantial change in classification distribution:

| Status | Baseline, approximate per run | Experimental, approximate per run |
|---|---:|---:|
| `LAT_UNKNOWN_WRITES` | 190–192 | 2–6 |
| `LAT_UNKNOWN` | 10 | 122–130 |

During the sampled reader-active interval, baseline traces were predominantly at scale step −3, while experimental traces were predominantly at step 0. Five sampled windows in one experimental repetition moved briefly to step 1 before returning to step 0.

These observations show that the patch changed the classifications and sampled controller-state trajectory. They do not prove that the configured write-depth ceiling was reached by actual requests or that device queue occupancy changed accordingly. The maximum WBT-accounted in-flight value observed in the active-window timer traces was one; this value is not total device queue depth.

### 5.4 Writer completion and errors

The archived writer records report zero write errors and zero `fsync()` errors. Writer operation counts differ only modestly between the paired conditions. This does not establish equivalent writeback completion timing or dirty-page behavior, neither of which was directly measured at sufficient resolution.

## 6. Source-Level Interpretation

The experimental patch changes the classification of invalid mixed windows and therefore changes which existing controller branch executes. It does not directly impose a smaller write-depth limit. In particular, the `LAT_UNKNOWN` path can later move a nonzero scale step toward zero through the existing consecutive-unknown recovery logic.

A second important distinction is between controller depth limits and effective write admission. The historical benchmark does not record the per-bio request flags, selected `get_limit()` result, `wb_recent_wait()` state, or successful admission decision. Therefore, it is not possible to determine retrospectively whether each buffered writeback bio was admitted under the background, normal, or maximum limit.

The WBT feedback signal also differs from the application's reported tail metric. The ordinary valid-window path compares a minimum read latency against the configured target. The benchmark reports application-level per-reader P50/P90/P99 values. P99 is not the direct feedback variable used by the controller. Without synchronized per-window and per-request observations, one cannot infer the controller's response from application P99 alone.

An initially proposed explanation attributed the P99 increase to a delayed writeback burst after readers completed. Timing analysis does not support that explanation: the estimated reader completion precedes the later writeback activity by several seconds, and the available WBT trace shows no WBT-accounted requests in flight during that later period. Reader completion timestamps are estimates derived from pacing and sample counts, not per-request timestamps. The delayed-burst explanation is therefore not a supported cause of the measured P99 difference.

Dirty-page accumulation, synchronization stalls, request contention, backend scheduling, and virtualization effects remain possible contributors. None is established by the available measurements.

## 7. Related Work

Storage read/write interference and latency-sensitive I/O scheduling are established research topics. CoDel introduced a feedback approach based on persistent queueing delay in packet networks [1]. WBT borrows aspects of this style of latency feedback, while operating in a storage writeback context with different semantics and constraints.

FIOS studied fairness and read preference for flash I/O [2], while FlashFQ explored fair queueing and throttled dispatch for flash-based SSDs [3]. These works establish that read responsiveness and write interference are not new problems. Regulator studied user-defined storage QoS and tail-read-latency objectives [4]. FastResponse examined cross-layer interference in mixed workloads [5], illustrating why block-layer controller state alone may not explain application-visible latency. Work on SSD tail latency also documents how writes and device-internal behavior can affect read response times [6]. More recent work on storage-stack robustness under SSD latency variation further motivates separating host policy from device and backend effects [7].

A directly adjacent Linux block-layer discussion was also identified during this investigation: a December 2026 mailing-list submission proposed limiting the `wb_recent_wait()` boost under competing reads and throttling. That proposal concerns the interaction of recent dirty-page waits with effective write-admission and wakeup limits, rather than the invalid-window fallback modified here. It is relevant because both investigations involve `wb_recent_wait()`, and it narrows any claim of novelty around the broader interaction between dirty-page throttling signals and read/write competition. The submission is a mailing-list proposal; this paper does not assume that it was merged or accepted.

The candidate research question is consequently narrower than general storage QoS: how a specific Linux WBT invalid-window fallback changes controller-state evolution when read observations exist but write samples are insufficient, and how that behavior interacts with effective write admission under sparse-write mixed workloads. This is a candidate gap, not an established novelty claim. The literature review remains preliminary rather than systematic.

## 8. Limitations

This study has several important limitations.

1. **Small number of pairs.** Five matched pairs are insufficient to establish a general performance effect. The exact sign-test p-value is 0.0625 and the reported t interval includes zero.
2. **Single virtualized configuration.** The result comes from QEMU/KVM with a single-queue virtio-SCSI device and one sparse-write workload. It does not establish behavior on physical NVMe or SATA devices, other schedulers, multi-queue configurations, or other workloads.
3. **Historical binary provenance.** The original compiled kernel artifacts are unavailable. The logs preserve a version/build string, and the source base and patch are documented, but exact historical source-to-binary identity cannot be authenticated now.
4. **No direct device queue measurement.** WBT-accounted in-flight counts are not equivalent to total device queue occupancy. The benchmark lacks synchronized block request issue/completion traces.
5. **No per-admission policy record.** The historical logs do not show which limit was selected for each writeback bio, whether `wb_recent_wait()` was active, or whether admission succeeded at a particular ceiling.
6. **Application and controller metrics differ.** The controller uses a minimum-latency feedback statistic in its ordinary valid-window path, whereas the benchmark's tail outcome is application-level P99.
7. **No established causal mechanism.** Dirty-page accumulation, fsync timing, request contention, backend behavior, and virtualization remain unmeasured or incompletely measured explanations.
8. **Preliminary related-work review.** The literature search is not systematic, and the candidate novelty claim requires further review of kernel history, mailing-list discussions, papers, and dissertations.

These limitations constrain the conclusion to the tested configuration and the evidence preserved in the repository.

## 9. Diagnostic Instrumentation and Future Work

The next experiment should instrument the existing baseline and experimental paths identically before proposing another controller-policy change.

The current instrumentation design proposes events for:

- one record per timer decision, including sample counts, classification reason, scale step, and relevant limits;
- each write-admission callback invocation, including request flags, selected limit, admission result, and an explicitly identified post-attempt counter snapshot;
- completion accounting and wakeup threshold decisions.

The design distinguishes callback attempts from successful admissions, and selected limits from observed in-flight counts. It avoids claiming an exact atomic compare value from a separate counter snapshot. The current patch draft has not yet been applied, compiled, booted, or exercised; it is a design artifact, not validated instrumentation.

A stronger follow-up experiment should collect:

1. Per-window read/write sample counts, minimum latency, classification, scale step, and all relevant limits.
2. Every write-admission attempt, request flags, selected limit, recent dirty-page wait state, admission result, and completion/wakeup behavior.
3. Per-request block issue and completion timestamps, operation type, and queue occupancy at the relevant layer.
4. Per-request reader latency timestamps rather than only aggregate percentiles.
5. Writer `pwrite()` and `fsync()` durations with timestamps.
6. Dirty and writeback page counters sampled during the workload.
7. Host and guest scheduling observations sufficient to quantify virtualization effects.

The workload matrix should vary write pacing across the three-write sample threshold, reader concurrency, and read/write mix. It should include reads-only and writes-only controls, a WBT-disabled control where appropriate, more repetitions, and randomized or carefully counterbalanced run order. The primary outcome and statistical analysis should be declared before collecting the next dataset.

A separate comparison against the December 2026 `wb_recent_wait()` proposal may be useful, but it must preserve each change as a distinct experimental condition. Combining the changes would make it difficult to attribute observed effects.

## 10. Conclusion

This study examined a narrow Linux WBT behavior: the classification of invalid mixed read/write windows when read completions exist but fewer than three write completions are available. A small patch changed the fallback classification for these windows and substantially altered the observed distribution of WBT statuses and sampled controller steps.

The performance hypothesis was not supported by the available benchmark. Reader P99 was higher in all five experimental pairs, with a mean paired increase of approximately 1.76 ms. However, the exact sign-test p-value was 0.0625, the reported 95% paired t interval crossed zero, and the dataset is too small and too specific to support a general regression claim. The cause of the observed difference remains unresolved.

The main result is therefore a bounded empirical characterization and a negative optimization result, not a proposed kernel fix. The next step is to measure the effective write-admission path and correlate controller decisions with per-request latency and writeback behavior under better-controlled conditions.

---

## References

[1] K. Nichols, V. Jacobson, A. McGregor, and J. Iyengar, *Controlled Delay Active Queue Management*, RFC 8289, 2018. https://www.rfc-editor.org/rfc/rfc8289

[2] S. Park and K. Shen, *FIOS: A Fair, Efficient Flash I/O Scheduler*, USENIX Conference on File and Storage Technologies (FAST), 2012. https://www.usenix.org/conference/fast12/fios-fair-efficient-flash-io-scheduler

[3] K. Shen and S. Park, *FlashFQ: A Fair Queueing I/O Scheduler for Flash-Based SSDs*, USENIX Annual Technical Conference (ATC), 2013. https://www.usenix.org/conference/atc13/technical-sessions/presentation/shen

[4] *Towards User-Defined SLA in Cloud Flash Storage*, ACM SIGOPS Asia-Pacific Workshop on Systems (APSys), 2021. https://doi.org/10.1145/3476886.3477509

[5] *Towards Low-Latency I/O Services for Mixed Workloads Using Ultra-Low Latency SSDs*, International Conference on Supercomputing (ICS), 2022. https://people.ucsc.edu/~lhu82/Biobibnet/22ICS_FastResponse.pdf

[6] *Trimming the Tail for Deterministic Read Performance in SSDs*, IEEE International Symposium on Workload Characterization (IISWC), 2019. https://doi.org/10.1109/IISWC47752.2019.9042073

[7] *μScope: Evaluating Storage Stack Robustness Against SSD's Latency Variation*, Journal of Systems Architecture, 2025. https://doi.org/10.1016/j.sysarc.2025.103405

[8] Linux kernel source, Microsoft WSL2 Linux, base commit `a07f9ea8a99139913acbcc1c160b132cb2a49c81`, files `block/blk-wbt.c`, `block/blk-rq-qos.c`, and `include/trace/events/wbt.h`. https://github.com/microsoft/WSL2-Linux-Kernel/tree/a07f9ea8a99139913acbcc1c160b132cb2a49c81

[9] X. Ma, *[PATCH v1] blk-wbt: limit wb_recent_wait() boost under reads and throttling*, Linux block mailing-list submission, 2 December 2026. https://lore-kernel.gnuweeb.org/linux-block/20261202003837.3486664-1-maxing.lan%40bytedance.com/

---

## Reproducibility

The raw benchmark logs, candidate patch, analysis scripts, independent audit, source-level analysis, and diagnostic instrumentation design are maintained at:

https://github.com/manoj-1407/wbt-research

The recorded-log audit can be rerun with:

```bash
python3 scripts/independent_benchmark_audit.py
```

This command audits the archived logs and recalculates the recorded statistics. It does not rebuild the historical kernels or reproduce the original experiment on hardware.
