# Manuscript claim audit

This file is an internal review aid. It is not part of the submitted paper unless a venue requests an artifact appendix.

| Manuscript claim | Evidence to inspect | Review status |
|---|---|---|
| Mixed statistics require at least one read sample and three write samples | Pinned source: `block/blk-wbt.c`, `stat_sample_valid()`; base commit `a07f9ea8a99139913acbcc1c160b132cb2a49c81` | Source checked |
| Invalid-window fallback can return `LAT_UNKNOWN_WRITES` when write samples, recent dirty wait, or WBT in-flight requests exist | Pinned source: `latency_exceeded()` | Source checked |
| `LAT_UNKNOWN_WRITES` scales write depth upward; `LAT_UNKNOWN` follows the unknown-window recovery path | Pinned source: `wb_timer_fn()`, `scale_up()`, `scale_down()` | Source checked |
| The experimental change modifies only the invalid-window fallback predicate | `patches/0005-blk-wbt-reclassify-sparse-writes-with-active-reads.patch` | Patch reviewed; historical binary linkage not authenticated |
| Five matched pairs, six readers and one writer per run | Ten files in `results/controlled_benchmark/`; `scripts/independent_benchmark_audit.py` | All ten logs pass the independent parser's structural checks |
| Per-run P99 value is the unweighted mean of six per-reader P99 values | `paper/data/paired-results.csv`; `scripts/independent_benchmark_audit.py` aggregation definition | Explicitly not a pooled request-level P99 |
| All five paired P99 differences are positive | `paper/data/paired-results.csv` | Recalculated from raw log records |
| Mean difference, median, sample SD, t interval, and exact sign-test p-value | `results/independent_audit/independent_audit_summary.json` | Independently recalculated; only five paired observations |
| Interpretation of paired inference | Five pair-level differences; repetition-index grouping; alternating but non-randomized run order | Exploratory only; sign-test independence and paired t-model assumptions cannot be assessed adequately with five pairs |
| Baseline- and modified-labelled timer callback classification counts | Raw `wbt_timer` records in all ten logs; `paper/data/classification-counts.csv` | Counts checked; totals differ. Shares are conditional on emitted callbacks; timer rearming is state-dependent, so callbacks are not independent samples or per-time rates |
| WBT in-flight count is not total device queue depth | Pinned source accounting path and tracepoint definition | Terminology must remain explicit |
| Original benchmark kernel binaries are unavailable | `docs/research-status-2026-12-17.md` | Limitation must remain prominent; do not attribute observed differences definitively to the preserved patch |
| Diagnostic instrumentation is not validated | `patches/0006-wbt-observability-v1.patch`; `docs/observability-patch-design.md` | Do not claim compile, boot, or runtime validation |
| Candidate novelty is not established | `docs/preliminary-related-work-review.md`; references in manuscript | Preliminary review only |

## Required checks before external submission

- [ ] Re-run the independent audit from a clean clone and archive the complete output.
- [ ] Recompute the classification counts directly from raw logs and compare with the committed CSV.
- [ ] Confirm every number in the manuscript against the generated data tables.
- [ ] Check every reference's title, author list, venue, year, and DOI or stable URL.
- [ ] Complete a broader related-work search, including Linux kernel mailing-list history.
- [ ] Have a systems researcher who did not participate in the project review the source interpretation and methodology.
- [ ] Select a venue, then use its exact template, page limits, and anonymity policy.
- [ ] Ensure the author can explain every equation, code path, statistical choice, and limitation without relying on the manuscript.
- [ ] Disclose AI assistance if required by the target venue's current policy; the author must personally verify and approve all submitted content.
- [ ] Do not submit while the historical binary provenance caveat is missing or softened.
