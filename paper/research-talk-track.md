# Explaining the WBT study

These notes are for research conversations and presentations. Use your own words; do not memorize them as a script. The paper is the source of record.

## 30-second explanation

I studied one decision in Linux's block-layer writeback throttling. WBT uses read-latency observations to regulate selected writeback requests. When a monitoring window has read samples but too few write samples for the normal mixed-workload check, the fallback can still classify it as write-related and increase the write-depth allowance. I analyzed a source-level change to that fallback and compared two historically labelled configurations in five QEMU/KVM benchmark pairs. Their recorded classification distributions differ, and reader P99 was higher in all five modified-labelled runs. The original binaries are unavailable, so I cannot cryptographically tie those measurements to the preserved patch. The sample is too small to claim a statistically significant effect, and I have not established the cause.

## Three-minute explanation

The question came from looking at how WBT handles monitoring windows that do not have enough samples for its normal read/write latency calculation. In the source revision I examined, a valid mixed window needs at least one read sample and three write samples. If the window is invalid, the baseline fallback checks for write samples, a recent dirty-page throttling wait, or WBT-accounted in-flight requests. If any of those signals is present, it returns LAT_UNKNOWN_WRITES.

That status is not neutral. The timer handler calls scale_up(), which can increase the write-depth allowance. My patch changes the fallback so that this status is returned only when there are no read samples. Invalid windows with read evidence instead take the LAT_UNKNOWN path. This avoids the immediate scale-up action for those windows; it does not directly throttle writes or permanently freeze the controller.

I compared the archived baseline-labelled and modified-labelled configurations in five pairs. The original binaries are unavailable, so exact source-to-binary correspondence cannot be verified. Each run used six paced direct-I/O readers and one buffered writer issuing 4 KiB writes followed by fsync(), inside QEMU/KVM with virtio-SCSI. The logs contain six reader summaries and one writer summary per run.

The recorded callback distributions differ: baseline-labelled logs had 958 LAT_UNKNOWN_WRITES events and 50 LAT_UNKNOWN events; modified-labelled logs had 21 and 634, respectively. Callback totals also differ (1,009 versus 656), and timer rearming depends on controller state. The proportions are conditional shares of emitted callbacks, not independent samples or per-second rates.

The performance result was not what I expected. The modified-labelled configuration had a higher mean of the six reader-specific P99 values in all five pairs. The average paired difference was about 1.76 ms. The exact two-sided sign-test p-value was 0.0625, and the paired t-based confidence interval includes zero. With only five pairs, both are exploratory summaries: the sign test assumes independent pair-level signs, and the t interval relies on assumptions that cannot be checked meaningfully at this sample size. I do not claim a statistically significant regression or causation.

The main unresolved issue is that the historical logs do not show which write-admission limit was selected for each writeback request, which bio flags were present, or the per-request timing needed to connect WBT decisions to reader tail latency. The next experiment needs identical instrumentation on both kernels and stronger binary provenance.

## Questions a reviewer may ask

### What exactly did you change?

One condition in the invalid-window fallback in latency_exceeded(). The baseline can return LAT_UNKNOWN_WRITES when write activity, a recent dirty-page wait, or WBT-accounted in-flight requests exist, even if read samples are present. The modified condition requires the read-sample count to be zero before taking that path.

### Does the patch make WBT protect reads?

No. It changes one fallback classification. It does not introduce a read-priority mechanism, change the valid-window latency estimator, or directly reduce write depth whenever reads are present.

### Why does the three-write threshold exist?

The source requires at least three write samples, and its comment explains the intention: avoid mistaking a lone read on a low-power device for read/write interference. The source does not provide a statistical derivation for the value three. I treat it as an implementation heuristic.

### Did the patch improve performance?

No improvement was demonstrated. The modified configuration had higher run-level reader P99 summaries in all five pairs. The experiment is too small to establish a statistically significant effect at the 5% level.

### Why not call it a regression?

Because the two-sided exact sign-test p-value is 0.0625 and the paired t-based 95% interval includes zero. The direction is consistent in these five pairs, but the evidence does not justify a definitive regression claim.

### What does the P99 number represent?

For each run, it is the unweighted arithmetic mean of six per-reader P99 values. It is not a pooled P99 over all requests. Reader identities are not stable across runs, so I did not pair individual readers across runs.

### Why only five pairs?

The archived experiment contains five pairs. That is a limitation, not a design choice I would defend as statistically sufficient. A follow-up needs more repetitions, randomized run order, and a predeclared primary outcome.

### Why use QEMU/KVM and virtio-SCSI?

That is the environment in which the historical measurements were collected. It makes the experiment reproducible within that setup, but it does not establish behavior on physical NVMe or SATA devices.

### Can you prove the tested binary came from the pinned source and patch?

Not completely. The logs preserve the kernel version/build string and the repository records the source base and patch, but the original build artifacts are unavailable. I cannot cryptographically authenticate the historical binaries against the exact source. This is a major provenance limitation.

### Do the traces show that the device queue reached the WBT limit?

No. The selected limit is an admission ceiling, not proof that it was reached. The WBT in-flight counter is also not the total device queue depth.

### Do you know why P99 was higher?

No. I examined one proposed delayed-writeback-burst explanation, but the available timing evidence did not support it. The historical logs still lack per-request issue/completion timing and admission-path details. Dirty-page behavior, synchronization timing, backend scheduling, and virtualization remain possible explanations, not findings.

### Is the patch ready for upstream Linux?

No. The experiment does not show a benefit, the diagnostic instrumentation remains unvalidated, and the cause of the latency result is unresolved. I would not propose this as a performance fix based on the current evidence.

### What is the contribution if the patch did not improve performance?

The work documents a specific WBT control path, tests a targeted change, reports a negative result, independently recalculates the archived measurements, and identifies the instrumentation needed to explain what happened. The contribution is empirical characterization, not a new scheduler or a proven optimization.

### Is the research novel?

I am not making a novelty claim yet. Related work already covers storage QoS, read/write interference, and tail latency. The narrower WBT question needs a more systematic literature and kernel-history review before I can say whether it is new.

## Phrases to use precisely

| Say | Avoid |
|---|---|
| “The modified runs had higher P99 summaries in all five pairs.” | “The patch increased P99 by 22%” as a general claim |
| “The exact sign-test p-value was 0.0625.” | “The result was statistically significant.” |
| “The logs show WBT-accounted in-flight requests.” | “The device queue depth was one.” |
| “The recorded configurations show different callback distributions.” | “The patch is proven to have caused the measured difference.” |
| “The original binaries are unavailable for authentication.” | “The tested kernel is proven to match the source commit.” |
| “The cause is unresolved.” | “Dirty-page accumulation caused the regression.” |

## Before presenting

- Be able to draw the stat_sample_valid() → latency_exceeded() → wb_timer_fn() path without notes.
- Explain why LAT_UNKNOWN_WRITES calls scale_up() and what a negative scale step means.
- Explain the difference between a WBT admission limit, WBT in-flight accounting, and device queue depth.
- Reproduce the five paired P99 deltas and explain how the run-level values were aggregated.
- State the binary-provenance limitation before a reviewer has to discover it.
- If a question exposes a gap, say what evidence is missing. Do not guess.
