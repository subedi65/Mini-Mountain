# Verification

From the prepared workspace with Google Chrome installed, run

```sh
sh mm check
sh mm makemigrations --check --dry-run
sh mm test
MM_DISK_TESTS=1 sh mm test school school.browser school.loadcheck
sh mm verify_backup
```

## Recorded Phase 3 run

The combined command passed 55 tests in 20.757 seconds. This includes the browser scenario and one file-backed concurrency rehearsal. The other 53 tests run under normal Django discovery. No pending model differences or Django system-check issues were reported in demo mode.

The first combined rehearsal revealed sequence counters persisting between the Chrome and concurrency fixtures. Both isolated transaction test cases now request sequence resets before setup. No reset was run on the workspace database.

| Role | Dashboard queries | Warm request median, ms |
|---|---:|---:|
| Parent | 25 | 6.8 |
| Student | 20 | 5.8 |
| Teacher | 21 | 7.3 |
| Principal | 20 | 4.4 |
| Accountant | 27 | 34.1 |
| Founder | 21 | 32.0 |
| Administrator | 26 | 48.7 |

Each role used a distinct authenticated Django test client. The query count was taken on a separate warm-up request. Medians cover three sequential requests per role. Three additional synchronized rounds of seven clients returned 21 successful responses in the range 70.6–254.4 ms per request. Tests used 1,000 pupils on the development machine. These are server-side Django timings without a network, proxy, password login, browser paint or simulated mobile link.

Separate concurrent pairs attempted one identical payment reference, one identical marks row and one daily scheduled job. Each created one logical result. The job created a class batch once. SQLite IMMEDIATE transactions serialize writers. This demonstration does not quantify PostgreSQL behavior, sustained demand, horizontal scaling or safe production capacity.

## Coverage

- tests.py exercises the original end-to-end Django client workflow and access boundaries, including staged result review.
- test_finance.py covers rates, targeted payments and advances, refunds, reversals, aid, duplicates, approval boundaries, final record guards, rollback, period closing, reporting and receipts.
- test_academics.py covers mark limits, batch rollback, teacher scope, class cards, grade thresholds, developmental feedback, publication, rejected corrections and overlapping slots.
- test_registry.py, test_operations.py and test_security.py cover CSV injection and validation, enrollment changes, payroll, attendance edits, capacity, stock, loans, role management, temporary access, reset links, OTP replay, throttling and cross-family URLs and writes.
- test_content.py covers publication, image re-encoding and rejection, enquiries, local mail and supplemental guardian links.
- test_calendar.py checks every BS month start from 1975 through 2100, plus days 2 and 28 onward, selected invalid inputs, and Devanagari digits. These are library consistency and round-trip tests, not independent calendar certification.
- browser.py checks all seven role dashboards and the homepage plus 17 published pages at 390, 768 and 1280 pixels. It checks key office routes and intercepts the print action before generating PDFs for a receipt, invoice, individual report and class reports and admit cards. This is a print smoke test. For private screenshots set MM_CAPTURE to an existing ignored directory.
- verify_backup restores a temporary snapshot and compares dumps and SQLite checks. restore_copy was also exercised against a retained pre-upgrade snapshot.

Unverified areas include physical printing, a screen reader review, long-running worker restart behavior, PostgreSQL migration execution, a public host, SMTP delivery and real-school policy or language acceptance.

A final loopback-only run using the prepared database returned HTTP 200 for the health check, homepage, login page, admissions page and bundled admin stylesheet. The process was stopped. All seven distinct private demo credential files matched their corresponding database hashes without printing any secret.
