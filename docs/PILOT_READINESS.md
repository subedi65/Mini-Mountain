# Pilot readiness

**Ready for supervised local evaluation with fictional records. Real-data operation and public deployment remain on hold.**

The application runs on Django 5.2 with a preserved SQLite demonstration. PostgreSQL migration and restore were exercised independently in an ephemeral cluster. The prepared local database has 1,000 students, 40 staff profiles, two buses, 5,000 attendance rows, 1,000 results and 2,910 paired postings. The prepared ledger is described in [DATABASE.md](DATABASE.md).

## What can be evaluated now

Begin with the [founder walkthrough](DEMO_SCRIPT.md) and [acceptance tests](ACCEPTANCE_TESTS.md). Resolve the open dependency advisory before real use. Use [DEMO.md](DEMO.md) for eleven role-based exercises and [USER_MANUAL.md](USER_MANUAL.md) for the working procedures. Verify search, enrollment, current billing, allocation details, independent review, class attendance, publication, family access and office operations. Use a separate disposable synthetic checkout for practice transactions. Retain a named observer and record discrepancies without copying credentials or private records.

## Entry criteria for a school pilot

| Owner | Evidence required before advancement |
|---|---|
| School office and principal | Approve enrollment dates, four-term naming, promotion exceptions, preschool rubric, timetable and correction responsibilities. Check linked-family consent and staff visibility. |
| Accountant and founder | Reconcile opening classifications, historical eligibility evidence, deposits, advances, corrections, cash closing and independent approvals. Obtain qualified review of local reporting obligations. |
| Teachers and parents | Complete representative tasks in English and Nepali, including low-end phones, keyboard and screen-reader navigation. Confirm terms and error messages. |
| Printer operator | Print a fictional receipt, invoice, ID, certificate, report and admit card. Verify margins, page separation, signatures, Devanagari glyphs and legibility. |
| Infrastructure and security reviewers | Run Compose locally, verify least privilege, private storage, HTTPS, proxy trust, protected OTP keys, recovery approvals, credential delivery, backups, restore times and incident response. Measure sustained mixed use. |

Use [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md) for sign-off. The automated checks are repeatable local evidence. No human or professional approval is implied.
