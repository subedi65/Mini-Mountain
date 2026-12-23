"""Verified local SQLite backups for small demo databases. Never replace the source."""

from contextlib import closing
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import sqlite3
import tempfile
import time
from cryptography.fernet import Fernet, InvalidToken
from django.core.management.base import BaseCommand, CommandError
from django.db import connection

FORMAT = re.compile(r"mm-\d{8}T\d{12}Z\.mmvault")


def private(path, directory=False):
    if (
        path.is_symlink()
        or not (path.is_dir() if directory else path.is_file())
        or path.stat().st_uid != os.getuid()
        or path.stat().st_mode & 0o077
    ):
        raise CommandError("Expected a private, owner-only path.")


def load_cipher(root, key, generate=False):
    if root.resolve() in key.resolve().parents or key.suffix != ".mmkey":
        raise CommandError(
            "Choose a separate .mmkey file outside the archive directory."
        )
    if generate:
        with os.fdopen(
            os.open(key, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb"
        ) as handle:
            handle.write(Fernet.generate_key())
            handle.flush()
            os.fsync(handle.fileno())
    private(key)
    return Fernet(key.read_bytes())


def validate(cipher, archive, restore=None):
    private(archive)
    try:
        raw = cipher.decrypt(archive.read_bytes())
    except InvalidToken:
        raise CommandError(
            "Archive authentication failed. Check the key and file."
        ) from None
    with tempfile.TemporaryDirectory(dir=archive.parent) as tmp:
        target = Path(tmp) / "isolated.sqlite3"
        target.touch(mode=0o600, exist_ok=False)
        target.write_bytes(raw)
        with closing(sqlite3.connect(target.as_uri() + "?mode=ro", uri=True)) as db:
            if (
                db.execute("pragma integrity_check").fetchall() != [("ok",)]
                or db.execute("pragma foreign_key_check").fetchone()
            ):
                raise CommandError("SQLite integrity check failed.")
            stats = db.execute(
                "select (select count(*) from school_student),count(*),coalesce(sum(round(amount*100)),0) from school_entry"
            ).fetchone()
        if restore:
            if restore.suffix != ".sqlite3":
                raise CommandError("Use a fresh .sqlite3 destination.")
            # Exclusive creation even if the destination is a symlink.
            with os.fdopen(
                os.open(restore, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb"
            ) as handle:
                handle.write(raw)
                handle.flush()
                os.fsync(handle.fileno())
        return stats


def snapshot(source, root, cipher, keep):
    private(root, True)
    if keep < 1:
        raise CommandError("Keep at least one verified archive.")
    dest = root / datetime.now(timezone.utc).strftime("mm-%Y%m%dT%H%M%S%fZ.mmvault")
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        original = Path(tmp) / "source.sqlite3"
        with closing(sqlite3.connect(original)) as db:
            source.backup(db)
        raw = original.read_bytes()
        pending = Path(tmp) / "pending"
        pending.touch(mode=0o600, exist_ok=False)
        with pending.open("wb") as handle:
            handle.write(cipher.encrypt(raw))
            handle.flush()
            os.fsync(handle.fileno())
        stats = validate(cipher, pending)
        if cipher.decrypt(pending.read_bytes()) != raw:
            raise CommandError("Restored bytes differ.")
        os.link(pending, dest)
    # Only rotate archives authenticated by this key. Ignore unrelated files.
    existing = sorted(
        (
            p
            for p in root.iterdir()
            if FORMAT.fullmatch(p.name)
            and p != dest
            and not p.is_symlink()
            and p.is_file()
        ),
        reverse=True,
    )
    verified = 1
    for old in existing:
        try:
            private(old)
            cipher.extract_timestamp(old.read_bytes())
        except (CommandError, InvalidToken):
            continue
        verified += 1
        if verified > keep:
            old.unlink()
    return dest, stats


class Command(BaseCommand):
    help = "Encrypt and verify a SQLite snapshot once or at a foreground interval."

    def add_arguments(self, parser):
        parser.add_argument("--directory", type=Path, default=Path(".local-vault"))
        parser.add_argument(
            "--key-file", type=Path, default=Path(".local-recovery.mmkey")
        )
        parser.add_argument("--generate-key", action="store_true")
        parser.add_argument("--keep", type=int, default=7)
        parser.add_argument("--every-minutes", type=int, default=0)
        parser.add_argument("--verify", type=Path)
        parser.add_argument("--restore-to", type=Path)

    def handle(
        self,
        directory,
        key_file,
        generate_key,
        keep,
        every_minutes,
        verify,
        restore_to,
        **options,
    ):
        if (
            connection.vendor != "sqlite"
            or every_minutes < 0
            or keep < 1
            or (restore_to and not verify)
            or (verify and (every_minutes or generate_key))
        ):
            raise CommandError(
                "Use SQLite, positive retention and a separate verification run."
            )
        try:
            root = directory.absolute()
            root.mkdir(mode=0o700, exist_ok=True)
            private(root, True)
            cipher = load_cipher(root, key_file, generate_key)
            if verify:
                if verify.resolve().parent != root.resolve() or verify.is_symlink():
                    raise CommandError("Choose a file within the archive directory.")
                stats = validate(cipher, verify.absolute(), restore_to)
                self.stdout.write(f"Verified pupils, entries, signed paisa {stats}")
                return
            while True:
                start = time.monotonic()
                connection.ensure_connection()
                path, stats = snapshot(connection.connection, root, cipher, keep)
                self.stdout.write(
                    f"Verified {path.name} {stats} in {time.monotonic() - start:.3f} seconds"
                )
                if not every_minutes:
                    return
                connection.close()
                time.sleep(every_minutes * 60)
        except (OSError, ValueError, sqlite3.Error) as exc:
            raise CommandError(
                "Check private files, database, key and destination. Existing files cannot be overwritten."
            ) from exc
