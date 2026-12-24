# Infrastructure rehearsal and deployment preparation

This build stays on loopback with fictional records. No production environment has been provisioned. External mail, payments, SMS, AI and tracking are disabled. Never point a rehearsal at a school database.

## Apple Silicon development setup

Use a native arm64 Python 3.13 virtual environment in .envdir and install requirements.txt there. Chrome is required only for the Playwright suite. For the database drill use a local PostgreSQL 16 toolchain with initdb, postgres, pg_ctl, createdb, pg_dump and pg_restore from the same installation. A running service, root account and published port are unnecessary. Use a current supported patch before a pilot. Allow space for two databases, a fixture, a snapshot and dump. Docker Desktop or another arm64 Compose v2 engine is optional. Installation and external services require separate authorization.

Run these from the repository root with the migrated synthetic SQLite database present.

```sh
sh mm verify_backup --keep
.envdir/bin/python scripts/rehearse.py --bin /path/to/postgresql/bin --test
```

The script copies SQLite through a read-only connection and removes account passwords, addresses, OTP seeds, sessions and login counters from the transfer. It retains fictional business data. It creates a private temporary directory, a Unix socket with no TCP listener, a fresh cluster and two disposable databases. It checks table counts, per-kind counts, signed and absolute paisa, account pair totals, constraints, trigger rejection and rollback before and after restoring the archive. The suite uses a separate test database. For repeatable fixture tests only, the rehearsal disables JIT, limits statement time to 30 seconds, bounds lock waits at 10 seconds and collects planner statistics. These settings do not apply to migration or archive verification. Success and normal exceptions stop the cluster and remove the temporary files. After an abrupt interruption inspect local temporary directories and stop the matching cluster before cleanup. Never expose the trust-authenticated socket.

## Local Compose option

Compose uses its own PostgreSQL volume, secret and persistent demonstration key directory. It does not mount the working database. Generate a private .local-compose-db file once, outside version control. On Linux ensure the file is readable by the container service identities via a proper secret mount. Keep the host binding on 127.0.0.1. The initial build and restart were tested on an Ubuntu runner. Local Apple Silicon execution is pending.

```sh
(umask 077 && set -C && openssl rand -hex 32 > .local-compose-db)
docker compose config --quiet
docker compose up --build --wait --wait-timeout 180
# Only for a new, empty demonstration volume
docker compose exec web python manage.py seed
docker compose exec web python manage.py pilot_demo
docker compose down
```

Compose runs migrations on startup. Sign-in material remains inside /state. The demonstration database owner is privileged. This topology is unsuitable for production.

## Deployment gates

1. Provision separate application, migration, backup and billing identities with independently reviewed permissions. Use private PostgreSQL networking, server certificate validation and managed secrets. Set MM_ENV=production, MM_SECRET to a unique high-entropy value of at least 50 characters, MM_HOSTS to explicit trusted hosts, the PG variables in .env.example and MM_PRIVATE_ROOT to an absolute owner-only directory outside the code and web roots. Inject environment variables through the process manager. No dotenv loader runs.
2. Collect static files into STATIC_ROOT. Serve those assets only. Run non-root WSGI workers behind a verified HTTPS endpoint. Do not trust client-supplied forwarding headers. Test authenticated redirects and client IP attribution before enabling any proxy configuration. Private media and archives must never be served. Verify cookies, password recovery controls, MFA key protection and staff onboarding. Production recovery delivery currently returns 503.
3. Run check --deploy in the real environment. Leave MM_HSTS_SECONDS at zero until HTTPS and domain ownership are confirmed. The resulting security.W004 warning is an open release gate. Test health, authentication, permissions and error logging. Collect only redacted operational logs. Monitor failed logins, 5xx rates, latency, storage and backup freshness.
4. Before changing schema, capture an encrypted archive and prove restoration in isolation. Use a release-specific migration job and review SQL and rollback compatibility. Never reverse a data migration blindly. If verification fails, pause writes, preserve the failed database, restore to a separate instance, reconcile and switch only with authorized approval.

## Backup automation

Schedule one daily invocation of `python manage.py archive_database` under a restricted operator account. No scheduler has been installed. SQLite invokes the online backup and full restore check with --keep. PostgreSQL writes an owner-only custom archive to MM_PRIVATE_ROOT/.local-archives, checks pg_restore --list and publishes a new timestamped file without overwriting prior snapshots. A listing alone cannot establish recoverability. Run periodic isolated restores, verify constraints and trial balances, and test recovery times. Require encryption at rest and in transit, independent access controls, retention, off-host copies and alerting before a pilot. The command does not delete archives. Never commit or share these files.

## Local encrypted SQLite archives

The prepared workstation already has a private recovery key and a tested snapshot. On a **fresh** demonstration workstation only, use `sh mm local_archives --generate-key` once. The command refuses to replace an existing key. Keep a separate protected recovery copy of the key before relying on these archives. Never paste its contents or commit the key. The default key is `.local-recovery.mmkey`, outside the private `.local-vault` directory. For a different location pass the same `--directory` and `--key-file` on each run. Use owner-only permissions, 0700 for the directory and 0600 for the key and archives.

Run one verified backup with `sh mm local_archives --keep 7`. For a foreground schedule, run the following on the local demo only.

```sh
sh mm local_archives --every-minutes 1440 --keep 7
```

The process takes a snapshot immediately, then waits the chosen interval after each successful run. Control+C stops it. It exits on errors. No persistent system job has been installed. The online SQLite backup is encrypted in memory with cryptography Fernet. A temporary isolated restore must match the original bytes and pass integrity and foreign-key checks before publication. Only matching filenames authenticated with the same key are eligible for rotation. The count includes the newest archive. Manual backups, archives under other keys and unrelated files remain untouched.

To rehearse recovery, use the exact archive name printed by the successful run. Substitute it below. The optional destination must be a fresh private path with a .sqlite3 extension.

```sh
sh mm local_archives --verify .local-vault/ARCHIVE.mmvault
sh mm local_archives --verify .local-vault/ARCHIVE.mmvault --restore-to .local-recovery-test.sqlite3
```

Never point restoration at db.sqlite3. The optional restored copy is plaintext. Keep any such copy private and apply the demo's retention policy. This procedure covers a small SQLite file and requires memory for the whole snapshot. PostgreSQL uses the separate archive and private-socket rehearsal described above. Neither procedure provides off-site recovery, managed key custody or a service availability guarantee.

## Compose readiness checks

Use `docker compose up --build --wait --wait-timeout 180` before seeding a disposable checkout. A running container alone does not establish readiness. The database must answer pg_isready and the web service must answer GET /health/ after Django migrations. Confirm `docker compose exec web python manage.py migrate --check` before any first-time data import. A different secret file can be selected with MM_COMPOSE_SECRET_FILE. Keep its parent directory private. Neither the host database nor local QA files belong in the image.

The workflow uses a per-run Compose project name and removes only its disposable runner volume after testing. Never apply that cleanup to the workstation demonstration. The workflow does not publish artifacts or connect to an existing database.
