# Publication Execution Plan

**Project:** Linux block-layer Writeback Throttling (WBT) under sparse-write mixed-I/O workloads  
**Primary repository:** https://github.com/manoj-1407/wbt-research  
**Working branch:** `research/validated-wbt-study`  
**Created:** 2026-12-13  
**Target venue:** HotOS XXI 2027 (conditional; fit and attendance feasibility must be established before submission)

## Objective

Turn the existing WBT investigation into one technically defensible research submission. Preserve the source data and engineering record. Do not optimize for the number of publications.

The publication must accurately present a bounded negative result, distinguish mechanism evidence from performance evidence, and avoid claiming a general Linux WBT regression.

## Current research claim — provisional

A three-line reclassification change altered WBT controller behavior as intended in one QEMU/KVM virtio-SCSI single-queue sparse-write workload. In five paired runs, reader P99 was higher under the experimental change in all five pairs. The mean paired increase was approximately 1.76 ms. The two-sided sign-test result was p = 0.0625, and the parametric 95% confidence interval crossed zero. The result is therefore a consistent directional observation in a small sample, not a conventionally statistically significant or generalizable performance conclusion.

The cause of the P99 difference remains unresolved. The delayed post-reader writeback-burst explanation was tested and rejected. Do not replace it with an untested causal explanation.

## Repository audit: mandatory before manuscript drafting

The repository contains at least two distinct experimental tracks. They must not be merged:

1. **Primary candidate — v5 reclassification study**
   - Five paired baseline/v5 runs using QEMU/KVM and virtio-SCSI.
   - Experimental patch: `0005-blk-wbt-reclassify-sparse-writes-with-active-reads.patch`.
   - Base kernel: WSL2 Linux 6.6.123.2, base commit `a07f9ea8a99139913acbcc1c160b132cb2a49c81`.
   - Experimental commit: `ebd45314d7e26ddb71110bb4702c8d82925de9b8`.
   - Primary evidence: ten raw logs in `results/controlled_benchmark/`, independent audit script, trace analysis, and current root-cause evidence review.

2. **Separate historical track — wbt_guard / hold-depth experiment**
   - Earlier guard implementation, 2×2×2 workload matrix, QEMU TCG CI runs, and three-run repeatability investigation.
   - Its documentation includes `docs/methodology.md` and `docs/final-decision.md`.
   - These results are not replications of the v5 KVM experiment and must not be pooled with it.

### Audit actions

- [ ] Create a definitive evidence map identifying which files and raw logs belong to each track.
- [ ] Verify every number in the primary study directly against the ten raw logs and the independent audit output.
- [ ] Verify the patch excerpt against the exact archived patch file.
- [ ] Reconcile conflicting statements in README, final investigation summary, controlled benchmark results, and root-cause documents.
- [ ] Correct or clearly label stale documents; preserve historical records rather than silently rewriting history.
- [ ] Confirm exact kernel source provenance and the mainline comparison claim.
- [ ] Verify all timing claims; label estimates as estimates and remove unsupported precision.
- [ ] Re-run the independent audit from a clean checkout and record interpreter/dependency versions.
- [ ] Record hashes for the raw logs, patch, analysis scripts, and final tables.

## Paper strategy

HotOS is a **conditional target**, not an assumed fit or guaranteed outcome. Its position-paper format requires a broader systems insight that can motivate future work, not merely a report that one patch lost one benchmark.

Potential framing to investigate:

> Controller decisions made under incomplete workload evidence can have non-obvious tail-latency consequences; changing a conservative classification rule may alter system behavior without improving the protected metric.

This framing is only a hypothesis for the paper's contribution. It must be supported by source analysis and carefully bounded experiments. Do not claim that the five-pair result proves a general controller-design principle.

### Required paper components

- [ ] A concise problem statement and motivation grounded in WBT's actual source behavior.
- [ ] Exact description of the classification path and the experimental change.
- [ ] Reproducible workload and environment description.
- [ ] Per-pair results, aggregate statistics, uncertainty, and limitations.
- [ ] Mechanism evidence separated from outcome evidence.
- [ ] Root-cause investigation, including the falsified burst hypothesis and unresolved cause.
- [ ] A discussion of what the result does and does not imply for controller design.
- [ ] A clear future-work section proposing the evidence needed to resolve the open question.
- [ ] Double-blind review of the manuscript, metadata, repository links, acknowledgements, and self-identifying references.

## Publication and archival sequence

1. Finish evidence audit and reconcile repository documentation.
2. Decide whether the result has a sufficiently broad HotOS contribution. If not, choose a more suitable systems venue rather than forcing the fit.
3. Produce a short anonymized HotOS-format position paper within the official page limit.
4. Have the paper reviewed by at least one systems researcher or faculty mentor before submission.
5. Archive a citable, non-peer-reviewed technical report and reproducibility materials on Zenodo only after the content is stable. Use a version DOI for the exact release and retain the concept DOI for the evolving record.
6. Publish an accessible engineering article only if it adds value beyond the paper; it is optional.

A Zenodo DOI is an archival identifier, not peer review or conference acceptance. A technical article is not a substitute for a research publication.

## Feasibility gates

- [ ] Confirm current HotOS XXI 2027 CFP requirements and deadline from the official site before formatting or submission.
- [ ] Confirm the in-person presentation requirement and whether travel to Germany is feasible if accepted.
- [ ] Identify potential faculty/advisor support and student award eligibility.
- [ ] Check whether the author's institution is covered by ACM Open before assuming an APC is payable.
- [ ] Do not pay submission, registration, publication, or travel costs before acceptance and a realistic funding decision.
- [ ] If in-person attendance cannot be funded or arranged, select a venue with a feasible presentation policy.

## Working schedule

| Period | Deliverable |
|---|---|
| 13–20 Dec 2026 | Evidence map, source reconciliation, raw-data audit |
| 21–27 Dec 2026 | Contribution statement, related-work search, venue-fit decision |
| 28 Dec 2026–10 Jan 2027 | First concise paper draft and figures |
| 11–17 Jan 2027 | Technical review, corrections, reproducibility check |
| 18–24 Jan 2027 | Blind review, final evidence and formatting audit |
| 25 Jan–1 Feb 2027 | Submission buffer, only if all gates pass |

Dates are planning targets, not guarantees. Re-check the official CFP.

## Rules for all future edits

- Never invent or estimate experimental data to fill gaps.
- Never describe the independent software audit as an independent hardware replication.
- Never call p = 0.0625 statistically significant at the conventional 5% level.
- Never generalize the result beyond the tested environment without new evidence.
- Never combine the v5 KVM study with the older wbt_guard/TCG study.
- Preserve raw logs and original patch history.
- Prefer a defensible negative result over a stronger but unsupported claim.
- Do not submit the experimental patch upstream as a performance improvement based on these results.

## Immediate next task

Complete the repository evidence map and reconcile the primary v5 study documents against the raw logs. Do not draft the submission paper until this task is complete.
