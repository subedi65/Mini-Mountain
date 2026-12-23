# Mini Mountain maintenance
Read README.md and docs/PROGRESS.md first. Keep Django 5.2 and the modular monolith. Local synthetic demo only. Do not expose the server publicly or commit databases, credentials, backups, screenshots or private records.

- Scope every query and POST on the server. Preserve linked family, teacher subject and founder aggregate boundaries.
- Use Decimal for NPR. Post new linked corrections. Never rewrite the journal. Check both manual and worker billing paths. Keep optional charges opt-in.
- Before schema changes run sh mm verify_backup --keep. Preserve existing rows, apply migrations and verify the restore again. Never reset the user's working copy for tests.
- Use sh mm test for integration coverage and sh mm test school school.browser for the Chrome suite. Check sh mm makemigrations --check --dry-run. Update tests and docs/PROGRESS.md with results and outstanding work.
- Maintain English fallback and school/locale/ne/LC_MESSAGES/django.po. Recompile with sh mm compilemessages -l ne -i .envdir -i .venv and include the compiled catalog.

Phase 3 additions
- Run MM_DISK_TESTS=1 sh mm test school school.browser school.loadcheck for combined browser and contention verification. Report observed timings separately from deployment capacity.
- Preserve the database guards in migration 0019. Recheck triggers after any SQLite table rebuild. Keep approval decisions independent and revisions invisible to families until publication.
- Use the seven separate local demo credentials. Never print secrets in tool output. Keep temporary mail and browser artifacts private. Preserve user-authored changes and leave unrelated files alone.

## Phase 4 maintenance

- Keep the demonstration database separate from disposable PostgreSQL and Compose instances. Follow docs/DEPLOYMENT.md for private-socket rehearsals. Never aim tests at a live service.
- Preserve migration 0021 guards and Allocation evidence. Run sh mm check_journal after changes to postings, replay, billing or chart mappings. Compare the original school tables and financial totals after any migration.
- Save browser captures only in an ignored, owner-only directory such as .local-qa. Preserve the independent demonstration notice. Document findings and limitations in docs/TESTING.md and docs/FEATURE_MATRIX.md.
- Use regular fast-forward Git updates only when authorized. Verify the target, outgoing history, private-file exclusions and remote commit. Keep integrations off and development servers on loopback.

## Phase 5 maintenance

- Preserve migration 0022, permanent term links, reviewed admission history and custody evidence. Use new Schedule revisions. Never infer past optional participation from current records.
- Check each search destination against its own role and family boundary. Keep real images out of pupil records. Use only the synthetic portrait choices.
- Keep .mmkey and .mmvault material private. Never print a key or restore over an existing database. Use the temporary test databases for simulation, including tests that interrupt billing.
- Review the dependency audit and open release gates before recommending a pilot. See docs/ACCEPTANCE_TESTS.md and docs/REMAINING_WORK.md.
