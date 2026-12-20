# Data model and recovery

Student IDs are permanent. An enrollment is unique by pupil and room, with one current enrollment and unique rolls per room. Use a separate Room for each class, section and academic session. Promotion closes the prior enrollment. Transfer and graduation change student status. Existing attendance, marks and pupil-level finances remain available. Current attendance and automatic billing use active pupils.

## Journal

- Ledger amounts use Decimal NPR. A charge is positive, a collection or credit negative. The voucher pairs the same absolute amount on one debit and one credit account. The journal uses the original entry amount, so the two sides cannot differ. Each reversal swaps the previous pair.
- Accounts 100, 110, 200, 400, 500, 510 and 520 represent cash, pupil accounts, deposits held, fees, general expenses, salaries, and aid or credits. School settings permits account creation and label changes. Expense entry can choose a custom expense account. Core category mapping remains in school/chart.py.
- The student statement replays signed entries. Each payment may prioritize specific invoice IDs. It consumes those charges in ID order and then the oldest open charges, carrying any remainder forward. Credits and advances reduce later charges. Linked refunds and reversals change the source amount before replay. A recalculated allocation may therefore differ from a prior view. Payment priority and financial entries remain stored. Per-allocation snapshots are not saved.
- Legacy Deposit charges remain receivables. New Deposit received and Deposit return entries are separate custody transactions excluded from fee balances. Pupil advances remain netted against receivables in the general ledger.
- The first rate is the original Fee. Add immutable Rate records to change amount and aid eligibility from a specified billing boundary. Use the Gregorian date equivalent for a BS month start. The invoice retains the applied policy, amount and discount description. Calendar, schedule, active roster and household eligibility are not fully versioned. Review those inputs before backfilling.
- Recurring eligibility uses the configured first and last months inclusive and interval in months. The fee named Bus is limited to riders. Other optional services must remain manual unless the whole class participates. Do not change a live schedule across calendars without a cutover review. Existing invoices are keyed by pupil, category name and month label. A new reference cannot identify the same underlying cash event automatically.
- Cash closes lock that day's cash postings. Founder period changes are append-only events for Gregorian accounting months. A month lock checks posting month and invoice period start. Reopening a month leaves individual closed days intact. Corrections are posted in an open period, without editing history.
- Approval requests preserve the maker, decision, checker, note and timestamps. Linked amounts are validated again at approval. Journal, voucher, period, audit, assessment history and related finalized rows have database triggers under migration 0019. SQLite connections register a reset flag for isolated Django flush operations. Direct database access remains a privileged operation.

These are internal demonstration books. They have no verified Nepalese tax treatment, prescribed financial statement formats, filing rules, payroll withholding, depreciation, bank reconciliation or statutory compliance. Have a qualified local accountant review mappings, opening balances and reporting before adoption.

## Backup and restore

Run `sh mm verify_backup --keep` to write a private .local-backup-* file using SQLite's online backup API. The command copies it into a separate scratch database, compares SQL dumps and checks integrity and foreign keys. Without --keep the copies are temporary.

To restore into a new private sibling file, run `sh mm restore_copy .local-backup-YYYYMMDDHHMMSSffffff` with a trusted filename from this checkout. The result is under .local-restored-*.sqlite3. It never replaces db.sqlite3. Verify the copy in isolation. For a deliberate cutover stop writers, preserve the current database, restore the matching application and secrets, migrate the verified copy and reconcile counts and balances before reopening. Snapshots do not include keys, mail, static files or credential files. These commands are SQLite-only.

## Migration result

The prepared database reached 0019. A read-only EXCEPT comparison of every original school table against the pre-upgrade snapshot found all 11,420 old rows unchanged on their prior columns. Supplemental records and new columns were added. Authentication credential hashes and demonstration emails intentionally changed outside the school tables. The upgraded database retained 1,000 students, 1,000 enrollments, 5,000 attendance rows, 1,000 results and 2,910 ledger entries. Signed ledger total remained 154,000,000 paisa. There were 2,910 corresponding vouchers with NPR 4,603,000.00 on each side. SQLite returned integrity ok and no foreign-key violations.
