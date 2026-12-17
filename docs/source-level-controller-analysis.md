# Source-Level WBT Controller Analysis

**Target revision:** Microsoft WSL2 Linux kernel source commit  
`a07f9ea8a99139913acbcc1c160b132cb2a49c81`

**Files examined at that exact revision:**
- `block/blk-wbt.c`
- `block/blk-rq-qos.c`
- `include/trace/events/wbt.h`

**Scope:** This is a source-level analysis of the historical base revision and the preserved v5 patch. It is not proof that the original benchmark guest booted binaries built from these exact sources.

## 1. Executive conclusion

WBT's normal mixed-workload feedback path is gated by a sample-validity heuristic: at least one read completion and at least three write completions must be present in the statistics window. If that condition is not met, WBT does not evaluate the normal read-latency minimum for that window, except for the separate outstanding synchronous-read timeout check performed earlier.

The baseline fallback can classify an invalid window as `LAT_UNKNOWN_WRITES` based on any of three signals:
- at least one write completion sample;
- a recent `balance_dirty_pages()` wait, remembered for approximately one second;
- WBT-accounted tracked write/discard requests currently in flight.

The timer handler maps `LAT_UNKNOWN_WRITES` to `scale_up()`. In this implementation, that means decrementing `scale_step` and allowing a larger writeback queue-depth limit. It is a throughput-oriented boost, not a read-latency throttle.

The v5 patch adds a no-read-sample guard to this fallback. When read samples exist but the mixed sample is invalid, the state becomes `LAT_UNKNOWN`. This removes the immediate write-depth boost for that window. It does not run the normal read-latency check, actively throttle writes, or permanently freeze the controller.

This means the patch changes the controller's treatment of ambiguous windows. It does not fix a demonstrated failure of the latency feedback loop.

## 2. Controller inputs and observation window

At this revision:
- Default statistics window: 100 ms (`RWB_WINDOW_NSEC`).
- Minimum write samples for a valid mixed window: 3 (`RWB_MIN_WRITE_SAMPLES`).
- Minimum read samples: 1.
- Unknown-window recovery threshold: 5 consecutive unknown windows (`RWB_UNKNOWN_BUMP`).
- Default WBT depth parameter: 16, subsequently bounded by the block queue depth.
- Default latency target: 2 ms for non-rotational queues and 75 ms for rotational queues. The experiment overrides the target to 150 µs.

The three-write requirement is an engineering heuristic. The source comment says write samples are needed to infer that writes are impacting the read path rather than observing a lone read on a device in a low-power state. The code does not derive the threshold from a statistical confidence interval, and the source does not document an empirical derivation for the value three.

The sample counts are completion samples in the block statistics window. They are not the number of application write syscalls, fsync calls, dirty pages, or requests currently queued at the device.

## 3. The classification decision

The relevant logic in `latency_exceeded()` executes in this order:

1. Compute the age of the stored synchronous read issue, if one is being tracked.
2. If that age exceeds the current monitoring window, return `LAT_EXCEEDED`.
3. Otherwise, if that age exceeds the latency target and there were no read samples in the window, return `LAT_EXCEEDED`.
4. Check `stat_sample_valid()`: at least one read sample and at least three write samples.
5. If invalid, baseline returns `LAT_UNKNOWN_WRITES` if any write sample exists, `wb_recent_wait()` is true, or WBT-tracked inflight count is nonzero. Otherwise it returns `LAT_UNKNOWN`.
6. Only after the validity gate succeeds does the function compare the minimum read completion latency against `min_lat_nsec`. If the minimum exceeds the target, it returns `LAT_EXCEEDED`; otherwise it returns `LAT_OK`.

Important consequence: for an invalid mixed window, the normal read-latency minimum is not evaluated. The earlier outstanding-sync-read age check is a separate exception and should not be conflated with the regular sample-based check.

The baseline fallback condition is an OR across three signals. In particular, `wb_recent_wait()` is not confined to the current 100 ms window: it checks whether the backing device's `last_bdp_sleep` timestamp is within roughly one second. Thus, the classification is not proof that only writes occurred in the current statistics window. It is an inference that writeback activity is relevant based on recent or current signals.

The source comment describes the fallback as a no-read/write-mix case, but the predicate itself does not require the absence of read samples. That mismatch is the narrow code path investigated by v5.

## 4. Timer state transitions

The timer handler maps classification to controller action:

| Classification | Action | Effect on `scale_step` |
|---|---|---|
| `LAT_EXCEEDED` | `scale_down(rwb, true)` | Increases step; if currently negative, hard-throttle resets it to zero |
| `LAT_OK` | `scale_up(rwb)` | Decreases step |
| `LAT_UNKNOWN_WRITES` | `scale_up(rwb)` | Decreases step; can go negative |
| `LAT_UNKNOWN` | Increment unknown counter; after 5 consecutive windows, move one step toward zero | Positive step moves down toward zero; negative step moves up toward zero; zero remains zero |

The helper names can be misleading unless read alongside `rq_depth_calc_max_depth()`:
- `scale_up()` means increasing the allowed write depth / write performance.
- `scale_down()` means reducing the allowed write depth / throttling more.
- A negative `scale_step` is a throughput boost state.
- A positive `scale_step` is a throttled state.
- Step zero is the default state.

For a queue depth greater than one, the maximum allowed depth is based on:

- Step 0: `min(default_depth, queue_depth)`
- Positive step: `1 + ((depth - 1) >> step)`, approximately halving the allowed depth per step.
- Negative step: `1 + ((depth - 1) << -step)`, capped at 75% of the hardware-reported queue depth.

The actual configured limits are then derived from that maximum: normal writeback is roughly half, and background writeback roughly one quarter, subject to special cases.

Therefore, the baseline's repeated `LAT_UNKNOWN_WRITES` decisions can move it from step zero into negative steps and increase writeback concurrency. The v5 classification sends those mixed invalid windows to the unknown path, which does not immediately change the depth at step zero. If the controller is already negative, five consecutive unknown windows move it one step back toward zero.

## 5. Monitoring-window adaptation

The timer window changes only for positive scale steps:
- At step zero or below, the normal 100 ms window is retained.
- At positive steps, the window is shortened approximately in proportion to (1 / \sqrt{step + 1}).

This creates an interaction between latency response and observation frequency: after WBT detects a latency violation and throttles, it observes more frequently. Negative throughput-boost states retain the default window.

This matters for interpreting event counts: one should not assume every timer event represents the same wall-clock duration if the controller enters positive steps.

## 6. What WBT actually throttles

The WBT hook classifies reads separately from tracked writeback operations:
- Reads receive the `WBT_READ` flag. WBT updates read issue/completion timestamps for activity detection and synchronous-read tracking; it does not use this hook to throttle reads.
- Buffered writes and discards can be tracked and throttled through the request-QoS wait path.
- Synchronous/priority writeback and other flagged cases can receive different limits.
- Direct-I/O writes marked with the relevant synchronous/idle flags can bypass WBT throttling.

WBT therefore controls selected writeback submissions, not all I/O at the device. Its `inflight` value is the WBT-accounted wait/inflight counter across its own classes. It is not a general measurement of the device's total hardware queue occupancy.

The `wbt_timer` tracepoint records this WBT-accounted inflight value. It cannot establish that the virtio-SCSI device queue was idle or had a queue depth of one. A separate block-layer request issue/complete trace is needed for that.

## 7. The v5 patch's exact semantic change

The patch changes the fallback from:

```c
if (stat[WRITE].nr_samples || wb_recent_wait(rwb) ||
    wbt_inflight(rwb))
        return LAT_UNKNOWN_WRITES;
```

to:

```c
if (!stat[READ].nr_samples &&
    (stat[WRITE].nr_samples || wb_recent_wait(rwb) ||
     wbt_inflight(rwb)))
        return LAT_UNKNOWN_WRITES;
```

Its effect is limited to invalid windows:
- No read samples + write evidence: still `LAT_UNKNOWN_WRITES`.
- Read samples + fewer than three write samples: now `LAT_UNKNOWN`.
- Valid mixed sample (at least one read and at least three writes): unchanged normal read-latency evaluation.
- A synchronous read issue older than the window: the earlier `LAT_EXCEEDED` path remains unchanged.

The patch is not a general read-protection mechanism. It changes the fallback classification and consequently the controller's response to a subset of windows.

## 8. What the historical benchmark can and cannot show

The archived study reports:
- Baseline active-window controller state predominantly at step -3.
- v5 active-window state predominantly at step 0, with a short step-1 excursion in one repetition.
- Higher reader P99 in all five v5 pairs.
- Mean paired increase of approximately 1.76 ms in the run-level mean of six per-reader P99 values.
- Two-sided exact sign-test p = 0.0625; the parametric 95% interval crosses zero.
- Writer operation counts were broadly similar.
- WBT timer-trace inflight did not exceed one in the sampled active interval.

These facts establish that the classification and sampled controller state differed. They do not establish that the configured write-depth ceiling was reached by actual device requests, that actual device queue occupancy differed, or that the scale-step difference caused the reader P99 difference.

A particularly important measurement mismatch: the benchmark reports reader P50/P90/P99, while WBT's ordinary valid-window trigger compares the minimum read completion latency against its target. Application-level P99 is not the feedback variable WBT uses. We cannot infer the WBT decision directly from the application's P99.

The fact that WBT-accounted inflight was at most one in the trace also weakens any simple explanation that the different depth ceiling necessarily produced a large difference in concurrent write requests. It does not eliminate effects from writeback timing, fsync synchronization, dirty-page state, backend scheduling, or virtualization.

The higher v5 P99 is therefore a measured association in this five-pair workload, not a demonstrated causal regression from the patch.

## 9. Main hypotheses and discriminating evidence

| Hypothesis | Evidence needed |
|---|---|
| Greater baseline write concurrency changes backend interference | Per-request block issue/complete events, operation type, queue occupancy, request latency |
| Baseline's higher write depth improves writeback progress and reduces later synchronization stalls | Timestamped writer write/fsync durations, dirty/writeback counters, writeback completion timeline |
| v5 changes timing without materially changing concurrency | Fine-grained event timelines and matched repetitions |
| Guest/host scheduling noise dominates | Host and guest CPU scheduling traces, vCPU steal/run delay, repeated randomized order |
| WBT's feedback variable does not capture application tail behavior | Correlate WBT per-window read minimum with per-request reader latency distributions |

## 10. Minimum diagnostic experiment

Do not change the controller algorithm again yet. First instrument the existing baseline and v5 implementations identically.

For each WBT timer window, record:
- window start/end timestamps and actual window length;
- read/write sample counts and min/mean/max latency;
- returned status and exact reason for fallback;
- `unknown_cnt`, `scale_step`, `scaled_max`, `max_depth`, `wb_normal`, `wb_background`;
- WBT-accounted inflight split by class;
- outstanding sync-read age and whether it caused `LAT_EXCEEDED`.

At the block layer, capture per-request issue and completion timestamps, operation, device, sector/length, and queue depth or in-flight request count at the relevant layer. At the application layer, record per-request read latency and write/fsync timing. Sample dirty/writeback counters throughout the run. Record host scheduling and guest CPU behavior sufficiently to assess VM noise.

Run conditions should include:
1. Reads only.
2. Sparse buffered writes only.
3. Mixed reads and writes with fewer than three write completions per WBT window.
4. Mixed reads and writes with at least three write completions per window.
5. A write-pacing sweep across the sample threshold.
6. A control with WBT disabled, if the goal is to separate WBT-mediated effects from backend interference.

Randomize or alternate baseline/v5 run order, use more than five pairs, predeclare primary outcomes, and retain raw per-request observations. Report both the WBT feedback metric and application-level tail latency; do not substitute one for the other.

## 11. Research judgement

The strongest defensible contribution at present is an implementation-level characterization of WBT's invalid-window fallback under sparse-write mixed workloads, accompanied by a negative optimization result.

The current evidence does not support:
- a general Linux WBT bug claim;
- a claim that the three-sample threshold is statistically invalid;
- a claim that v5 protects reads;
- a causal explanation for the observed P99 increase;
- a general feedback-control principle;
- a HotOS-level novelty claim without broader validation.

The next substantive work is diagnostic instrumentation and a better-controlled experiment. Further patch variants before this experiment would confound the research.


## 12. Timer re-arming and observation lifetime

The timer callback re-arms statistics collection only when the current scale step is nonzero or WBT-accounted requests remain in flight.

This has two implications:
- A negative baseline state can keep the timer active even after the current WBT-accounted inflight count reaches zero, because the nonzero scale step itself keeps the callback armed.
- At step zero, if no WBT-accounted requests remain in flight, the timer is not re-armed by this callback. A later throttled write can activate it again through the wait path.

Consequently, controller-state trajectories and trace-event counts are partly shaped by timer lifetime. Comparing raw counts of timer events without accounting for actual window duration and re-arm conditions can be misleading. The diagnostic instrumentation should record activation, deactivation, and each actual window boundary.


## 13. Existing tracepoint coverage is asymmetric

The trace definitions at the target revision expose:
- `wbt_timer`: classification status, scale step, WBT-accounted inflight count;
- `wbt_step`: scale step, current window, background/normal/max limits;
- `wbt_stat`: read/write min/mean/max and sample counts;
- `wbt_lat`: a latency value used for a trigger.

However, `wbt_stat` is not emitted unconditionally for every timer window. In the examined implementation it is emitted on a latency-exceeded path, or when the current scale step is nonzero. A v5 run remaining at step zero can therefore have less `wbt_stat` visibility than a baseline run that has moved to a negative step. This is an instrumentation-selection effect, not evidence that v5 had no read/write samples.

The existing `wbt_timer` event does not include read/write sample counts or the reason the invalid-window fallback was selected. A fair baseline/v5 comparison needs an identical added tracepoint or equivalent instrumentation that records every timer decision and all decision inputs, independent of the current scale step.
