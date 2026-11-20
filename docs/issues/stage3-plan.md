# Stage 3 Execution Plan and Change Request Dependencies

This document decomposes Stage 3 (target migration and defect resolution under
Strategy E, [ADR-001](../adr/001-evolution-strategy.md)) into eight ordered
Change Requests (`CR01`–`CR08`). Each Change Request corresponds to a dedicated
topic branch and pull request, with impact analysis completed against the
`v0-legacy-2009` (`29feb37`) baseline before implementation.

## Dependency Graph

```mermaid
flowchart TD
    CR01["CR01: Django 5.2 Foundation<br/>(adapt/django52-foundation)"]
    CR02["CR02: Crime Model & Data Migration<br/>(adapt/crime-model-data)"]
    CR03["CR03: Views, Forms & Single Template Set<br/>(adapt/views-forms)"]
    CR04["CR04: Leaflet & OpenStreetMap<br/>(adapt/leaflet-maps)"]
    CR05["CR05: Comments Migration<br/>(adapt/comments)"]
    CR06["CR06: Safe Markdown Filter<br/>(fix/safe-markdown)"]
    CR07["CR07: Security & Deploy Hardening<br/>(fix/security-hardening)"]
    CR08["CR08: Coordinate & Date Validation<br/>(fix/input-validation)"]

    CR01 --> CR02
    CR02 --> CR03
    CR03 --> CR04
    CR02 --> CR05
    CR03 --> CR05
    CR03 --> CR06
    CR05 --> CR06
    CR03 --> CR08
    CR04 --> CR07
    CR05 --> CR07
    CR06 --> CR07
    CR08 --> CR07
```

## Ordered Work Checklist

| Step | ID | Change Request | Type | Branch | Depends On | Findings Addressed | Acceptance Criteria | Draft |
|---|---|---|---|---|---|---|---|---|
| 1 | `CR01` | Django 5.2 project foundation, env settings, `manage.py`, `Dockerfile` | Adaptive | `adapt/django52-foundation` | — | F02, F03a | AC1, AC2, AC12 | [CR01](change-requests/CR01-django52-foundation.md) |
| 2 | `CR02` | `Crime` model port, migrations, and `import_legacy` data migration | Adaptive | `adapt/crime-model-data` | CR01 | F02, F03b | AC5, AC8 | [CR02](change-requests/CR02-crime-model-and-data-migration.md) |
| 3 | `CR03` | Views, forms, anchored URLs, single template set, and error display | Adaptive / Corrective / Preventive | `adapt/views-forms` | CR01, CR02 | F01, F02, F03b, F04, F05, F07 | AC4, AC8, AC10 | [CR03](change-requests/CR03-views-forms-and-templates.md) |
| 4 | `CR04` | Replace Google Maps v2 with Leaflet, OpenStreetMap, and `json_script` | Adaptive / Corrective | `adapt/leaflet-maps` | CR03 | F01, F03c, F07 | AC3, AC7, AC11 | [CR04](change-requests/CR04-leaflet-maps.md) |
| 5 | `CR05` | Migrate comments to `django-contrib-comments 2.2` with CSRF and TZ fixes | Adaptive / Corrective | `adapt/comments` | CR01, CR02, CR03 | F02, F03a, F07 | AC4, AC5, AC6 | [CR05](change-requests/CR05-comments-migration.md) |
| 6 | `CR06` | Replace `contrib.markup` with `Markdown 3.11 + nh3` sanitiser | Adaptive / Preventive | `fix/safe-markdown` | CR02, CR03 | F02, F03d | AC4, AC7 | [CR06](change-requests/CR06-safe-markdown.md) |
| 7 | `CR08` | Enforce Malaysia coordinate bounds, finite floats, zoom range, and date rules | Corrective | `fix/input-validation` | CR02, CR03 | F01, F04, F06 | AC4, AC9 | [CR08](change-requests/CR08-input-validation.md) |
| 8 | `CR07` | Remove legacy trackers/keys, enforce CSRF & deploy checks, run `pip-audit` | Corrective / Preventive | `fix/security-hardening` | CR04, CR05, CR06, CR08 | F02, F03a–F03d | AC1, AC2, AC6, AC11 | [CR07](change-requests/CR07-security-hardening.md) |

*(Note: `CR08` is executed ahead of `CR07` final hardening so all form and endpoint behaviours are settled before final deployment, security, and end-to-end Playwright verification.)*

## Concise Impact Summary per Change Request

- **`CR01` (Foundation):** Replaces root `manage.py`, `settings_default.py`, and `urls.py` with `config/{settings,urls,wsgi,asgi}.py`, `requirements.txt`, and `Dockerfile`; updates `.gitignore` so `config/settings.py` is tracked while `.env` and SQLite files remain excluded. Temporarily defers `crime` and `main` from `INSTALLED_APPS` until their Python 2 imports are ported in CR02/CR03.
- **`CR02` (Model & Data Migration):** Updates `crime/models.py` and `crime/admin.py` for Python 3 / Django 5.2 and widens `Crime.password` to 128 characters for PBKDF2 hashes. Ripples into `crime/forms.py` (which must keep user input capped at 20 chars and switch from `!=` to `check_password`) and requires read-only SQLite import with `Asia/Kuala_Lumpur` -> UTC conversion, `content_type_id` remapping, and SHA-256 row checksums.
- **`CR03` (Views, Forms & Single Templates):** Touches all four core views, URL patterns, and HTML templates; deletes `crime/templates/crime/` and the `TEMPLATE_DIRS = ()` test override so tests exercise production templates. Surfaces previously hidden errors (`details`, `lat`, `lng`, `zoom`), fixes `"Showing 200 of 200"` and 402-query N+1 on `/`, anchors `/crime/` URLs, and adds `500.html`.
- **`CR04` (Leaflet Maps):** Removes dead Google Maps v2 and `googlecode.com` scripts plus `<body onload="initialize()">` from `base.html` and rewrites map blocks in `index.html`, `show.html`, `create.html`, and `update.html`. Critical security ripple: restoring popups on `index.html` would trigger dormant JS injection (`F03c`) unless marker data is passed via `json_script` and rendered with safe DOM text methods.
- **`CR05` (Comments):** Wires `django_comments` into `INSTALLED_APPS` and `/comments/`, updates `show.html`, `comments/preview.html`, and `comments/posted.html` with `{% csrf_token %}` and timezone-safe `{{ comment.submit_date|timesince }}`, and links legacy comments via remapped `ContentType` IDs.
- **`CR06` (Safe Markdown):** Introduces `crime/templatetags/markup.py` keeping the `{% load markup %}` and `|markdown:"safe"` contract so detail and comment templates require no tag syntax edits, while replacing raw HTML with `[HTML_REMOVED]` and cleaning output through `nh3`.
- **`CR08` (Input Validation):** Adds finite-float (`math.isfinite`), Malaysia bounding-box (`lat 0.8–7.5`, `lng 99.5–119.5`), zoom (`0–18`), and non-future date checks in `crime/forms.py` while retaining `21 Mar 2009` date parsing. Ripples into `crime/tests/create_tests.py:31-32`, which previously asserted acceptance of Arctic coordinates `(80, 60)`.
- **`CR07` (Security Hardening):** Removes `ga.js` analytics and hardcoded keys from `base.html`, configures production cookie/header flags in `config/settings.py` gated cleanly for local HTTP container testing, and verifies `check --deploy`, CSRF 403 across all POST routes, `pip-audit`, and secret scanning.
