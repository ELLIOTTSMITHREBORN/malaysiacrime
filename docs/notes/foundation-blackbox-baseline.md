# Django 5.2 Foundation Check and Black-Box Starting Baseline

- **Branch:** `adapt/django52-foundation`
- **Date:** 2026-11-26
- **Runtime:** Python 3.13.17, Django 5.2.20 (`django-contrib-comments 2.2.0`, `Markdown 3.11.4`, `nh3 0.3.8`)

This note records the initial verification status of the Django 5.2 foundation
slice (`CR01`) prior to porting domain models, views, forms, templates, maps,
comments, Markdown sanitisation, and input validation (`CR02`–`CR08`).

## 1. System and Deployment Checks

Both required `manage.py` checks pass with zero warnings or errors:

```text
$ python manage.py check
System check identified no issues (0 silenced).

$ DJANGO_DEBUG=false \
  DJANGO_SECRET_KEY="<ephemeral-56-char-key>" \
  DJANGO_ALLOWED_HOSTS="malaysiacrime.example" \
  DJANGO_SECURE_SSL=true \
  python manage.py check --deploy
System check identified no issues (0 silenced).
```

`python manage.py migrate --noinput` initializes Django's core tables (`auth`,
`admin`, `contenttypes`, `sessions`, `sites`) and `django_comments` tables
cleanly on SQLite.

## 2. Black-Box Suite Starting Baseline (7 Passed / 18 Failed of 25)

Executed via `tests/blackbox/run_blackbox.py --mode modern --allow-failures`
against the running `adapt/django52-foundation` server (`DJANGO_DEBUG=true`):

- **Total scenarios:** 25
- **Passing at foundation baseline:** 7
- **Failing at foundation baseline (to resolve in `CR02`–`CR08`):** 18

### Passing Scenarios (7 / 25)

| ID | Scenario | Measured Output | Addressed By |
|---|---|---|---|
| `BB03` | `GET /static/stylesheets/base.css` serves stylesheet | `200` (3,186 bytes) | `CR01` |
| `BB04` | `GET /admin/login/` renders Django admin login | `200` | `CR01` |
| `BB05` | `GET /crime/create` redirects to trailing slash | `301` (`Location: /crime/create/`) | `CR01` |
| `BB06` | `GET /crime/xcreate/` rejects unanchored prefix | `404` (anchored `path()` routes) | `CR01` |
| `BB08` | Cross-site `POST /crime/create/` without CSRF token rejected | `403` (`CsrfViewMiddleware`) | `CR01` |
| `BB09` | Cross-site `POST /crime/update/1/` without CSRF token rejected | `403` (`CsrfViewMiddleware`) | `CR01` |
| `BB10` | Cross-site `POST /comments/post/` without CSRF token rejected | `403` (`CsrfViewMiddleware`) | `CR01` |

### Failing Scenarios Recorded as Stage 3 Starting Baseline (18 / 25)

| ID | Scenario | Current Baseline Behaviour | Target Slice |
|---|---|---|---|
| `BB01` | `GET /` renders home page (`200`) | Returns `501` (`not_ported_yet` stub) | `CR02`, `CR03` |
| `BB02` | `HEAD /` returns `200` | Returns `501` (`not_ported_yet` stub) | `CR03` |
| `BB07` | `GET /no-such-page/` renders custom `404.html` without missing `initialize()` | Returns debug 404 (`DEBUG=true`); `templates/base.html` still has unquoted `{% url %}` and `onload="initialize()"` | `CR03`, `CR04` |
| `BB11` | `GET /crime/show/1/` displays fixture report (`200`) | Returns `501` (`not_ported_yet` stub) | `CR02`, `CR03` |
| `BB12` | `GET /crime/show/99999/` returns `404` | Returns `501` (`not_ported_yet` stub) | `CR03` |
| `BB13` | `GET /crime/create/` renders 9 report form inputs (`200`) | Returns `501` (0/9 inputs rendered) | `CR03` |
| `BB14` | `POST /crime/create/` accepts `21 Mar 2009` and redirects `302` | `GET` returns `501` (no CSRF token issued); `POST` returns `403` | `CR03`, `CR08` |
| `BB15` | `POST /crime/create/` without `lat`/`lng`/`zoom` shows visible errors | `POST` returns `403` (0 error spans) | `CR03` |
| `BB16` | `POST /crime/create/` with empty `details` shows visible error | `POST` returns `403` (0 error spans) | `CR03` |
| `BB17` | Out-of-bounds coordinates and future dates rejected with visible error | `POST` returns `403` | `CR08` |
| `BB18` | `POST /crime/create/` with `lat=nan` returns `200` validation error | `POST` returns `403` | `CR08` |
| `BB19` | Home page serializes marker text safely (`json_script`) | Create `403`, `GET /` `501` | `CR04` |
| `BB20` | Detail page renders Markdown and neutralises XSS payloads | Create `403` (detail page unreachable) | `CR06` |
| `BB21` | `GET /crime/update/1/` returns `200` without leaking stored password | Returns `501` (`not_ported_yet` stub) | `CR03` |
| `BB22` | `GET` and `POST /crime/update/99999/` return `404` | Both return `501` (`not_ported_yet` stub) | `CR03` |
| `BB23` | `POST /crime/update/1/` with wrong password shows error without echoing input | `POST` returns `403` | `CR03`, `CR07` |
| `BB24` | `POST /comments/post/` with tampered `security_hash` returns `400` | `GET /crime/show/1/` returns `501` (comment metadata unavailable) | `CR05` |
| `BB25` | Comment preview (`200`) and post (`302 -> 200`) render Markdown | `GET /crime/show/1/` returns `501` (comment metadata unavailable) | `CR05`, `CR06` |

## 3. Planned Burndown Sequence

As subsequent Stage 3 branches merge, the 18 failing scenarios above are expected
to turn green in groups:

1. **`CR02` + `CR03` (`adapt/crime-model-data`, `adapt/views-forms`):** `BB01`, `BB02`, `BB11`–`BB16`, `BB21`–`BB23` (+11 scenarios -> 18/25 passing).
2. **`CR04` (`adapt/leaflet-maps`):** `BB07`, `BB19` (+2 scenarios -> 20/25 passing).
3. **`CR05` + `CR06` (`adapt/comments`, `fix/safe-markdown`):** `BB20`, `BB24`, `BB25` (+3 scenarios -> 23/25 passing).
4. **`CR08` + `CR07` (`fix/input-validation`, `fix/security-hardening`):** `BB17`, `BB18` (+2 scenarios -> 25/25 passing, at which point `--allow-failures` is removed in `.github/workflows/ci.yml`).
