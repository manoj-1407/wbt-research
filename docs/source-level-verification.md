# WBT Source-Level Verification

Date: 2026-12-13

## Source revisions checked

The experiment's stated base commit, `a07f9ea8a99139913acbcc1c160b132cb2a49c81`, resolves in the official Microsoft WSL2 Linux kernel repository:

- [Base commit](https://github.com/microsoft/WSL2-Linux-Kernel/commit/a07f9ea8a99139913acbcc1c160b132cb2a49c81)
- [Base `block/blk-wbt.c`](https://github.com/microsoft/WSL2-Linux-Kernel/blob/a07f9ea8a99139913acbcc1c160b132cb2a49c81/block/blk-wbt.c)

GitHub identifies that commit as the WSL kernel 6.6.123.2 release. The fetched `block/blk-wbt.c` blob SHA is `f8fda9cf583e1cc903dfaea246ecf5587e369593`. The `linux-msft-wsl-6.6.y` branch and `linux-msft-wsl-6.6.123.2` tag currently resolve to the same file blob.

The experimental change is preserved in this repository as [patch v5](../0005-blk-wbt-reclassify-sparse-writes-with-active-reads.patch). Its stated experimental kernel commit `ebd45314d7e26ddb71110bb4702c8d82925de9b8` does not resolve in the Microsoft upstream repository; it is not presented here as an upstream commit.

For a current mainline comparison, the checked Linux repository HEAD was `09a36f3815fa2b8b490d085bd52abe1817fe9b25` (2026-12-13). See the [pinned mainline commit](https://github.com/torvalds/linux/commit/09a36f3815fa2b8b490d085bd52abe1817fe9b25) and its [`block/blk-wbt.c`](https://github.com/torvalds/linux/blob/09a36f3815fa2b8b490d085bd52abe1817fe9b25/block/blk-wbt.c).

## Baseline control-flow finding

In the WSL base source, `stat_sample_valid()` requires at least one read sample and at least `RWB_MIN_WRITE_SAMPLES` write samples (three). When that condition is false, `latency_exceeded()` classifies the window as `LAT_UNKNOWN_WRITES` if any of these are true:

- at least one write completion sample exists;
- `wb_recent_wait(rwb)` is true; or
- `wbt_inflight(rwb)` is nonzero.

That classification does not check whether read samples are also present. Thus a window with one or more read samples but fewer than three write samples can enter `LAT_UNKNOWN_WRITES`.

In `wb_timer_fn()`, `LAT_UNKNOWN_WRITES` calls `scale_up()`. The WBT source comments explain that this state permits the scale step to go negative to increase write performance. This establishes the control-flow premise addressed by the patch; it does not by itself establish a user-visible performance regression.

## Patch behavior

The patch adds a `!stat[READ].nr_samples` guard around the existing write-activity predicates. Therefore, when the read sample count is nonzero and the full read/write sample-validity condition is not met, the classification falls through to `LAT_UNKNOWN` instead of `LAT_UNKNOWN_WRITES`.

This avoids the immediate write-only `scale_up()` action for those windows. It does not freeze the controller indefinitely: the existing `LAT_UNKNOWN` path increments `unknown_cnt` and, after `RWB_UNKNOWN_BUMP` consecutive unknown windows, may move a nonzero scale step back toward zero. The precise description is therefore “avoid immediate write-only scale-up and use the existing unknown-state recovery path,” not “hold the state unchanged forever.”

The earlier sync-read latency check remains ahead of this classification. If its existing conditions indicate an exceeded latency, the function still returns `LAT_EXCEEDED` before the patched branch is reached.

## Mainline comparison

The pinned mainline `block/blk-wbt.c` checked on 2026-12-13 retains the same relevant classification predicate and the same `LAT_UNKNOWN_WRITES` to `scale_up()` switch behavior. This is a source comparison at that specific mainline commit, not a claim that every kernel version or vendor tree is identical.

## Scope and limitations

- The source inspection verifies the baseline code path and the patch's intended classification change.
- It does not prove that the classification is incorrect for all devices or workloads.
- The five-pair QEMU/KVM experiment did not show a P99 improvement from the patch; its observed P99 deltas were positive in all five pairs. Those results are limited to the tested virtualized setup.
- The source inspection does not establish the cause of that measured latency difference.
- This document does not claim that the patch is accepted upstream, reviewed by maintainers, or suitable for merging.

