# Characterizing Sparse-Window Feedback in Linux Writeback Throttling

*Anonymous submission draft for HotOS XXI. Author and affiliation intentionally omitted.*

## Abstract

Linux block-layer writeback throttling (WBT) adjusts the admission of selected writeback requests using read-latency observations and adaptive depth limits. Its controller must also act when a monitoring window contains too few samples for the normal mixed read/write evaluation. In the source revision examined here, a window with at least one read completion but fewer than three write completions is invalid for the mixed estimator. The fallback can nevertheless classify it as write-related when write samples, a recent dirty-page-throttling wait, or WBT-accounted in-flight requests are present; that status triggers an increase in the write-depth allowance.

We analyze this control path and an experimental change that prevents invalid windows containing read samples from taking that immediate scale-up path. We also examine ten archived QEMU/KVM virtio-SCSI runs, grouped into five baseline/modified pairs, using six paced direct-I/O readers and one sparse buffered writer. The recorded configurations differ substantially in WBT callback classifications and sampled controller state. The modified-labelled configuration has a higher run-level mean of six per-reader P99 values in all five pairs (mean paired difference: 1.76 ms). With five pairs, the exact two-sided sign-test p-value is 0.0625 and the paired t-based interval includes zero.

The historical guest binaries are no longer available, so their correspondence to the preserved source and patch cannot be authenticated. We therefore report the performance and trace observations as exploratory comparisons between archived configurations, not as causal effects of the patch. The study illustrates a measurement problem in adaptive I/O control: a fallback status, the controller state it changes, the selected admission limit, and application-visible tail latency are distinct quantities. We identify the instrumentation needed to connect them.

## 1. Motivation

Foreground reads often share a storage path with buffered writes that are submitted later by page-cache writeback. Linux WBT attempts to limit interference by adjusting the admission of selected writeback requests according to observed read latency [1]. This makes the controller's treatment of incomplete observations important: a monitoring window may contain evidence of reads without enough write completions to evaluate the normal mixed-workload latency rule.

In the source revision studied, mixed statistics are valid only when at least one read sample and at least three write samples are present. When the predicate fails, the fallback does not simply preserve the current controller state. It checks for write samples, a recent dirty-page throttling wait, or WBT-accounted in-flight requests. If any signal is present, it returns `LAT_UNKNOWN_WRITES`. The timer handler responds to that status with `scale_up()`, increasing the permitted write-depth ceiling. The fallback can therefore increase the write allowance even when the current window contains read completions.

This behavior raises a narrow systems question: what happens when WBT sees read completions but receives too few write completions for its normal mixed-workload evaluation? We examine the control flow, a small reclassification experiment, and the limits of the available measurements. Our goal is not to propose a kernel fix. It is to characterize an under-observed controller path and identify what must be measured before its system-level consequences can be understood.

## 2. Control-path analysis

The implementation's mixed-sample validity predicate requires one read sample and three write samples. The source comment explains the motivation for requiring multiple write observations: a lone read on a low-power device should not be mistaken for read/write interference. The code establishes the threshold of three, but does not provide a statistical derivation for that value.

Before evaluating mixed-window validity, `latency_exceeded()` has earlier checks for the age of outstanding synchronous reads. Those checks can return `LAT_EXCEEDED` independently of the mixed-sample predicate. For invalid mixed windows that reach the fallback, the baseline path returns `LAT_UNKNOWN_WRITES` if any of three signals is present: write samples, a recent `balance_dirty_pages()` wait, or WBT-accounted in-flight requests. The predicate does not require the read-sample count to be zero.

The timer handler gives these statuses different control consequences. `LAT_EXCEEDED` calls `scale_down()`; `LAT_OK` and `LAT_UNKNOWN_WRITES` call `scale_up()`. `LAT_UNKNOWN` increments an unknown-window counter and, after five consecutive unknown windows, can move a nonzero scale step back toward zero. A negative scale step allows a larger write-depth ceiling; a positive step is more restrictive. Thus, `LAT_UNKNOWN_WRITES` is not a neutral observation, while `LAT_UNKNOWN` is not a permanent hold.

The experimental source change adds a read-sample condition to the invalid-window fallback. It allows `LAT_UNKNOWN_WRITES` only when no read samples are present and write-activity evidence exists. Targeted invalid windows with read samples instead take the existing `LAT_UNKNOWN` path. The change does not alter the valid mixed-window latency calculation, the earlier synchronous-read checks, or the admission-limit selection logic. It does not directly throttle writes whenever reads are present.

Two distinctions matter when interpreting the controller. First, a selected WBT depth limit is an admission ceiling, not evidence that the corresponding in-flight count reached it. Second, WBT's in-flight counter accounts for requests tracked by WBT; it is not total device queue occupancy. WBT observes read completions but does not throttle the reads themselves.

## 3. Exploratory experiment

The archived workload ran under QEMU 8.2.2 with KVM acceleration, a single-queue virtio-SCSI device, 1024 MB of guest memory, 128 MB raw disk images, and a WBT latency target of 150 µs. Each 20-second run used six paced readers issuing 4 KiB direct-I/O reads and one writer issuing buffered 4 KiB writes followed by `fsync()`, with an 80 ms delay between writer iterations. Buffered writes exercise page-cache writeback, a path WBT can regulate. The historical logs do not include bio flags or per-request admission decisions, so they cannot establish which WBT limit applied to each writeback request.

The archive contains five repetition-index pairs (ten runs). Baseline and modified configurations were alternated, but run order was not randomized. The run-level P50, P90, and P99 values are unweighted arithmetic means of six per-reader percentiles. They are not pooled request-level percentiles, and reader identities are not stable across runs. The primary reported outcome is the paired difference in this run-level P99 summary.

The five P99 differences (modified-labelled minus baseline-labelled) are +1,446.000, +90.833, +2,165.167, +630.500, and +4,484.833 µs. Their mean is +1,763.467 µs and median is +1,446.000 µs. All five differences are positive. The two-sided exact sign-test p-value is 0.0625; a paired t-based 95% interval is [−364.575, +3,891.508] µs. With only five pairs, both statistics are exploratory. The sign test assumes independent pair-level signs, and the t interval relies on distributional assumptions that cannot be meaningfully assessed at this sample size. The data do not establish a statistically significant effect.

The archived baseline-labelled logs contain 958 `LAT_UNKNOWN_WRITES`, 50 `LAT_UNKNOWN`, and one `LAT_EXCEEDED` callback (1,009 callbacks). The modified-labelled logs contain 21, 634, and one, respectively (656 callbacks). Among emitted callbacks, the `LAT_UNKNOWN_WRITES` shares are 94.95% and 3.20%; the `LAT_UNKNOWN` shares are 4.96% and 96.65%. These are conditional shares of emitted callbacks, not independent observations, per-second rates, or direct counts of targeted invalid windows. Callback totals differ because timer rearming depends on controller state and in-flight accounting.

During the sampled reader-active interval, baseline traces were predominantly at scale step −3, while modified-labelled traces were predominantly at step 0. Five sampled windows in one modified-labelled run briefly moved to step 1 before returning to zero. The available WBT-accounted in-flight count did not exceed one in the sampled active interval. These traces show different recorded controller trajectories, but do not establish that an admission ceiling was reached or that device queue occupancy differed.

Writer operation-count differences across pairs were +2, −2, −4, 0, and −9. Writer and `fsync()` errors were zero. The archive lacks per-operation writer latency, so these counts do not establish equivalent writeback or synchronization behavior.

## 4. Interpretation and limitations

The observed direction of the P99 differences was opposite to the performance hypothesis. That result is a reason to investigate, not a demonstrated regression. The five-pair sample, non-randomized run order, virtualized device, aggregate per-reader percentiles, and incomplete admission-path tracing all limit inference. In particular, the callback distribution cannot be treated as a set of independent samples, and the WBT in-flight count cannot be substituted for device queue depth.

A more fundamental limitation is provenance. The original kernel source worktrees and compiled guest binaries are no longer available. The logs preserve the kernel version/build string, and the repository preserves a pinned base-source reference and the experimental patch, but the binaries cannot be cryptographically authenticated against them. Consequently, the archived comparison cannot establish that the preserved patch caused the observed differences. The source-level analysis describes what the patch would change if applied to the pinned source; the archived measurements remain observations of two historically labelled configurations.

Nor do the measurements identify why the modified-labelled runs have higher P99 summaries. The historical logs lack per-request block issue/completion timestamps, bio flags, selected admission limits, admission attempts, wakeup thresholds, dirty-page counters, and writer synchronization timings. Dirty-page behavior, filesystem synchronization, backend scheduling, and virtualization are possible explanations, not findings.

Prior work has studied read/write interference, flash-I/O fairness, storage QoS, and tail latency [2–6]. Linux WBT's dirty-throttling signal has also evolved: a 2024 fix moved the dirty-sleep timestamp to device-wide backing-device state so that WBT could detect throttling in non-root cgroups [7]. A December 2026 mailing-list proposal separately discusses limiting the `wb_recent_wait()` boost under reads and throttling [8]. That proposal is adjacent but not identical to the fallback reclassification examined here. These connections mean the present study does not claim broad novelty for read/write interference or for interactions involving `wb_recent_wait()`. A more complete kernel-history and literature review remains necessary.

## 5. What should be measured next?

A follow-up should prioritize observability over another policy change. Identical instrumentation on baseline and modified kernels should record every timer decision, the reason for each classification, read/write sample counts, latency statistics, unknown-window counter, scale step, and timer interval. It should record every admission callback attempt, request flags, selected limit and its reason, admission result, post-attempt WBT accounting, completion decrement, and wakeup threshold. Application-level read latency and writer `pwrite()`/`fsync()` durations should be timestamped and correlated with block issue/completion events and dirty/writeback page counters.

The workload matrix should vary write pacing around the three-write threshold, reader concurrency, and write intensity, with reads-only, writes-only, and WBT-disabled controls. Run order should be randomized, the primary outcome predeclared, and repetitions increased. Most importantly, each tested kernel should be built from a recorded source commit and patch, with build configuration, toolchain, binary hashes, and booted kernel identity archived. A fresh experiment can establish new provenance; it cannot repair the provenance of the historical runs.

## 6. Conclusion

Sparse mixed-workload observation windows expose a non-neutral decision in Linux WBT: the invalid-window fallback can classify a window with read completions as write-related, and that status increases the write-depth allowance. A source-level reclassification changes that control path. The archived experiment shows different callback distributions and sampled controller trajectories between two labelled configurations, alongside higher run-level reader P99 summaries in all five modified-labelled pairs. The evidence is exploratory and cannot be attributed definitively to the preserved patch because the historical binaries are unavailable.

The central lesson is methodological: controller classification, controller state, admission limits, device queue occupancy, and application-visible tail latency must be measured separately before causal claims are made. This study records one concrete path where those quantities can diverge and specifies the instrumentation required to connect them.

## References

[1] Linux kernel source, `block/blk-wbt.c` and block request-QoS implementation, Microsoft WSL2 Linux kernel repository, base revision `a07f9ea8a99139913acbcc1c160b132cb2a49c81`. https://github.com/microsoft/WSL2-Linux-Kernel/tree/a07f9ea8a99139913acbcc1c160b132cb2a49c81

[2] Stan Park and Kai Shen. “FIOS: A Fair, Efficient Flash I/O Scheduler.” In *Proceedings of the 10th USENIX Conference on File and Storage Technologies (FAST ’12)*, 2012. https://www.usenix.org/conference/fast12/fios-fair-efficient-flash-io-scheduler

[3] Kai Shen and Stan Park. “FlashFQ: A Fair Queueing I/O Scheduler for Flash-Based SSDs.” In *Proceedings of the 2013 USENIX Annual Technical Conference (USENIX ATC ’13)*, pp. 67–78, 2013. https://www.usenix.org/conference/atc13/technical-sessions/presentation/shen

[4] Jinhao Fan, Ziyue Yang, Ran Shu, Peng Cheng, and Yongqiang Xiong. “Towards User-Defined SLA in Cloud Flash Storage.” In *Proceedings of the 12th ACM SIGOPS Asia-Pacific Workshop on Systems (APSys ’21)*, pp. 1–8, 2021. https://doi.org/10.1145/3476886.3477509

[5] Mingzhe Liu, Haikun Liu, Chencheng Ye, Xiaofei Liao, Hai Jin, Yu Zhang, Ran Zheng, and Liting Hu. “Towards Low-Latency I/O Services for Mixed Workloads Using Ultra-Low Latency SSDs.” In *Proceedings of the 2022 ACM International Conference on Supercomputing (ICS ’22)*, 2022, 12 pages. https://doi.org/10.1145/3524059.3532378

[6] Nima Elyasi, Changho Choi, Anand Sivasubramaniam, Jingpei Yang, and Vijay Balakrishnan. “Trimming the Tail for Deterministic Read Performance in SSDs.” In *Proceedings of the 2019 IEEE International Symposium on Workload Characterization (IISWC ’19)*, pp. 49–58, 2019. https://doi.org/10.1109/IISWC47752.2019.9042073

[7] Jan Kara. “blk-wbt: Fix detection of dirty-throttled tasks.” Linux kernel commit `f814bdda774c183b0cc15ec8f3b6e7c6f4527ba5`, authored 23 January 2024 and committed 6 February 2024. https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/commit/?id=f814bdda774c183b0cc15ec8f3b6e7c6f4527ba5

[8] Xing Ma. “[PATCH v1] blk-wbt: limit wb_recent_wait() boost under reads and throttling.” Linux block mailing-list posting, 2 December 2026. https://lore.kernel.org/linux-block/20261202003837.3486664-1-maxing.lan%40bytedance.com/
