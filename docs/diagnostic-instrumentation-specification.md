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
