# Publication and submission plan

Status date: 19 December 2026

## Primary target: HotOS XXI (2027)

Official CFP: https://www.sigops.org/s/conferences/hotos/2027/cfp.html

- Submission deadline: 1 February 2027, hard deadline.
- Notification: 9 April 2027.
- Camera-ready: 3 May 2027.
- Workshop: 24–26 May 2027, Burghausen, Germany.
- Submission type: research or position paper.
- Length: at most five pages including figures and tables; references may use additional pages.
- Format: ACM `acmart`, `sigconf`, 10 pt, two columns, US letter, 0.75-inch margins, 0.33-inch gutter.
- Review: double blind. The submitted PDF must not identify the author directly or indirectly.
- Attendance: at least one author is expected to attend and present.
- ACM publication: open access; an APC may apply depending on institutional ACM Open coverage or an approved waiver. Confirm the applicable amount and waiver eligibility before accepting any publication commitment.

HotOS is a plausible target because it explicitly solicits early-stage systems work and deep insights from experience. This is not a prediction of acceptance. The current study has serious limitations, especially unavailable historical binaries and only five non-randomized pairs. The paper must present itself as exploratory characterization, not as a verified patch evaluation or performance result.

## Submission framing

Working submission title:

"Characterization of Linux WBT's Sparse-Write Feedback Under Concurrent Reads"

The public repository and the submitted manuscript must use distinct project names, as required by the CFP's double-blind guidance. Do not reuse a public project/system name in the submission. The PDF must omit author, affiliation, email, acknowledgments, and identifying self-citations. Check metadata and PDF properties for identifying information.

The central contribution should be limited to:
1. A source-level explanation of how invalid mixed read/write observation windows reach the WBT fallback and how the resulting status affects scale-step control.
2. An exploratory analysis of ten archived QEMU/KVM runs, with five repetition-index pairs, showing a marked difference between the two recorded configurations.
3. A transparent account of what the historical logs cannot establish and a concrete instrumentation agenda.

Do not claim:
- the archived binaries are authenticated to the pinned source and patch;
- the source patch caused the observed classification or latency differences;
- the patch improves or regresses Linux generally;
- the callback percentages are independent samples, event rates per second, or direct counts of targeted invalid windows;
- WBT in-flight accounting is device queue depth;
- the work establishes novelty over all prior WBT/kernel work.

## Hard release gates

### Evidence and reproducibility
- Re-run the raw-log validator and independent audit from a clean checkout.
- Verify all manuscript numbers against the raw logs and committed CSV files.
- Verify the figures are generated from committed data by the checked-in script.
- Record exact commands, Python and dependency versions, host/guest details, and checksums for every archived raw log and generated artifact.
- Clearly separate historical evidence from any new reproduction. A new run cannot retroactively authenticate the old binaries.
- Do not call the observability patch validated unless it has been applied to the exact source, compiled, booted, and exercised.

### Technical review
- Recheck the exact source commit and patch diff.
- Recheck the WBT control-flow explanation against source, including early synchronous-read checks, mixed-sample validity, fallback branches, timer actions, and scale-step sign.
- Recheck the related-work section against kernel history and mailing-list discussion.
- Obtain an external review from a storage/Linux systems researcher if possible. Do not invent or imply endorsement.

### Paper and submission
- Rewrite the manuscript to fit HotOS's five-page body limit.
- Use the official ACM `acmart` `sigconf` 10-point template; do not use the current generic Pandoc template.
- Make the submission double blind and use a submission-only project name distinct from the public repository/project name.
- Ensure all coauthors, authorship, conflicts, ORCID, ACM policy, and AI-use disclosures are accurate.
- Confirm attendance feasibility and any APC/waiver exposure before final submission.
- Submit only after every author has reviewed and approved the exact PDF.

## Schedule

| Target date | Deliverable |
|---|---|
| 19–23 Dec 2026 | Freeze evidence; run clean-checkout validation; checksum archived logs; audit source claims |
| 24–30 Dec 2026 | Complete external literature/kernel-history check; obtain independent technical review |
| 31 Dec 2026–10 Jan 2027 | Rewrite to HotOS structure and five-page body |
| 11–17 Jan 2027 | Compile with official ACM template; double-blind and metadata audit |
| 18–24 Jan 2027 | Final technical review; verify citations, artifact, and submission fields |
| 25–29 Jan 2027 | Author approval and final PDF freeze |
| 30 Jan–1 Feb 2027 | Submit before the hard deadline; retain submission receipt |

## Public release route

Keep the GitHub repository as the live development record. After the submission package is frozen, create a tagged release containing the exact artifact snapshot and connect the repository to Zenodo. Publish the Zenodo record only after checking the venue's anonymity requirements and deciding whether a public preprint would compromise review. Zenodo assigns a DOI when a record is published; publication is permanent, so do not upload an unfinished or misleading snapshot.

Zenodo guidance: https://help.zenodo.org/docs/get-started/quickstart/

## Current decision

HotOS XXI is the primary submission target. OSDI 2027's deadline has passed (8 December 2026), so it is not an available target for this manuscript. Do not submit the same manuscript simultaneously to another peer-reviewed venue. If HotOS is not pursued or is rejected, identify the next storage/OS workshop or journal only after checking its current CFP and prior-publication policy.
