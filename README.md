# Mini-Mountain

Independent **Mini Mountain English Secondary School** prototype for Bharadashi-06, Jhapa. The website, examples and accounts are fictional. Run on loopback with synthetic data only.

## Phase 5 • demonstration readiness

Follow the [15-minute founder walkthrough](docs/DEMO_SCRIPT.md). Use a disposable synthetic checkout for practice transactions. Review the [Phase 5 findings](docs/PHASE5_REVIEW.md), [acceptance tests](docs/ACCEPTANCE_TESTS.md) and [remaining work](docs/REMAINING_WORK.md) before any supervised session.

The office now reviews and converts applications, assigns admission fees and handles staff CSV. Teachers can save an initial draft before submission. Financial reports include posting-age bands, and school settings support service periods and schedule revisions. The [local archive guide](docs/DEPLOYMENT.md#local-encrypted-sqlite-archives) describes key handling and restore verification. No backup service is running by default.

## Open the prepared demo

The local database has already been migrated and populated. From the project root in a private terminal run

```sh
pbcopy < .local-demo-admin
sh mm runserver 127.0.0.1:8000 --noreload
```

Open [the local site](http://127.0.0.1:8000/), select **Portal login**, type `admin` and paste the password. Leave the authenticator field empty unless you enrolled that account. Stop the server with Control+C.

Each username has a different local password. The old shared password has been retired. In another terminal in this directory, use the corresponding command before switching roles. The commands copy the initial credentials without printing them. Use a private clipboard and clear it afterward with `pbcopy < /dev/null`. Changing a password invalidates its initial file.

| Username | macOS command | Start here |
|---|---|---|
| admin | `pbcopy < .local-demo-admin` | Admissions, Registry & staff, Accounts, School settings |
| accountant | `pbcopy < .local-demo-accountant` | Students, payment entry, expenses, cash reconciliation |
| founder | `pbcopy < .local-demo-founder` | Ledger & approvals, monthly reports |
| teacher | `pbcopy < .local-demo-teacher` | Nursery A English, class register, examinations |
| principal | `pbcopy < .local-demo-principal` | Pending assessments and publication |
| parent | `pbcopy < .local-demo-parent` | MM-1 and MM-21 |
| student | `pbcopy < .local-demo-student` | MM-1 only |

Use [the eleven pilot exercises](docs/DEMO.md) for a complete walkthrough. All transactions persist. Use fresh references and unused rolls when repeating exercises.

## Fresh demo checkout

Install into the project environment with uv and Python 3.13.

```sh
uv venv --python 3.13 .envdir
uv pip install --python .envdir/bin/python -r requirements.txt
sh mm migrate
sh mm seed
sh mm pilot_demo
sh mm check
```

The first seed requires an empty user table. The supplemental command installs fictional operational records once. Existing generated credentials, databases, local email and snapshots stay out of Git. Export settings in the shell. The application does not parse .env files.

## Upgrade another synthetic checkout

Stop its local server and billing worker. Preserve its private key and old password file until credential migration succeeds. Update the existing virtual environment with the pinned dependencies first.

```sh
uv pip install --python .envdir/bin/python -r requirements.txt
sh mm verify_backup --keep
sh mm migrate
sh mm pilot_demo
sh mm verify_backup
```

The demo access upgrade changes only named demo accounts still matching the old local shared secret. It preserves customized passwords. The supplemental fixture assumes the project's original synthetic IDs. Never run it against a different dataset. See [recovery procedures](docs/SECURITY.md).

## Billing and data

To start recurring charges, set **Starts** on a new fee or add an effective Schedule revision to an existing one. Computer, Dance and Singing always need a Service period for the pupil. The worker is optional. Run `sh mm billing_worker` in a separate terminal. It checks once per Kathmandu day, retries failed work and runs only while the process is alive. For a manual run use `sh mm bill`. A backdated bill uses dated eligibility. Earlier months require recorded history. See the [operator guide](docs/USER_MANUAL.md). See [financial rules](docs/DATABASE.md).

Bulk registration accepts UTF-8 CSV with header `name,guardian,room_id,roll`. The guardian column uses a parent username. Use Registry & staff or `sh mm import_students file.csv`. The roster display export has additional fields.

The destructive reset `MM_ENV=demo sh mm reset_demo` is for an expendable local copy only. It backs up the SQLite file and replaces all local records, including edits and account changes. Stop all writers first. Tests use disposable databases and need no reset.

## Verification

```sh
sh mm check
sh mm makemigrations --check --dry-run
sh mm test
MM_DISK_TESTS=1 sh mm test school school.browser school.loadcheck
sh mm check_journal
sh mm verify_backup
```

The combined test needs Google Chrome and permission to bind a temporary local server. [Test results](docs/TESTING.md), [architecture](docs/ARCHITECTURE.md), [progress](docs/PROGRESS.md) and [roadmap](docs/ROADMAP.md) describe the limits of this local pilot. No external deployment, payment gateway, GPS service or AI integration is enabled.

## Local pilot preparation

Django 5.2 continues as a single modular application. The prepared working database remains SQLite. An isolated migration, contention test and full PostgreSQL archive restore have passed. The development server stays on loopback. Docker Compose passed a cold start and restart on a disposable Ubuntu runner. The local Mac has no Docker engine. The separate [dependency audit](docs/SECURITY.md#phase-5-boundary-review) remains open.

- Start with the [user manual](docs/USER_MANUAL.md) and [pilot readiness assessment](docs/PILOT_READINESS.md).
- Review the [feature matrix](docs/FEATURE_MATRIX.md), [technical review](docs/REVIEW.md) and [known limitations](docs/KNOWN_LIMITATIONS.md).
- For operators, see [infrastructure and backups](docs/DEPLOYMENT.md), [security](docs/SECURITY.md) and [release checklist](docs/RELEASE_CHECKLIST.md).

Public Git history contains source and documentation only. Keep demo credentials, databases, archives, exported records and browser captures private. No real-school approval, deployment or statutory accounting certification is represented.
