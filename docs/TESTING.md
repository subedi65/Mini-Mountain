# Verification
Run from the prepared workspace with Google Chrome installed.

```sh
sh mm check
sh mm makemigrations --check --dry-run
sh mm test
sh mm test school school.browser
sh mm verify_backup
```

The combined suite passed 27 tests. Django creates isolated test databases. The final command reads the configured database and restores a snapshot to a separate temporary file.

- tests.py covers the original cross-role workflow, public intake, office modules, classroom messages and access limits.
- test_finance.py covers duplicate references, manual/worker collision, recurring intervals, eligibility, rounding, aid, cash movement, annual/monthly statements, day lock, balances, payment and deposit returns, reversals, immutability and permissions.
- test_academics.py covers mark bounds, rollback, custom scales, preschool feedback, clearance visibility, restricted results, approval, class cards and comparison visibility.
- test_registry.py covers malformed and duplicate CSV rows, rollback, formula escaping, upload and export, graduation, staff access, locale switching and BS inputs.
- browser.py checks mobile-width logins for all seven roles, all fourteen public pages and homepage at 390 and 1280 px, language switching, key office screens, HTTP errors and browser PDF generation for a receipt, invoice, individual report, class reports and admit cards. The report button's native print dialog is intercepted before PDF generation.

Browser PDF output is a smoke test. No physical printer, long-running scheduler, concurrent load, external gateway, screen reader or disaster-site restoration was tested.
