# Feature matrix

Status applies to a local, single-school demonstration. **Implemented** means the named local workflow exists. **Partially implemented** identifies an explicit gap. **Untested** means preparation exists with no direct verification. **Blocked** identifies an external dependency. **Planned** describes work outside this release. Related features with the same status and evidence share a row. Source and test paths are relative to school/ unless otherwise marked. See [TESTING.md](TESTING.md) for actual runs. Readiness for school use is a separate decision.

## Phase 5 review

All 88 original groups remain listed. The local scope includes **65 implemented**, **9 partially implemented**, **11 planned**, **3 blocked** and **0 untested** groups. A tested subset of a larger requirement remains partial where the rest is outstanding. The [hosted run](https://github.com/subedi65/Mini-Mountain/actions/runs/51515949948) exercises checks, browser and database suites plus Compose. Its independent dependency audit has an unresolved [Pillow finding](SECURITY.md#phase-5-boundary-review). Status counts do not measure production readiness.

## Public website and communication

| Feature | Status | Source | Evidence and scope |
|---|---|---|---|
| Homepage, original school illustration, independent demo designation, live pupil, teacher and class counts | Implemented | views.py, content.py, templates/home.html, templates/campus.svg | test_content.py headcounts, browser.py |
| About, history, founder and principal messages, academics, faculty, facilities, activities and achievements | Implemented | templates/home.html, management/commands/seed.py | browser.py visited each route. Content is fictional and includes placeholders. |
| Admissions application, contact enquiry, review queue, status and local reply | Implemented | views.py, content.py, admin.py | test_content.py contact and inbox, tests.py public |
| Direct conversion of an accepted application into a registered pupil | Implemented | admissions.py, pilot_models.py, templates/admissions.html | test_phase5.py checklist, duplicate, atomic conversion, retry and parent scope |
| Editable school identity, headline, bilingual copy, drafts, publishing and navigation | Implemented | models.py Page and Branding, admin.py, content.py | test_content.py draft and editor |
| Announcements, events, holidays, bilingual notices and calendar | Implemented | views.py, templates/home.html, management/commands/pilot_demo.py | browser.py pages 1 and 11, test_registry.py locale |
| Gallery categories, still photo upload, size and type checks, re-encoding, alternative text and published-only delivery | Implemented | content.py, models.py Page | test_content.py draft and upload rejection |
| Video gallery | Planned | templates/home.html provides placeholder copy | No video upload or playback integration |
| Search metadata and discovery | Partially implemented | templates/base.html | Page titles and descriptions exist. Demonstration indexing intentionally disabled. |
| In-portal notifications, notices and parent-teacher messages | Implemented | views.py, dashboard.py, templates/quick.html | tests.py office, test_content.py family |
| External notifications, SMS and real email | Planned | mountain/mail.py at project root handles local files only | test_security.py checks recovery restrictions |

## Records, staff and school services

| Feature | Status | Source | Evidence and scope |
|---|---|---|---|
| Student registration, permanent MM IDs, profiles, guardian links and multiple children | Implemented | models.py, views.py, security.py | tests.py cycle, test_content.py family |
| Sessions, levels Nursery through 10, sections, unique rolls and enrollment history | Implemented | models.py, admin.py, management/commands/seed.py | test_registry.py progression, tests.py cycle |
| Scoped name and ID search, Nepali numerals, status, class, session, order, pagination and outstanding filter | Implemented | views.py, templates/directory.html, templates/pager.html | test_registry.py directory, browser.py |
| Validated student CSV import, bulk registration, safe roster CSV export | Implemented | registry.py, management/commands/import_students.py, exports.py, views.py | test_registry.py rollback, empty upload, invalid ID and spreadsheet formula cases |
| Bulk staff CSV transfer | Implemented | registry.py | test_phase5.py staff CSV. Profiles for existing staff accounts only |
| Promotion, section transfer, change of status, graduation and preservation of previous results | Implemented | views.py, progress.py, operations.py | test_registry.py graduation and progression |
| Printable ID and status certificate, safe placeholder portrait | Implemented | templates/desk.html, templates/style.css | test_registry.py graduation, profile browser inspection |
| Private student photograph capture, real signatures and extended certificate templates | Partially implemented | pilot_models.py Portrait and Stationery, templates/desk.html | test_phase5.py private documents. Selectable synthetic portraits only. No signatures, capture or uploads |
| Staff profiles, employment dates, contracts, teacher assignment and subject workload | Implemented | registry.py, admin.py, attendance.py | test_registry.py profile, test_operations.py payroll, browser.py |
| Student bulk register, late arrival, approved leave, reasons, correction audit and absence explanation | Implemented | attendance.py, views.py, models.py RollChange | test_operations.py roll, test_security.py manipulated explanation |
| Student and staff summaries by day, month and year, attendance exports, workload hours | Implemented | attendance.py, exports.py | test_operations.py roll and payroll, browser.py |
| Staff attendance, teacher and student leave requests and approval | Implemented | admin.py, attendance.py, views.py | tests.py office, test_content.py leave, browser.py |
| Basic salary, allowance, deductions, pay statements and linked postings | Implemented | attendance.py, templates/personnel.html | test_operations.py payroll |
| Tax, withholding and statutory payroll | Planned | No statutory module | Requires professional review |
| Books, titles, individual copies, search, student and staff lending, return, renewal, availability, overdue and CSV reports | Implemented | resources.py, operations.py, templates/resources.html | test_operations.py loans, browser.py library |
| Asset categories, equipment, quantity, condition, purchase, issue, adjustment, maintenance, audit and stock export | Implemented | models.py Stock, resources.py Movement, operations.py | test_operations.py inventory |
| Equipment holder custody, physical counts and overdue follow-up | Implemented | custody.py, operations.py, templates/quick.html | test_phase5.py custody, physical count, over-return and private overdue alerts |
| Two synthetic bus routes, vehicle registration, stops, runs, capacity and pupil assignment | Implemented | models.py Bus, resources.py Stop, operations.py | test_operations.py transport, management/commands/pilot_demo.py |
| Driver and assistant profiles | Implemented | pilot_models.py Crew and VehicleDeadline, operations.py | test_phase5.py crew reminders. Local profiles and due dates only |
| Bus eligibility, daily passenger list, printing, export, fuel efficiency, expense, maintenance and next service | Implemented | operations.py, finance.py, resources.py | test_operations.py transport and run validation, test_finance.py old bus evidence |
| Real boarding and pickup confirmation, GPS and live bus tracking | Planned | No external service | Current assignment lists only |

## Financial workflows

| Feature | Status | Source | Evidence and scope |
|---|---|---|---|
| Class fee categories and rates, monthly tuition, admission, bus, computer, dance, singing, optional activities and exam fees | Implemented | models.py Fee, admin.py, management/commands/seed.py | test_finance.py schedule and optional charges |
| Opt-in monthly or interval billing, AD and BS periods, manual and foreground worker generation, duplicate prevention | Implemented | finance.py, management/commands/bill.py and billing_worker.py | test_finance.py scheduling, collision and rates, loadcheck.py concurrent batches |
| Worker supervision and unattended restart | Partially implemented | management/commands/billing_worker.py, finance.py | test_phase5.py billing worker retry, interruption and restart. No installed supervisor |
| Historical rate versions, dated class, status, bus, guardian, sibling and aid evidence, invoice basis | Implemented | ledger.py, billing_history.py, finance.py, management/commands/record_eligibility.py | test_finance.py transfer and bus history, migration 0021 |
| Historical fee schedules and per-pupil optional enrollment periods | Implemented | pilot_models.py Schedule, ServicePeriod, finance.py | test_phase5.py immutable schedules and activity period. Legacy settings remain the baseline |
| Scholarships, sibling discounts, exceptional credits, independent decisions and paisa rounding | Implemented | finance.py, books.py, views.py | test_finance.py aid, full aid, independent decision and review |
| Prior balances, partial payment, advances, targeted multi-invoice allocation, oldest charges and signed allocation changes | Implemented | ledger.py, billing_history.py | test_finance.py allocation and advance, allocation deltas and print |
| Held refundable deposits, linked returns, partial refunds, full reversals, corrections and immutable records | Implemented | finance.py, ledger.py, migrations 0019 and 0021 | test_finance.py deposits, refunds, guards, rechecks, loadcheck.py refund race |
| Maker and checker separation, financial audit trail, original reference validation and rollback | Implemented | books.py, finance.py, models.py Entry | test_finance.py approval, duplicate, atomicity and rollback tests |
| Detecting a second cash posting under an unrelated reference, external bank reconciliation | Partially implemented | views.py, finance.py | test_phase5.py repeat payment warning. No external reconciliation |
| Daily cash reconciliation, variance, posting locks, monthly close and founder reopening | Implemented | finance.py, books.py, ledger.py | test_finance.py close and reopen, test_phase5.py unresolved day blocking, variance acknowledgement and report headings |
| Expenses, salary, transport and inventory costs with posting references | Implemented | attendance.py, operations.py, chart.py | test_operations.py payroll, inventory, transport |
| Chart configuration, paired entries, trial balance, cashbook, income, balance sheet and reconciliation | Implemented | ledger.py, chart.py, books.py, management/commands/check_journal.py | test_finance.py books, live synthetic ledger and restore checks |
| Daily, monthly and annual reports, aggregate founder financial analytics, current class debt ranking and outstanding pupil list | Implemented | finance.py, views.py, templates/finance.html and summary.html | test_finance.py roles and statements, browser.py |
| Student statements, printable invoice, receipts and HTML download with allocation history | Implemented | views.py, templates/receipt.html, receipt_download.html, allocation.html | browser.py PDF, test_finance.py receipt permissions and allocation history |
| Historical as-of aging, statutory statements, depreciation and local compliance review | Partially implemented | finance.py, books.py | test_phase5.py validates replay and 30, 60 and 90 day age bands by posting date. Depreciation and statutory review remain open |

## Teaching, examinations and family access

| Feature | Status | Source | Evidence and scope |
|---|---|---|---|
| First, Second, Third and Final terminals, exam creation, class subjects, venues, exam and lesson timetable clashes | Implemented | models.py Exam, academic_models.py, admin.py, academics.py | test_academics.py clash and timetable, browser.py |
| Permanent term IDs and exception calendars | Implemented | terms.py, migrations/0022_office_workflows.py, attendance.py | test_phase5.py terminal rename, calendar and exception |
| Subject-specific full and pass marks, written, internal, practical and configurable grade bands | Implemented | models.py Exam and Result, academics.py | test_academics.py bulk and criteria |
| Preschool developmental assessment and configurable rubric labels | Implemented | academic_models.py Rubric, academics.py | test_academics.py development and roster rubric test |
| Structured multi-domain preschool scoring | Implemented | academics.py, progress.py, pilot_models.py | test_phase5.py draft and domain publication |
| Advisory financial clearance, individual and class admit cards without automatic exclusion | Implemented | academics.py, templates/desk.html and cards.html | test_academics.py scope, browser.py admit PDF |
| Single and bulk teacher marks, invalid score rejection and transaction rollback | Implemented | views.py, academics.py, models.py | tests.py cycle, test_academics.py bulk, loadcheck.py |
| Draft, submission, verification, rejection, approval, release and authorized corrections with prior snapshot | Implemented | academics.py, progress.py | test_phase5.py initial drafts and test_academics.py publication, rejection and revision |
| Principal verification, family visibility after publication, individual and bulk printable reports | Implemented | progress.py, academics.py, templates/score.html and cards.html | test_academics.py publication and comparison, browser.py |
| Subject statistics, term comparisons, weighted annual summary, percentage and pass criteria, history export | Implemented | academics.py, progress.py, views.py | test_academics.py annual and comparison, test_registry.py progression |
| Automatic progression overrides and documented exceptions | Partially implemented | progress.py, views.py | test_phase5.py independent grade jump approval. Normal progression remains manual and incomplete annual results are advisory |
| Class 8 BLE and Class 10 SEE practice records | Implemented | academic_models.py Preparation, admin.py, templates/annual.html | test_phase5.py class eligibility, saved practice and linked family history. Internal practice only |
| Timetables, homework, materials, class notices and teacher messages | Implemented | models.py Lesson and Message, views.py, dashboard.py | tests.py office, test_content.py family |
| Parent switching, linked-child access, student self-service, transport details, leave, attendance, balances and downloadable documents | Implemented | access.py, views.py, dashboard.py | test_content.py family and leave, test_security.py isolation, browser.py |

## Interface, localization and operations

| Feature | Status | Source | Evidence and scope |
|---|---|---|---|
| Responsive light theme, original branding, local typography, breadcrumbs, collapsible sidebar, role shortcuts and seven dashboards | Implemented | templates/base.html, navigation.html, style.css, dashboard.py | browser.py three widths, seven accounts |
| Accessible labels, keyboard focus, form confirmation, invalid fields, loading, empty and error feedback | Partially implemented | templates/base.html and style.css, mountain/errors.py | browser.py tests Escape and focus, phone layouts and print. Independent assistive technology review remains open |
| Charts, current statistics, linked period filters, scoped search, sorting, table pagination and reporting | Implemented | templates/summary.html, directory.html, finance.html, pager.html, operations.py | browser.py, test_registry.py directory, test_content.py headcounts |
| Unified search across modules, optional dark theme | Implemented | search.py, templates/search.html, templates/style.css | test_phase5.py scoped queries across seven roles, browser.py desktop and mobile checks. Device colour preference selects dark mode |
| English and Nepali catalogs, fallback, bilingual notices, translated dashboard and selected print fields | Partially implemented | locale.py, locale/ne/LC_MESSAGES, templatetags/labels.py | 304 translations compiled. test_registry.py, browser.py. Some specialist fields retain English fallback |
| Gregorian and BS display, validated BS input, Nepali digits, monthly periods, session labels, holidays, NPR and Kathmandu dates | Implemented | locale.py, finance.py, templatetags/labels.py, models.py | test_calendar.py checks 1,512 BS month starts and last month, test_finance.py rates |
| Physical printer, rural phone network, screen reader and native-language sign-off | Blocked | templates/style.css and local captures | Requires devices and human reviewers |
| Seven individual role passwords, provisioning, activation, revocation, password change, temporary password, reset and console recovery | Implemented | security.py, management/commands/recover.py, mountain/mail.py | test_security.py accounts, access creation, reset and private files. Demo recovery only. |
| Session limits, throttling, optional staff TOTP and authentication audit events | Implemented | security.py, models.py AccessState and AttemptWindow | test_security.py OTP replay, throttle and session lifetime |
| Protected OTP key management, independent device recovery, secure external delivery and retention policy | Planned | Private database storage and local recovery only | Requires security review |
| Role, resource and family authorization, private documents, CSRF, input and upload validation | Implemented | access.py, security.py, views.py, content.py | test_security.py isolation, test_finance.py roles, test_content.py upload |
| Independent penetration testing and school privacy review | Blocked | docs/SECURITY.md | No outside assessment commissioned |
| Django modular monolith, environment separation, secret injection, WSGI, static assets, private storage, health and redacted logs | Implemented | mountain/settings.py, wsgi.py, logging_safe.py, security.py | System checks, Gunicorn parser, test_security.py. Live proxy and storage installation remain open. |
| SQLite online backup, isolated restore, PostgreSQL rehearsal, archive command, counts, relationships, triggers and financial comparison | Implemented | management/commands/verify_backup.py, restore_copy.py, archive_database.py, project scripts/rehearse.py | TESTING.md recovery evidence, test_finance.py database guards |
| Dockerfile and local Compose topology | Implemented | Dockerfile, compose.yaml, mountain/compose.py and .github/workflows/quality.yml | [Ubuntu cold start and restart](https://github.com/subedi65/Mini-Mountain/actions/runs/51344775447/job/158625068407) verified 1,000 pupils and 2,910 entries. Native Apple Silicon execution remains open |
| Scheduled backup job, encrypted off-site retention and timed disaster recovery | Partially implemented | management/commands/local_archives.py and archive_database.py | test_archives.py schedule, key, retention and integrity. Local recovery timed in TESTING.md. No off-site copy or installed service |
| Production service identities, HTTPS, proxy, HSTS and deployment | Blocked | mountain/settings.py and docs/DEPLOYMENT.md | security.W004 remains. No verified environment or deployment authorization. |
| Deterministic fixtures for 1,000 students, 40 staff, guardians, 26 sections, two buses, four terms, attendance, marks, fees, payments, aid and notices | Implemented | management/commands/seed.py and pilot_demo.py | tests.py, test_content.py, browser.py and database counts |
| Database indexes, constraints, immutable guards, migration preservation and transaction consistency | Implemented | migrations 0018–0022, ledger.py, pilot_models.py | test_finance.py and test_phase5.py database guards, 45 original tables compared in both directions |
| Concurrent staff, family and pupil clients, duplicate worker and writer races, query counts and local response times | Implemented | loadcheck.py, testing.py | TESTING.md reports seven clients, 630 mixed requests per engine and four writer races |
| Production-scale sustained demand, failover and multi-school isolation | Planned | One school per database today | No production capacity claim |

## Future expansion

| Feature | Status | Source | Evidence and scope |
|---|---|---|---|
| AI administrative assistant, question paper generation and lesson planning | Planned | No integration | Deferred by instruction |
| Nepali voice assistant, document scanning and OCR | Planned | No integration | No service enabled |
| Automated school-wide narrative reports | Planned | Existing financial and academic reports only | No automation provider |
| eSewa, Khalti and other online payments | Planned | No gateway | Local accounting only |
| Native mobile application and multi-school SaaS | Planned | Server-rendered browser application | No native client or shared tenant service |
