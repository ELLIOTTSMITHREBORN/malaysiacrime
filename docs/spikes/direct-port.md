# Spike Report: Direct Port to Django 5.2 (Crime Model and Show Page)

- **Branch:** `spike/direct-port` (never merged)
- **Objective:** Measure the per-slice cost and failure modes of Strategy E (direct port onto a fresh Django 5.2 project) using a vertical slice covering the `Crime` model and `/crime/show/<id>/`.
- **Scope:** Fresh Django 5.2 project under `modern/`; port `Crime`, `/crime/show/<id>/`, `base.html`, Markdown rendering, and comments (list, form, preview, posted). Other endpoints return HTTP 501 stubs.
- **Timebox:** 3 hours (actual elapsed: 2 h 35 min)
- **Date:** 2026-11-16

## Summary

Porting the `Crime` model and report detail page to Python 3.13 and Django 5.2
surfaced 1 hard error on the first request (unquoted `{% url %}` syntax). A
51-scenario side-by-side comparison against the 2009 Django 1.1.4 baseline
(`scripts/spikes/compare_show.py`) then identified 1 additional hard breakage
(comment POST returning HTTP 403), 3 silent behavioural differences (broken
relative stylesheet path, differing Markdown raw-HTML handling, and empty
comment `timesince` output), and 1 cosmetic difference (`rel` attributes on
links). After 3 fix iterations, 36 of 51 scenarios matched identically, with 3
intended security improvements, 12 HTML serialization differences, and 0
regressions. Static inspection of the 16-payload XSS corpus remained at 0 active
payloads on both runtimes. Reading the 2009 SQLite database through the Django
5.2 models confirmed schema compatibility, while identifying two required data
migration adjustments: timezone conversion and `content_type_id` remapping.

## Environment

| Item | Configuration |
|---|---|
| Python | 3.13.17 |
| Django | 5.2.20 |
| Libraries | `django-contrib-comments 2.2.0`, `Markdown 3.11.4`, `nh3 0.3.8` |
| Project layout | `modern/` beside legacy root: `config/` (project), `crime/` (app), `templates/` |
| Comparison baseline | Legacy 2009 app (Python 2.7.18, Django 1.1.4) loaded with identical `crimes.json` fixture, compared via `scripts/spikes/compare_show.py` |

## Session Log (2026-11-16, +08:00)

| Time | Activity |
|---|---|
| 14:00 | Created isolated worktree and Python 3.13 virtual environment with Django 5.2.20, `django-contrib-comments`, `Markdown`, and `nh3` |
| 14:20 | Generated unmodified Django 5.2 skeleton (`startproject config`, `startapp crime`) and committed separately to isolate ported code diffs |
| 15:05 | Ported `Crime` model, `show` view, URLs, custom `markup` template tag (`Markdown 3 + nh3`), settings, and templates; resolved `TemplateSyntaxError` (P1) on first request |
| 15:40 | Built `scripts/spikes/compare_show.py` and executed Comparison 1 against legacy 1.1.4 (23/51 identical; identified P2–P5) |
| 16:05 | Applied fix round 2 (CSRF tokens, `{% static %}`, raw-HTML `[HTML_REMOVED]` postprocessor, `link_rel=None`); Comparison 2 reached 36/51 identical and exposed empty comment `timesince` (P6) |
| 16:20 | Fixed P6 (`comment.submit_date|timesince` without naive `now`); Comparison 3 confirmed 36/51 identical with 0 regressions; inspected 2009 SQLite database via Django 5.2 ORM |
| 16:35 | Finalised comparison matrix and spike report (total elapsed: 2 h 35 min) |

## Planned Changes

The following changes were anticipated from Stage 1 code reading and applied upfront:

| Change | Location |
|---|---|
| Replace `__unicode__` with `__str__`; drop unused `ugettext` import | `modern/crime/models.py` |
| Replace `render_to_response` + `RequestContext` with `render`; convert implicit relative imports to explicit relative imports | `modern/crime/views.py` |
| Replace `patterns()` and regex `url()` with `path()` | `modern/crime/urls.py`, `modern/config/urls.py` |
| Replace removed `django.contrib.markup` with custom `markup` tag library using Markdown 3 + `nh3` | `modern/crime/templatetags/markup.py` |
| Replace removed `django.contrib.comments` with `django_comments` | `modern/config/settings.py`, `modern/config/urls.py` |
| Replace `DATABASE_*`, `TEMPLATE_DIRS`, `MIDDLEWARE_CLASSES` with Django 5.2 settings layout | `modern/config/settings.py` |

Keeping the template library name (`{% load markup %}`) and filter signature
(`|markdown:"safe"`) allowed the detail and comment templates to be ported
without modifying Markdown tag invocations.

## Breakages Encountered

| ID | Detected By | Symptom | Root Cause | Resolution | Classification |
|---|---|---|---|---|---|
| P1 | First request | HTTP 500 `TemplateSyntaxError: Could not parse the remainder: '-update'` | Unquoted `{% url crime-update %}` syntax removed in Django 1.5 | Quoted 3 URL names across templates | Hard |
| P2 | Comparison 1 | Comment preview and submit POST return HTTP 403 | `CsrfViewMiddleware` is enabled by default; legacy comment forms lack CSRF tokens | Added `{% csrf_token %}` to 2 comment forms | Hard |
| P3 | Comparison 1 | Stylesheet href rendered as relative `stylesheets/base.css` (404 below `/`) | Legacy `MEDIA_URL` context processor is absent | Replaced with `{% load static %}` and `{% static %}` | Silent |
| P4 | Comparison 1 | Raw HTML stripped silently instead of rendered as `[HTML_REMOVED]`; `<img src=x onerror=...>` retained as `<img src="x">` | Markdown 3 removed safe mode; `nh3` preserves allowed tags while stripping disallowed attributes | Added a Markdown postprocessor replacing raw HTML stash items with `[HTML_REMOVED]` prior to `nh3` sanitisation | Silent |
| P5 | Comparison 1 | Rendered links include `rel="noopener noreferrer"` | Default `nh3` behaviour | Passed `link_rel=None` to `nh3.clean()` | Cosmetic |
| P6 | Comparison 2 | Comment header renders `"written about  ago"` (empty duration) | With `USE_TZ = True`, `comment.submit_date` is timezone-aware while `now` from the view is naive; `timesince` catches `TypeError` and returns `""` | Rendered `{{ comment.submit_date|timesince }}` without passing naive `now` | Silent |

Regarding P6, shell verification showed that a single `now` value cannot satisfy
both fields under `USE_TZ = True`: `crime.date` (a plain `date`) requires a
naive `now`, whereas `comment.submit_date` (an aware `datetime`) requires an
aware `now`. Passing either breaks the other. The production port must decide in
ADR-002 whether to set `USE_TZ = False` (matching 2009 behaviour) or keep
`USE_TZ = True` and handle date/datetime display consistently.

## Side-by-Side Equivalence Results (51 Scenarios)

Full scenario matrix: [direct-port-show-comparison.md](direct-port-show-comparison.md).

| Comparison Run | Identical | Differences |
|---|---|---|
| Run 1 (initial bootable port) | 23 | 28 |
| Run 2 (after P2–P5 fixes) | 36 | 15 |
| Run 3 (after P6 fix) | 36 | 15 (3 intended, 12 serialization-only, 0 regressions) |

Breakdown of the 15 remaining differences:

| Category | Count | Scenarios |
|---|---|---|
| Intended (security) | 3 | `/crime/x/show/1/` returns 404 instead of 200 (anchored `path()`); POST without CSRF token returns 403 instead of 302; CSRF token rendered in comment form |
| Serialization-only | 12 | `0 minutes` contains a non-breaking space; HTML5 `<img ...>` vs XHTML `<img ... />` (2); unsafe links drop `href` instead of outputting `href=""` (7); two attribute-breakout payloads split at a different quote boundary while remaining inert (2) |

All functional elements matched across both versions: page title, headline,
subline, details HTML, map point and zoom, update link, comment form action and
fields, comment preview, comment post redirect and back link, comment count,
Markdown formatting, and 0 of 16 active XSS payloads under static inspection.

## Legacy 2009 SQLite Database Compatibility

A copy of the 2009 SQLite database was attached via a secondary Django database
alias (`legacy`) and queried directly through the Django 5.2 models:

| Check | Result |
|---|---|
| `crime_crime` columns vs Django 5.2 `Crime` model | Identical |
| `django_comments` columns vs `django_comments.Comment` | Identical |
| Report 1 read via `Crime.objects.using('legacy')` | All fields loaded cleanly (`password` read as plain text `'123456'`) |
| `created_at` stored as `2009-04-04 00:00:00` (Kuala Lumpur local time) | Interpreted as `00:00 UTC` under `USE_TZ = True` (8-hour offset) |
| Comment `content_type_id` | `11` in 2009 database vs `10` for `crime.crime` in the fresh Django 5.2 database |

Accordingly, the planned `import_legacy` data migration can copy rows directly
column-for-column, provided it:

1. Interprets legacy datetimes as `Asia/Kuala_Lumpur` and converts them to UTC (unless `USE_TZ = False` is selected in ADR-002).
2. Remaps `content_type_id` by `(app_label, model)` rather than copying raw integer IDs.
3. Hashes plain-text edit passwords during import (AC8).

## Measured Cost

| Metric | Value |
|---|---|
| Elapsed time | 2 h 35 min (within 3 h timebox) |
| Django-generated boilerplate (excluded from diff) | 12 files, 94 lines (`startproject` / `startapp`), plus `0001_initial.py` and base `settings.py` |
| Python written or modified | `settings.py` (+16 / -4 vs generated); `config/urls.py` (12 lines); `crime/models.py` (21 lines; +1 / -2 vs 2009); `crime/views.py` (26 lines; `show()` is 12 non-blank lines vs 13 in 2009); `crime/urls.py` (10 lines); `templatetags/markup.py` (42 lines, new) |
| Templates copied and adjusted | 5 templates; diff vs 2009: `base.html` (+3 / -2), `show.html` (+3 / -3), `preview.html` (+1 / -1), `posted.html` (+1 / -1), `404.html` (unchanged) |
| Spike-only scaffolding | `not_ported` 501 stub for 3 out-of-scope routes; `legacy` database alias |
| Hard breakages | 2 (P1, P2) |
| Silent breakages | 3 (P3, P4, P6), plus 1 cosmetic (P5) |
| Fix iterations after initial bootable slice | 2 |
| Remaining deprecation warnings | 1 inside `django_comments` (`URLField` default scheme, Django 6.0); 0 in project code |

## Strategy Comparison: Upgrade Ladder vs. Direct Port

| Criterion | Ladder Hop (1.1.4 to 1.3.7) | Direct Port (Django 5.2, First Slice) |
|---|---|---|
| Scope covered | Full application, 1 of ~8 required hops | `Crime` model + `show` page (1 of 4 pages) on target platform |
| Resulting platform | Python 2.7 + Django 1.3 (EOL since 2013) | Python 3.13 + Django 5.2 LTS (supported until April 2028) |
| Elapsed time (3 h timebox) | 1 h 45 min | 2 h 35 min |
| Hard breakages | 1 | 2 |
| Silent behavioural changes | 2 | 3 (+1 cosmetic) |
| Diff size | +32 / -21 lines across 8 files | 111 Python lines across 5 files + 16 settings lines; +8 / -7 template lines |
| Remaining deprecations | 6 categories fixed here; further removals in every subsequent hop | 1 third-party warning (`django_comments`, Django 6.0) |
| Caught by existing unit tests | 0 | Not applicable (existing suite requires Python 2) |
| Caught by side-by-side comparison | 3 of 3 runtime issues | 5 of 6 issues (P1 failed on first request) |
| Remaining work | ~7 additional hops (`contrib.markup`, `contrib.comments`, Python 3, URL/middleware rewrites) | 3 remaining slices (home, create, update) plus `import_legacy` |

Both spikes confirmed the same testing constraint: once CSRF protection is
active, black-box POST tests must fetch the form, retain cookies, and submit the
CSRF token.

## Decisions to Record in ADRs

- **ADR-001 (Migration Strategy):** A single ladder hop produces a comparable
  number of breakages to a vertical port slice (3 vs 5) while leaving the
  application on an unsupported runtime with roughly seven hops remaining. Both
  paths eventually require replacing `contrib.markup` and migrating to
  `django-contrib-comments`; direct porting completes that work once on the
  final target stack.
- **ADR-002 (Target Stack and Settings):** Confirm `USE_TZ` policy (P6 and
  `Asia/Kuala_Lumpur` timestamp conversion), raw-HTML sanitisation output policy
  (retaining `[HTML_REMOVED]` vs stripping/escaping), and adoption of
  `django-contrib-comments 2.2.0` on Django 5.2.20.

## Reproduction

```bash
git switch spike/direct-port
py -3.13 -m venv venv
venv/Scripts/pip install "Django>=5.2,<5.3" django-contrib-comments Markdown nh3
cd modern
python manage.py migrate
python manage.py loaddata ../crime/fixtures/crimes.json
python manage.py runserver 127.0.0.1:8785
# With the legacy 1.1.4 server running on :8765 using the same fixture:
python ../scripts/spikes/compare_show.py --legacy http://127.0.0.1:8765 --modern http://127.0.0.1:8785 ...
```
