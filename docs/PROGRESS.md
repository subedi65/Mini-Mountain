# Local pilot
Implemented and exercised the acceptance path, seven logins, seeded database and scoped student access. Added editable public copy, application intake, schedules, messages, class materials, leave and office registers. Seed counts verified at 1,000 students, 1,000 enrollments and 2,910 ledger entries.

Combined test run passed three Django tests and one Chrome test. No deployment. Currently preparing local evaluation. CSV intake, reset, printed paper, BS edge dates, office edits and every financial variation still need dedicated tests. CMS navigation assumes original page IDs. Fees are manual per month. Reference uniqueness cannot catch retries with different references. The founder sees gross payment totals including opening fixtures. Localization is partial. Prioritize the controls and gaps in ROADMAP.md before a real pilot.

Finance milestone — 11 Django tests passed. Recurrence is opt-in. Cash close and linked adjustments use serialized SQLite transactions. Local data migration pending verification.
Academic milestone — four targeted tests passed for component grading, permissions, preschool evaluation, printing and approvals.

Registry, interface and integrity milestone — 27 tests passed including Chrome. Applied migrations through 0008. Isolated restores and row comparisons passed.
