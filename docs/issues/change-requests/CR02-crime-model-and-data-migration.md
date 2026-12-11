## Requested Change

Port the `Crime` model and `CrimeAdmin` to Python 3.13 / Django 5.2, generate
initial migrations, expand `Crime.password` from `max_length=20` to `128` to
hold Django PBKDF2 password hashes, and implement a repeatable `import_legacy`
management command that migrates records from the 2009 SQLite database with
timezone conversion, `content_type_id` remapping, password hashing, and per-row
SHA-256 checksum verification.

## Rationale

`spike/direct-port` confirmed that `crime_crime` and `django_comments` columns
match Django 5.2's schema, but identified three required transformations during
import: legacy naive timestamps represent `Asia/Kuala_Lumpur` local time rather
than UTC (8-hour offset under `USE_TZ = True`), `content_type_id` for
`crime.crime` shifts from `11` to `10` in a fresh Django 5.2 database, and
legacy edit passwords are stored in plain text (`F03b`).

Related findings: F02, F03b

## Maintenance Classification

adaptive

## Impact Analysis

Porting `crime/models.py` and `crime/admin.py` removes Python 2 constructs
(`ugettext`, `__unicode__`, implicit `from models import Crime`) and widens
`password` storage for PBKDF2 hashes. As a ripple effect, `CrimeCreateForm` and
`CrimeUpdateForm` (CR03) must enforce the user-facing 20-character password
input limit at the form layer and switch from `!=` string comparison to
`make_password` / `check_password`, while `CrimeAdmin` should avoid exposing raw
password hash strings as editable plain text.

| Location (file:line) | Impact Type (direct / ripple) | Reason | Verification Method |
|---|---|---|---|
| `crime/models.py:2,17,21-22` | direct | Drop unused `ugettext`; widen `password` to `max_length=128`; rename `__unicode__` to `__str__` | `makemigrations`, `migrate`, model unit tests |
| `crime/admin.py:3` | direct | Replace Python 2 `from models import Crime` with `from .models import Crime` and hide/read-only `password` field | Admin check and test client |
| `config/settings.py` | ripple | Register `'crime'` in `INSTALLED_APPS` | `python manage.py check` |
| `crime/management/commands/import_legacy.py` | direct | New idempotent import command converting naive KL datetimes to UTC, remapping `content_type_id`, hashing plain-text passwords, and verifying SHA-256 field checksums | Unit test against 2009 fixture SQLite DB |
| `crime/forms.py:14,34,37-41` | ripple | Form layer (CR03) must keep `max_length=20` on password input and verify via `check_password` instead of `!=` | Tracked and verified in CR03 |

## Risks

- Modifying the source legacy SQLite file during import could corrupt baseline
  data; open the legacy database strictly in read-only mode (`?mode=ro`) and
  support `--dry-run`.
- Re-running `import_legacy` must not double-hash already-hashed passwords or
  duplicate comments; check existing keys/hashes idempotently.

## Acceptance Criteria

- [ ] `AC5`: `import_legacy` migrates 100% of `crime_crime` and comment rows with matching row counts and per-row SHA-256 checksums across all non-password fields
- [ ] `AC8`: 0 plain-text passwords remain in the target database; migrated passwords validate cleanly with `django.contrib.auth.hashers.check_password`

## Planning

- **Order / Dependencies:** Step 2 (depends on CR01; blocks CR03, CR05, CR08)
- **Estimated effort (hours):** 6.0
- **Target branch:** `adapt/crime-model-data`
