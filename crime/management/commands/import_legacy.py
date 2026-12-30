"""
Migrate records from a legacy 2009 MalaysiaCrime SQLite database into Django 5.2.

Performs four transformations identified during Stage 1 and spike/direct-port:
  1. Converts naive legacy timestamps from Asia/Kuala_Lumpur to timezone-aware UTC.
  2. Hashes plain-text edit passwords with Django's PBKDF2-SHA256 hasher (AC8).
  3. Remaps django_comments.content_type_id by (app_label, model) when comments exist.
  4. Verifies row counts, per-row SHA-256 checksums across all non-password fields,
     and zero plain-text passwords in the target database (AC5, AC8).
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import sqlite3
from pathlib import Path
from urllib.parse import quote
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password, identify_hasher, make_password
from django.contrib.contenttypes.models import ContentType
from django.contrib.sites.models import Site
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django_comments.models import Comment

from crime.models import Crime

KL_TZ = ZoneInfo('Asia/Kuala_Lumpur')


def is_password_hashed(value: str) -> bool:
    """Return True if value is recognized by Django's password hasher registry."""
    if not value or '$' not in value:
        return False
    try:
        identify_hasher(value)
        return True
    except ValueError:
        return False


def parse_legacy_date(value: str | dt.date) -> dt.date:
    if isinstance(value, dt.date) and not isinstance(value, dt.datetime):
        return value
    return dt.date.fromisoformat(str(value).strip()[:10])


def parse_legacy_kl_datetime(value: str | dt.datetime, source_tz: ZoneInfo = KL_TZ) -> dt.datetime:
    """Parse a naive legacy SQLite timestamp as Asia/Kuala_Lumpur and convert to UTC."""
    if isinstance(value, dt.datetime):
        parsed = value
    else:
        text = str(value).strip()
        parsed = dt.datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=source_tz)
    return parsed.astimezone(dt.timezone.utc)


def crime_row_checksum(
    *,
    pk: int,
    headline: str,
    report_date: dt.date,
    location: str,
    lat: float,
    lng: float,
    zoom: int,
    details: str,
    author: str,
    created_at: dt.datetime,
    updated_at: dt.datetime,
) -> str:
    """Compute canonical SHA-256 over all non-password fields of a Crime record."""
    canonical = [
        int(pk),
        str(headline),
        report_date.isoformat(),
        str(location),
        f'{float(lat):.8f}',
        f'{float(lng):.8f}',
        int(zoom),
        str(details),
        str(author),
        created_at.astimezone(KL_TZ).isoformat(timespec='microseconds'),
        updated_at.astimezone(KL_TZ).isoformat(timespec='microseconds'),
    ]
    payload = json.dumps(canonical, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    return hashlib.sha256(payload).hexdigest()


def comment_row_checksum(
    *,
    pk: int,
    model_key: str,
    object_pk: str,
    site_id: int,
    user_name: str,
    user_email: str,
    user_url: str,
    comment_text: str,
    submit_date: dt.datetime,
    ip_address: str | None,
    is_public: bool,
    is_removed: bool,
) -> str:
    """Compute canonical SHA-256 over a migrated Comment record."""
    canonical = [
        int(pk),
        model_key,
        str(object_pk),
        int(site_id),
        str(user_name or ''),
        str(user_email or ''),
        str(user_url or ''),
        str(comment_text or ''),
        submit_date.astimezone(KL_TZ).isoformat(timespec='microseconds'),
        str(ip_address or ''),
        bool(is_public),
        bool(is_removed),
    ]
    payload = json.dumps(canonical, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    return hashlib.sha256(payload).hexdigest()


def open_readonly_sqlite(db_path: Path) -> sqlite3.Connection:
    # opening with mode=ro uri so we physically cant corrupt the 2009 dev.db by accident
    resolved = db_path.resolve()
    if not resolved.is_file():
        raise CommandError(f'Legacy SQLite database not found: {resolved}')
    uri = f"file:{quote(resolved.as_posix(), safe='/:')}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def sync_sqlite_sequence(table_name: str) -> None:
    """Advance sqlite_sequence to MAX(id) so subsequent inserts never collide."""
    # sqlite_sequence doesnt always exist until an autoincrement insert happens so yeah we get to babysit it manually
    if connection.vendor != 'sqlite':
        return
    with connection.cursor() as cursor:
        has_seq = cursor.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='sqlite_sequence'"
        ).fetchone()
        if not has_seq:
            return
        max_id = cursor.execute(f'SELECT COALESCE(MAX(id), 0) FROM "{table_name}"').fetchone()[0]
        exists = cursor.execute(
            'SELECT 1 FROM sqlite_sequence WHERE name = %s', [table_name]
        ).fetchone()
        if exists:
            cursor.execute(
                'UPDATE sqlite_sequence SET seq = %s WHERE name = %s AND seq < %s',
                [max_id, table_name, max_id],
            )
        elif max_id > 0:
            cursor.execute(
                'INSERT INTO sqlite_sequence (name, seq) VALUES (%s, %s)',
                [table_name, max_id],
            )


class Command(BaseCommand):
    help = (
        'Import Crime reports and comments from a legacy 2009 SQLite database, '
        'hash plain-text passwords, and verify 100% row counts and SHA-256 checksums.'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--source',
            required=True,
            help='Path to the legacy 2009 SQLite database file (opened read-only).',
        )
        parser.add_argument(
            '--source-tz',
            default='Asia/Kuala_Lumpur',
            help='Timezone of naive timestamps in the legacy database (default: Asia/Kuala_Lumpur).',
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Execute import and checksum verification inside a transaction and roll back.',
        )
        parser.add_argument(
            '--report-json',
            help='Optional file path to write structured migration verification metrics.',
        )

    def handle(self, *args, **options):
        source_path = Path(options['source'])
        source_tz = ZoneInfo(options['source_tz'])
        dry_run = bool(options['dry_run'])
        report_json = options.get('report_json')

        src = open_readonly_sqlite(source_path)
        try:
            tables = {
                row['name']
                for row in src.execute("SELECT name FROM sqlite_master WHERE type='table'")
            }
            if 'crime_crime' not in tables:
                raise CommandError(f'Source database {source_path} does not contain table crime_crime.')

            legacy_crimes = src.execute(
                'SELECT id, headline, date, location, lat, lng, zoom, details, '
                'author, password, created_at, updated_at '
                'FROM crime_crime ORDER BY id'
            ).fetchall()

            has_comments = 'django_comments' in tables
            legacy_ct_map: dict[int, tuple[str, str]] = {}
            if has_comments and 'django_content_type' in tables:
                for ct_row in src.execute('SELECT id, app_label, model FROM django_content_type'):
                    legacy_ct_map[int(ct_row['id'])] = (ct_row['app_label'], ct_row['model'])

            legacy_comments = (
                src.execute(
                    'SELECT id, content_type_id, object_pk, site_id, user_id, '
                    'user_name, user_email, user_url, comment, submit_date, '
                    'ip_address, is_public, is_removed '
                    'FROM django_comments ORDER BY id'
                ).fetchall()
                if has_comments
                else []
            )
        finally:
            src.close()

        summary = self._migrate_and_verify(
            legacy_crimes=legacy_crimes,
            legacy_comments=legacy_comments,
            legacy_ct_map=legacy_ct_map,
            source_tz=source_tz,
            dry_run=dry_run,
        )

        if report_json:
            out_path = Path(report_json)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')

        mode_note = ' (dry-run rolled back)' if dry_run else ''
        self.stdout.write(
            f"Crime rows: {summary['crimes']['migrated']}/{summary['crimes']['source_count']} "
            f"| Checksums matched: {summary['crimes']['checksum_matched']}/{summary['crimes']['source_count']} "
            f"| Plain-text passwords remaining: {summary['crimes']['plaintext_passwords_in_db']}"
            f"{mode_note}"
        )
        if summary['comments']['present_in_source']:
            self.stdout.write(
                f"Comment rows: {summary['comments']['migrated']}/{summary['comments']['source_count']} "
                f"| Checksums matched: {summary['comments']['checksum_matched']}/{summary['comments']['source_count']}"
                f"{mode_note}"
            )

    def _migrate_and_verify(
        self,
        *,
        legacy_crimes: list[sqlite3.Row],
        legacy_comments: list[sqlite3.Row],
        legacy_ct_map: dict[int, tuple[str, str]],
        source_tz: ZoneInfo,
        dry_run: bool,
    ) -> dict:
        crime_source_checksums: dict[int, str] = {}
        plain_passwords_by_id: dict[int, str] = {}
        passwords_hashed_count = 0

        comment_source_checksums: dict[int, str] = {}

        with transaction.atomic():
            for row in legacy_crimes:
                pk = int(row['id'])
                report_date = parse_legacy_date(row['date'])
                created_at = parse_legacy_kl_datetime(row['created_at'], source_tz)
                updated_at = parse_legacy_kl_datetime(row['updated_at'], source_tz)
                raw_pw = str(row['password'] or '')

                crime_source_checksums[pk] = crime_row_checksum(
                    pk=pk,
                    headline=row['headline'],
                    report_date=report_date,
                    location=row['location'],
                    lat=float(row['lat']),
                    lng=float(row['lng']),
                    zoom=int(row['zoom']),
                    details=row['details'],
                    author=row['author'],
                    created_at=created_at,
                    updated_at=updated_at,
                )

                existing = Crime.objects.filter(pk=pk).first()
                if is_password_hashed(raw_pw):
                    encoded_pw = raw_pw
                elif existing and is_password_hashed(existing.password) and check_password(raw_pw, existing.password):
                    # Preserve existing PBKDF2 salt on idempotent re-run.
                    encoded_pw = existing.password
                    plain_passwords_by_id[pk] = raw_pw
                else:
                    encoded_pw = make_password(raw_pw)
                    plain_passwords_by_id[pk] = raw_pw
                    passwords_hashed_count += 1

                Crime.objects.update_or_create(
                    pk=pk,
                    defaults={
                        'headline': row['headline'],
                        'date': report_date,
                        'location': row['location'],
                        'lat': float(row['lat']),
                        'lng': float(row['lng']),
                        'zoom': int(row['zoom']),
                        'details': row['details'],
                        'author': row['author'],
                        'password': encoded_pw,
                    },
                )
                # auto_now and auto_now_add silently nuke the real 2009 timestamps on save() so we have to do a separate .update() right after because django still has no disable_auto_now flag
                Crime.objects.filter(pk=pk).update(created_at=created_at, updated_at=updated_at)

            sync_sqlite_sequence(Crime._meta.db_table)

            UserModel = get_user_model()
            existing_user_ids = set(UserModel.objects.values_list('id', flat=True))

            for crow in legacy_comments:
                # content_type_id was 11 in 2009 and 10 in django 5.2 because why would primary keys ever stay consistent across 17 years
                cpk = int(crow['id'])
                legacy_ct_id = int(crow['content_type_id'])
                app_label, model_name = legacy_ct_map.get(legacy_ct_id, ('crime', 'crime'))
                try:
                    target_ct = ContentType.objects.get(app_label=app_label, model=model_name)
                except ContentType.DoesNotExist as exc:
                    raise CommandError(
                        f'Cannot remap legacy content_type_id={legacy_ct_id} ({app_label}.{model_name})'
                    ) from exc

                site_id = int(crow['site_id'] or 1)
                Site.objects.get_or_create(
                    pk=site_id,
                    defaults={'domain': 'www.malaysiacrime.com', 'name': 'Malaysia Crime'},
                )

                submit_date = parse_legacy_kl_datetime(crow['submit_date'], source_tz)
                ip_addr = (str(crow['ip_address']).strip() or None) if crow['ip_address'] else None
                raw_user_id = crow['user_id']
                user_id = int(raw_user_id) if raw_user_id in existing_user_ids else None
                model_key = f'{app_label}.{model_name}'

                comment_source_checksums[cpk] = comment_row_checksum(
                    pk=cpk,
                    model_key=model_key,
                    object_pk=str(crow['object_pk']),
                    site_id=site_id,
                    user_name=crow['user_name'],
                    user_email=crow['user_email'],
                    user_url=crow['user_url'],
                    comment_text=crow['comment'],
                    submit_date=submit_date,
                    ip_address=ip_addr,
                    is_public=bool(crow['is_public']),
                    is_removed=bool(crow['is_removed']),
                )

                Comment.objects.update_or_create(
                    pk=cpk,
                    defaults={
                        'content_type': target_ct,
                        'object_pk': str(crow['object_pk']),
                        'site_id': site_id,
                        'user_id': user_id,
                        'user_name': crow['user_name'] or '',
                        'user_email': crow['user_email'] or '',
                        'user_url': crow['user_url'] or '',
                        'comment': crow['comment'] or '',
                        'submit_date': submit_date,
                        'ip_address': ip_addr,
                        'is_public': bool(crow['is_public']),
                        'is_removed': bool(crow['is_removed']),
                    },
                )

            if legacy_comments:
                sync_sqlite_sequence(Comment._meta.db_table)

            # Post-import verification against persisted target rows.
            crime_mismatches: list[int] = []
            for pk, expected_digest in crime_source_checksums.items():
                persisted = Crime.objects.filter(pk=pk).first()
                if persisted is None:
                    crime_mismatches.append(pk)
                    continue
                actual_digest = crime_row_checksum(
                    pk=persisted.pk,
                    headline=persisted.headline,
                    report_date=persisted.date,
                    location=persisted.location,
                    lat=persisted.lat,
                    lng=persisted.lng,
                    zoom=persisted.zoom,
                    details=persisted.details,
                    author=persisted.author,
                    created_at=persisted.created_at,
                    updated_at=persisted.updated_at,
                )
                if actual_digest != expected_digest:
                    crime_mismatches.append(pk)

            plaintext_ids: list[int] = []
            unverifiable_pw_ids: list[int] = []
            for persisted in Crime.objects.all():
                if not is_password_hashed(persisted.password):
                    plaintext_ids.append(persisted.pk)
                if persisted.pk in plain_passwords_by_id:
                    raw_pw = plain_passwords_by_id[persisted.pk]
                    if persisted.password == raw_pw or not check_password(raw_pw, persisted.password):
                        unverifiable_pw_ids.append(persisted.pk)

            comment_mismatches: list[int] = []
            for cpk, expected_cdigest in comment_source_checksums.items():
                persisted_c = Comment.objects.select_related('content_type').filter(pk=cpk).first()
                if persisted_c is None:
                    comment_mismatches.append(cpk)
                    continue
                actual_cdigest = comment_row_checksum(
                    pk=persisted_c.pk,
                    model_key=f'{persisted_c.content_type.app_label}.{persisted_c.content_type.model}',
                    object_pk=str(persisted_c.object_pk),
                    site_id=persisted_c.site_id,
                    user_name=persisted_c.user_name,
                    user_email=persisted_c.user_email,
                    user_url=persisted_c.user_url,
                    comment_text=persisted_c.comment,
                    submit_date=persisted_c.submit_date,
                    ip_address=persisted_c.ip_address,
                    is_public=persisted_c.is_public,
                    is_removed=persisted_c.is_removed,
                )
                if actual_cdigest != expected_cdigest:
                    comment_mismatches.append(cpk)

            if crime_mismatches:
                raise CommandError(f'Crime row checksum mismatch on IDs: {crime_mismatches}')
            if plaintext_ids:
                raise CommandError(f'Plain-text passwords detected in target DB on IDs: {plaintext_ids}')
            if unverifiable_pw_ids:
                raise CommandError(f'Hashed passwords failed check_password verification on IDs: {unverifiable_pw_ids}')
            if comment_mismatches:
                raise CommandError(f'Comment row checksum mismatch on IDs: {comment_mismatches}')

            summary = {
                'dry_run': dry_run,
                'crimes': {
                    'source_count': len(legacy_crimes),
                    'migrated': len(crime_source_checksums),
                    'checksum_matched': len(crime_source_checksums) - len(crime_mismatches),
                    'checksum_mismatches': len(crime_mismatches),
                    'passwords_hashed': passwords_hashed_count,
                    'plaintext_passwords_in_db': len(plaintext_ids),
                },
                'comments': {
                    'present_in_source': bool(legacy_comments) or bool(legacy_ct_map),
                    'source_count': len(legacy_comments),
                    'migrated': len(comment_source_checksums),
                    'checksum_matched': len(comment_source_checksums) - len(comment_mismatches),
                    'checksum_mismatches': len(comment_mismatches),
                },
            }

            if dry_run:
                transaction.set_rollback(True)

        return summary
