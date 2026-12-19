# Characterizing Linux Writeback Throttling Under Sparse Buffered Writes and Concurrent Reads

**Author:** G. Manoj Kumar  
**Affiliation:** Independent undergraduate researcher, Hyderabad, India  
**Contact:** manojkumar148700@gmail.com  
**Status:** Working manuscript; not peer reviewed

## Abstract

Linux block-layer writeback throttling (WBT) regulates selected writeback I/O using observed request latency and adaptive write-depth limits. Its feedback path must also handle monitoring windows that do not contain enough samples for the normal mixed read/write latency evaluation. This study examines one such case: windows containing read completions but fewer than the minimum number of write completions required by the implementation's mixed-sample validity predicate.

We analyze the relevant WBT control flow in a pinned Microsoft WSL2 Linux kernel source revision and evaluate a small experimental change to the invalid-window fallback. The change restricts the `LAT_UNKNOWN_WRITES` classification to windows with no read samples, causing invalid mixed windows with read evidence to follow the existing `LAT_UNKNOWN` path instead. We compare baseline and modified kernels in five matched QEMU/KVM virtio-SCSI benchmark pairs. Each run uses six paced direct-I/O readers and one sparse buffered writer issuing 4 KiB writes followed by `fsync()`.

The logs labelled as the modified configuration show a markedly different WBT classification distribution and sampled controller-state trajectory. The run-level mean of six per-reader P99 values is also higher in all five modified-versus-baseline pairs. Because the original kernel binaries are unavailable, these observations cannot be cryptographically tied to the preserved source patch. The mean paired difference is +1,763.47 µs; the two-sided exact sign-test p-value is 0.0625, and the reported paired t-based 95% confidence interval spans zero. The experiment therefore does not establish a statistically significant P99 effect at the conventional 5% level, nor does it identify a causal mechanism.

We provide an implementation-level account of the classification change, an independent audit of the ten archived logs, and a discussion of the evidence needed to distinguish controller-policy effects from writeback, synchronization, backend, and virtualization effects. The result is negative for this particular virtualized workload. It is not evidence of a general Linux regression, and the patch should not be treated as a kernel recommendation.

**Keywords:** Linux kernel; block layer; writeback throttling; storage QoS; tail latency; mixed I/O; buffered writeback; feedback control.

---

## 1. Introduction

Storage systems frequently execute foreground reads alongside background or buffered writes. The latency experienced by a read can depend on activity elsewhere in the storage stack, including writeback submission, device scheduling, filesystem behavior, and virtualization. Linux includes block-layer writeback throttling (WBT) to regulate selected writeback requests using latency observations and adaptive queue-depth limits.

A feedback controller must decide what to do when its observation window contains too little information for its normal control rule. In the WBT implementation studied here, a mixed read/write window is considered valid only when it contains at least one read completion and at least three write completions. When that predicate fails, the fallback classification can still treat the window as write-related if write samples, a recent dirty-page throttling wait, or WBT-accounted in-flight requests are present. That classification has a concrete controller consequence: `LAT_UNKNOWN_WRITES` is handled by scaling write depth upward.

This behavior motivates a narrow question:

> How does WBT's invalid-window fallback affect controller classification and observed performance when read completions are present but write completions are too sparse for normal mixed-workload evaluation?

We investigate a small change to that fallback. The change does not add a new latency estimator or directly throttle writes in response to read latency. It only prevents an invalid window containing read samples from taking the immediate write-only scale-up path. We expected this to avoid expanding write depth when the controller had evidence of concurrent reads but insufficient write samples for a valid mixed window.

The observed outcome did not support the performance hypothesis. The configuration labelled modified had a higher run-level reader P99 summary in all five pairs. This is a descriptive comparison of the archived configurations, not a verified causal effect of the source patch. That is the opposite of the expected performance result. It is also a reminder that a change in controller state is not, by itself, evidence of an application-level improvement.

The work reported here has three parts:

1. A source-level analysis of the invalid-window fallback and the controller actions that follow it.
2. A five-pair comparison of the baseline and modified kernels, with ten archived logs and an independently recalculated statistical summary.
3. An account of the missing measurements that prevent us from attributing the latency result to a particular WBT admission or scheduling mechanism.

The experiment covers one virtualized configuration. It does not establish that the baseline policy is generally wrong or that the modification is suitable for upstream use.

## 2. Background: Linux Writeback Throttling

WBT is implemented in the Linux block layer in `block/blk-wbt.c`, with request-QoS support in the block layer [1]. The implementation describes its latency-control approach as loosely based on CoDel [2]. It regulates selected writeback submissions by maintaining in-flight accounting and dynamically adjusting limits. Reads contribute latency observations but are not themselves throttled by WBT.

The controller collects read and write completion statistics over monitoring windows. In the source revision used for this investigation, the mixed-sample validity predicate requires:

- at least one read sample; and
- at least three write samples.

The minimum write-sample requirement is an implementation heuristic intended to avoid making a mixed-workload decision from an extremely small number of write observations. The source establishes the threshold, but does not provide a statistical derivation for the value three.

When the mixed statistics are invalid, the baseline fallback checks for evidence of write activity. It returns `LAT_UNKNOWN_WRITES` if there are write samples, a recent `balance_dirty_pages()` wait as represented by `wb_recent_wait()`, or WBT-accounted in-flight requests. Otherwise it returns `LAT_UNKNOWN`. Importantly, the baseline predicate does not require the read-sample count to be zero.

There are earlier checks in `latency_exceeded()` that can return `LAT_EXCEEDED` based on the age of an outstanding synchronous read. Those checks occur before mixed-sample validation. For ordinary invalid mixed windows that reach the fallback, however, the normal valid-window comparison against the minimum read latency is bypassed.

The timer handler treats the classifications differently [1]:

- `LAT_EXCEEDED` invokes `scale_down()`, reducing the permitted write depth.
- `LAT_OK` invokes `scale_up()`.
- `LAT_UNKNOWN_WRITES` also invokes `scale_up()`.
- `LAT_UNKNOWN` increments an unknown-window counter. After a run of five unknown windows, a nonzero scale step can move back toward zero.

The sign convention matters: a negative scale step permits a larger write-depth ceiling, while a positive step represents more restrictive write depth. Therefore, `LAT_UNKNOWN_WRITES` is not a neutral or hold-current-state result. It can increase the write-depth allowance. Conversely, `LAT_UNKNOWN` avoids that immediate scale-up action but is not a permanent freeze of controller state.

WBT's in-flight counter is an accounting value for requests tracked by WBT. It is not a measurement of total device queue occupancy. Similarly, the selected write-depth limit is an admission ceiling, not proof that the device or WBT counter reached that ceiling.

## 3. Related Work

Storage QoS and read/write interference are established research topics. FIOS studies fairness and read preference for flash I/O, while FlashFQ uses throttled dispatch to balance fairness and responsiveness [3, 4]. These works establish that read/write asymmetry and dispatch control are longstanding concerns; they do not examine the specific WBT invalid-window fallback evaluated here.

Regulator addresses user-defined storage service-level objectives, including asymmetric throughput and tail-read-latency requirements, through SLA-aware placement and runtime QoS enforcement [5]. FastResponse studies mixed-workload interference across the storage and operating-system stack, including block-layer scheduling, filesystem transaction commits, and process scheduling [6]. Work on deterministic SSD read latency also shows that long-latency writes and internal device queue variation can contribute to read-tail behavior [7]. The μScope study examines storage-stack sensitivity to SSD latency variation using controlled fault injection and fine-grained monitoring [8].

This literature makes clear that neither read/write interference, tail-latency optimization, nor queue-depth control is a novel contribution by itself. Linux WBT's recent dirty-throttling signal also has a history of implementation changes: a 2024 fix moved the dirty-sleep timestamp to device-wide backing-device state so that WBT could detect throttling in non-root cgroups [10]. That fix concerns the correctness of the signal's observation, not the invalid-window classification studied here. The narrower question here concerns how one Linux WBT implementation classifies invalid mixed read/write observation windows and how a change to that fallback correlates with controller state and application-level measurements. This is a candidate scope for further study, not an established novelty claim. The current review is preliminary rather than systematic.

## 4. Research Question and Hypothesis

The study focuses on invalid mixed windows where read completions are observed but the write-completion count is below the threshold for valid mixed statistics.

The experimental change adds a condition to the fallback so that `LAT_UNKNOWN_WRITES` is returned only when no read samples are present and write-activity evidence exists. An invalid window with read samples therefore returns `LAT_UNKNOWN`.

The hypothesis was:

> Reclassifying invalid windows that contain read samples would prevent an immediate write-depth expansion during concurrent reads and would improve reader latency under sparse buffered writes.

This hypothesis has two separable parts:

1. **Mechanism hypothesis:** The modification changes the classification and resulting controller-state behavior for the targeted invalid windows.
2. **Performance hypothesis:** The changed controller behavior improves application-level reader latency.

The source-level control-flow analysis predicts the first mechanism, and the archived traces show a classification and state-trajectory difference between the labelled configurations. However, unavailable binaries prevent definitive attribution of that difference to the preserved patch. The performance hypothesis was not supported by the observed P99 direction, and the experiment does not establish that the modification caused it.

## 5. Experimental Methodology

### 5.1 Source and kernel provenance

The source base is Microsoft WSL2 Linux kernel commit:

`a07f9ea8a99139913acbcc1c160b132cb2a49c81`

The historical kernel version string recorded in the benchmark logs is:

`6.6.123.2-microsoft-standard-WSL2+`

The experimental source change is preserved in:

`0005-blk-wbt-reclassify-sparse-writes-with-active-reads.patch`

The patch changes only the invalid-window fallback in `latency_exceeded()`. The relevant semantic difference is that the baseline may return `LAT_UNKNOWN_WRITES` despite having read samples, whereas the modified predicate requires the read-sample count to be zero before returning that status.

The original kernel source worktrees and compiled kernel artifacts are no longer available in the author's current environment. The repository preserves the base commit reference, patch, logs, and analysis. The historical logs preserve the kernel version/build string, but the original benchmark binaries cannot currently be cryptographically authenticated against the source and patch. This provenance limitation is material and is not treated as resolved.

### 5.2 Test environment

The workload ran in QEMU 8.2.2 with KVM acceleration, using a virtio-SCSI device configured with one queue and a 1024 MB guest memory allocation. The virtual disk images were 128 MB raw images. The WBT latency target was configured as 150 µs.

The archived experiment labels its two configurations baseline and modified; the original binaries are unavailable, so their exact source-to-binary correspondence cannot now be verified. Five pairs of runs were collected, for ten runs in total; runs were grouped by repetition index (baseline rep1 with modified rep1, and so on). The execution order alternated between configurations, but was not randomized. This grouping defines the reported paired differences; it should not be read as evidence that each pair was a randomized or independently controlled experimental block.

### 5.3 Workload

Each run used:

- six paced readers issuing 4 KiB direct-I/O reads;
- one writer issuing buffered 4 KiB writes;
- an 80 ms delay between writer iterations;
- an `fsync()` after each write iteration;
- approximately 1000 µs reader pacing; and
- a 20-second workload duration.

Buffered writes were used to exercise page-cache writeback, one path that WBT can regulate. The readers use direct I/O so their requests reach the block layer rather than being satisfied from the page cache. The logs do not record the bio flags or per-request admission decisions, so they cannot establish which WBT limit applied to each writeback request.

Each run produces six reader summaries and one writer summary. The reader probe reports per-reader P50, P90, and P99 latency, among other values. The writer reports operation counts and errors.

### 5.4 Outcome construction

For each run, the reported run-level P50, P90, and P99 values are the unweighted arithmetic means of the six individual reader percentiles. They are not pooled request-level percentiles. Pairwise differences are calculated as modified-kernel minus baseline.

This distinction is important: the reported run-level P99 summary is an average of six per-reader P99 values, not the P99 of all read requests combined. Reader identities are not stable across runs, so no reader-by-reader pairing is claimed.

The primary comparison is the paired difference in the run-level P99 summary. P50, P90, and writer operation counts are reported as secondary descriptive outcomes.

### 5.5 Independent log audit

Ten raw benchmark logs are preserved under `results/controlled_benchmark/`. The repository includes an independent audit script, `scripts/independent_benchmark_audit.py`, which parses the logs and recalculates the paired statistics. A clean-checkout execution recorded in the repository reported all ten logs valid, five paired comparisons, and no failures. A separate raw-log review also recalculated the aggregates from the committed logs.

These checks establish reproducibility of the recorded calculations. They are not an independent hardware rerun, do not authenticate the original guest binaries, and cannot establish that the logs were unaltered before they entered the repository.

## 6. Results

### 6.1 Per-pair results

The paired differences below are modified-kernel minus baseline.

| Pair | P50 difference (µs) | P90 difference (µs) | P99 difference (µs) | Writer OPS difference |
|---:|---:|---:|---:|---:|
| 1 | +2.500 | +131.333 | +1,446.000 | +2 |
| 2 | −106.500 | −280.667 | +90.833 | −2 |
| 3 | +37.500 | +332.000 | +2,165.167 | −4 |
| 4 | −70.667 | −48.167 | +630.500 | 0 |
| 5 | +129.000 | +669.667 | +4,484.833 | −9 |

P99 was higher in all five modified-kernel pairs. P50 differences were mixed, with three positive and two negative values. P90 was higher in four pairs and lower in one. Writer operation-count differences were small in absolute terms.

![Mean per-reader P99 values for each matched pair](figures/reader-p99-paired.svg)

**Figure 1.** For each run, the plotted value is the unweighted mean of the six reader-specific P99 values. Lines connect matched repetitions; they do not represent repeated measurements of the same reader.

### 6.2 P99 paired-difference summary

| Statistic | Value |
|---|---:|
| Number of pairs | 5 |
| Mean paired P99 difference | +1,763.467 µs |
| Median paired P99 difference | +1,446.000 µs |
| Sample standard deviation | 1,713.863 µs |
| Minimum paired difference | +90.833 µs |
| Maximum paired difference | +4,484.833 µs |
| Two-sided exact sign-test p-value | 0.0625 |
| Paired t-based 95% confidence interval | [−364.575, +3,891.508] µs |

All five paired P99 differences are positive. With only five pairs, the two-sided exact sign test yields p = 0.0625. This calculation treats the five pair-level signs as independent under the null; the small sample and sequential virtualized environment make that assumption difficult to assess. The paired t-based 95% interval also includes zero. That interval relies on the distribution of pair-level differences being adequately represented by a t model, an assumption that cannot be meaningfully checked with five observations. We therefore treat both statistics as exploratory summaries rather than strong inferential evidence. The data show a consistent direction in these five recorded pairs, but do not establish a general effect.

### 6.3 WBT classification and controller state

The archived baseline-labelled logs contain 958 `LAT_UNKNOWN_WRITES` events, 50 `LAT_UNKNOWN` events, and one `LAT_EXCEEDED` event (1,009 callbacks total). The modified-labelled logs contain 21 `LAT_UNKNOWN_WRITES`, 634 `LAT_UNKNOWN`, and one `LAT_EXCEEDED` event (656 callbacks total). Among the callbacks recorded in each configuration, `LAT_UNKNOWN_WRITES` accounts for 94.95% of baseline callbacks and 3.20% of modified callbacks; `LAT_UNKNOWN` accounts for 4.96% and 96.65%, respectively. These are conditional shares of emitted timer callbacks, not rates per unit time or independent observations. Callback totals differ because timer rearming depends on controller state and in-flight accounting, so the distributions should not be interpreted as a direct measure of the frequency of targeted invalid windows.

During the sampled reader-active interval, baseline traces were predominantly at scale step −3, while modified-kernel traces were predominantly at step 0. Five sampled windows in one modified run briefly moved to step 1 before returning to step 0. These observations show different recorded callback distributions and sampled controller-state trajectories across the two labelled configurations. They do not, given the provenance limitation, independently verify that the preserved patch produced the difference.

They do not prove that the selected write-depth ceiling was reached, that actual device queue occupancy differed, or that the scale-step difference caused the measured P99 differences. The WBT-accounted in-flight count in the available timer trace did not exceed one during the sampled active interval. That counter is not total device queue depth.

![WBT timer classification proportions](figures/wbt-classification-share.svg)

**Figure 2.** Distribution of emitted timer callback classifications aggregated across five runs per labelled configuration. The totals differ (1,009 baseline; 656 modified). Shares are conditional on callbacks that were emitted; they are not normalized by elapsed time, and callbacks are state-dependent repeated observations rather than independent samples.

### 6.4 Writer outcomes

Writer operation counts differed by +2, −2, −4, 0, and −9 operations across the five pairs. Writer errors and `fsync()` errors were zero in the archived runs. These operation counts are descriptive and do not establish equivalence in writeback completion behavior or synchronization latency; the logs do not provide the per-operation timing required for that conclusion.

## 7. Source-Level Interpretation

The modified predicate changes the classification of invalid windows containing read samples but fewer than three write samples. It does not change the valid mixed-window latency calculation, the synchronous-read age checks that occur earlier in the function, or the behavior of windows with no read samples.

The immediate effect is to replace a `LAT_UNKNOWN_WRITES` response with `LAT_UNKNOWN` for the targeted windows. Since `LAT_UNKNOWN_WRITES` invokes `scale_up()`, this removes an immediate write-depth expansion for those windows. It does not actively reduce write depth in response to read latency. It also does not permanently freeze the controller, because the unknown-window recovery path can move a nonzero scale step toward zero after consecutive unknown windows.

A second relevant part of the implementation is write admission. WBT chooses among different limits according to request flags, recent dirty-page throttling, background status, and other conditions. The `wb_recent_wait()` signal can affect the selected limit and is also used in the invalid-window fallback. The historical benchmark does not record the selected admission limit, every admission attempt, the relevant bio flags, or the per-class counter state needed to determine which admission path each writeback request followed.

Consequently, the controller-state difference alone is insufficient to explain the application-level latency result. The benchmark does not show whether requests were admitted at background, normal, or maximum limits, whether those limits were reached, or how writeback and `fsync()` timing changed between configurations.

There is also a measurement mismatch between the feedback variable and the reported outcome. WBT's ordinary valid-window check uses the minimum observed read completion latency, while the benchmark reports application-level P50/P90/P99 summaries. Application P99 is not the direct feedback variable used by this controller path. Future analysis must correlate per-window WBT inputs with timestamped per-request reader latency rather than infer one from the other.

## 8. Discussion

The central result is that a classification change can produce the intended internal state transition without producing the expected application-level outcome. In this workload, the patch moved many invalid windows away from `LAT_UNKNOWN_WRITES` and changed the sampled scale-step distribution. Yet the reader P99 summary was higher in every modified-kernel pair.

The result does not imply that more aggressive writeback is generally better, nor that the baseline policy is optimal. It shows that the proposed inference—avoiding immediate scale-up should improve reader tail latency—was not supported by this experiment.

Several mechanisms remain plausible but unproven:

- different writeback progress may change dirty-page accumulation;
- write and `fsync()` timing may alter when storage work reaches the block layer;
- backend scheduling or virtual-device behavior may contribute to read latency;
- guest and host scheduling may affect the measured tails; and
- the controller's minimum-latency feedback signal may not track application-level tail behavior.

The delayed post-reader writeback-burst explanation was examined using the available timing estimates and was not supported: the estimated reader completion preceded the later writeback period, and the available WBT trace showed no in-flight requests during that later period. These completion times are estimates rather than per-request timestamps. The delayed burst should therefore not be presented as the cause of the observed P99 difference.

A December 2026 Linux block mailing-list submission by Xing Ma independently discusses the interaction between `wb_recent_wait()`, competing reads, and write-admission limits [9]. That proposal addresses the admission-limit path, not the invalid-window classification change studied here. It is adjacent work and narrows any broad novelty claim involving recent dirty-page waits. Its existence reinforces the need to distinguish classification policy from admission policy in future experiments.

## 9. Limitations

This study has several important limitations.

**Small sample size.** Five matched pairs provide limited statistical power. The two-sided exact sign-test p-value is 0.0625, and the paired t-based interval includes zero.

**Virtualized environment.** The experiment uses QEMU/KVM and virtio-SCSI rather than a physical storage device. The absolute latency values should not be generalized to physical NVMe or SATA devices.

**Single workload configuration.** The reported primary result concerns one sparse-write workload, one virtual device configuration, one WBT target, and one reader/writer arrangement. It does not establish behavior under other write rates, queue depths, devices, or concurrency levels.

**Run ordering.** Baseline and modified runs were alternated, but the order was not fully randomized. Run-order and environmental effects remain possible.

**Aggregate latency reporting.** The reader probe reports per-process percentiles rather than timestamped per-request observations. The run-level summary averages six per-reader percentiles and is not a pooled request-level P99.

**Incomplete admission-path observability.** The historical logs do not include the selected write-admission limit, bio flags, every admission attempt, wakeup thresholds, or complete per-class accounting. They cannot establish which admission path was taken by each writeback request.

**No direct dirty-page measurements.** The benchmark does not record synchronized dirty-page and writeback counters, so dirty-page accumulation cannot be established as the cause.

**Binary provenance.** The original kernel binaries and build worktrees are unavailable. The preserved logs and source records do not cryptographically establish exact source-to-binary correspondence for the historical runs.

**Preliminary related-work review.** The related-work map is not a systematic literature review. The candidate research gap and novelty remain unestablished.

## 10. Future Work

The next experiment should prioritize observation over another policy change. Baseline and modified kernels should receive identical instrumentation, and the experiment should capture:

1. every WBT timer decision, including read/write sample counts, latency statistics, classification reason, unknown counter, scale step, and active window duration;
2. every write-admission callback attempt, request flags, selected limit, admission result, and post-attempt WBT counter snapshot;
3. completion accounting and the wakeup threshold used by `wbt_rqw_done()`;
4. per-request block issue and completion timestamps, operation type, and queue occupancy at the relevant layer;
5. timestamped application-level read latency and writer `pwrite()`/`fsync()` durations;
6. dirty and writeback page counters sampled throughout each run; and
7. host and guest scheduling evidence sufficient to characterize virtualization effects.

The workload matrix should vary write pacing across the three-write sample threshold, reader concurrency, and write intensity. Reads-only and writes-only controls should be included. A WBT-disabled control may help separate WBT-mediated effects from backend interference. Run order should be randomized, the primary outcome predeclared, and the number of paired repetitions increased.

The instrumentation patch currently preserved in the repository is a design-stage artifact. It must not be described as compiled, booted, or validated until those steps have actually succeeded. A fresh rebuild and benchmark can improve future provenance, but it cannot retroactively authenticate the binaries used in the historical experiment.

## 11. Conclusion

This paper examined Linux WBT's handling of invalid mixed read/write observation windows under a sparse buffered-write workload. The archived logs from the modified-labelled configuration show a substantially different distribution of WBT status classifications and sampled controller-state trajectory from the baseline-labelled logs. However, in five matched QEMU/KVM virtio-SCSI pairs, the modified-labelled configuration had a higher run-level mean of per-reader P99 values in every pair. The unavailable historical binaries prevent definitive attribution of these differences to the preserved source patch. The mean paired difference was +1,763.47 µs, with a two-sided exact sign-test p-value of 0.0625 and a paired t-based 95% interval that included zero.

The experiment does not establish a statistically significant general performance effect, a causal mechanism, or a general Linux regression. It does show that the expected benefit of this particular reclassification was not demonstrated and that controller-state observations alone are insufficient to explain application-level tail latency.

The study provides a source-level account of the fallback path, an archived five-pair experiment, an independent recalculation of the recorded results, and a concrete list of measurements needed to explain the outcome. Further progress requires stronger binary provenance, per-request observability, and a broader workload evaluation before any kernel-policy recommendation can be justified.

## References

1. Linux kernel source, `block/blk-wbt.c` and related block request-QoS implementation, experimental base commit `a07f9ea8a99139913acbcc1c160b132cb2a49c81`, Microsoft WSL2 Linux kernel repository: https://github.com/microsoft/WSL2-Linux-Kernel/commit/a07f9ea8a99139913acbcc1c160b132cb2a49c81
2. K. Nichols, V. Jacobson, A. McGregor, and J. Iyengar, “Controlled Delay Active Queue Management,” RFC 8289, Internet Engineering Task Force, January 2018. https://www.rfc-editor.org/rfc/rfc8289
3. S. Park and K. Shen, “FIOS: A Fair, Efficient Flash I/O Scheduler,” *Proceedings of the 10th USENIX Conference on File and Storage Technologies (FAST)*, 2012. https://www.usenix.org/conference/fast12/fios-fair-efficient-flash-io-scheduler
4. K. Shen and S. Park, “FlashFQ: A Fair Queueing I/O Scheduler for Flash-Based SSDs,” *2013 USENIX Annual Technical Conference (USENIX ATC 13)*, pp. 67–78, 2013. https://www.usenix.org/conference/atc13/technical-sessions/presentation/shen
5. J. Fan, Z. Yang, R. Shu, P. Cheng, and Y. Xiong, “Towards User-Defined SLA in Cloud Flash Storage,” *Proceedings of the 12th ACM SIGOPS Asia-Pacific Workshop on Systems (APSys ’21)*, pp. 1–8, 2021. https://doi.org/10.1145/3476886.3477509
6. M. Liu, H. Liu, C. Ye, X. Liao, H. Jin, Y. Zhang, R. Zheng, and L. Hu, “Towards Low-Latency I/O Services for Mixed Workloads Using Ultra-Low Latency SSDs,” *Proceedings of the 36th ACM International Conference on Supercomputing (ICS ’22)*, 2022. https://doi.org/10.1145/3524059.3532378
7. N. Elyasi, C. Choi, A. Sivasubramaniam, J. Yang, and V. Balakrishnan, “Trimming the Tail for Deterministic Read Performance in SSDs,” *Proceedings of the 2019 IEEE International Symposium on Workload Characterization (IISWC)*, pp. 49–58, 2019. https://doi.org/10.1109/IISWC47752.2019.9042073
8. L. Bai, S. Li, Z. Jia, Y. Jiang, Y. Zhang, Z. Xu, B. Lin, S. Zheng, and X. Liao, “μScope: Evaluating Storage Stack Robustness Against SSD's Latency Variation,” *Journal of Systems Architecture*, vol. 164, article 103405, July 2025. https://doi.org/10.1016/j.sysarc.2025.103405
9. X. Ma, “[PATCH v1] blk-wbt: limit wb_recent_wait() boost under reads and throttling,” Linux block mailing-list submission, 2 December 2026. https://lore-kernel.gnuweeb.org/linux-block/20261202003837.3486664-1-maxing.lan%40bytedance.com/
10. J. Kara, “blk-wbt: Fix detection of dirty-throttled tasks,” Linux kernel commit f814bdda774c183b0cc15ec8f3b6e7c6f4527ba5, merged for Linux 6.8, February 2024. https://github.com/torvalds/linux/commit/f814bdda774c183b0cc15ec8f3b6e7c6f4527ba5

---

## Artifact and data availability

The source patch, ten raw benchmark logs, analysis scripts, independent audit output, source-level analysis, and research-status documentation are maintained at:

https://github.com/manoj-1407/wbt-research

The repository's `research/validated-wbt-study` branch is the primary record for the experiment described here. The older `wbt_guard` experiment is a separate research track and is not included in the results of this paper.
