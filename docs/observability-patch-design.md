# WBT Observability Patch Design

**Status:** Design for review; not an applied kernel patch.
**Target:** Microsoft WSL2 Linux kernel base `a07f9ea8a99139913acbcc1c160b132cb2a49c81`.
**Variants:** Build the same instrumentation into baseline and v5. Do not include the December 2026 `wb_recent_wait()` policy proposal in either variant.
**Scope:** WBT controller decisions, admission-limit selection, accounting and wakeups. No block policy or algorithm changes.

## 1. Design constraints

1. Preserve all WBT decisions and ordering. Instrumentation must not alter return values, counter updates, wait conditions, wakeups, or timer rearming.
2. Emit a record for every timer decision, including invalid mixed windows and windows where the existing `wbt_stat` tracepoint is not emitted.
3. Record admission attempts separately from successful admissions. `rq_qos_wait()` may call its acquire callback multiple times for one bio, including after wakeups.
4. Distinguish a selected admission ceiling from observed inflight occupancy. Selecting `max_depth` does not mean the queue reached it.
5. Do not describe WBT-accounted inflight as device queue depth or total block concurrency.
6. Use tracepoints, not printk. Keep events disabled by default and avoid allocating memory or formatting strings in hot paths.
7. Build identical instrumentation into both variants and measure its overhead against uninstrumented controls.

## 2. Proposed events

Add versioned events to `include/trace/events/wbt.h`. Use numeric enums/bitmasks with documented decoders; do not encode free-form branch strings in each event.

### 2.1 `wbt_decision_v1`

Emit exactly once per `wb_timer_fn()` callback, after the decision inputs have been read and the status has been computed, but before the switch changes controller state.

Fields:

- device name (same convention as existing WBT events);
- status returned by `latency_exceeded()`;
- decision-reason enum identifying the exact return branch;
- read/write sample counts and read/write min/mean/max values;
- synchronous-read age and whether the early timeout condition fired;
- `wb_recent_wait()` result and age of `last_bdp_sleep` where meaningful;
- aggregate WBT inflight and per-accounting-class counters;
- `scale_step`, `unknown_cnt`, `max_depth`, `wb_normal`, `wb_background`, `cur_win_nsec` before transition.

Reason enum must distinguish at least: sync issue age beyond window; sync issue age beyond target with no read samples; invalid sample window with write activity; invalid sample window without write activity; valid read minimum above target; valid read minimum within target.

The existing `wbt_timer` event remains for compatibility. The new event is the complete, unconditional decision record. Do not rely on `wbt_stat` for complete window coverage.

### 2.2 `wbt_transition_v1`

Emit for each attempted state transition, including transitions rejected by `rq_depth_scale_up()` because `scaled_max` is already set or by `rq_depth_scale_down()` at minimum depth.

Fields:

- device;
- transition source/status (scale-up, scale-down-hard, scale-down-gradual, explicit limits reset);
- old/new `scale_step`;
- old/new `max_depth`, `wb_normal`, and `wb_background`;
- whether the operation changed state;
- `scaled_max` before/after and `unknown_cnt` before/after.

This event must be emitted at the caller or scaling helper without changing the helper's behavior. If emitted in a helper, ensure the event identifies the caller's transition reason.

### 2.3 `wbt_admission_v1`

Emit once for every invocation of `wbt_inflight_cb()`, after `rq_wait_inc_below()` returns.

Fields:

- device and WBT accounting class;
- bio operation and full `bi_opf` bitmask;
- decoded `REQ_SYNC`, `REQ_IDLE`, `REQ_META`, `REQ_PRIO`, `REQ_BACKGROUND` flags;
- `WBT_TRACKED`, `WBT_KSWAPD`, and `WBT_DISCARD` classification;
- selected limit from `get_limit()`;
- predicate snapshot used to select it: `REQ_HIPRIO`, `wb_recent_wait`, `current_is_kswapd`, `close_io`, and background flag;
- `rq_wait_inc_below()` success/failure;
- per-class inflight snapshot immediately after the attempt.

Important concurrency qualification: a separate atomic read before or after `rq_wait_inc_below()` is only a snapshot. Other CPUs can change the counter concurrently. The success boolean is authoritative for whether this callback acquired a token; do not claim a separately sampled pre-value is the exact compare value. If exact old-counter values become necessary, add a WBT-specific compare/exchange helper only after a separate semantic review. Do not modify the generic `rq_wait_inc_below()` implementation merely for convenience.

To avoid evaluating policy predicates twice and recording a state different from the one used for the limit, refactor the internal limit calculation to return a small local decision structure (limit plus predicate/reason bits), then pass that snapshot through the callback. This refactor must preserve the exact branch order and values. An alternative is a pair of events (limit selection and acquire result), correlated by a per-callback sequence token; prefer the local decision structure if it remains small and does not escape the stack.

### 2.4 `wbt_completion_v1`

Emit from the tracked-request completion path and cleanup path with:

- device;
- accounting class;
- tracked/not-tracked state;
- per-class inflight count after decrement;
- completion path (normal request completion, bio cleanup, race cleanup);
- wakeup threshold selected by `wbt_rqw_done()`;
- whether waiters existed and whether `wake_up_all()` was called.

Do not emit a second decrement record for untracked requests. Validate that each successful admission token is released exactly once, allowing for the documented merge, cleanup, and race paths.

### 2.5 `wbt_timer_arm_v1`

Record timer activation/rearm and the reason: first tracked I/O, nonzero scale step, nonzero inflight, or deactivation/no rearm. Include selected window duration and state. This closes a gap in interpreting timer-event counts.

## 3. Source integration points

All paths below refer to the pinned source revision and must be rechecked in the actual checkout before generating a patch:

- `block/blk-wbt.c: latency_exceeded()`: expose a local decision-reason enum without changing branch ordering.
- `block/blk-wbt.c: wb_timer_fn()`: emit one `wbt_decision_v1` record per callback, before state mutation.
- `block/blk-wbt.c: scale_up(), scale_down(), wbt_update_limits()`: emit transition records with old/new values and rejected-operation information.
- `block/blk-wbt.c: rwb_arm_timer(), wbt_wait()`: emit timer activation/rearm records only when tracing is enabled.
- `block/blk-wbt.c: wb_recent_wait()`: avoid a standalone event on every call; capture its value and timestamp in the decision/admission snapshots to limit volume.
- `block/blk-wbt.c: get_limit(), wbt_inflight_cb()`: capture one predicate snapshot and the returned admission result.
- `block/blk-wbt.c: wbt_rqw_done(), wbt_cleanup_cb()`: capture decrement and wakeup behavior.
- `block/blk-wbt.c: bio_to_wbt_flags(), wbt_track(), wbt_done()`: capture bio/request classification and accounting lifecycle.
- `block/blk-rq-qos.c: rq_depth_calc_max_depth()`: no standalone high-frequency event initially; transition event should include its resulting values. Add a separate event only if queue-depth changes outside the known transition paths are observed.

Do not add guest or host block-request correlation to this first patch. That is a second instrumentation stage after WBT event completeness and overhead are validated.

## 4. Event correlation and identities

The current source does not provide a durable request identifier in all relevant WBT callbacks. Do not invent a correlation key from sector, operation and timestamp.

For the first patch:
- use a per-CPU monotonically increasing event sequence for ordering diagnostics;
- include a boot-scoped device identity where available;
- use explicit lifecycle counters and reconciliation rather than claiming per-request linkage where no stable cookie exists.

If exact token-to-request correlation is required, introduce a request cookie only after tracing the lifecycle through `wbt_track()`, merge, requeue, `wbt_done()`, and bio cleanup. Verify that the cookie survives all paths and does not add unsafe lifetime assumptions.

## 5. Critical implementation caveats

- `get_limit()` is called from `wbt_inflight_cb()`, which can be invoked repeatedly by `rq_qos_wait()` for the same waiting bio. Count attempts and successful tokens separately.
- `rq_wait_inc_below()` uses an atomic increment-below operation. A sampled inflight value around the call is not necessarily the exact value compared due to concurrent CPUs.
- `wbt_rqw_done()` recomputes a wakeup limit. Record the exact selected limit from that invocation; do not infer it from the earlier admission event.
- `wb_recent_wait()` reads a device-wide dirty-throttle timestamp. It is not a per-writer attribution signal.
- `REQ_HIPRIO` in this historical revision is `REQ_SYNC | REQ_META | REQ_PRIO`; do not import flags from newer kernel revisions.
- The historical source uses `rwb->wc` in `wbt_rqw_done()`; do not silently replace it with a newer write-cache helper while backporting.
- The first patch must not change `scale_step` memory ordering or introduce `READ_ONCE/WRITE_ONCE` as part of an observability-only change. Such changes belong to a separately justified concurrency patch.
- Tracepoint payloads must use fixed-width types and explicit units. Keep event fields compact.
- Use tracepoint static-key behavior and avoid additional work when the event is disabled. Avoid unconditional `atomic_read()` calls solely for tracing.

## 6. Validation plan before performance runs

1. Apply the patch to the exact base commit and build with the recorded configuration/toolchain.
2. Run a short synthetic read-only, write-only and mixed-I/O test.
3. Verify one decision event per timer callback and explain timer rearm/deactivation transitions.
4. Verify admission attempts can repeat and successful-token counts reconcile with completion/cleanup decrements.
5. Exercise `REQ_HIPRIO`, `REQ_BACKGROUND`, recent dirty-wait, write-cache and non-write-cache branches where the platform permits.
6. Compare trace-enabled and trace-disabled runs for CPU overhead, event loss, throughput and latency. Report event loss counters.
7. Repeat the same validation on baseline and v5 instrumentation builds.
8. Only after the observability gate passes, collect the randomized workload matrix in the diagnostic specification.

## 7. Explicit non-goals

This patch does not:
- alter WBT admission limits or controller policy;
- backport the December 2026 mailing-list proposal;
- prove the cause of the historical P99 difference;
- establish hardware queue depth from WBT inflight;
- provide host QEMU backend request tracing;
- claim performance improvement or regression.


## 8. Draft patch status (2026-12-17)

A first-stage patch artifact is now stored at `patches/0006-wbt-observability-v1.patch`, generated against the exact base commit above.

It currently adds three events:

- `wbt_decision_v1`: per timer callback, including status, reason enum, read/write sample statistics, synchronous-read age, aggregate WBT inflight, controller step, unknown counter, depth limits and window duration.
- `wbt_admission_v1`: per invocation of the admission callback, including accounting class, `bi_opf`, selected limit, selection-reason enum, success/failure and post-attempt inflight snapshot.
- `wbt_completion_v1`: per tracked accounting decrement, including accounting class, selected wakeup limit, sleeper presence and whether wakeup was issued.

The draft distinguishes the invalid-window fallback reasons (write samples, recent dirty-page wait, WBT inflight, or none) and the admission limit reasons (discard, high-priority, recent dirty wait, kswapd, background, recent competing I/O, or normal).

### Deliberate omissions in this first-stage draft

- It does not yet add explicit transition events for rejected/successful scale changes.
- It does not yet add timer arm/deactivation events.
- It does not provide request-level correlation between admission attempts and completions.
- It records an inflight snapshot after the atomic admission attempt, not the exact value compared by the atomic operation.
- It does not record the age of `last_bdp_sleep` as a dedicated field.
- It does not yet add a complete per-class inflight snapshot to the timer decision event.

The patch changes the local evaluation of `get_limit()` only to expose the selected reason. Its short-circuit order is preserved: recent-wait and kswapd predicates are not evaluated after a higher-priority condition succeeds, and `close_io()` is not evaluated when the background flag or a higher-priority condition already selects a limit.

**Validation state: unvalidated draft.** The patch has not been applied to a kernel checkout, compiled, booted, or exercised. No claim of clean application, compile success, trace completeness, or zero overhead is made. The next gate is mechanical patch application to the exact base commit, followed by source review and compilation before adding further events.
