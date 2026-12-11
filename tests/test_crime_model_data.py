import datetime as dt
import json
import sqlite3
import tempfile
from io import StringIO
from pathlib import Path

from django.contrib.auth.hashers import check_password, identify_hasher
from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test import TestCase
from django_comments.models import Comment

from crime.models import Crime


def build_legacy_2009_sqlite(db_path: Path) -> None:
    """Create a 2009-schema SQLite database populated with plain-text passwords and comments."""
    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(
            """
            CREATE TABLE django_content_type (
                id INTEGER PRIMARY KEY,
                name VARCHAR(100) NOT NULL,
                app_label VARCHAR(100) NOT NULL,
                model VARCHAR(100) NOT NULL
            );
            INSERT INTO django_content_type (id, name, app_label, model)
            VALUES (11, 'crime', 'crime', 'crime');

            CREATE TABLE crime_crime (
                id INTEGER PRIMARY KEY,
                headline VARCHAR(100) NOT NULL,
                date DATE NOT NULL,
                location VARCHAR(300) NOT NULL,
                lat REAL NOT NULL,
                lng REAL NOT NULL,
                zoom INTEGER NOT NULL,
                details TEXT NOT NULL,
                author VARCHAR(50) NOT NULL,
                password VARCHAR(20) NOT NULL,
                created_at DATETIME NOT NULL,
                updated_at DATETIME NOT NULL
            );

            CREATE TABLE django_comments (
                id INTEGER PRIMARY KEY,
                content_type_id INTEGER NOT NULL,
                object_pk TEXT NOT NULL,
                site_id INTEGER NOT NULL,
                user_id INTEGER NULL,
                user_name VARCHAR(50) NOT NULL,
                user_email VARCHAR(75) NOT NULL,
                user_url VARCHAR(200) NOT NULL,
                comment TEXT NOT NULL,
                submit_date DATETIME NOT NULL,
                ip_address CHAR(15) NULL,
                is_public BOOL NOT NULL,
                is_removed BOOL NOT NULL
            );
            """
        )

        crimes = [
            (
                1, 'Terrible Crime', '2009-03-30', 'Ipoh, Perak',
                3.1, 101.1, 13, 'Stealing of power by force.',
                'Nizar', '123456', '2009-04-04 00:00:00', '2009-04-04 00:00:00',
            ),
            (
                2, 'Snatch theft near LRT', '2009-05-10', 'Petaling Jaya, Selangor (八打灵再也)',
                3.1073, 101.6067, 15, 'Occurred near _Kelana Jaya_ station.',
                'Aiman', 'pj-pass-09', '2009-05-10 21:30:15', '2009-05-11 08:15:00',
            ),
            (
                5, 'Break-in reported', '2009-05-14', 'Kuching, Sarawak',
                1.5533, 110.3592, 14, 'Back window forced open.',
                'Mei Ling', 'kchSecret!', '2009-05-14 09:05:00', '2009-05-14 09:05:00',
            ),
        ]
        conn.executemany(
            'INSERT INTO crime_crime VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',
            crimes,
        )

        comments = [
            (
                1, 11, '1', 1, None, 'Witness', 'witness@example.com', '',
                'Saw two suspects leaving.', '2009-04-04 02:15:00', '127.0.0.1', 1, 0,
            ),
            (
                2, 11, '5', 1, 999, 'Neighbour', 'n@example.com', 'http://example.com',
                'Reported to local police pondok.', '2009-05-14 10:00:00', '', 1, 0,
            ),
        ]
        conn.executemany(
            'INSERT INTO django_comments VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)',
            comments,
        )
        conn.commit()
    finally:
        conn.close()


class CrimeModelAndMigrationTests(TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.legacy_db = Path(self.tmpdir.name) / 'legacy_2009.db'
        self.report_json = Path(self.tmpdir.name) / 'import_report.json'
        build_legacy_2009_sqlite(self.legacy_db)

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_crime_model_str_and_password_field_width(self):
        field = Crime._meta.get_field('password')
        self.assertEqual(field.max_length, 128)
        crime = Crime(
            headline='Sample headline',
            date=dt.date(2009, 5, 1),
            location='Kuala Lumpur',
            lat=3.14,
            lng=101.69,
            zoom=12,
            details='Details',
            author='Author',
            password='hashed-value',
        )
        self.assertEqual(str(crime), 'Sample headline')

    def test_import_legacy_row_counts_checksums_and_password_hashing(self):
        out = StringIO()
        call_command(
            'import_legacy',
            source=str(self.legacy_db),
            report_json=str(self.report_json),
            stdout=out,
        )

        report = json.loads(self.report_json.read_text(encoding='utf-8'))
        self.assertEqual(report['crimes']['source_count'], 3)
        self.assertEqual(report['crimes']['migrated'], 3)
        self.assertEqual(report['crimes']['checksum_matched'], 3)
        self.assertEqual(report['crimes']['checksum_mismatches'], 0)
        self.assertEqual(report['crimes']['plaintext_passwords_in_db'], 0)

        self.assertEqual(report['comments']['source_count'], 2)
        self.assertEqual(report['comments']['migrated'], 2)
        self.assertEqual(report['comments']['checksum_matched'], 2)
        self.assertEqual(report['comments']['checksum_mismatches'], 0)

        # Verify raw SQL contains zero plain-text passwords and valid PBKDF2 hashes.
        plain_inputs = {'123456', 'pj-pass-09', 'kchSecret!'}
        with connection.cursor() as cursor:
            raw_rows = cursor.execute('SELECT id, password FROM crime_crime ORDER BY id').fetchall()
        self.assertEqual(len(raw_rows), 3)
        for pk, stored_pw in raw_rows:
            self.assertNotIn(stored_pw, plain_inputs, f'Row {pk} stored a plain-text password')
            self.assertTrue(stored_pw.startswith('pbkdf2_sha256$'))
            identify_hasher(stored_pw)

        c1 = Crime.objects.get(pk=1)
        self.assertTrue(check_password('123456', c1.password))
        self.assertFalse(check_password('wrongpw', c1.password))
        # 2009-04-04 00:00:00 Asia/Kuala_Lumpur == 2009-04-03 16:00:00 UTC
        self.assertEqual(
            c1.created_at,
            dt.datetime(2009, 4, 3, 16, 0, 0, tzinfo=dt.timezone.utc),
        )

        # Verify ContentType remapping from legacy id=11 to current Crime ContentType.
        crime_ct = ContentType.objects.get_for_model(Crime)
        self.assertEqual(Comment.objects.filter(content_type=crime_ct).count(), 2)
        c_second = Comment.objects.get(pk=2)
        self.assertIsNone(c_second.ip_address)
        self.assertIsNone(c_second.user_id)

    def test_import_legacy_idempotent_rerun_and_sequence_advance(self):
        call_command('import_legacy', source=str(self.legacy_db), stdout=StringIO())
        first_hash = Crime.objects.get(pk=1).password

        # Re-running must preserve existing valid password hash (no double-hashing).
        call_command('import_legacy', source=str(self.legacy_db), stdout=StringIO())
        second_hash = Crime.objects.get(pk=1).password
        self.assertEqual(first_hash, second_hash)
        self.assertTrue(check_password('123456', second_hash))
        self.assertEqual(Crime.objects.count(), 3)
        self.assertEqual(Comment.objects.count(), 2)

        # Creating a new Crime after explicit-PK import must advance beyond max(id)=5.
        created = Crime.objects.create(
            headline='Post-migration report',
            date=dt.date(2026, 11, 27),
            location='Johor Bahru',
            lat=1.4927,
            lng=103.7414,
            zoom=12,
            details='New report after import.',
            author='Tester',
            password='pbkdf2_sha256$placeholder',
        )
        self.assertGreater(created.pk, 5)

    def test_import_legacy_dry_run_rolls_back(self):
        call_command(
            'import_legacy',
            source=str(self.legacy_db),
            dry_run=True,
            report_json=str(self.report_json),
            stdout=StringIO(),
        )
        report = json.loads(self.report_json.read_text(encoding='utf-8'))
        self.assertTrue(report['dry_run'])
        self.assertEqual(report['crimes']['checksum_matched'], 3)
        self.assertEqual(Crime.objects.count(), 0)
        self.assertEqual(Comment.objects.count(), 0)

    def test_import_legacy_missing_source_raises_command_error(self):
        with self.assertRaises(CommandError):
            call_command('import_legacy', source=str(Path(self.tmpdir.name) / 'nope.db'))
