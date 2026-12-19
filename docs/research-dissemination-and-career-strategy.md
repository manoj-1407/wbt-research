# Research dissemination and career strategy

**Owner:** G. Manoj Kumar  
**Project:** Linux writeback throttling (WBT) sparse-window study  
**Purpose:** Turn one carefully qualified research project into a durable public research portfolio, publication opportunities, technical relationships, and future graduate-study evidence.

## 1. One project, several outputs

Do not treat a conference submission as the only outcome. Maintain one canonical research record and derive audience-specific outputs from it:

1. **Canonical repository:** source analysis, patches, raw data, scripts, validation, limitations, and versioned manuscript.
2. **Preprint / technical report:** a stable, citable public explanation, released only after a reproducibility and double-blind policy check.
3. **Peer-reviewed paper:** HotOS XXI is one candidate. Other venues must be selected based on scope, novelty, evidence, page limits, and their current CFPs.
4. **Artifact release:** immutable source/data/scripts snapshot with hashes and a DOI only after it is reviewed and frozen.
5. **Engineering write-up:** a practical article explaining the WBT decision path, sparse samples, controller states, and measurement pitfalls. It must link to the full technical report and clearly label exploratory results.
6. **Talk material:** a short slide deck and a 5-minute talk track for lab meetings, seminars, meetups, and online systems communities.
7. **Research portfolio page:** a concise project page linking the question, contribution, limitations, artifacts, manuscript versions, talks, and contact details.

The same underlying results may be reused across these formats, but do not submit substantially the same manuscript to multiple peer-reviewed venues simultaneously. Check each venue's rules on preprints, prior publication, anonymity, and artifact availability before release.

## 2. Audience and opportunity tracks

### A. Peer-reviewed systems venues
- HotOS XXI 2027: near-term target, with a position-paper framing. It is a workshop and should be treated as one venue, not the only validation.
- Storage / OS / systems workshops and conferences: maintain a rolling CFP watchlist. Reassess only after a source-pinned reproducible experiment exists. Do not target a venue merely because its deadline is open.
- Smaller workshops, doctoral consortia, poster sessions, and student research tracks may be useful for feedback and visibility, subject to eligibility and current CFPs.

### B. Preprint and archival visibility
- arXiv: consider an appropriate systems category after the manuscript is stable and the submission policy is checked.
- Zenodo: use for a frozen artifact/release with a DOI, not for a moving development snapshot.
- GitHub: keep the repository as the live engineering record. Tag versions and attach release notes after validation.
- Personal portfolio: publish a project page that points to the canonical sources rather than copying an outdated paper.

Do not call a preprint peer-reviewed. Do not mint a DOI for an unreviewed snapshot simply to add a DOI to a CV.

### C. Research connections
Prioritize researchers who work on Linux block layer, storage QoS, I/O scheduling, filesystem/writeback, kernel performance, and systems measurement. Contact:
- relevant kernel maintainers and mailing-list contributors for narrow technical questions;
- faculty and PhD students whose recent papers overlap directly;
- research labs that accept undergraduate interns or project contributors;
- workshop organizers only for public process questions, not private review of a prospective submission.

Every outreach message should contain a specific question, a short project summary, one or two relevant links, and a clear request for feedback or a meeting. Do not mass-mail generic claims or ask for endorsement.

### D. Jobs and research internships
Use the project as evidence for roles involving Linux, C, kernel debugging, storage, performance engineering, systems software, benchmarking, and infrastructure. The project does not by itself qualify the author for a PhD-only research internship. Match eligibility honestly.

### E. PhD preparation
This project can demonstrate research initiative, source-level reasoning, experimental design, statistical caution, and technical writing. It is not a substitute for strong grades, recommendation letters, research fit, or a reproducible contribution. Build a targeted faculty/lab list based on research overlap, not university rankings alone. A strong next step is to contribute a verified, reviewable kernel or tooling change and obtain a detailed recommendation from a research mentor.

## 3. Scientific integrity constraints

The historical benchmark binaries are unavailable. The archived logs cannot be cryptographically tied to the preserved patch. Five non-randomized pairs on a virtualized virtio-SCSI setup are exploratory. The run-level mean of six per-reader percentiles is not a pooled request-level percentile. Timer callback counts are state-dependent and are not independent samples. WBT-accounted in-flight requests are not device queue occupancy.

Therefore:
- never say the patch caused the observed P99 changes;
- never describe the observed result as a general WBT regression;
- never imply that the observability patch is validated until applied, built, booted, and exercised;
- never present an exploratory archive as a reproducible benchmark package without prominently stating provenance gaps;
- keep the source-level claim separate from the historical performance comparison.

## 4. Evidence upgrade: next experiment

The single highest-value scientific upgrade is a fresh source-pinned run with:
- exact base commit and patch recorded;
- reproducible kernel config, toolchain, build artifacts and hashes;
- booted kernel identity recorded from inside the guest;
- same instrumentation on baseline and modified kernels;
- randomized run order and more repetitions;
- workload sweeps around the three-write sample threshold;
- reads-only, writes-only, and WBT-disabled controls;
- per-request read latency and writer `pwrite()`/`fsync()` durations;
- per-window WBT decision inputs, reason, scale transition, selected admission limit, admission result, completion and wakeup information;
- block issue/completion correlation and dirty/writeback counters.

If the current laptop cannot support this reliably, seek access to a lab machine or remote testbed rather than weakening the experiment or making claims from an unverified environment.

## 5. Execution sequence

### Phase 1 — Stabilize the research record
- Finish technical source review and correct all references.
- Build and inspect the ACM PDF.
- Ask for independent review.
- Freeze the manuscript version and record unresolved limitations.

### Phase 2 — Build a public portfolio
- Create a concise project page.
- Prepare a two-page technical brief and a 5-minute talk.
- Publish one engineering article after the technical brief is stable.
- Create a DOI-bearing artifact release only after exact snapshot review.

### Phase 3 — Outreach
- Build a small, high-fit list of 15–25 researchers, maintainers, and labs.
- Send individualized technical requests in batches of 3–5.
- Track replies, feedback, follow-up dates, and requested changes.
- Attend relevant online seminars and public community meetings; contribute useful technical questions and patches.

### Phase 4 — Applications
- Maintain separate CV variants for systems engineering and research.
- Research CV: research question, methods, evidence, limitations, artifacts, talks, publications, and open-source work.
- Engineering CV: Linux/C, debugging, performance measurement, reproducibility, Git, automation, and code contributions.
- Apply only when eligibility matches; explicitly state undergraduate status and availability.

## 6. Current opportunities found (19 December 2026)

- **IISc Centre for Networked Intelligence (CNI):** Spring 2027 internships are filled. The official page says not to email for Summer 2027; wait for the online application link. It is an in-person paid undergraduate/graduate opportunity focused on systems/networking, with Linux, C/C++, Python, quantitative skills, and evidence through GitHub/projects/publications. https://cni.iisc.ac.in/opportunities/research-intern/
- **IIIT-Delhi Networked Systems & Security Lab:** the lab invites UG/PG/RA/PhD interest emails with a 2–3 page SOP and CV, with self-funded applications considered year-round; stipends depend on advertised positions. Verify faculty fit and current openings before applying. https://iiitd.ac.in/IHERN/joinus.php
- **IISc DREAM:Lab:** its opportunities page is primarily for PhD/MTech(Research) students and research staff; it is not a direct undergraduate internship promise. Use it to identify faculty and research fit, not as an assumed open role. https://dream-lab.in/opportunities/
- **Marvell Research Intern (PhD), Storage Systems for AI, Hyderabad:** currently listed as a PhD/MS-by-Research/MTech-by-Research opportunity, so an undergraduate should not apply as though eligible. It is a useful employer/lab to track for future storage systems roles. https://marvell.wd1.myworkdayjobs.com/MarvellCareers/job/Hyderabad/Research-Intern--PhD---Storage-Systems-for-AI_2604256

## 7. What success looks like

Success is not just acceptance at one conference. Within the next cycle, aim to have:
- a defensible, reviewed manuscript;
- a transparent public repository and frozen artifact;
- a clear project page and short talk;
- feedback from at least two domain researchers;
- at least one meaningful technical collaboration or review relationship;
- applications to a small set of genuinely relevant internships / RA opportunities;
- a stronger next experiment that removes the current provenance limitation.

This strategy is not a guarantee of publication, employment, or PhD admission. It is a way to convert the work into multiple credible opportunities without overstating the evidence.
