## Requested Change

Replace the 2009 Python 2.7 / Django 1.1 project scaffolding at the repository
root with a Python 3.13 / Django 5.2 LTS foundation: pinned `requirements.txt`,
environment-variable-driven `config/settings.py`, modern `manage.py` and
WSGI/ASGI entrypoints, `path()` root URLconf, and a `python:3.13-slim`
`Dockerfile` (followed by Compose orchestration in Stage 3).

## Rationale

All downstream Stage 3 domain, template, map, and security slices require a
bootable, supported Python 3.13 / Django 5.2 LTS runtime ([ADR-001](../../adr/001-evolution-strategy.md),
[ADR-002](../../adr/002-target-versions.md)) residing in place at the
repository root ([ADR-003](../../adr/003-in-place-migration.md)). Eliminating
`settings_default.py` and the manual copy-and-edit setup step also removes
committed placeholder secrets and fixes the `malaysiacrime` checkout-folder-name
coupling.

Related findings: F02, F03a

## Maintenance Classification

adaptive

## Impact Analysis

Replacing root project configuration directly removes `manage.py`
(`execute_manager`), `settings_default.py` (including the `TEMPLATE_DIRS` string
tuple bug and hardcoded placeholder `SECRET_KEY`), and root `urls.py`
(`django.conf.urls.defaults`). As a ripple effect, `.gitignore` must stop
ignoring `settings.py` globally so `config/settings.py` is tracked, and `crime`
/ `main` cannot be added to `INSTALLED_APPS` until their Python 2 relative
imports and `ugettext` calls are updated in CR02 and CR03.

| Location (file:line) | Impact Type (direct / ripple) | Reason | Verification Method |
|---|---|---|---|
| `manage.py:1-11` | direct | `execute_manager` removed in Django 1.6; replaced by `execute_from_command_line` targeting `config.settings` | `python manage.py check` |
| `settings_default.py:1-97` | direct | Replaced by `config/settings.py` reading `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_DB_PATH` from environment | `python manage.py check` and `check --deploy` |
| `urls.py:1-25` | direct | Replaced by `config/urls.py` using `django.urls.path` | `python manage.py check` |
| `__init__.py` (root) | direct | Removed so project root is no longer coupled to parent directory name `malaysiacrime` | Run `manage.py check` from arbitrary checkout folder name |
| `.gitignore:5` | ripple | Unanchored `settings.py` rule would ignore `config/settings.py`; narrow to `/settings.py` and add `.env`, `.venv/`, `db.sqlite3` | `git status` check |
| `crime/*`, `main/*` | ripple | Deferred from `INSTALLED_APPS` until CR02/CR03 port Python 2 imports (`ugettext`, implicit relative imports) | Verified incrementally in CR02/CR03 |

## Risks

- Enabling production security settings unconditionally would break local HTTP
  development and HTTP equivalence tests; gate HTTPS-only cookie/HSTS flags on
  `not DEBUG` (and explicit environment overrides).
- Leaving a fallback `SECRET_KEY` active when `DEBUG=False` would recreate
  committed-secret exposure; raise `ImproperlyConfigured` whenever `DEBUG` is
  off and `DJANGO_SECRET_KEY` is unset.

## Acceptance Criteria

- [ ] `AC1`: `python manage.py check` passes with 0 issues on Python 3.13 + Django 5.2 LTS; `manage.py check --deploy` passes when production environment variables are supplied
- [ ] `AC2`: `requirements.txt` pins `Django 5.2.x`, `django-contrib-comments 2.2.x`, `Markdown 3.11.x`, and `nh3 0.3.x` with 0 known `pip-audit` advisories
- [ ] `AC12`: `Dockerfile` (and Stage 3 `compose.yaml`) starts the application without manual file editing

## Planning

- **Order / Dependencies:** Step 1 (no code prerequisites; blocks CR02–CR08)
- **Estimated effort (hours):** 5.0
- **Target branch:** `adapt/django52-foundation`
