# Phase 5 review • December 2026

**Decision** — Suitable for a supervised demonstration with fictional data. Real records and public deployment remain on hold. The previous approved baseline was 9bb32f4. Development continued on the same Django 5.2 modular application.

## What changed

| Area | Demonstrable result | Boundary |
|---|---|---|
| Admissions | An office decision records a checklist, reviewer, time and note. Approval permits one transactional conversion with a guardian, enrollment and admission charge. Staff profiles support validated batch CSV. | Duplicate matching uses normalized names. New accounts require private provisioning. No document scans. |
| Academic records | Four permanent slots per class, teacher drafts, separate principal transitions, domain levels, practice history, date overrides and independent progression permits. | Existing exam and pupil IDs remain. Annual suggestions require complete numeric publication. Incomplete history stays advisory. |
| Finance | Append-only schedules, individual service periods, cutoff-based eligibility, duplicate warning, founder close review, statement groups and posting-age bands. | Historical evidence begins at recorded facts. No reconstructed original schedules, bank verification or statutory claims. |
| Operations | Crew and deadline records, custody, counted availability and linked movements, personal overdue alerts, sample portraits, stationery and additional certificates. | Reminders stay within the portal. No external delivery, real faces, signatures or live vehicle tracking. |
| Portal | Bounded role-aware search, improved keyboard behavior, cached static CSS, device dark preference, Nepali labels and print views. | Specialist English fallback remains. Hardware, screen readers and native language review are pending. |
| Reliability | Verified encrypted local snapshots with retention and a foreground interval. PostgreSQL and SQLite rehearsal, billing retries, interruptions and mixed-role tests. | A short local run cannot establish field capacity, independent recovery or production availability. |

## Review findings

- A phone test selected the first occurrence of a pupil name after a new overdue notice appeared. The notice now links to the related profile and the test selects the family card directly.
- Date-boundary checks confirm that aging uses the selected reporting date. A 91-day charge today belongs in the 61–90 band at yesterday's cutoff.
- The first Compose smoke test reached the seed command before migration 0015 created the vehicle registration column. A web readiness probe and explicit migration check now protect startup.
- The hosted PostgreSQL regression job twice reached the 20-minute limit after migration and restoration passed. Updated fixture statistics, test session settings and per-test diagnostics preserved coverage. The [revised hosted job](https://github.com/subedi65/Mini-Mountain/actions/runs/51515949948/job/159208188180) completed all 97 tests in 66.881 seconds. The separate effect of each setting is unknown.
- A simulated phone connection transferred 24,964 bytes for the first homepage view and 8,086 bytes for the second. The parent dashboard reused the stylesheet in English and Nepali. Field testing remains open.
- The dependency audit reports CVE-2026-137940 in Pillow 13.0.0. The current photo route accepts JPEG and PNG only. The vulnerability remains a release gate. See [SECURITY.md](SECURITY.md).

## Evidence and handoff

See the [feature matrix](FEATURE_MATRIX.md) for all 88 groups. Local evidence in [TESTING.md](TESTING.md) covers overlapping runs of 96 integration tests, 97 with Chrome, 98 with Chrome and contention, and 97 on PostgreSQL. The original 45 school tables matched the protected pre-migration snapshot. All 208 exams were linked. Both sides of the journal remained NPR 4,603,000.

The [hosted Compose job](https://github.com/subedi65/Mini-Mountain/actions/runs/51344775447/job/158625068407) built and started the stack, verified the demo journal, restarted the web service, rechecked the database counts and removed the isolated project. Native macOS Docker execution is outstanding.

Use the [15-minute walkthrough](DEMO_SCRIPT.md), [acceptance plan](ACCEPTANCE_TESTS.md) and [remaining work](REMAINING_WORK.md) together. Independent human review has not occurred. The application is still a local demonstration.
