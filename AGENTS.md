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
