# Spike Report: Django 1.1.4 to 1.3.7 Upgrade Hop (Python 2.7)

- **Branch:** `spike/ladder-1.3` (never merged)
- **Objective:** Evaluate the effort and breakage profile of a single incremental upgrade hop (Strategy D) on the legacy Python 2.7 runtime.
- **Timebox:** 3 hours (actual elapsed: 1 h 45 min)
- **Date:** 2026-11-11

## Summary

Upgrading the legacy baseline (`29feb37`) from Django 1.1.4 to Django 1.3.7 on
Python 2.7.18 allows the server to boot, run `syncdb`, and pass all 9 existing
unit tests without source modifications. However, running the 31-scenario
verification suite (`scripts/verify/verify_code_reading.py`) against the 1.1.4
baseline uncovered 1 hard breakage (all comment submissions fail with HTTP 403),
2 silent behavioural changes, and 6 categories of deprecation warnings that
become hard errors in Django 1.4 and 1.5. Resolving these issues required
changes across 8 files (+32 / -21 lines). Once CSRF middleware is enabled, all
17 POST checks in the verification script return 403 because that script does
not maintain a session cookie or CSRF token; browser-equivalent cookie/token
flows were verified separately via `scripts/spikes/cookie_flows.py`.

## Environment

| Item | Configuration |
|---|---|
| Python | 2.7.18 (portable Windows build) |
| Django | 1.1.4 upgraded to 1.3.7 (`pip install --no-binary Django Django==1.3.7`) |
| Markdown | 2.0.3 (unchanged) |
| Code baseline | `master` at `29feb37` |
| Settings | Legacy README settings (`DEBUG = True`) plus a `DEBUG = False` copy |
| Verification baseline | 31 scenarios from `test/code-reading-verification` recorded on Django 1.1.4 |

## Session Log (2026-11-11, +08:00)

| Time | Activity |
|---|---|
| 14:05 | Created isolated worktree and installed Django 1.3.7 in Python 2.7.18 environment |
| 14:25 | Ran `syncdb`, loaded `crime/fixtures/crimes.json`, and executed existing unit tests (9 passing, deprecation warnings observed) |
| 14:40 | Ran verification suite Run 1 against unchanged code (25/31 identical to 1.1.4; 6 differences: H1, S1, S2) |
| 15:05 | Fixed deprecation warnings (D1–D6) and added `{% csrf_token %}` to POST forms; Run 2 confirmed comments still failed with 403 without `CsrfViewMiddleware` |
| 15:25 | Enabled `CsrfViewMiddleware`, re-ran verification (Run 3), and wrote `scripts/spikes/cookie_flows.py` to test cookie-backed POST flows |
| 15:50 | Completed measurements and spike write-up (total elapsed: 1 h 45 min) |

## Findings

### Hard Breakages

| ID | Symptom | Root Cause | Detected By | Resolution |
|---|---|---|---|---|
| H1 | All comment POST requests (preview and post) return HTTP 403 | Django 1.2 applied `@csrf_protect` to `contrib.comments.views.comments.post_comment`; legacy templates lack CSRF tokens and `CsrfViewMiddleware` is not enabled | Verification suite Section 3.5 (4 scenarios: 400 -> 403, preview 200 -> 403, post 302 -> 403, cross-site 302 -> 403) | Added `CsrfViewMiddleware` to `MIDDLEWARE_CLASSES` and inserted `{% csrf_token %}` into all 4 POST forms (`show.html`, `comments/preview.html`, `create.html`, `update.html`) |

Adding `{% csrf_token %}` without enabling `CsrfViewMiddleware` did not resolve
H1 (confirmed in Run 2), because the tag outputs nothing and no CSRF cookie is
issued without the middleware.

### Silent Behavioural Changes

| ID | Scenario | Django 1.1.4 | Django 1.3.7 | Root Cause |
|---|---|---|---|---|
| S1 | Failed report update: password field | Echoes `value="wrongpw"` | Blank input | `PasswordInput` changed default to `render_value=False` in Django 1.3 |
| S2 | Failed report update: map coordinates | Retains stored coordinates (`3.1, 101.1`, zoom `13`) | Displays submitted coordinates (`5.5, 100.5`, zoom `7`) | Model validation introduced in Django 1.2 populates cleaned values onto the bound instance during `_post_clean()` |

S1 improves security, whereas S2 alters UI behaviour after validation failure.
Neither change was caught by the existing unit tests.

### Deprecation Warnings

| ID | Warning | Location | Resolution | Removed In |
|---|---|---|---|---|
| D1 | `settings.DATABASE_*` deprecated | `settings_default.py:14-19` | Migrated to `DATABASES = {'default': {...}}` | Django 1.4 |
| D2 | Short database `ENGINE` names deprecated | `settings_default.py:14-19` | Updated to `'django.db.backends.sqlite3'` | Django 1.4 |
| D3 | `filesystem.load_template_source` deprecated | `settings_default.py:63` | Updated to `filesystem.Loader` | Django 1.4 |
| D4 | `app_directories.load_template_source` deprecated | `settings_default.py:64` | Updated to `app_directories.Loader` | Django 1.4 |
| D5 | `django.core.context_processors.auth` deprecated | `settings_default.py:75` | Updated to `django.contrib.auth.context_processors.auth` | Django 1.4 |
| D6 | Unquoted `{% url name %}` syntax (`PendingDeprecationWarning`) | 6 templates | Added `{% load url from future %}` and quoted URL names | Django 1.5 |

Additional warnings observed but left out of scope for this timebox:

- `main/tests.py:15`: `failUnlessEqual` emits `PendingDeprecationWarning` (test code only).
- `django.contrib.markup` emits a runtime security warning on every report detail page stating that Markdown versions prior to 2.1 do not support disabling attributes. The 16-payload static Markdown corpus still yielded 0 active payloads on 1.3.7, but subsequent hops will require upgrading Markdown as well.

## Equivalence Comparison Against Django 1.1.4

| Verification Run | State | Identical to 1.1.4 | Differences |
|---|---|---|---|
| Run 1 | Unmodified code | 25 / 31 | 6: H1 (4 comment scenarios), S1, S2 |
| Run 3 | After all fixes | 14 / 31 | 17: all POST scenarios return 403 because the verification client sends no CSRF cookie or token |

Cookie- and token-aware browser flows verified via `scripts/spikes/cookie_flows.py` after fixes:

| Flow | Result |
|---|---|
| `GET /crime/show/1/` sets `csrftoken` cookie and renders `csrfmiddlewaretoken` | Passed |
| Comment preview POST with cookie and token | HTTP 200, Markdown rendered (`<em>italic</em>`) |
| Comment submit POST with cookie and token | HTTP 302 to `/comments/posted/?c=1` |
| Report create POST with cookie and token | HTTP 302 to `/crime/show/<id>/` |
| Report create POST without cookie or token | HTTP 403 |

**Implication for the Stage 2 black-box suite:** Once CSRF protection is active,
POST scenarios must fetch the form first, preserve cookies, and submit the CSRF
token; otherwise the suite only tests CSRF rejection rather than application
behaviour.

## Measured Cost

| Metric | Value |
|---|---|
| Elapsed time | 1 h 45 min (within 3 h timebox) |
| Files modified | 8 (`settings_default.py` and 7 templates) |
| Diff size | +32 / -21 lines |
| Application Python modules modified | 0 (only `settings_default.py`) |
| Hard breakages | 1 (H1) |
| Silent behavioural changes | 2 (S1, S2) |
| Deprecation categories resolved | 6 (D1–D6) |
| Defects caught by existing unit tests | 0 of 9 |
| Runtime defects caught by verification suite | 3 of 3 (H1, S1, S2) |
| Fix and re-test iterations | 2 (CSRF required a second pass) |

## Remaining Work on the Upgrade Ladder

This initial hop (1.1 to 1.3) is relatively small because Django 1.3 retains the
core APIs and contrib packages used by the 2009 codebase. Substantially larger
breaking changes remain in subsequent hops:

| Future Hop | Expected Breaking Changes |
|---|---|
| 1.4 | Removal of D1–D5 (addressed here); updated `manage.py` project layout |
| 1.5 | Removal of unquoted `{% url %}` (D6); deprecation of `django.contrib.markup` |
| 1.6 | Removal of `django.conf.urls.defaults` and `execute_manager` |
| 1.7 | Replacement of `syncdb` with migrations; removal of `django.contrib.markup` |
| 1.8 | Removal of `django.contrib.comments` (migration to `django-contrib-comments`) |
| 1.11 to 2.0 | Drop of Python 2 support (requires porting `print`, `unicode`, implicit relative imports, `__unicode__`) |
| 2.x to 5.2 | `url()` to `path()`, `MIDDLEWARE` format, `ForeignKey.on_delete`, `TEMPLATES` configuration |

Exact removal versions above are noted for planning purposes and should be
cross-checked against official Django release notes before finalising ADR-001.

## Reproduction

```bash
git switch spike/ladder-1.3
# In a Python 2.7 environment with:
#   pip install --no-binary Django Django==1.3.7 Markdown==2.0.3
cp settings_default.py settings.py  # configure DATABASES, DEBUG, MEDIA_URL
python manage.py syncdb --noinput
python manage.py loaddata crime/fixtures/crimes.json
python -W always manage.py test crime main
# Start DEBUG=True (:8775) and DEBUG=False (:8776) dev servers, then run:
python3 scripts/verify/verify_code_reading.py ...
python3 scripts/spikes/cookie_flows.py http://127.0.0.1:8775
```
