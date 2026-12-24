# Architecture decisions

## Original development environment

Node, Docker and psql were absent. Django 5.2 on Python 3.13 combines forms, ORM, admin and session auth without a build server. SQLite supports a single local operator. Use PostgreSQL before concurrent deployment. Deterministic fixtures avoid contact data.

## Second milestone
Keep Django and SQLite. IMMEDIATE transactions serialize local financial check-and-write operations. Decimal calculations use signed NPR and round net charges once. Existing invoice references remain authoritative. Preserve old Deposit fee charges as billed amounts because no evidence of collection exists. Track new refundable custody outside receivables. Use opt-in fee schedules and an explicit foreground worker to avoid installing a system service.

Retain existing numeric results as written scores. New component maxima default to zero. Exam-specific JSON bands support varying assessment policies. Staff profiles extend existing login identities. Django gettext catalogs localize the interface while separate CMS fields store translated public copy. The database stores Gregorian dates.

## Phase 3

- Keep existing journal rows and backfill one accounting pair per row. Treat a payment's selected invoice IDs as replayable priorities, with oldest charges next. Recompute after adjustments to preserve the cash source history.
- Use a founder as the independent financial checker. The initiating account cannot decide its request, even if it has multiple staff roles. Keep daily cash closes distinct from monthly accounting locks.
- Keep approved snapshots visible while corrections are reviewed. The same principal role can perform each explicit academic transition. Do not turn school practice marks or automated eligibility calculations into government results.
- Preserve the original pupil count and primary guardians. Add a secondary link for the demonstration household. Divide existing bus registrations into synthetic capacity groups without moving pupils between buses.
- Prefer generated role-specific local passwords and development mailbox reset links. The versioned code contains no actual credentials. Administrator recovery uses a local interactive prompt. Optional TOTP setup stays inside the authenticated portal.
- Use a temporary, random file-backed SQLite database for concurrency checks. The test runner resets identity counters on transaction fixtures that require deterministic IDs. Do not infer production throughput from this rehearsal.

## Phase 4

- Use an additive, immutable record of student, class, active status, transport, household and aid changes. For each billed month choose the last known revision on or before the last calendar day. Multiple revisions on one date use insertion order. Seeded demonstration dates in tests are explicit. The migration creates no fictional earlier eligibility. Future and current invoices use facts available at issue time. Later changes need independent corrections.
- A manual invoice must match its configured calendar and schedule, if any. A blank start remains manual only. An explicit CLI month targets its own calendar. Automatic daily runs cover both. Keep the original unique invoice reference. A reversal preserves the original reference and needs an independently documented follow-up adjustment.
- Store every signed difference in credit allocation with its source, charge and triggering posting. Mark reconstructions. Use exact Python Decimal sums because SQLite aggregate arithmetic can leave a fractional remainder after cancellation. Check voucher totals and replay using `sh mm check_journal`.
- Require each subject's four named, published numeric terminals for a promotion recommendation. Keep the decision advisory. Permit same-session class transfers. Block promotion of inactive pupils and moves into an earlier numbered session.
- Adopt a Unix-socket-only temporary PostgreSQL cluster for local rehearsal. Keep Compose separate from the host demonstration. Keep all external integrations disabled. A shared database counter replaces process-local request limits.

## Phase 5

- Keep the public intake form minimal. The office authenticates, checks synthetic evidence and chooses an existing parent or a new username. Newly created parents receive no login credential during conversion. The admission charge, enrollment and link succeed together or roll back.
- Carry stable term IDs alongside existing captions. Missing or duplicate mappings prevent an annual recommendation. Allow initial drafts and preserve published results during corrections. Require an independent principal permit for a grade jump or a grade change after an annual Review. Routine transfers and incomplete histories retain manual office judgment.
- Use the original Fee as the baseline and append dated changes. Treat any overlap as a whole month of service. Require explicit opt-in for named activities and configurable additional services. A same-amount, same-day warning requires confirmation, while exact references remain unique.
- Keep document sign-off and placeholder portraits fictional. Prefer on-screen library and vehicle reminders. Do not add external communication or tracking.
- Encrypt small local SQLite copies with the maintained Fernet implementation and a separate key. Verification precedes publication and rotation. Use private disposable databases for rehearsal. Never represent same-host backups as disaster recovery.
