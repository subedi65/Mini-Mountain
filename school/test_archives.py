from contextlib import closing
from io import StringIO
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest.mock import patch
from cryptography.fernet import Fernet
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase
from .management.commands.local_archives import validate, load_cipher, snapshot


class ArchiveTests(SimpleTestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.root = self.base / "archives"
        self.root.mkdir(mode=0o700)
        self.key = self.base / "restore.mmkey"
        self.cipher = load_cipher(self.root, self.key, True)
        self.source = sqlite3.connect(":memory:")
        self.addCleanup(self.source.close)
        self.source.executescript(
            "CREATE TABLE school_student(id INTEGER PRIMARY KEY); INSERT INTO school_student VALUES(1); CREATE TABLE school_entry(amount NUMERIC, student INTEGER REFERENCES school_student); INSERT INTO school_entry VALUES(1.23,1);"
        )

    def test_rehearsal(self):
        path, stats = snapshot(self.source, self.root, self.cipher, 2)
        self.assertEqual(stats, (1, 1, 123))
        self.assertFalse(path.read_bytes().startswith(b"SQLite"))
        dest = self.base / "scratch.sqlite3"
        validate(self.cipher, path, dest)
        with closing(sqlite3.connect(dest)) as db:
            self.assertEqual(
                db.execute("select * from school_entry").fetchall(), [(1.23, 1)]
            )
        with self.assertRaises(FileExistsError):
            validate(self.cipher, path, dest)
        with self.assertRaises(CommandError):
            validate(Fernet(Fernet.generate_key()), path)
        path.write_bytes(path.read_bytes()[:60])
        with self.assertRaises(CommandError):
            validate(self.cipher, path)

    def test_rotation_and_integrity(self):
        unrelated = self.root / "manual.mmvault"
        unrelated.write_bytes(b"keep")
        for _ in range(3):
            snapshot(self.source, self.root, self.cipher, 2)
        self.assertEqual(len(list(self.root.glob("mm-*"))), 2)
        self.assertTrue(unrelated.exists())
        self.source.executescript("insert into school_entry values(5,9);")
        with self.assertRaises(CommandError):
            snapshot(self.source, self.root, self.cipher, 1)
        self.assertEqual(len(list(self.root.glob("mm-*"))), 2)
        self.key.chmod(0o644)
        with self.assertRaises(CommandError):
            load_cipher(self.root, self.key)

    def test_interval(self):
        with (
            patch("school.management.commands.local_archives.connection") as db,
            patch(
                "school.management.commands.local_archives.time.sleep",
                side_effect=[None, KeyboardInterrupt],
            ) as sleep,
            self.assertRaises(KeyboardInterrupt),
        ):
            db.vendor = "sqlite"
            db.connection = self.source
            call_command(
                "local_archives",
                directory=self.root,
                key_file=self.key,
                every_minutes=5,
                keep=1,
                stdout=StringIO(),
                skip_checks=True,
            )
        self.assertEqual(sleep.call_count, 2)
        sleep.assert_called_with(300)
        self.assertEqual(len(list(self.root.iterdir())), 1)
