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
