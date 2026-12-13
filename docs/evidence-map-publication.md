# Evidence Map — WBT Publication Candidate

**Status:** Initial document-level audit; raw-log rerun still pending.  
**Branch:** `research/validated-wbt-study`  
**Audit date:** 2026-12-13

This map identifies the evidence hierarchy for the proposed v5 reclassification study. It is not a claim that every raw artifact has been independently re-executed in this audit pass.

## 1. Primary study: v5 reclassification (QEMU/KVM)

| Evidence item | Repository artifact | Role | Current confidence / action |
|---|---|---|---|
| Experimental change | `0005-blk-wbt-reclassify-sparse-writes-with-active-reads.patch` | Exact treatment | Primary source; compare excerpt byte-for-byte before paper |
| Kernel provenance | README and `docs/FINAL-INVESTIGATION-SUMMARY.md` | Base and experimental commits | Confirm source tree and build configuration |
| Raw measurements | `results/controlled_benchmark/` | Five baseline + five v5 runs | Highest-priority evidence; rerun audit and hash all ten logs |
| Original analysis | `scripts/analyze_controlled.py` | Original calculations | Secondary to raw logs |
| Independent parser/calculation | `scripts/independent_benchmark_audit.py` | Recalculates metrics from raw logs | Inspect aggregation assumptions; rerun from clean checkout |
| Published analysis table | `docs/controlled-benchmark-results.md` | Human-readable paired results | Useful summary, but contains stale causal interpretation in its Interpretation section |
| Root-cause evidence | `docs/p99-root-cause-evidence-review.md` | Distinguishes measured, calculated, estimated, hypothesized evidence | Use with `docs/p99-causation-analysis.md`; preserve estimates as estimates |
| Burst hypothesis correction | `docs/p99-causation-analysis.md` | Falsifies post-reader burst overlap | Use as correction; do not repeat old burst explanation |
| Reproducibility | `docs/reproducibility-guide.md` | Build and run instructions | Verify commands, dependencies, and environment from a clean checkout |
| Final closure summary | `docs/FINAL-INVESTIGATION-SUMMARY.md` | Narrative history | Contains wording that conflicts with current maintainer email status; correct before public release |
| Current project overview | `README.md` | Entry point | Has stale maintainer inquiry delivery statement; update after status reconciliation |

### Primary result that can be stated provisionally

- Five matched pairs; v5 reader P99 delta is positive in all five pairs.
- Mean paired P99 increase: approximately +1763.5 µs.
- Two-sided sign test: p = 0.0625.
- Reported parametric 95% CI: approximately [-364.6, +3891.5] µs.
- P50 and writer operations are broadly flat/mixed.
- Controller classification/depth behavior changed as intended.
- The cause of the P99 result remains unresolved.

These values are transcribed from the repository's analysis documents. They are not yet re-certified in this audit pass by executing the script against the raw logs.

## 2. Separate historical study: wbt_guard / hold-depth

| Evidence item | Repository artifact | Treatment |
|---|---|---|
| Earlier guard experiment | `docs/methodology.md` | Separate study; do not merge with v5 KVM dataset |
| Earlier decision record | `docs/final-decision.md` | Separate TCG/CI evidence and repeatability caveats |
| Guard implementation and tracepoint | Earlier patch files / `exp/*` branches | Historical development evidence only |
| TCG repeatability limitations | `docs/limitations.md` | Explicitly not a replication of the v5 KVM experiment |

**Important:** The three-run TCG guard study is not additional replication for the five-pair KVM v5 study. Do not combine their samples, metrics, or conclusions.

## 3. Contradictions and document defects identified

1. `README.md` says maintainer inquiry delivery is pending after a formatting bounce. Gmail history shows two sent copies, but delivery to or distribution by the mailing list is unconfirmed. Replace this with a precise status: sent copies exist; list receipt/distribution and response are unconfirmed.
2. `docs/FINAL-INVESTIGATION-SUMMARY.md` says the inquiry was not sent/contacting maintainers was held. This conflicts with the later sent copies. Preserve the historical decision but add a dated status correction.
3. `docs/controlled-benchmark-results.md` still presents delayed writeback burst and BUMP oscillation as candidate explanations. The burst hypothesis was later falsified; the current root-cause review supersedes that interpretation. Mark the old section superseded or correct it with a dated note.
4. `docs/p99-causation-analysis.md` contains a revised dirty-page accumulation hypothesis. Later evidence review qualifies this as unproven and notes the low write volume and fsync behavior. The paper must state the cause is unresolved, not claim dirty-page accumulation.
5. `docs/methodology.md` and `docs/final-decision.md` document the separate wbt_guard/TCG track. They must not be cited as methods or repetitions for the v5 KVM study without explicit separation.
6. The root-cause timeline uses estimated reader completion times derived from sample counts and pacing. Do not describe these as exact per-request timestamps.
7. The independent audit is a software-level recalculation of the recorded logs. It is not an independent hardware run or external replication.
8. The README's statement that the kernel controller logic was verified identical to Linux mainline master needs a dated source permalink and reproducible comparison before being used as a paper claim.

## 4. Priority verification queue

- [ ] Fetch and hash all ten raw logs from `results/controlled_benchmark/`.
- [ ] Execute `python3 scripts/independent_benchmark_audit.py` in a clean environment.
- [ ] Compare the regenerated JSON/output with the committed audit output.
- [ ] Independently recompute the paired P99 deltas, mean, standard deviation, two-sided sign test, and t interval.
- [ ] Confirm the six-reader P99 aggregation is an unweighted mean of per-reader P99s; do not call it a globally pooled P99.
- [ ] Confirm raw logs support the status counts, step transitions, workload metadata, and no-error gates.
- [ ] Compare the exact patch file with the applied diff and source commit.
- [ ] Inspect the complete reproducibility guide and verify all required scripts/artifacts exist.
- [ ] Correct the stale narrative sections listed above in a separate documentation commit.
- [ ] Record the exact Linux mainline commit/date used for the source-equivalence claim, or remove that claim.

## 5. Publication-safe wording

Use:

> In this five-pair QEMU/KVM virtio-SCSI experiment, the experimental reclassification changed WBT controller behavior as intended, while the mean of the six per-reader P99 values was higher in each matched pair. The mean paired increase was approximately 1.76 ms. With five pairs, the two-sided sign test gives p = 0.0625 and the reported 95% parametric interval crosses zero. These results are limited to the tested virtualized workload; the mechanism behind the observed tail-latency difference remains unresolved.

Avoid:

- "Statistically significant regression."
- "The patch causes a general Linux performance regression."
- "Dirty-page accumulation caused the P99 regression."
- "Independent replication confirmed the result."
- "The burst caused the regression."
- "The result proves the existing WBT policy is optimal."

## 6. Next execution gate

Do not draft or submit the HotOS paper until the ten raw logs have been re-audited, the conflicting documents have been corrected or explicitly superseded, and the broader systems contribution has been reviewed for venue fit.
