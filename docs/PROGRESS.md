# Current pilot
Baseline 22034aa retained. Finance milestone a244846 added recurring billing, aid, advances, separate deposit custody, linked refund and reversal limits, cash closing, statements and printable documents. Academic milestone 9b57811 added component marks, grade bands, preschool feedback, timetable management, class entry and bulk printing. Registry and QA milestone d15a4f7 added web intake, staff profiles, bilingual pages, charts, DB checks, migration and restoration tooling.

## Verification
27 tests passed together (26 Django tests plus one Chrome scenario). Django checks passed. No ungenerated migrations. Existing local database upgraded through 0008 after retaining a private backup. All prior school-table rows compared equal on original columns. Verified restores before and after migration reported 1,000 students, 2,910 postings and signed total 154,000,000 paisa. No reset, activation of billing schedules or public deployment.

## Limitations and next work
- The worker must run to schedule charges. It handles the current month, with manual backfill against current enrollment. There is no historical policy versioning or invoice-level payment allocation. Distinct payment references can represent the same real event.
- Cash reports assume all payments and expenses move cash. The system does not implement double-entry accounting or audited statutory reporting. Old Deposit charges remain receivables. New deposit custody is separate.
- Approval and publication occur together. Entries have no revise-and-resubmit workflow. Matching exam names group term printouts. Developmental assessment uses one level plus feedback per subject. Certificates state enrollment status only.
- Translation infrastructure and public copy are bilingual. Secondary forms, report wording, validation and configuration still have English text. Gregorian billing periods only. Paper, assistive technology and native-language review remain outstanding.
- SQLite is intended for this local demo. Shared demo credentials, process-local throttling and local file access require production redesign. Next prioritize independent controls for finance and academic sign-off.

Phase 3 finance checkpoint — 30 Django tests passed on isolated SQLite. Voucher pairs, effective monthly rates, settlement priority, approvals, monthly locks and BS billing added. Working database still at 0008 pending integrated migration.

Academic and staff checkpoint — 34 tests passed, including staged publication, revisions, schedule conflicts, audited attendance and payroll.

Access checkpoint — 38 tests passed. Individual credential issuance, session invalidation, temporary password change, reset and optional authenticator checks added. PostgreSQL and Docker unavailable.

Operations checkpoint — 44 integration tests passed and Chrome passed separately at 390, 768 and 1280 px. Added CMS publication, contact inbox, two-child demo, transport runs, loan circulation, stock movements and dashboard summaries.

Reliability checkpoint — migrations 0018–0019, database posting guards and file-backed contention checks are verified. All 55 tests passed together after isolating test sequence counters. Verified 2,910 matching journal pairs, equal totals of NPR 4,603,000.00 and an isolated restore.
