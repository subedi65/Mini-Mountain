# Infrastructure rehearsal and deployment preparation

This build stays on loopback with fictional records. No production environment has been provisioned. External mail, payments, SMS, AI and tracking are disabled. Never point a rehearsal at a school database.

## Apple Silicon development setup

Use a native arm64 Python 3.13 virtual environment in .envdir and install requirements.txt there. Chrome is required only for the Playwright suite. For the database drill use a local PostgreSQL 16 toolchain with initdb, postgres, pg_ctl, createdb, pg_dump and pg_restore from the same installation. A running service, root account and published port are unnecessary. Use a current supported patch before a pilot. Allow space for two databases, a fixture, a snapshot and dump. Docker Desktop or another arm64 Compose v2 engine is optional. Installation and external services require separate authorization.

Run these from the repository root with the migrated synthetic SQLite database present.

```sh
sh mm verify_backup --keep
.envdir/bin/python scripts/rehearse.py --bin /path/to/postgresql/bin --test
```

The script copies SQLite through a read-only connection and removes account passwords, addresses, OTP seeds, sessions and login counters from the transfer. It retains fictional business data. It creates a private temporary directory, a Unix socket with no TCP listener, a fresh cluster and two disposable databases. It checks table counts, per-kind counts, signed and absolute paisa, account pair totals, constraints, trigger rejection and rollback before and after restoring the archive. The suite uses a separate test database. Success and normal exceptions stop the cluster and remove the temporary files. After an abrupt interruption inspect local temporary directories and stop the matching cluster before cleanup. Never expose the trust-authenticated socket.

## Local Compose option

Compose uses its own PostgreSQL volume, secret and persistent demonstration key directory. It does not mount the working database. Generate a private .local-compose-db file once, outside version control. On Linux ensure the file is readable by the container service identities via a proper secret mount. Keep the host binding on 127.0.0.1. These commands are a proposed runbook pending engine testing.

```sh
(umask 077 && set -C && openssl rand -hex 32 > .local-compose-db)
docker compose config --quiet
docker compose up --build -d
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
