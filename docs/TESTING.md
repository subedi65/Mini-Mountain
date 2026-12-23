# Phase 4 verification

Measured on the local Apple Silicon development machine on 20 December 2026. Django 5.2, Python 3.13, deterministic synthetic data, 1,000 pupils. Final application tree at ee257a5. Test databases are disposable. The counts overlap.

| Run | Passed | Django elapsed |
|---|---:|---:|
| `sh mm test` | 74 | 11.252 s |
| `sh mm test school school.browser` | 75 | 20.444 s |
| `MM_DISK_TESTS=1 MM_CAPTURE=.local-qa sh mm test school school.browser school.loadcheck` | 76 | 27.080 s |
| PostgreSQL 16.2, `scripts/rehearse.py --test` | 75 | 21.466 s |

The PostgreSQL duration covers the Django tests, excluding initialization, migration and backup time. Use the same binary directory for all PostgreSQL tools, as documented in [DEPLOYMENT.md](DEPLOYMENT.md). The PostgreSQL suite runs school and school.loadcheck. Chrome used SQLite. Create the optional ignored screenshot directory with `mkdir -m 700 .local-qa` if it does not exist. Omit MM_CAPTURE to run without saving screens.

## Observed dashboard timings

Each role used a distinct authenticated Django test client. One separate request counted SQL queries. The elapsed columns are medians of three subsequent sequential GET requests to /desk/ per role. Both backends had the same query counts.

| Role | SQL queries | SQLite ms | PostgreSQL ms |
|---|---:|---:|---:|
| Parent | 13 | 3.9 | 6.3 |
| Student | 13 | 3.7 | 6.0 |
| Teacher | 22 | 6.0 | 7.4 |
| Principal | 20 | 4.1 | 5.3 |
| Accountant | 27 | 20.6 | 17.6 |
| Founder | 19 | 16.9 | 11.3 |
| Administrator | 25 | 15.1 | 13.6 |

Three synchronized rounds sent all seven dashboard requests concurrently, with separate connections per thread. All 21 responses per backend returned 200. Individual elapsed times ranged from 54.0 to 174.5 ms for file-backed SQLite and from 24.2 to 67.8 ms for local PostgreSQL. These timings include Django middleware, database access and template rendering. They exclude network, login, browser rendering, proxy and mobile connectivity. No sustained capacity, database lock duration, percentile SLA or production throughput was established.

The first Phase 4 SQLite measurement had 25 parent queries, 20 student queries and a 46.7 ms median for admin. Batch loading eliminated the per-child query pattern. The new directory prefetch adds one teacher query for class and roll. Removing the 1,000-option guardian list and reading only needed financial columns reduced rendering work. Ledger scans, history replay, account pickers and journal serialization are remaining costs. Variations between short runs prevent attributing exact time savings to one change.

## Integrity and operational checks

- Both backends ran paired concurrent attempts for one payment reference, one pupil assessment, one scheduled billing batch and two refunds of NPR 75 against a single NPR 107.52 payment. Exactly one payment, one marks row, one class batch and one refund committed. The test journal reconciled at 2,950 postings, 1,075 allocation movements and NPR 4,660,182.52 per side.
- Before both schema changes, `sh mm verify_backup --keep` produced protected SQLite snapshots. Afterward `sh mm verify_backup` performed an independent online restore, dump comparison, integrity and foreign-key checks. Comparing original school tables to the first snapshot with EXCEPT found all 14,462 original records intact. All 32 protective SQLite triggers were present.
- `sh mm check_journal` verified the prepared database with 2,910 entries, 1,073 reconstructed allocations and NPR 4,603,000.00 per side. Signed journal total was NPR 1,540,000.00. These are journal totals, not a cash balance or revenue statement.
- PostgreSQL loaded 17,578 serialized objects. Source copy, migrated database and restored custom archive matched counts across 46 transferred tables, per-kind signed and absolute paisa, and voucher pair totals. Constraints were validated. Protected journal updates failed and rolled back on both databases. The server stopped after verification. The first run had sequence-dependent test failures. A test-only fixture reset fixed them.
- SQLite SUM produced a tiny floating-point residue during a refund and reversal test. Sums now use individual Decimal values. The reversal must cancel exactly.
- `sh mm check`, migration drift check, Nepali catalog compilation and Gunicorn configuration parsing passed. A temporary production settings check reported security.W004 for unset HSTS. Seven distinct private credential files matched the demo account hashes without displaying values. The Compose YAML parsed. An engine was unavailable.
- Chrome loaded the homepage, all 17 published pages and seven role dashboards at widths 390, 768 and 1280. It toggled the mobile menu and locale, searched by MM number with Nepali digits, opened office workflows and created in-memory PDFs for payment receipt, invoice, individual report, class reports and admit cards. Screenshots are local only. Print output on hardware, assistive technology and human interpretation remain open.

## Evidence map

Source-level coverage and work that still needs tests are listed in [FEATURE_MATRIX.md](FEATURE_MATRIX.md). Run `sh mm makemigrations --check --dry-run` and `sh mm check_journal` with each release. Use only synthetic data. Browser, database and concurrency tests do not require resetting the user's database.

## Confirmation on 22 December 2026

Reran the combined SQLite, Chrome and contention suite on ee257a5 without recording new screenshots. All 76 tests passed in 26.917 seconds. The seven roles retained the query counts above. Sequential median dashboard times were 4.2 ms for parent, 4.0 for student, 6.3 for teacher, 4.2 for principal, 20.5 for accountant, 17.2 for founder and 15.2 for administrator. The 21 simultaneous requests ranged from 54.2 to 178.3 ms. These short runs vary with local load. The PostgreSQL results above are from the 20 December rehearsal.

Repeated the SQLite restore, protection-trigger count, original-table comparison, journal check, migration drift check and catalog check. All passed. The local link check covered 19 Markdown documents and 31 internal links.

## Phase 5 office milestone

The SQLite regression run passed 89 tests in 13.996 seconds. A private PostgreSQL rehearsal imported the masked snapshot and validated 62 tables through archive and restore. The 90 tests including contention passed in 24.368 seconds. New cases in school/test_phase5.py cover failed and repeated admission conversion, permissions, CSV rollback, term identity, initial drafts, publication of preschool domains, BLE and SEE practice, calendar overrides, grade jumps, duplicate receipts, billing restart, closed periods, custody, reminders and private documents. Times are specific to this host.

## Phase 5 final local verification • 23 December 2026

| Run | Passed | Django elapsed |
|---|---:|---:|
| `sh mm test` | 96 | 13.700 s |
| `sh mm test school school.browser` | 97 | 23.431 s |
| `MM_DISK_TESTS=1 MM_CAPTURE=.local-qa sh mm test school school.browser school.loadcheck` | 98 | 42.678 s |
| PostgreSQL 16.2, private socket, school and school.loadcheck | 97 | 30.275 s |

Runs overlap. Chrome used SQLite. PostgreSQL timing excludes provisioning and restoration. Chrome tested home, 17 published pages and seven dashboards at 390, 768 and 1280 pixels. It exercised English and Nepali, phone menu focus, device dark colours, scoped lookup, class documents, payments, invoices and an admission from public form through registration and invoice. Captures stayed in the ignored owner-only .local-qa folder. No hardware printing or screen reader validation occurred.

The PostgreSQL rehearsal compared 62 tables at import and archive restore, including 1,000 pupils and 2,910 entries. Signed and absolute amounts were 154,000,000 and 460,300,000 paisa. Relationship, constraint and rollback checks passed. The original SQLite file matched all original columns in 45 school tables. All original triggers remained among 48 SQLite triggers. Journal replay verified 1,073 allocation movements. The higher journal counts printed by loadcheck refer to disposable test records.

| Role | SQL per dashboard on each engine | SQLite median ms | PostgreSQL median ms |
|---|---:|---:|---:|
| Parent | 15 | 4.8 | 9.4 |
| Student | 15 | 4.4 | 9.0 |
| Teacher | 24 | 6.2 | 8.0 |
| Principal | 22 | 4.5 | 5.8 |
| Accountant | 29 | 20.4 | 15.6 |
| Founder | 21 | 17.2 | 11.8 |
| Admin | 27 | 15.3 | 13.3 |

One query capture and three sequential timings per role. After the four contention checks and three concurrent dashboard rounds, seven clients each ran 90 requests alternating dashboard, a role-specific page and search. Every mixed GET returned HTTP 200. Percentiles use nearest rank. One run per engine, local Django clients with independent connections, no real network, browser rendering, long soak or production throughput inference.

| Engine | Requests | Wall seconds | Requests/s | Median ms | p95 ms | Maximum ms |
|---|---:|---:|---:|---:|---:|---:|
| SQLite on disk | 630 | 9.45 | 66.6 | 56.75 | 257.2 | 1,040.7 |
| PostgreSQL | 630 | 5.69 | 110.6 | 50.3 | 129.9 | 166.9 |

The encrypted SQLite snapshot and immediate verification took 0.031 seconds in the command. A separate fresh-file restore and integrity verification took 0.160 seconds including process startup. Test archives cover invalid keys, corrupted ciphertext, unsafe permissions, foreign-key violations, refusal to overwrite, interval execution and retention. These warm local timings do not establish recovery objectives.

Django system checks, migration drift, dependency compatibility and Ruff formatting and selected correctness checks passed. The catalog validator matched 304 translations and 193 literal template labels. The separate dependency audit returned one finding for Pillow 13.0.0. See [SECURITY.md](SECURITY.md). No finding was suppressed.
