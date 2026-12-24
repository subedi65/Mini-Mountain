# Phase 5 acceptance tests

Use a disposable, initialized **fictional** database. Preserve the original demonstration. Follow [DEMO_SCRIPT.md](DEMO_SCRIPT.md) for the presentation. Record the tested commit, language, device and expected versus observed result. Never record passwords, OTP material, database dumps or identifiable information.

## Automated evidence

Run the following from the repository root with the project environment installed. Only the browser run requires Chrome and a temporary loopback listener. The database rehearsal uses the private-socket procedure in [DEPLOYMENT.md](DEPLOYMENT.md).

```sh
sh mm check
sh mm makemigrations --check --dry-run
sh mm test
MM_DISK_TESTS=1 MM_CAPTURE=.local-qa sh mm test school school.browser school.loadcheck
sh mm check_journal
sh mm verify_backup
```

Results and timing methodology are in [TESTING.md](TESTING.md). All test paths below are under school/. The following cases identify the expected behavior for supervised practice. An automated pass alone does not establish staff acceptance.

| Exercise | Expected result | Evidence |
|---|---|---|
| Submit two applications with the same normalized pupil and guardian. Review with an incomplete checklist, then approve one. | Missing checks prevent approval. Matched applications are flagged and a second approval is blocked. Contact enquiries stay separate. | test_phase5.py checklist and parent scope |
| Convert using an occupied roll, then a free one. Retry. | A failed transaction leaves no new guardian, pupil or charge. Success creates one pupil, one enrollment and one admission invoice. No password appears. | test_phase5.py atomic conversion, browser.py |
| Upload two staff profiles, including one repeated username or an invalid contract. | The batch rolls back. Correct CSV updates only existing staff profiles, with roles unchanged. | test_phase5.py staff CSV |
| Set up scheduled activity and bus periods, interrupt billing, then rerun. | Only eligible pupils are charged for matching months. An interrupted posting rolls back and restart posts once. | test_phase5.py worker resume, schedule and bus cases, loadcheck.py |
| Make a partial payment and an advance. Repeat a reference, then try a second reference for the same amount. | Duplicate references cannot post twice. A different reference prompts for confirmation. Receipts show allocation history. | test_finance.py, test_phase5.py, browser.py |
| Request a refund and choose a historical balance cutoff. | Only a different founder can decide. Open charges reconcile to the selected day. The founder cannot export pupil-level balances. | test_finance.py, test_phase5.py replay and close review |
| Close a month with uncounted cash, then resolve the count. | The initial close fails. Variances must be acknowledged. Reopening a month leaves the daily lock in force. | test_finance.py books, test_phase5.py close review |
| Save preschool domains as a draft and try skipping stages. | A draft stays private. The principal can reject or verify, approve and publish. Correcting a published row preserves the old family view until release. | test_phase5.py, test_academics.py |
| Change an exam caption, close a weekday, add a makeup exception and try a grade jump. | Term grouping remains stable. Attendance respects the override. An independent principal permit must match the current enrollment and destination. | test_phase5.py, test_registry.py |
| Add BLE and SEE practice to the wrong grade. | The record is refused. Valid practice is visible to the linked family as internal history. | test_phase5.py permanent terms and practice |
| Assign and return stock, attempt an excess return and reconcile a count. | The holder balance and availability match. Excess returns fail and counts preserve before and after quantities. | test_phase5.py custody |
| Review an overdue loan and upcoming vehicle documents. | Related borrowers see the alert. An unrelated parent cannot see it. Return clears it. Only relevant due dates appear. | test_phase5.py crew and private documents |
| Search as all seven roles, then attempt direct links outside scope. | Student and family scopes, teacher assignments and founder aggregate limits apply. No cross-role export. | test_phase5.py, test_registry.py, tests.py, browser.py |
| Restore a new encrypted archive with the wrong key and a damaged copy. | Both are rejected. The valid copy passes checks. An occupied restore destination is refused. | test_archives.py |
| Submit simultaneous payment, grade, worker and refund requests. | One valid winner for each contested write, consistent journal and successful mixed GETs. | loadcheck.py |
| Use phone, tablet and desktop layouts. Switch languages and device colour mode. | Keyboard focus is visible. Navigation closes with Escape. Printable reports omit unrelated fees. | browser.py, test_content.py |

## Human review still required

1. Print an admission form, ID, invoice, receipt, admit card and report on the intended printer. Check margins, Devanagari glyphs, totals and signature space.
2. Ask an accountant, principal, teacher and parent to complete their tasks without coaching. Record where they hesitate or need help. Repeat on a local phone under constrained connectivity and with assistive technology.
3. Have an independent accountant review classification, aid, deposits, monthly locks, legacy opening entries and corrections. Ask the school to confirm progression, service-period, calendar and duplicate-handling policies.
4. Rehearse independent key recovery and check operational restoration time before considering any real-data pilot.
