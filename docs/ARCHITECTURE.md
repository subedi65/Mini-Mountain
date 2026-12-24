# Request flow
Django routes public pages and authenticated desk requests to school/views.py. Group membership, guardian links and subject assignments determine querysets and valid form choices. Writes and audit rows share atomic transactions. Django admin manages configuration and public copy. Templates render locally without CDNs. Kathmandu local dates are converted to BS for dashboard display. Keep one independent database per demo school. Introduce tenant keys and scoped constraints before sharing infrastructure.

school/finance.py centralizes posting, fee generation, statement and close logic. The bill and billing_worker commands use the same service as the portal. school/academics.py shares score validation between single and class entry and scopes term printing. school/registry.py uses the CLI importer inside an atomic web upload. school/locale.py selects the session locale and converts BS input. Admin CSS and JS are served locally for this demo.

## Phase 3 modules

- school/ledger.py, chart.py and books.py handle posting controls, account pairs, invoice allocation replay and reports. The billing job locks one database row and records successful scheduled days. Additional journal serialization protects posting and close checks. The invoice reference provides a second duplicate barrier.
- school/progress.py keeps a published score visible during review of a proposed replacement. ReviewLog retains revision snapshots. A teacher may propose a change, and the principal handles verification, approval and release. Permanent TermExam links group exams. Annual eligibility requires published numeric assessments for all four slots in each subject, a total weighted by maximum marks, and room-level percentage and pass rules. It does not automatically promote pupils.
- school/attendance.py records bulk changes and staff pay. school/operations.py coordinates cash expenses with stock and vehicle activity inside one database transaction. Stock holds copies and equipment, with separate loan and movement records.
- school/content.py validates uploads, serves published derivatives and exposes branding. Public page roles use the original seeded navigation IDs. Rows default to draft. Staff can manage event dates, holidays, announcements and gallery albums. Media derivatives are stored in the database, included in the SQLite snapshot and served through an authorization-aware route.
- school/security.py and access.py provide account state, role checks and linked pupil scope. school/dashboard.py assembles role-specific counts and household summaries. The generic office configuration area uses Django admin.

## Environment preparation

Local mode uses SQLite, loopback hosts, private file email, Django's development server and generated keys. The production settings branch requires MM_ENV=production, MM_SECRET of at least 50 characters, MM_HOSTS, an absolute MM_PRIVATE_ROOT outside the application and PGDATABASE, PGUSER, PGPASSWORD, PGHOST and optional PGPORT. Secrets must be injected outside Git. The PostgreSQL client uses certificate verification. The server needs a trusted CA and matching hostname. TLS and secure cookies are enabled for that branch. External delivery is disabled and the production reset endpoint is unavailable.

Gunicorn, psycopg and Pillow are pinned in requirements.txt. The WSGI module is mountain.wsgi:application. The production settings branch expects collected assets under static-root and a separate private media path. It does not expose arbitrary media. Configure a trusted TLS proxy, static file service, secure logging and private storage before deployment. GET /health/ performs SELECT 1 and gives a status-only response. Warning logs for requests omit request bodies and URL paths.

Gunicorn configuration parsing and the Django production settings check ran with temporary configuration. The deployment check warned that HSTS was unset. Keep HSTS disabled until the target domain and end-to-end TLS are verified. The Phase 4 migration and restore rehearsal used a disposable PostgreSQL 16.2 cluster. Docker remains untested. No public endpoint was created.

## Phase 4 boundaries

- school/billing_history.py receives enrollment, student and guardian-link changes, resolves the latest effective household per pupil and derives allocation changes when the journal is posted. Enrollment moves and aid decisions persist state through the same transaction. The original bulk fixture explicitly reconstructs opening settlement records. Future bulk writers must provide equivalent history.
- school/security.py checks the authentication epoch, forced change state and absolute session lifetime. Request counters are shared through the active database. mountain/mail.py writes only to the owner-only local mailbox. mountain/errors.py renders safe failure pages without contacting the database.
- school/dashboard.py batches household cards. The office directory uses scoped queries and page-level enrollment prefetch. Accounting totals read selected columns and add Decimal values in Python. The chronological replay cost still grows with a pupil's history.
- scripts/rehearse.py uses mountain/rehearsal.py for isolated imports. The SQLite demonstration, temporary PostgreSQL cluster, optional mountain/compose.py container setup and production settings have separate data paths. See DEPLOYMENT.md for configuration and recovery.

## Phase 5 modules

- school/admissions.py accepts decisions only from the office, links newly created or existing parent accounts and uses the same invoice service as the accountant. The source application, immutable events, admission and resulting student remain traceable.
- school/pilot_models.py adds office and schedule records. school/terms.py assigns stable slots on room and standard exam creation. Raw fixture loading skips the hooks and loads recorded mappings. Custom exams need explicit mappings. ReviewLog retains domain snapshots.
- school/custody.py locks the asset and journal before recording counts and holder changes. school/search.py builds limited per-module results for each role, with authorization repeated on the target page. The only shared cacheable application resource is the static stylesheet.
- The local_archives command keeps encrypted SQLite rotation separate from the PostgreSQL archive and restore path. The GitHub workflow uses disposable synthetic databases and does not receive workstation files or credentials.
