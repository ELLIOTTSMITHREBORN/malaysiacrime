# MalaysiaCrime

MalaysiaCrime is a public crime-reporting web application originally built by
Kegan Gan in April and May 2009 on Python 2 and Django 1.1. That original
version is preserved at git tag `v0-legacy-2009` (commit `29feb37`).

This repository migrates the application in place to a supported runtime while
keeping the existing URL routes, core workflows, and historical data intact:

- Python 3.13 and Django 5.2 LTS
- Leaflet 1.9.4 with OpenStreetMap tiles (replacing the retired Google Maps v2 API and `markermanager.js`)
- `django-contrib-comments` 2.2 (replacing removed `django.contrib.comments`)
- `Markdown` 3.11 with `nh3` HTML allowlist cleaning (replacing removed `django.contrib.markup` and Markdown 2.0 `safe_mode`)
- PBKDF2-SHA256 edit passwords (`make_password` / `check_password`), CSRF protection on all state-changing forms, and server-side validation for Malaysian coordinates and dates

## Quick Start (Docker Compose)

Start the modernised application with a single command:

```bash
docker compose up --build
```

The server listens on `http://127.0.0.1:8000` and runs database migrations on
startup. To load the sample crime report fixture in a running container:

```bash
docker compose exec web python manage.py loaddata crime/fixtures/crimes.json
```

All runtime configuration uses environment variables documented in
`.env.example` (`DJANGO_DEBUG`, `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`,
`DJANGO_CSRF_TRUSTED_ORIGINS`, `DJANGO_DB_PATH`, `DJANGO_SECURE_SSL`,
`OSM_TILE_URL`, and `OSM_TILE_ATTRIBUTION`).

## Local Development Setup (Python 3.13)

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python manage.py loaddata crime/fixtures/crimes.json
python manage.py runserver
```

For production-like error pages (`templates/404.html` and `templates/500.html`)
while still serving local static files, run:

```bash
DJANGO_DEBUG=false DJANGO_SECRET_KEY="<long-random-key>" \
  DJANGO_ALLOWED_HOSTS="127.0.0.1,localhost" DJANGO_SECURE_SSL=false \
  python manage.py runserver --noreload --insecure
```

## Migrating a Legacy 2009 Database

To import a 2009 `dev.db` SQLite database into the modern schema:

```bash
python manage.py import_legacy --source path/to/dev.db --report-json import-report.json
```

The command reads the source database in read-only mode, copies crime reports
and comments, remaps legacy `content_type_id` values, preserves original
`created_at`/`updated_at` timestamps, hashes plain-text edit passwords with
PBKDF2-SHA256, and writes row-count and per-row SHA-256 checksum verification
to the JSON report.

## Testing and Verification

Run the Django unit and integration suite:

```bash
python manage.py test tests
```

Run the black-box HTTP equivalence suite against a live server running with
`DJANGO_DEBUG=false` and `--insecure`:

```bash
python tests/blackbox/run_blackbox.py --base-url http://127.0.0.1:8000 --mode modern
```

Run security, deployment, and hygiene checks:

```bash
pip-audit -r requirements.txt
python scripts/verify/check_no_secrets.py
DJANGO_DEBUG=false DJANGO_SECRET_KEY="<long-random-key>" \
  DJANGO_ALLOWED_HOSTS="malaysiacrime.example" DJANGO_SECURE_SSL=true \
  python manage.py check --deploy
```

Regenerate before/after metrics JSON files from git history and the current
working tree:

```bash
python scripts/metrics.py
```

The CI workflow in `.github/workflows/ci.yml` executes the Django checks,
unit tests, `pip-audit`, secret scan, and the strict 25/25 black-box gate on
every push and pull request.

## Repository Layout

- `config/` - Django 5.2 settings, URLs, WSGI/ASGI entrypoints
- `crime/` - `Crime` model, forms, views, `markup` template filter, `import_legacy` command, fixtures
- `main/` - Home page view, URL routing, and map marker serialisation
- `templates/` - Single-source HTML templates (`base.html`, `404.html`, `500.html`, `main/`, `crime/`, `comments/`)
- `static/` - Local stylesheets, vendored Leaflet 1.9.4 assets, and `js/maps.js`
- `tests/` - Unit, integration, XSS regression, validation, security, and black-box HTTP tests
- `scripts/` - Verification helpers (`verify/`) and reproducible metrics script (`metrics.py`)
- `metrics/` - Generated `baseline.json` and `after.json` comparison artefacts
- `docs/` - Code-reading notes, ADRs, spike reports, impact analysis, issue drafts, and AI usage log

## Reproducing the 2009 Baseline

The unmodified 2009 codebase is available at tag `v0-legacy-2009` (commit
`29feb37`), and the containerised legacy test harness lives on branch
`legacy-baseline`. Historical evolution spikes are kept unmerged on
`spike/ladder-1.3` and `spike/direct-port`.
