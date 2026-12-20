# Phase 3 pilot status

Approved baseline 1c588b3. The prepared workspace is a local, synthetic Django 5.2 demo. Migrations through 0019 have been applied and billing schedules remain opt-in. No public deployment or real records.

## Completed checkpoints

| Commit | Work |
|---|---|
| e2f4378 | Effective fee rates, allocation replay, independent review, period locks, chart of accounts and reporting |
| 568ca76 | Staged exam review and revisions, annual progress, bulk attendance, staff records and payroll |
| 431f37a | Individual demo credentials, optional TOTP, recovery, session revocation and production settings |
| 1a97886 | Vehicle runs, loans, stock movements, CMS, parent dashboard and supplementary fixtures |
| 71031e2 | Finalized-record guards, restore tooling, locale and reporting refinements, file-backed concurrency and browser checks |

## Current verification

The combined suite passed 55 tests in 20.757 seconds after fixing transaction fixture sequence isolation. Concurrent requests created one payment, one marks row and one scheduled billing batch per contested key. Seven dashboard clients completed 21 parallel requests in three rounds. See TESTING.md for timings and test boundaries.

The migration retained 11,420 original school records across the original columns. The database contains 1,000 pupils and 2,910 paired postings. Both journal sides total NPR 4,603,000.00. SQLite integrity, foreign-key checks, isolated restoration and comparison passed. The seven demo accounts use new individual secrets. README.md explains sign-in and DEMO.md lists practice exercises.

## Open work

- The chart and reports are internal accounting foundations. They have no statutory or tax certification. Allocation replay is not an archived settlement statement. Backfill uses current household and enrollment data.
- Publication and corrections have explicit states but no mandatory separation between academic reviewers. Initial entries are submitted directly. Preschool uses one configurable level and feedback per subject. Annual eligibility is advisory. BLE and SEE records are practice only.
- Vehicle runs are synthetic grouping examples. Today's list is based on current assignments. There is no GPS, physical boarding scan, custody system or external provider. Inventory movement reasons are free text.
- Core navigation and public content are bilingual. Specialist forms, print wording and configuration have English fallback. Accounting close periods are Gregorian. Calendar consistency checks use the installed conversion library.
- Individual account passwords and optional TOTP work locally. File mail, process-local throttling, local OTP storage and administrator privileges need deployment review. PostgreSQL and Docker were unavailable. HSTS is pending a verified domain and TLS.
- Next task is an isolated PostgreSQL and operational rehearsal using synthetic data only. See ROADMAP.md. Physical printing and live user acceptance remain unverified.
