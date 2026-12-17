# Preliminary Related-Work Audit — 2026-12-17

This is a preliminary search memo, not a completed systematic literature review. Search coverage is incomplete. The purpose is to identify close prior work and constrain novelty claims before drafting.

## 1. Linux WBT's documented control model

The current upstream `block/blk-wbt.c` describes buffered writeback throttling as loosely based on CoDel. It monitors completion latency in windows, reduces write queue depth when the read-latency target is exceeded, increases depth when latency is acceptable, and handles insufficient statistics through distinct unknown states.

Relevant upstream source:
- https://github.com/torvalds/linux/blob/master/block/blk-wbt.c
- `stat_sample_valid()` requires at least one read sample and at least `RWB_MIN_WRITE_SAMPLES` write samples.
- If the statistics are invalid, `latency_exceeded()` may return `LAT_UNKNOWN_WRITES` when write samples, recent writer wait, or WBT-tracked inflight writes indicate write activity.
- `wb_timer_fn()` calls `scale_up()` for `LAT_UNKNOWN_WRITES`, allowing the scale step to move in the write-throughput-favoring direction.
- `LAT_UNKNOWN` increments an unknown counter and, after the configured threshold, gradually moves a nonzero scale step back toward zero.
- The read minimum-latency comparison is reached only after the sample-validity check succeeds (apart from the separate synchronous-issue latency check earlier in the function).

These details are relevant to the v5 patch. The patch changes the fallback classification for mixed windows with insufficient write samples; it does not add a new read-latency estimator or a new active throttling response for such windows.

## 2. Closely related current Linux discussion

A Linux block mailing-list post dated 2026-12-01, titled "[PATCH v1] blk-wbt: limit wb_recent_wait() boost under reads and throttling", discusses another WBT interaction between write progress and read latency:
- https://lkml.rescloud.iu.edu/2612.0/02136.html

The proposal argues that `wb_recent_wait()` can cause `get_limit()` to select `max_depth` under sustained buffered writes, overriding background/normal writeback limits even when reads compete or WBT is actively throttling. It proposes suppressing the boost while actively throttling and limiting the boost under competing reads.

The post reports KVM/NVMe measurements for its own proposed change. Those measurements and its patch are separate from this repository's v5 classification change and must not be combined with the current dataset.

Why it matters:
- It is contemporaneous evidence that WBT's interaction between writeback progress, read latency, and controller feedback is an active engineering concern.
- It weakens any broad novelty claim such as "we are the first to identify a WBT write-boost/read-latency interaction."
- It does not appear, from the available post summary, to study the same `stat_sample_valid()` / `LAT_UNKNOWN_WRITES` fallback condition or the same sparse-write experiment. That distinction must be checked against the full patch and discussion before making a narrower novelty claim.

## 3. CoDel relationship

The WBT source itself describes the design as loosely based on CoDel. This establishes a design lineage, not equivalence: WBT operates in the block layer and controls writeback admission/queue depth rather than dropping network packets.

A paper framing WBT as a latency-feedback controller should explain this lineage and focus on the differences in measurement windows, sample validity, actuation, and storage workload behavior. Do not claim that the current experiment is a new general theory of feedback control.

## 4. Preliminary gap statement — deliberately conservative

The current evidence supports investigating a specific Linux WBT policy edge case: when the controller sees read activity but does not collect the minimum number of write completions required for a valid mixed-workload latency estimate, its fallback classification can still take a write-throughput-favoring path.

The current five-pair experiment evaluates one narrow reclassification of that path under one QEMU/KVM virtio-SCSI workload. It does not yet establish:
- a general failure of WBT;
- a new general solution to sparse or incomplete feedback;
- a causal explanation for the measured reader P99 increase;
- novelty relative to all prior WBT, storage QoS, or feedback-control research.

A defensible possible contribution, pending further work, is an empirical characterization of this specific fallback-policy interaction and its tradeoffs under sparse writes with concurrent reads.

## 5. Required follow-up literature review

Before asserting novelty, review:
1. The full December 2026 LKML patch, follow-up discussion, and any resulting commits.
2. WBT design history and prior Linux block-layer discussions involving `LAT_UNKNOWN_WRITES`, `wb_recent_wait()`, `scale_step`, `stat_sample_valid()`, and `RWB_MIN_WRITE_SAMPLES`.
3. Storage QoS and mixed read/write tail-latency work, including device-level and host-level controllers.
4. CoDel and related feedback-control approaches, only to establish conceptual lineage and distinguish the storage-specific control problem.
5. Work on sparse observations, noisy measurements, and controller behavior under insufficient feedback, prioritizing storage systems rather than making a broad cross-domain novelty claim.

## 6. Publication decision

Do not draft an abstract claiming novelty yet. First establish whether the December 2026 discussion or earlier work already covers the same sample-validity fallback. Then decide whether the paper's contribution is:
- a narrow empirical case study;
- a broader WBT characterization supported by additional experiments; or
- not sufficiently novel for HotOS.

The current dataset remains useful as a bounded negative result regardless of that decision.
