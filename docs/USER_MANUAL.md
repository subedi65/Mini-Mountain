# Mini Mountain user manual

This guide uses fictional data only. Work on a private computer. Changes persist in the active database. For practice use a separate synthetic checkout. See [README.md](../README.md) for setup and individual sign-in instructions.

## Getting around

Open the loopback site and choose Portal login. Enter the account name and private password. Use an authenticator code only after enrollment. A temporary password must be changed at first sign-in. Choose नेपाली or English in the header. The phone Menu opens the same role tools as the sidebar. Sign out before another person uses the device.

Dates accept YYYY-MM-DD or a BS prefix such as `BS २०८३-०१-०१` in supported school date fields. Accounting reports use Gregorian YYYY, YYYY-MM or YYYY-MM-DD as indicated. Times use Asia/Kathmandu. NPR amounts use two decimal places.

| Role | Starting task |
|---|---|
| Administrator | Review enquiries, register pupils, set classes and fee schedules, assign teachers, manage roles and approve leave. |
| Accountant | Find pupils, issue charges, record payments, reconcile cash, enter expenses and request corrections. |
| Founder | Review aggregate financial information, decide requests independently and close or reopen accounting months. |
| Teacher | Choose an assigned class, take attendance, post learning materials and submit or revise marks. |
| Principal | Review attendance, check marks, approve and publish results, print class reports. |
| Parent | Switch between linked children, read statements, review attendance and results, request leave and message teachers. |
| Student | Read personal academic and fee records, schedules, lessons and messages. |

## Enrollment and accounts

1. Open Admissions for a fictional enquiry. Review it in School settings → Applications. The demo response is saved locally. Registration is separate.
2. In Accounts, locate or provision the parent. Assign the parent role, activate and issue a temporary credential privately. Register accepts an active parent username or numeric account ID. Use the ID for a numeric username.
3. Choose Register, class with academic session, and unused roll. Save the permanent MM number. Use Find a student with name, ID or MM-२१. Combine class, current session, status, order and outstanding filters. Clear filters returns to the directory.
4. For batch intake use Registry & staff. Save UTF-8 CSV with the exact heading `name,guardian,room_id,roll`. The guardian column takes a parent username. Check class keys and unused rolls. Empty uploads, invalid rows, unsafe names and conflicts fail the batch. The directory CSV is a reporting format with different columns.
5. Open a profile to print an ID, inspect previous classes or issue the sample status certificate. Set bus, matching stop, run and active status through Update. To move a pupil use Promote with a new room and roll. The previous enrollment remains in history. Use Update to transfer or graduate. Check actual results before deciding.

## Accountant and founder

- Configure an initial fee by class. A blank Starts field makes it manual. Set the calendar, first and final months and interval before enabling automatic charges. Use a new Rate for a later price or aid policy, effective on the Gregorian equivalent of the month's first day. Keep optional activities manual unless the whole class participates. Bus charges require recorded transport.
- An administrator submits scholarships and sibling percentages under Aid. A separate founder confirms the request. The sibling component needs another active child sharing a recorded guardian. Total aid cannot exceed 100%.
- Use Bill for the current scheduled classes or Invoice for one eligible pupil. Review the calendar and month. Repeating the same month and charge does not add another invoice. The optional local worker runs only while its process is active.
- In Record choose Payment, enter the amount, unique reference and note. Select priority invoices if needed. Surplus goes to other open charges in ID order, then stays as an advance. Use the same reference on retry. Check the receipt, allocation history and available advance. Open the linked invoice for remaining balance. A minus sign on the student balance indicates credit.
- Use Deposit received for refundable cash. Deposit return requires the original deposit. Refund requires a payment. Use Reversal for a full unadjusted eligible posting. Choose the original, enter a new reference and explain the reason. A request stays pending until a different founder decides it under Ledger & approvals. Never edit an old posting.
- Use Expense for costs. Record staff pay through Staff & payroll using the configured basic salary, allowance and deduction. An accountant closes a day in Statements & cash by entering net counted cash after opening float and a reason. Check variance first. A closed cash day cannot be reopened through the monthly control.
- Founder reports include movements, trial balance, cashbook, income statement and internal balance sheet. Filter to a Gregorian month to close or reopen with a reason. Check both the posting month and the month containing an invoice period's start.

### Operator assistance for prior periods

Eligibility begins with the first recorded revision. Obtain a verified fictional roster before any earlier run. In an isolated copy, an authorized operator can inspect `sh mm record_eligibility --help`. Supply an active admin username, an existing enrollment ID, earlier Gregorian effective date, active or inactive status, each guardian's numeric user ID, bus ID or zero, both percentages and the reason. This operator command records the supplied attribution and relies on console access. It appends a dated revision. It cannot rewrite a billed amount.

Use `sh mm bill --month 2026-09` for a Gregorian schedule or `sh mm bill --month "BS 2083-06"` for a BS schedule after reviewing recorded eligibility. The month selects one calendar. Check the results using `sh mm check_journal`. Never use these illustrative historical commands on the working demo without intentionally scheduling those charges.

## Teachers, principal and families

1. Choose Class register and date. Mark pupils present, late, absent or on approved leave. Corrections need a reason. The summary accepts day, month or year. Download the scoped CSV when needed.
2. Select Examinations and a subject. Read written, internal, practical and passing limits. Enter marks only in intended rows. For a preschool evaluation choose a rubric and write feedback without numeric scores. A validation error prevents partial class submission.
3. The principal checks Submitted records. Return errors through Rejected or continue through Verified, Approved and Published. Record a reason each time. A teacher can draft and submit a correction. Families see the previously published score until replacement publication. Financial clearance is advisory and cannot exclude a pupil.
4. Print individual report and admit cards from the profile. Class printing is available to the principal and administrator from an exam. Use the annual summary as guidance. Published history can be downloaded from the pupil profile.
5. Parents and students choose the linked pupil, read fee activity, print or download receipts, open homework and transport details, submit absence explanations, request leave and message assigned staff. A missing child link must be checked by the office.

## Office services and troubleshooting

- Use School settings for staff subjects, class slots, buses, stops, books, copies, equipment, holidays, gallery and page drafts. Publish only fictional content. Images require safe still formats and descriptive alternative text.
- Use Library for checkout, renewal, return and overdue review. Use Inventory for quantities, condition and movement reasons. Use Transport for passenger lists by bus and run, fuel and maintenance costs. Check that any linked expense uses one reference.
- If a submission fails, read the highlighted message, correct the input and check for an existing posting before retrying. After a sign-in limit wait one minute. For account recovery use [SECURITY.md](SECURITY.md).
- In the print dialog use A4 and preview before printing. Keep generated receipts, archives, exports and browser screenshots private. Never send demo output as an official school document.
