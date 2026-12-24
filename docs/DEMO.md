# Eleven local pilot exercises

Use fictional information only. The practice transactions below modify the local demo. Start the server and switch accounts using [README.md](../README.md). The example month and IDs refer to the seeded demo. Choose a new period, reference and roll for repeated practice.

## 1. Admit a pupil
On the public Admissions page submit a sample application. Use only an address ending in @example.invalid or leave the optional email blank. Sign in as **admin**. Review the application in Admissions, check synthetic documents and record a reason for approval. For a separate contact enquiry, use Enquiries and set Responded to save a local reply.

In the approved application choose guardian username parent, Nursery A · 2083 and an unused roll such as 88. Confirm and select Register and invoice. Note the new MM number. The class selects the fee schedule. For a CSV batch, open Registry & staff to check the room key and use a different roll for each row. Any invalid row rolls back the batch.

## 2. Generate monthly charges
As **admin** open School settings → Schedules and add a revision for Nursery A Tuition in a fresh demo. Set Effective and Starts to the first day of the current Gregorian month and Interval to 1. Enter a synthetic reason. This affects every eligible active pupil in the class. Add an effective Rate for later price or aid changes. For a BS policy choose the BS calendar before entering versioned rates. Rate dates are Gregorian equivalents of the first day of a billing month.

As **accountant** use Bill and confirm. Repeat for the same period. The second run should create zero additional invoices. Search the new MM number. The invoice reference includes the student, charge and month. The individual Invoice form also supports manual charges.

## 3. Make a partial payment
On the pupil's Record form select Payment, enter NPR 100.75, reference PILOT-P1 and a fictional note. Select an open tuition invoice to prioritize it. The rest goes to the oldest open charges. View the receipt, download its standalone HTML or use the browser print dialog. A payment greater than the balance leaves an advance. Retry with the same reference to check duplicate protection.

## 4. Approve a correction
As **accountant** request a Refund of NPR 10 against PILOT-P1 with reference PILOT-R1 and a reason. The request does not change the balance. As **founder**, open Ledger & approvals, review the original and give a separate decision reason. Approve once. The payment and linked refund remain visible. Net collection from this example is NPR 90.75. For a complete reversal use a separate, unadjusted posting. Reversals require the full amount.

As **admin**, Aid requests percentages in scholarship / sibling order. Founder approval is required. Aid applies only to eligible future charges. Refundable funds use Deposit received and a linked Deposit return.

## 5. Take attendance
As **teacher** open Class register, choose Nursery A and enter a date. Mark the unfilled rows present, set one late and another absent, then save. Change a saved row and include a correction reason. Inspect the change log. Use YYYY-MM-DD, YYYY-MM or YYYY in the summary field. A Leave row requires an approved child request. **Admin** reviews Leave records under School settings.

## 6. Submit marks
As **teacher** choose Examinations → Nursery A → Second Terminal English. Complete only the desired rows. For preschool choose a developmental level and add feedback with numeric fields blank. For numeric assessment use the displayed written, internal and practical limits. Invalid submissions save no rows. Choose Save draft for a private first entry, then open Draft and submit with a note. The primary submit button goes straight to Submitted.

## 7. Verify, approve and publish
As **principal** open the pending result. Add a note at each transition. Move through Verified, Approved and Published. Rejection sends it back to the teacher. The same pupil's published result can be revised by the assigned teacher, saved as a draft and resubmitted. The family keeps the previous publication until the replacement is published. Review the history on the result page. Term reports and admit cards are available from the exam page independent of balances.

## 8. Switch children
As **parent**, compare MM-1 and MM-21 and the newly admitted child if linked. Use the child's name to open the profile. View notices, homework, messages, fees, receipt history, class timetable and reports. Submit an explanation for an absence or a dated leave request. Academic history downloads include published scores only. As **student**, verify access is limited to MM-1.

## 9. Borrow, renew and return
As **admin**, open Library and search for a demo title. Check out an available copy to either a pupil or staff member with a future due date. Renew for 14 days and return it. Select all loans to review history. School settings → Books registers titles and Stock registers individual copies. Equipment uses the separate Inventory movement register. The accountant records purchases with one expense reference.

## 10. Assign transport
As **admin**, choose a pupil → Update. Select a bus, a stop on its route and a run with a vacancy. The final seeded run has space. Confirm the daily list in Transport and export CSV. Runs group the pre-existing assignments for capacity exercises. They are not a verified vehicle timetable. The scheduled fee named Bus filters out non-riders. **Accountant** enters fuel or service costs with one reference and can review period totals.

## 11. Review the month
As **founder**, inspect outstanding balances and open Ledger & approvals. Select YYYY-MM, then compare cashbook, all postings, trial balance, income statement and closing balance sheet. Select YYYY or YYYY-MM-DD for other reporting windows. Statements & cash shows monthly movement. Opening fixtures use the seed posting date.

Only close a cash day on a disposable copy after all cash exercises. An accountant records counted net movement and a reason. Monthly closing and reopening belong to the founder. Reopening a month does not remove a daily cash close.

## Phase 4 verification exercises

Use Find a student with an MM number, including Nepali numerals. Filter by class and status and return through Clear filters. In the receipt, compare Allocation history before and after allocating an advance or approving a partial refund. Older movements are labelled Reconstructed. Verify another account cannot approve its own request. Open the same student's annual progress after publication. The system waits for four published numeric terminals per subject. A promotion keeps earlier results available in the published history export.

For a backdated billing exercise use an expendable synthetic copy. Record a known revision using the procedure in USER_MANUAL.md. Compare an earlier period with a later one and run `sh mm check_journal`. Leave the original working database intact.
