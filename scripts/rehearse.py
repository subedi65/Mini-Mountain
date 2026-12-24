"""One disposable, Unix-socket-only PostgreSQL migration and restore rehearsal."""

import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile

import psycopg

BASE = Path(__file__).resolve().parent.parent


def run(root, args):
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("PG", "MM_", "DJANGO_"))
    }
    env.update(
        MM_REHEARSAL=str(root),
        DJANGO_SETTINGS_MODULE="mountain.rehearsal",
        PGHOST=str(root),
        PGPORT="5449",
        PGUSER="rehearsal",
        LC_ALL="C",
    )
    if args.bin:
        env["PATH"] = str(Path(args.bin).resolve()) + os.pathsep + env["PATH"]
    (root / "marker").touch()

    def command(*cmd, **options):
        return subprocess.run(cmd, check=True, env=env, cwd=BASE, **options)

    def pg(name, *flags, **options):
        return command(
            str(Path(args.bin).resolve() / name) if args.bin else name,
            *flags,
            **options,
        )

    manage = (sys.executable, "manage.py")
    with (
        closing(
            sqlite3.connect((BASE / "db.sqlite3").as_uri() + "?mode=ro", uri=True)
        ) as live,
        closing(sqlite3.connect(root / "snapshot.sqlite3")) as snapshot,
    ):
        live.backup(snapshot)
        if snapshot.execute("pragma foreign_key_check").fetchall():
            raise RuntimeError("Broken source relationships")
        env["MM_SNAPSHOT"] = "1"
        command(*manage, "migrate", "--check")
        data = json.loads(
            command(
                *manage,
                "dumpdata",
                "auth.user",
                "school",
                "--natural-foreign",
                stdout=subprocess.PIPE,
            ).stdout
        )
        del env["MM_SNAPSHOT"]
        for row in data:
            if row["model"] == "auth.user":
                row["fields"].update(password="!", email="", last_login=None)
            if row["model"] == "school.accessstate":
                row["fields"].update(otp="", counter=-1)
        fixture = root / "masked.json"
        fixture.write_text(json.dumps(data))
        tables = sorted(
            name
            for (name,) in snapshot.execute(
                "select name from sqlite_master where type='table'"
            )
            if name.startswith("school_") or name == "auth_user"
        )

        def measure(db):
            counts = {
                name: db.execute(f'select count(*) from "{name}"').fetchone()[0]
                for name in tables
                if name.replace("_", "").isalnum()
            }
            amounts = db.execute(
                "select kind,count(*),sum(round(amount*100)),sum(abs(round(amount*100))) from school_entry group by kind order by kind"
            ).fetchall()
            pairs = db.execute(
                "select debit_id,credit_id,count(*),sum(abs(round(amount*100))) from school_entry e join school_voucher v on v.entry_id=e.id group by debit_id,credit_id order by debit_id,credit_id"
            ).fetchall()
            if sum(x[2] for x in pairs) != counts["school_entry"]:
                raise RuntimeError("Unpaired journal")
            print(
                len(counts),
                "tables,",
                counts["school_student"],
                "pupils,",
                counts["school_entry"],
                "entries, signed/absolute paisa",
                int(sum(x[2] for x in amounts)),
                int(sum(x[3] for x in amounts)),
                flush=True,
            )
            return counts, amounts, pairs

        expected = measure(snapshot)
    cluster = root / "cluster"
    pg("postgres", "--version")
    pg(
        "initdb",
        "-D",
        cluster,
        "-A",
        "trust",
        "--no-locale",
        "-E",
        "UTF8",
        "-U",
        "rehearsal",
        stdout=subprocess.DEVNULL,
    )
    pg(
        "pg_ctl",
        "-D",
        cluster,
        "-l",
        root / "server.log",
        "-o",
        f"-k {root} -c listen_addresses='' -p 5449",
        "-w",
        "start",
    )
    try:
        for name in ("copydb", "restored"):
            pg("createdb", name)
            if name == "copydb":
                command(*manage, "migrate", "--noinput", "-v", "0")
                command(*manage, "loaddata", fixture)
                command(*manage, "check_journal")
                archive = Path(
                    command(
                        *manage, "archive_database", stdout=subprocess.PIPE, text=True
                    ).stdout.strip()
                )
            else:
                pg("pg_restore", "--exit-on-error", "-d", name, archive)
            with psycopg.connect(
                host=str(root), port=5449, dbname=name, user="rehearsal"
            ) as db:
                if measure(db) != expected:
                    raise RuntimeError("Mismatched totals or row counts")
                if db.execute(
                    "select count(*) from pg_constraint where not convalidated"
                ).fetchone()[0]:
                    raise RuntimeError("Unvalidated constraints")
                try:
                    db.execute(
                        "update school_entry set amount=0 where id=(select min(id) from school_entry)"
                    )
                except psycopg.errors.RaiseException:
                    db.rollback()
                else:
                    raise RuntimeError("Journal protection missing or empty journal")
                if measure(db) != expected:
                    raise RuntimeError("Rollback failed")
        if args.test:
            # Only test clients on this disposable cluster inherit these limits.
            # Keep short, repeated fixture queries independent of host LLVM support.
            env["PGOPTIONS"] = "-c jit=off -c lock_timeout=10s -c statement_timeout=30s"
            command(
                *manage,
                "test",
                "school",
                "school.loadcheck",
                "--noinput",
                "--verbosity=2",
                "--durations=10",
            )
    finally:
        pg("pg_ctl", "-D", cluster, "-m", "fast", "-w", "stop")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--bin", help="PostgreSQL binary directory (default PATH)")
    parser.add_argument("--test", action="store_true")
    if os.getenv("MM_ENV", "demo") != "demo":
        parser.error("Synthetic demo only")
    os.umask(0o077)
    with tempfile.TemporaryDirectory(prefix="mm-pg-", dir="/tmp") as directory:
        run(Path(directory).resolve(), parser.parse_args())
