# Research Question and Diagnostic Experiment Design

## 1. The more precise problem

The primary result should not be framed as "the patch protects read latency" or "the patch regresses Linux."

The source-level issue is narrower:

1. `stat_sample_valid()` requires at least one read completion and at least three write completions in the statistics window.
2. When the window fails that validity check, the baseline fallback can classify it as `LAT_UNKNOWN_WRITES` if write samples, recent writer wait, or WBT-tracked in-flight writes indicate write activity.
3. `wb_timer_fn()` handles `LAT_UNKNOWN_WRITES` with `scale_up()`, allowing a negative scale step and a larger write-depth limit.
4. The v5 patch requires that there be no read samples before using this write-only classification. Mixed windows with insufficient write samples therefore fall through to `LAT_UNKNOWN`.
5. `LAT_UNKNOWN` does not evaluate the read-latency threshold in that window. It follows the unknown-state recovery path; at scale step zero, this does not create an active read-latency throttle.

The important distinction is that v5 **removes the write-only boost in ambiguous mixed windows**. It does not replace that boost with an active response to elevated read latency. The existing read-latency check is reached only after the sample-validity gate succeeds.

This suggests a better research question:

> How should a latency controller behave when it observes foreground reads but lacks enough write-completion samples to classify the mixed workload confidently?

That question is about the semantics of incomplete feedback, not a claim that the existing Linux policy is incorrect.

## 2. What the current experiment establishes

The five-pair dataset establishes, for this specific QEMU/KVM virtio-SCSI workload:

- The patch changes the status distribution in the intended direction.
- The sampled controller state differs: baseline is predominantly at scale step −3 during reader activity; v5 is predominantly at step 0.
- The mean of six per-reader P99 values is higher under v5 in all five pairs.
- The paired P99 mean increase is about 1.76 ms, but the two-sided sign test is 0.0625 and the reported t interval crosses zero.
- The cause of the P99 difference is not identified.

It does not establish that the queue-depth change caused the P99 difference, that the result generalizes to physical devices, or that the baseline policy is optimal.

## 3. Competing explanations to discriminate

| Hypothesis | What it predicts | Required observation |
|---|---|---|
| Per-write fsync synchronization | Reader tail events align with writer fsync latency or blocked writeback progress | Timestamped pwrite/fsync durations and request-correlated block traces |
| Device/backend contention | Reader outliers overlap with write requests or backend service delays | Block request issue/complete timestamps, operation type, and queue occupancy |
| Dirty/writeback interaction | Dirty or writeback pages evolve differently between baseline and v5 and correlate with stalls | Time-series `nr_dirty`, `nr_writeback`, `nr_dirtied`, `nr_written` |
| WBT feedback semantics | The key difference is the fallback status and scale-step trajectory, independent of a single queue-depth explanation | Per-window read/write sample counts, status, scale step, configured limits |
| Virtualization/scheduling noise | Tail outliers align with host scheduling or emulator pauses and are not stable across matched repeats | Host and guest scheduling/CPU utilization traces, randomized run order, repeated sessions |

These are competing hypotheses, not conclusions. Multiple mechanisms may coexist.

## 4. Minimum diagnostic instrumentation

The next experiment should preserve the original workload first, changing measurement rather than workload semantics.

### Guest-side measurements

Record on a common monotonic clock:

- Every reader request's issue and completion time, reader ID, offset, and result.
- Every writer pwrite and fsync start/end time and return status.
- Every WBT timer event: status, scale step, WBT inflight count.
- Every WBT step transition and the configured normal/background/max limits.
- Per-window read and write sample counts and the read minimum/mean if available.
- Block request issue/complete events, direction, size, device, and timestamps.
- Dirty/writeback counters sampled periodically.

WBT's own `inflight` value must not be described as total device queue depth. Derive device outstanding requests separately from block issue/complete events, and state the exact accounting method.

### Host-side measurements

Record QEMU process CPU utilization and host scheduling pressure. Preserve QEMU version, command line, image hashes, CPU model, memory, and storage backend configuration. Keep the same host and runner operating point within each matched pair.

### Integrity gates

- Fail the run if reader or writer errors occur.
- Verify all expected tracepoints are enabled and non-empty.
- Record run order and randomization seed.
- Preserve raw logs before analysis.
- Hash every raw output and generated binary.
- Separate workload validation from performance analysis.

## 5. Experimental sequence

Avoid a large factorial experiment initially. Use staged comparisons.

### Stage A — reproduce and instrument the original workload

Run baseline and v5 with the original six-reader / one-buffered-writer workload, five or more randomized matched pairs. The only change from the archived study should be the additional instrumentation.

Goal: determine whether P99 outliers overlap with fsync stalls, block request contention, dirty/writeback changes, or host scheduling events.

### Stage B — isolate writer synchronization

Keep the reader workload fixed. Compare:
- 4 KB write followed by fsync (original behavior).
- A small batch of writes followed by fsync.

This changes the workload and must be analyzed as a separate condition. It tests whether per-operation synchronization is a major contributor.

### Stage C — vary write intensity

Keep the readers and device configuration fixed; vary writer pacing around the original 80 ms interval. Include a no-writer control.

Goal: determine whether the observed effect depends on sparse-write cadence and whether there is a threshold at which the WBT sample-validity condition changes.

### Stage D — test external validity

Only after the mechanism is understood, repeat on a physical block device and at least one additional queue configuration. Do not generalize from QEMU/KVM alone.

## 6. Analysis plan

- Use per-request reader latencies to calculate pooled request-level percentiles, while retaining per-reader percentiles as a secondary view.
- Report each run and each matched-pair delta, not only aggregate means.
- Predefine the primary endpoint and analysis before collecting the next dataset.
- Treat the run, not each request or each reader, as the experimental unit for between-kernel inference.
- Use randomized paired order and report the randomization procedure.
- Report uncertainty and effect sizes; do not use a one-sided test after seeing the observed direction.
- Correlate outlier requests with events descriptively first. Correlation alone does not prove a mechanism.

## 7. Publication contribution gate

The study becomes a stronger systems paper only if it can support a general insight beyond this one patch and virtualized workload. A possible contribution is a careful characterization of controller behavior under insufficient mixed-workload evidence, including the tradeoff between write progress and foreground tail latency.

That contribution is not yet demonstrated. It requires:
- a clear related-work comparison;
- evidence across workload intensities and at least one non-virtualized environment;
- measurements that identify or substantially narrow the mechanism;
- an explanation of why the result matters beyond this specific WBT predicate.

Until those gates are met, describe the current work as a bounded negative experimental study and do not present the patch as an improvement.
