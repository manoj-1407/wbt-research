# HotOS XXI submission readiness audit

**Updated:** 19 December 2026  
**Target:** HotOS XXI, 1 February 2027  
**Status:** Draft in progress; not submission-ready

## What is now verified

- The official CFP invites early-stage position papers and research papers that open discussion about future systems research.
- The submission limit is five pages including figures and tables, with references allowed beyond the limit.
- Required format is `\documentclass[sigconf,10pt]{acmart}`; submissions are double-blind.
- The deadline is 1 February 2027. At least one author is expected to attend and present in person in Burghausen, Germany, 24–26 May 2027.
- ACM's 2027 subsidized APC is $500 for ACM/SIG members and $750 for non-members where ACM Open institutional coverage does not apply; waivers are rare.
- The draft bibliography's publication metadata for FIOS, FlashFQ, Regulator, FastResponse, and ATLAS/SSD tail latency has been checked against publisher, conference, or author publication sources.
- The December 2026 Xing Ma posting is a [PATCH v1] proposal, not evidence of an accepted or merged change. It is adjacent work and must be described as such.
- The 2024 dirty-throttling detection fix is authored by Jan Kara; the upstream commit is `f814bdda774c183b0cc15ec8f3b6e7c6f4527ba5`.

## Current scientific position

The strongest defensible contribution is not a kernel optimization or a demonstrated performance regression. It is a concrete example of a broader systems measurement problem:

1. A controller's observation-validity predicate is distinct from its fallback classification.
2. A fallback classification can change controller state.
3. A selected admission limit is distinct from actual admitted occupancy.
4. WBT-accounted in-flight requests are distinct from device queue occupancy.
5. Application-visible tail latency is distinct from the minimum-latency signal used by WBT.
6. Without provenance and correlated instrumentation, the path between these quantities cannot be established.

The historical benchmark is an exploratory case study only. The original guest kernel binaries are unavailable, the source/patch-to-binary relationship cannot be authenticated, the run order was not randomized, and there are only five pairs. The paper must preserve these qualifications prominently.

## Blocking items before submission

- [ ] Reframe the manuscript explicitly as an early-stage position paper with a discussion-provoking systems measurement agenda; do not present the five-pair experiment as causal evidence.
- [ ] Have an independent Linux block-layer or storage-systems researcher review the source interpretation and novelty claim.
- [ ] Complete a source-history review of `stat_sample_valid()`, `LAT_UNKNOWN_WRITES`, `wb_recent_wait()`, and `get_limit()` across upstream revisions relevant to the pinned WSL2 base.
- [ ] Validate the observability patch by applying it to the exact base, compiling, booting, and exercising it. If that cannot be completed, remove any implication that the patch itself is a validated artifact and keep it clearly labelled as a design draft.
- [ ] Build the submission using the official ACM `acmart` class, then verify the five-page body limit, references, page numbers, font/margins, and figure legibility.
- [ ] Perform a double-blind audit. Remove author identity from metadata, acknowledgments, self-identifying links, and repository references. Use a system/project name that differs from any public preprint name.
- [ ] Verify every reference and in-text citation in the final PDF.
- [ ] Confirm authorship, ORCID, in-person attendance feasibility, and funding for travel/registration. Check whether the author's institution is covered by ACM Open before assuming an APC is payable.
- [ ] Obtain the author's final approval of the exact PDF before submission.

## Release policy

Do not create a DOI-bearing Zenodo record or publish a frozen archival release until the manuscript and artifact are reviewed and the author approves the exact public snapshot. GitHub development commits are not a substitute for a reviewed release. Do not claim submission, acceptance, or publication until the relevant platform confirms it.

## Official venue source

HotOS XXI CFP: https://www.sigops.org/s/conferences/hotos/2027/cfp.html  
Workshop information: https://www.sigops.org/s/conferences/hotos/2027/
