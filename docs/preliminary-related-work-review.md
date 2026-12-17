# Preliminary Related-Work Review and Research Positioning

**Status:** Preliminary literature map, not a systematic review.  
**Scope:** Linux block-layer writeback throttling under sparse buffered writes concurrent with latency-sensitive reads.

## 1. Research question under review

The narrow question supported by the current experiment is:

> How does Linux WBT's controller state evolve when read completions are observed but the write-completion sample count is below the threshold required for a valid mixed read/write latency window?

This is not yet a claim that WBT is generally defective, that the baseline policy is incorrect, or that sparse observations are a previously unstudied control problem.

## 2. Direct implementation background

Linux WBT is a block-layer mechanism for limiting buffered background writeback so it has less impact on foreground activity. Its implementation describes a controller that monitors request latency over windows, changes write queue-depth limits, and treats windows without sufficiently solid data specially. The implementation is explicitly described as loosely based on CoDel.

Relevant implementation details to pin to the experimental base revision before publication:

- The sample-validity predicate requires at least one read sample and at least three write samples.
- In the invalid-sample fallback, the baseline can classify a window as `LAT_UNKNOWN_WRITES` when write samples, recent writer wait, or WBT-tracked in-flight writes indicate write activity.
- The timer handler responds to `LAT_UNKNOWN_WRITES` with `scale_up()`, which can move the scale step in the write-performance-increasing direction.
- `LAT_UNKNOWN` does not evaluate the normal read-latency threshold for that window. After enough consecutive unknown windows, the recovery path can move a nonzero scale step back toward the center state.

The experimental v5 patch adds a no-read-sample guard to the `LAT_UNKNOWN_WRITES` fallback. Therefore, an invalid window containing read samples and insufficient write samples falls through to `LAT_UNKNOWN`. This removes the immediate write-only scale-up action in that case; it does not create an active read-latency throttle and does not freeze the controller permanently.

Primary implementation references:
- Linux mainline `block/blk-wbt.c`: https://github.com/torvalds/linux/blob/master/block/blk-wbt.c
- Historical WBT design discussion by Jens Axboe (2016): https://lkml.indiana.edu/1604.2/00769.html
- CoDel RFC 8289: https://www.rfc-editor.org/rfc/rfc8289

**Version caveat:** The mainline source link is useful for understanding the design, but publication claims about the experiment must be checked against the exact Microsoft WSL2 base commit used in the study. Do not silently assume that current mainline and the experimental base are identical.

## 3. Related systems research

### 3.1 CoDel: latency feedback under changing traffic

Nichols et al., *Controlled Delay Active Queue Management*, RFC 8289, 2018.  
https://www.rfc-editor.org/rfc/rfc8289

CoDel uses a local minimum of packet sojourn time over an interval to detect persistent queueing delay and applies a control law to reduce it. Linux WBT explicitly borrows ideas from CoDel, but storage writeback is not packet dropping: WBT controls writeback queue depth and has to preserve filesystem/writeback semantics.

**Relevance:** Establishes the ancestry of WBT's latency-window feedback approach. It does not directly answer how WBT should classify a mixed-I/O window with insufficient write samples.

### 3.2 FIOS: fairness and read preference for flash I/O

Park and Shen, *FIOS: A Fair, Efficient Flash I/O Scheduler*, USENIX FAST 2012.  
https://www.usenix.org/conference/fast12/fios-fair-efficient-flash-io-scheduler

FIOS studies the read/write performance asymmetry of flash devices and scheduler mechanisms for fairness, parallelism, and read preference.

**Relevance:** Mixed read/write interference and read responsiveness are longstanding storage-systems problems. Our paper cannot claim that protecting reads from writes is itself novel.

### 3.3 FlashFQ: fairness, throttled dispatch, and responsiveness

Shen and Park, *FlashFQ: A Fair Queueing I/O Scheduler for Flash-Based SSDs*, USENIX ATC 2013.  
https://www.usenix.org/conference/atc13/technical-sessions/presentation/shen

FlashFQ uses throttled dispatch to exploit restricted flash parallelism while maintaining fairness and responsiveness.

**Relevance:** Queue-depth/dispatch control has a substantial prior literature. The distinction for this study is the Linux WBT feedback path and its handling of statistically invalid latency windows, not the general idea of throttling I/O.

### 3.4 Regulator: user-defined QoS and read-tail guarantees

Fan et al., *Towards User-Defined SLA in Cloud Flash Storage*, ACM SIGOPS APSys 2021.  
https://doi.org/10.1145/3476886.3477509

Regulator formalizes user-defined storage SLAs, including asymmetric throughput and tail-read-latency requirements, and enforces them through runtime QoS mechanisms.

**Relevance:** Tail-read latency under read/write interference is already a well-established research objective. Our potential contribution must be lower-level and more specific than proposing read-latency protection as a goal.

### 3.5 FastResponse: cross-stack I/O interference

Liu et al., *Towards Low-Latency I/O Services for Mixed Workloads Using Ultra-Low Latency SSDs*, ICS 2022.  
Available paper: https://people.ucsc.edu/~lhu82/Biobibnet/22ICS_FastResponse.pdf

FastResponse attributes interference to interactions across the filesystem, block-device, and CPU scheduling layers, and coordinates those layers to improve latency-sensitive I/O.

**Relevance:** Supports treating the observed reader P99 difference as potentially cross-layer. WBT state alone may not explain the result; instrumentation must include writeback, block requests, and scheduling.

### 3.6 Tail latency and read/write interference inside SSDs

*Trimming the Tail for Deterministic Read Performance in SSDs*, IISWC 2019.  
https://doi.org/10.1109/IISWC47752.2019.9042073

This work studies long-tail read latency and identifies reads waiting behind long-latency writes as an important mechanism in its evaluated SSDs.

**Relevance:** Shows that write-induced read tail latency is not a new phenomenon. Its device-internal mechanism is distinct from the host-side WBT classification policy studied here.

### 3.7 Storage-stack sensitivity to device latency variation

Bai et al., *μScope: Evaluating Storage Stack Robustness Against SSD's Latency Variation*, Journal of Systems Architecture, 2025.  
https://doi.org/10.1016/j.sysarc.2025.103405

This study examines how storage-stack behavior changes under SSD latency variation, including differences between read- and write-intensive workloads.

**Relevance:** Further motivates separating host-controller effects from device/backend variability. It does not directly study WBT's insufficient-sample classification.

## 4. Preliminary synthesis

The literature already covers:
- Read/write interference and read-tail latency.
- Storage QoS and SLA enforcement.
- Fairness and queue-depth/dispatch control.
- Cross-layer sources of I/O latency.
- Feedback controllers based on latency measurements.

The potentially narrower gap is:

> The observable policy consequence of WBT's invalid mixed-window fallback when read completions exist but the write sample count is insufficient, and how alternative fallback classifications alter the controller's state trajectory under sparse-write workloads.

This is a **candidate gap**, not a novelty claim. The current literature search is not exhaustive, and we have not yet searched all Linux block-layer discussions, WBT patches, dissertations, or storage-controller papers for this exact behavior.

## 5. What the current dataset contributes—and does not

The existing five-pair QEMU/KVM study reports:
- A substantial shift in WBT status classifications under the v5 patch.
- Different sampled scale-step trajectories during reader activity.
- Higher reader P99 under v5 in all five pairs.
- A mean paired increase of about 1.76 ms in the run-level mean of six per-reader P99 values.
- A two-sided exact sign-test p-value of 0.0625; the reported parametric 95% interval crosses zero.

This is a bounded negative result from one virtualized workload configuration. It does not establish a general kernel regression, identify a causal mechanism, or show that either controller policy is optimal.

## 6. Implications for the next experiment

A useful follow-up must discriminate policy behavior from side effects and environment noise. At minimum, collect synchronized per-window and per-request evidence:

1. Read and write sample counts for every WBT statistics window.
2. The exact returned latency classification and the reason for it.
3. Scale step, write-depth limits, unknown counter, and timer-window duration.
4. Per-request block issue and completion timestamps, operation type, and device/virtual-device queue occupancy.
5. Writer `pwrite()` and `fsync()` durations with timestamps.
6. Dirty and writeback page counters over time.
7. Reader per-request latency samples, not only aggregate per-reader percentiles.
8. Host and guest CPU scheduling evidence sufficient to quantify virtualization/scheduling effects.

The most informative matrix would vary write pacing and read concurrency while holding the virtual device and guest configuration fixed. Include a control with WBT disabled only if the goal is to separate WBT-mediated behavior from general backend interference.

## 7. Current publication decision

Do not yet position this as a general new feedback-control principle or a broad storage-QoS contribution. The defensible candidate is a focused Linux WBT implementation study with a carefully bounded negative result.

Before deciding on HotOS or another venue:
- Complete a systematic related-work search.
- Verify all relevant code paths against the exact experimental base commit.
- Reconcile the repository's older experiment track so no `wbt_guard` results are mixed into this dataset.
- Decide whether the next diagnostic experiment can be run with sufficient instrumentation and stronger provenance.


## 8. Wording correction for the historical patch description

The preserved patch email says that `LAT_UNKNOWN` makes the controller "preserve the status quo." That phrase is too strong and should not be repeated in the paper. The `LAT_UNKNOWN` path avoids the immediate `LAT_UNKNOWN_WRITES`-triggered `scale_up()`, but the existing consecutive-unknown recovery logic can move a nonzero scale step toward zero. The precise description is:

> The patch prevents the immediate write-only scale-up action for invalid windows containing read samples; such windows instead follow the existing unknown-state handling and recovery path.

The original patch file is retained unchanged as historical evidence. This correction applies to future explanations and manuscript wording.
