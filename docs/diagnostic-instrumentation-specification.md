# Diagnostic Instrumentation Specification

**Status:** Design only. No kernel instrumentation patch has been applied.
**Target source:** Microsoft WSL2 Linux kernel base commit `a07f9ea8a99139913acbcc1c160b132cb2a49c81`, with the v5 change applied separately for the patched build.
**Purpose:** Explain the observed difference in application-level reader tail latency without assuming that the WBT controller caused it.

## 1. Research question

The existing five-pair experiment found higher run-level reader P99 under v5 in all five pairs (mean paired delta approximately +1.76 ms), while writer OPS and reader P50/P90 were broadly similar. This is an association in one QEMU/KVM workload, not proof of a causal regression.

The diagnostic experiment must distinguish three layers:

1. **Controller policy:** What inputs did WBT observe, which branch/status did it choose, and how did its internal state and write-depth limits change?
2. **Actual block I/O:** What requests were issued and completed, with what concurrency and latency at the guest block device and, where observable, the host backend?
3. **Application outcome:** Which reader requests experienced tail latency, and how did writer `pwrite()` and `fsync()` timing align with those requests?

A change at one layer must not be inferred from a measurement at another.

## 2. Source locations to instrument

All instrumentation must be rebased and reviewed against the exact target source commit before implementation. Do not assume function line numbers from a different kernel revision.

### 2.1 WBT decision inputs and result

**File:** `block/blk-wbt.c`
**Function:** `latency_exceeded()`

Emit one record for every invocation, including windows that do not emit the existing `wbt_stat` tracepoint.

Capture:

- run ID, kernel variant, device identifier, monotonic timestamp, window start/end and duration;
- read and write sample counts;
- read and write minimum, mean and maximum completion latency, with explicit units;
- synchronous-read issue age used by the early timeout checks;
- whether the recent `balance_dirty_pages()` wait condition is active;
- WBT-accounted in-flight count, plus any available class breakdown;
- sample-validity result;
- exact decision branch/reason and returned status.

Use a stable reason enum rather than inferring the branch later. At minimum distinguish:

- synchronous-read age exceeded current window;
- synchronous-read age exceeded target with no read samples;
- mixed-window sample validation failed;
- invalid-window fallback due to write samples;
- invalid-window fallback due to recent dirty-page wait;
- invalid-window fallback due to WBT in-flight requests;
- valid-window read minimum exceeded target;
- valid-window read minimum within target.

Record the individual predicates as well as the selected reason. Multiple fallback predicates may be true simultaneously; preserve that fact.

### 2.2 Timer decision and state transition

**File:** `block/blk-wbt.c`
**Function:** `wb_timer_fn()`

Emit one record per timer callback, before and after the decision is applied.

Capture:

- callback timestamp and elapsed window duration;
- status returned by `latency_exceeded()`;
- `scale_step` before and after;
- unknown-window counter before and after;
- timer active/rearm decision and reason;
- WBT-accounted in-flight count;
- current monitoring-window duration;
- write-depth limits before and after the callback.

This event must be emitted for every callback, including `LAT_UNKNOWN`, `LAT_UNKNOWN_WRITES`, and `LAT_OK` paths. Existing tracepoint coverage is not sufficient for this purpose because `wbt_stat` is not emitted uniformly across all windows.

### 2.3 Depth calculation and scaling

**Files:** `block/blk-rq-qos.c` and `block/blk-wbt.c`
**Functions:** `scale_up()`, `scale_down()`, and `rq_depth_calc_max_depth()` (verify exact ownership and call sites in the target revision).

At each state transition, capture:

- old and new `scale_step`;
- queue-depth input used by the calculation;
- calculated maximum depth;
- normal and background write limits;
- scaled maximum, if distinct;
- whether a hard-throttle path or a special-case path was taken.

Also emit a periodic snapshot of the calculated limits even when the step does not change. A state value alone does not prove that the controller reached or saturated the corresponding limit.

### 2.4 WBT request accounting and waits

Instrument the exact target-revision sites that increment/decrement WBT in-flight accounting and record WBT wait entry/exit. Identify the request class at each event.

Required fields:

- timestamp, device, request identity suitable for matching within one run;
- operation and request class;
- in-flight count before/after;
- whether the request is counted by WBT;
- wait start/end and wait duration;
- whether the request is eligible for WBT throttling or follows a bypass path.

Do not label WBT in-flight as device queue depth. It is only the number of requests tracked by WBT's accounting. Do not aggregate distinct request classes unless the source confirms that they share the same accounting path.

## 3. Block-layer and host-side observations

Use existing block tracepoints where possible rather than adding high-frequency printk logging.

### Guest block device

Collect per-request issue and completion events (for example, the target kernel's `block_rq_issue` and `block_rq_complete` tracepoints) with:

- monotonic timestamp;
- device major/minor and device name;
- request identity, operation, sector, byte count and flags;
- issue-to-completion latency;
- observable queue/in-flight occupancy.

Validate tracepoint field definitions against the exact kernel's trace-event format files. Account for request merging, splitting, requeueing and partial completions; do not assume one application I/O maps one-to-one to one block request.

### QEMU/KVM host backend

Where practical, collect host-side block issue/completion events for the backing image and vCPU scheduling data. Record the mapping between guest device and host backing device explicitly.

Guest and host timestamps must use a documented clock-correlation method. If clocks cannot be correlated reliably, analyze each timeline separately rather than subtracting timestamps across clock domains.

Report guest-visible request latency separately from host backend service time. A guest virtual-device request is not automatically equivalent to a physical-device request.

## 4. Application-level measurements

Preserve request-level observations rather than only per-reader percentiles.

For each reader request, record:

- run ID, reader ID, request sequence number;
- issue and completion timestamps from a monotonic clock;
- operation, offset and size;
- observed latency and completion/error status.

For the writer, record:

- each buffered write timestamp, offset and size;
- each `fsync()` start/end timestamp and duration;
- writer operation rate over fixed intervals;
- write and synchronization errors.

Compute application P50/P90/P99 from the raw request-level observations. Also preserve per-reader distributions. Do not call an arithmetic mean of six reader-specific P99s a pooled P99; if retained for continuity, label it explicitly as the mean of per-reader P99 values.

Correlate slow reader requests with WBT windows, writer `fsync()` intervals, guest block requests and host events. Correlation is diagnostic evidence, not by itself proof of causation.

## 5. Dirty-page and scheduler context

Sample guest dirty/writeback counters at a fixed cadence and record the sampling interval. Prefer kernel counters such as the relevant `/proc/vmstat` dirty/writeback fields, with exact field names and units captured in the run manifest.

Collect CPU utilization, vCPU scheduling delay and host contention indicators where feasible. These are controls for virtualization and scheduling effects, not substitutes for block-layer measurements.

Do not claim a dirty-page or scheduler mechanism unless the corresponding time series shows the proposed sequence and it repeats across runs.

## 6. Required event schema

Use a versioned structured format (JSON Lines or a binary trace format with a documented decoder). A WBT decision record should contain at least:

| Field | Meaning |
|---|---|
| `schema_version` | Event schema version |
| `run_id` | Unique run identifier |
| `variant` | Baseline or v5 |
| `kernel_commit` | Exact source commit |
| `patch_sha256` | Patch digest, or explicit null for baseline |
| `device` | WBT device identity |
| `timestamp_ns` | Monotonic timestamp |
| `window_start_ns`, `window_end_ns` | Window boundaries |
| `read_samples`, `write_samples` | Completion sample counts |
| `read_min_us`, `read_mean_us`, `read_max_us` | Read completion statistics |
| `write_min_us`, `write_mean_us`, `write_max_us` | Write completion statistics |
| `sync_read_age_ns` | Synchronous-read issue age, nullable if unavailable |
| `recent_bdp_wait` | Recent dirty-page wait predicate |
| `wbt_inflight` | WBT-accounted in-flight count |
| `sample_valid` | Result of sample validation |
| `decision_reason` | Explicit branch reason |
| `status` | Returned WBT status |
| `unknown_count_before`, `unknown_count_after` | Unknown-window counter |
| `scale_step_before`, `scale_step_after` | Controller state |
| `max_depth`, `wb_normal`, `wb_background` | Calculated limits |
| `window_duration_ns` | Monitoring interval |

Use null for unavailable values; do not encode missing data as zero. Store the complete run manifest separately, including workload parameters, VM configuration, device mapping, tracing configuration, CPU allocation, kernel configuration, build identity, and raw artifact hashes.

## 7. Workload matrix

Run the same instrumented baseline and v5 kernels under the following cases:

1. Reads only.
2. Sparse buffered writes only.
3. Mixed workload with fewer than three write completions in a WBT statistics window.
4. Mixed workload with at least three write completions in a WBT statistics window.
5. A writer pacing sweep around the observed sample-count boundary.
6. WBT-disabled mixed-I/O control, if the kernel and device support a valid comparable configuration.

The central contrast is not simply “sparse” versus “busy.” It is whether the same window contains read samples while failing the write-sample threshold, and how the two implementations handle that exact state.

Keep reader load and device image state controlled. Randomize baseline/v5 order within matched pairs, use more than five pairs, and record all exclusions before looking at outcome differences. Predeclare one primary application outcome and one primary controller outcome.

## 8. Primary outcomes and analysis

Recommended primary outcomes:

- **Application:** pooled request-level reader P99 latency, with per-reader distributions reported as secondary outcomes.
- **Controller:** per-window status and `scale_step` trajectory, stratified by sample-validity class.

Required secondary outcomes:

- reader P50/P90/P99 and maximum;
- WBT read-minimum latency per window;
- actual guest block request concurrency and latency;
- writer throughput and `fsync()` latency distribution;
- dirty/writeback trajectory;
- host backend and vCPU scheduling observations.

Use paired run-level comparisons with confidence intervals. Preserve per-run results and avoid treating individual I/Os as independent experimental replicates. Report effect sizes and uncertainty; do not rely only on a p-value.

## 9. Diagnostic questions this design must answer

1. Does baseline actually reach its calculated write-depth ceiling, or is the observed negative `scale_step` only a policy state?
2. Does v5 change actual guest block request concurrency, or only WBT's internal ceiling?
3. Are differences in reader tail latency temporally aligned with writer `fsync()` stalls, writeback bursts, or host scheduling delays?
4. Does the v5 P99 association persist with randomized run order and a larger number of matched pairs?
5. How often does WBT's minimum-read-latency feedback metric exceed its target when application-level reader tails are high?
6. Does the sample-count boundary itself explain a repeatable state-transition difference?

## 10. Instrumentation quality and overhead controls

- Prefer tracepoints or low-overhead per-CPU buffers; avoid synchronous printk in hot paths.
- Use the same instrumentation in baseline and v5 builds.
- Record dropped-event counters and tracing buffer sizes.
- Run an uninstrumented control to estimate instrumentation overhead.
- Verify event ordering and request matching with a short synthetic test before collecting benchmark data.
- Check that trace collection does not materially change throughput, latency, or timer behavior.
- Retain raw traces, decoder version, scripts, manifests and checksums.
- Confirm that every timer callback has exactly one decision record; reconcile WBT accounting increments/decrements; document any unmatched requests.
- Validate that all timestamps use the same clock within each analysis and document cross-host clock limitations.

## 11. Provenance gate

The historical benchmark binaries and build artifacts are unavailable. The historical logs identify a kernel version/build string, but do not authenticate the exact binary or prove that the v5 patch shown in this repository was the precise source used to build it.

Therefore, the diagnostic experiment must use newly built kernels from recorded source commits and preserve:

- full source commit IDs and patch files;
- patch SHA-256;
- kernel `.config`;
- compiler and linker versions;
- build command and environment;
- `bzImage`, `vmlinux` and module hashes;
- booted kernel identity captured from the running VM;
- VM image and QEMU command line.

This provenance gate applies to the new diagnostic experiment. It does not retroactively repair the provenance limits of the historical data.

## 12. Implementation order

1. Re-check the target source revision and map every instrumentation point to exact functions and trace-event formats.
2. Implement only the WBT decision/state events first.
3. Validate event completeness and measure instrumentation overhead.
4. Add guest block request tracing and application request-level logging.
5. Add host/QEMU and dirty-page context if the first-stage data leaves ambiguity.
6. Run the workload matrix with randomized matched pairs.
7. Analyze controller state, actual I/O concurrency and application latency as separate layers.

**No new optimization patch is proposed by this specification.** The next code change should be an observability-only patch, reviewed for overhead and semantic correctness before any new performance claim is made.


## 13. Exact-base source map (commit `a07f9ea8a99139913acbcc1c160b132cb2a49c81`)

The following locations were checked in the pinned source revision. Line numbers are navigation aids for this exact revision, not stable identifiers across kernel versions.

| Location | Function / event | Instrumentation purpose |
|---|---|---|
| `block/blk-wbt.c:304` | `latency_exceeded()` | Capture sync-age checks, sample validity, fallback predicates, read-minimum comparison and branch reason. |
| `block/blk-wbt.c:379-399` | `scale_up()`, `scale_down()` | Capture state transition, whether scaling was rejected, recalculated limits and wakeups. |
| `block/blk-wbt.c:402-419` | `rwb_arm_timer()` | Capture window calculation and timer activation. |
| `block/blk-wbt.c:422-474` | `wb_timer_fn()` | Capture every timer callback, status, state before/after, unknown counter and rearm decision. |
| `block/blk-wbt.c:487` | `wbt_update_limits()` | Capture initialization or explicit reset of scale state and calculated limits. |
| `block/blk-wbt.c:585-604` | `__wbt_wait()` | Capture the WBT wait path and the selected accounting class. |
| `block/blk-wbt.c:647-662` | `wbt_wait()` | Capture read issue timestamping, non-throttled paths and timer activation after a tracked wait. |
| `block/blk-wbt.c:665-670` | `wbt_track()` | Capture WBT flags attached to requests. |
| `block/blk-wbt.c:229-263` | `__wbt_done()`, `wbt_done()` | Capture WBT accounting completion and decrement path. |
| `block/blk-wbt.c:600-635` | `wbt_should_throttle()`, `bio_to_wbt_flags()` | Capture which bio classes are tracked, read-observed, throttled or bypassed. |
| `block/blk-rq-qos.c:110-153` | `rq_depth_calc_max_depth()` | Capture queue-depth input, scale formula, cap and resulting maximum. |
| `block/blk-rq-qos.c:158-172` | `rq_depth_scale_up()` | Capture scale-up rejection at `scaled_max` and the new maximum. |
| `block/blk-rq-qos.c:177-197` | `rq_depth_scale_down()` | Capture minimum-depth rejection and hard-throttle reset behavior. |
| `include/trace/events/wbt.h:15` | `wbt_stat` | Existing read/write sample statistics; emission is conditional in `latency_exceeded()`. |
| `include/trace/events/wbt.h:89` | `wbt_step` | Existing step/window/background/normal/max limits; emitted on successful scale changes. |
| `include/trace/events/wbt.h:129` | `wbt_timer` | Existing status/step/aggregate WBT in-flight event; emitted once per active timer callback. |

### Source-level corrections for implementation

- `wbt_inflight()` sums the per-class `rq_wait[].inflight` counters. The existing `wbt_timer` event exposes only that aggregate. Instrument each counter separately and record the enum/class mapping from the target revision; do not infer class names from array indices without verifying the header definitions.
- `bio_to_wbt_flags()` distinguishes reads from tracked write/discard classes. `wbt_should_throttle()` explicitly excludes synchronous idle writes (the `WRITE_ODIRECT` path described by the source comment). Record these paths so application writes are not assumed to be WBT-throttled.
- `wbt_track()` attaches flags to a request, while `wbt_done()` removes WBT accounting at completion. Instrument both request lifecycle points and the wait callbacks; a single aggregate in-flight sample cannot identify which class or request caused the count.
- `rwb_arm_timer()` computes the monitoring window and activates the callback. The callback rearms only when `scale_step` is nonzero or the captured aggregate WBT in-flight count is nonzero. Record timer activation and deactivation, not just callback events.
- The existing `wbt_stat` event definition has sample counts and min/mean/max fields, but the call sites do not emit it on every timer window. Its trace coverage is therefore asymmetric between controller states.
- The existing `wbt_timer` event is emitted after `latency_exceeded()` returns but before the switch changes controller state. It contains the pre-transition step and aggregate inflight value, not the post-transition state or resulting depth limits.
- The block trace events in `include/trace/events/block.h` include `block_rq_insert`, `block_rq_issue`, `block_rq_requeue` and `block_rq_complete`. Their common fields are device, sector, sector count, operation flags and (for issue-class events) byte count and task name. The completion event is a separate event class and reports the completed byte count and error.
- These stock block trace events do **not** expose a stable request identifier shared by issue and completion, nor a direct queue-depth value. A sector/op/time matching heuristic can be ambiguous when identical or overlapping requests exist, and completion can be partial. If exact request-level issue-to-completion matching is required, add a low-overhead custom event with a per-request correlation cookie and explicit partial-completion handling. Derive observed concurrency by replaying issue/completion lifecycle events only after validating that the event stream is complete.
- The stock block tracepoints describe the guest block layer when collected inside the VM. They do not expose the host QEMU backend's physical request lifecycle; host-side tracing must be collected separately and mapped to the guest backing image.

### Minimum viable first instrumentation patch

The first patch should touch only the WBT path and emit a versioned decision event from `wb_timer_fn()` after collecting all decision inputs but before applying the status switch. It should also emit a transition event from the successful and rejected scaling paths, plus per-class accounting and timer arm events. Avoid adding block request tracing to the same first patch: validate event completeness and overhead in isolation before introducing the higher-volume block event stream.


## 14. Additional admission-limit instrumentation required by adjacent WBT work

The related-work review identified a December 2026 Linux block mailing-list proposal concerning `wb_recent_wait()` in the writeback admission path. This makes it insufficient to instrument only `latency_exceeded()` and the timer state machine.

On the pinned base revision, also instrument:

| Exact location | Function | Required observation |
|---|---|---|
| `block/blk-wbt.c:166-173` | `wb_recent_wait()` | Predicate result, current jiffies, `last_bdp_sleep`, and age of the most recent dirty-throttle wait. |
| `block/blk-wbt.c:196-227` | `wbt_rqw_done()` | Per-class inflight decrement, selected wakeup limit, and whether waiters are woken. |
| `block/blk-wbt.c:534-560` | `get_limit()` | Exact selected admission limit and all predicates that selected it: request flags, recent dirty wait, `current_is_kswapd()`, `close_io()`, background status, and current WBT depth state. |
| `block/blk-wbt.c:566-580` | `wbt_inflight_cb()`, `wbt_cleanup_cb()` | Admission attempt, configured limit, observed inflight before/after, and cleanup/wakeup path. |

For every admission decision, record both the *requested limit* and the *actual inflight count* used by `rq_wait_inc_below()`. Do not infer that the configured limit was reached merely because it was selected.

The historical base uses `wb_recent_wait()` directly in `get_limit()` and `wbt_rqw_done()`. Therefore, for the historical baseline/v5 comparison, capture these exact paths as they existed in the pinned base; do not silently backport the December 2026 mailing-list proposal into the experiment. If evaluating that proposal, make it a separate kernel variant and a separately pre-registered experiment.

This addition changes the minimum viable observability patch: WBT decision/state events alone are no longer enough to explain effective writeback pressure. The first instrumentation patch should include low-overhead events for (1) latency classification and timer state, and (2) admission/wakeup limit selection. Keep block request tracing as a later stage.


## 15. Exact-base admission-path findings

A source-level review of the pinned base commit confirms that the admission path is directly relevant to the benchmark's buffered-write workload, but it does **not** establish which limit was selected in the historical runs.

### 15.1 What the source does

- `wbt_should_throttle()` tracks `REQ_OP_WRITE` bios except the special `REQ_SYNC | REQ_IDLE` path; discard bios are also tracked.
- `bio_to_wbt_flags()` returns `WBT_READ` for reads, but does not count reads in the writeback admission counter. Tracked writes enter `__wbt_wait()` and are admitted through `wbt_inflight_cb()`.
- `get_limit()` selects `max_depth` when any of these are true: `REQ_HIPRIO` (defined here as `REQ_SYNC | REQ_META | REQ_PRIO`), `wb_recent_wait()`, or `current_is_kswapd()`.
- Consequently, a recent dirty-page throttle wait can select `max_depth` for an otherwise ordinary tracked buffered write, even when reads are active. The same is true for a high-priority/synchronous writeback bio. Otherwise, background/close-I/O conditions can select `wb_background`; the remaining case selects `wb_normal`.
- `rq_wait_inc_below()` compares the per-class WBT inflight count with the selected limit. The selected ceiling is not evidence that the counter reached that ceiling.
- On completion, `wbt_rqw_done()` chooses a wakeup threshold separately. For write-cache devices, a false `wb_recent_wait()` can set that threshold to zero; otherwise the normal limit is used. Therefore admission and wakeup policy both need instrumentation.
- Read bios are observed/timestamped by WBT but are not part of the tracked write admission counter. WBT inflight must not be described as total device concurrency.

### 15.2 What this means for the historical workload

The benchmark uses buffered writes followed by `fsync()`, so it is plausible that the writeback bios pass through WBT's tracked-write path. However, the historical application logs do not contain the bio `bi_opf` flags, the selected `get_limit()` value, `last_bdp_sleep` age, or per-class admission counter at each attempt. We therefore cannot determine retrospectively whether each write was admitted at `wb_background`, `wb_normal`, or `max_depth`, nor whether a synchronous/high-priority path was used.

Do not claim that the December 2026 proposal's reported mechanism caused our historical P99 difference. The correct statement is that the exact-base source exposes a plausible, unmeasured admission-policy interaction that the next diagnostic run must observe.

### 15.3 Required admission event fields

In addition to section 14, each admission attempt must record:

- bio operation and complete `bi_opf` bitmask, with decoded `REQ_SYNC`, `REQ_IDLE`, `REQ_META`, `REQ_PRIO`, `REQ_BACKGROUND`, and `REQ_OP_WRITE` fields;
- `WBT_TRACKED`, `WBT_KSWAPD`, and `WBT_DISCARD` classification;
- `wb_recent_wait()` result, `last_bdp_sleep`, current jiffies, and elapsed age;
- `current_is_kswapd()`, `close_io()`, `REQ_HIPRIO`, and `REQ_BACKGROUND` predicate results;
- selected limit, per-class inflight value immediately before the admission test, admission success/failure, and post-increment value on success;
- matching completion/decrement and wakeup threshold/result.

Record the request's provenance where available (writeback worker/task identity and cgroup) without assuming that the userspace writer thread itself submits every bio. Do not add high-frequency printk; use a low-overhead trace event and measure its overhead.

### 15.4 Experimental implication

The first observability patch should cover classification/timer state **and** `get_limit()`/admission/wakeup decisions. A classification-only patch cannot explain effective writeback pressure in this source revision. The first workload validation should confirm that the benchmark's write bios are actually tracked, identify their flag classes, and reconcile every successful admission with its completion. Only then should the full randomized performance matrix run.
