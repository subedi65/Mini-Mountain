# Mini Mountain
Independent local demonstration for Bharadashi-06, Jhapa. Only synthetic records. Never expose this development service or use school credentials.

## Start in the prepared workspace
```sh
cat .local-MM_PASSWORD; echo
sh mm runserver 127.0.0.1:8000 --noreload
```
Open http://127.0.0.1:8000/ and choose Portal login. The seven usernames admin, accountant, teacher, principal, parent, student and founder share that randomly generated local demo password. Other profiles have no usable password. Keep the hidden password file private. An MM_PASSWORD override applies at seed time only.

## Fresh clone with uv
```sh
uv venv --python 3.13 .envdir
uv pip install --python .envdir/bin/python -r requirements.txt
sh mm migrate
sh mm seed
```
Then use the start instructions. Environment overrides must be exported in the shell.

## Walkthrough
1. As admin expand Register, choose guardian parent, Nursery A (2083), unused roll 88. Note the new ID. The class determines available fees. Expand Invoice, choose Tuition and enter 2026-10. Configure rates under School settings before billing. Prices are illustrative.
2. Sign out between roles. As accountant search by numeric ID. Open Record, choose Payment, enter 100.75, unique reference DEMO88 and note Cash. Print the receipt. Reuse the reference on retries.
3. As teacher open the pupil, mark Present, then enter 87 for First Terminal English and add descriptive feedback. This demo teacher covers Nursery A English.
4. As principal review the balance and approve & publish on that profile. As parent select the new child and review fees, attendance and print the report. The separate student login is linked to MM-1.
5. As founder check student count, payments and outstanding balances. Refresh after changes.

## Maintenance
Back up first. Only for an expendable local fixture, run `MM_ENV=demo sh mm reset_demo` with the server stopped. This replaces all local records after making a backup. Never run against a shared database. See docs/DATABASE.md. CLI roster intake uses `sh mm import_students file.csv` with header name,guardian,room_id,roll and existing guardian username and room key. The dashboard CSV is a separate display export.

## Upgrading from 22034aa
The prepared workspace has already been migrated. For another copy, stop the old server and worker, run `sh mm verify_backup --keep`, then `sh mm migrate` and `sh mm verify_backup`. Do not seed over an existing database.

## Finance walkthrough
- As admin go to School settings → Fees. Set the first month using Starts and optionally Ends. Both whole Gregorian months are included. Interval 1 is monthly, 3 is quarterly. An empty start leaves the charge manual. The schedule covers every active current pupil in that room. Keep optional services manual unless everyone participates.
- Enable Aid on eligible fees. Set percentages on the pupil's Aid form. Sibling aid requires another active child of the same guardian. Percentages add up to at most 100 and the final net fee rounds half up to paisa.
- Run `sh mm billing_worker` in a separate terminal for automatic billing. It checks at launch and once per Kathmandu day while running. Stop with Control+C. No background service was installed. A one-off run uses `sh mm bill` or `sh mm bill --month 2027-01`. The accountant's Bill action runs the current month. Use explicit months carefully as these use today's roster and rates.
- Post Payment on Record for any partial or advance amount. Negative fee balance means credit. Use Deposit received for refundable cash. Select its original entry on Deposit return. Use Refund against a payment, or Reversal for the exact original unadjusted amount, and include a reason. A corrected posting needs a new reference. Use the Expense panel for expenses, salaries and their reversals. Print from the student's ledger.
- Statements & cash accepts YYYY or YYYY-MM by posting date. The initial dataset was posted together, so its opening transactions appear in the seed month. Close only after counting net cash less opening float. A close blocks further cash posting that day. Outstanding amounts are current, independent of statement period.

## Classroom and office
- Admin → Registry & staff accepts a CSV using the intake header above. Use the displayed class keys. The roster export includes ID, name, status, room ID, roll and guardian. The staff list opens profile editing and subject assignments.
- Promote assigns a new room and roll while retaining the prior enrollment. Update records graduation or transfer. Print a sample status certificate or ID from the profile.
- Admin → School settings → Exams configures each subject's schedule, total, passing score, internal and practical maxima and percentage bands. Written maximum is the remaining total. Use matching term names across subjects. Scoring settings lock once a result exists.
- Teacher → Examinations → Second Terminal English → enter completed rows. First Terminal already has sample scores. Blank rows are skipped. For preschool, select a developmental level and provide feedback without scores. Principal opens the pending pupil to approve and publish. Principal and admin can print term cards from Examinations. Unpaid balances never prevent inclusion.
- Use नेपाली in the header. Portal dates with a format hint accept Gregorian dates or e.g. BS २०८३-०१-०१. Billing periods and Django admin dates remain Gregorian.

See docs/TESTING.md for the complete verification command and docs/PROGRESS.md for limitations.
# Mini-Mountain
