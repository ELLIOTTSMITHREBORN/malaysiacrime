# ADR-001: Evolution Strategy Selection (Strategies A–H)

- **Status:** Accepted
- **Date:** 2026-11-17
- **Related records:** `spike/ladder-1.3`, `spike/direct-port`, [ADR-002](002-target-versions.md), [ADR-003](003-in-place-migration.md)

## Context

MalaysiaCrime (`29feb37`, 15 May 2009) is a legacy Django 1.1.4 application
comprising roughly 520 lines of application Python and two template trees
(`templates/` and skeleton test templates under `crime/templates/`). Stage 1
assessment and runtime verification established two coupled root problems:

1. **Core workflow failure (Finding F01):** Google shut down the Maps JavaScript
   API v2 in 2021 and Google Code (`markermanager.js`) in 2016. Because
   `create.html` and `update.html` populate the required hidden `lat`, `lng`,
   and `zoom` inputs exclusively via Maps v2 JavaScript and omit validation
   error output for `lat`, `lng`, `zoom`, and `details`, every browser attempt
   to create or edit a report fails silently.
2. **Unsupported runtime and removed dependencies (Finding F02):** Python 2.7
   reached end of life in January 2020 and Django 1.1 has received no security
   updates since 2011, leaving the dependency stack exposed to 46 known security
   advisories. In addition, `django.contrib.markup` and `django.contrib.comments`
   were removed from Django core in later releases, and the codebase relies on
   Python 2 implicit relative imports and unquoted `{% url %}` template tags.

Alongside platform obsolescence, Stage 1 verification documented missing CSRF
protection (`F03a`), plain-text edit passwords (`F03b`), dormant JavaScript
string injection in home-page map markers (`F03c`), template-bypassing unit
tests (`F04`), home-page count and N+1 query defects (`F05`), missing coordinate
and date bounds including an unhandled `lat=nan` HTTP 500 error (`F06`), and
missing error templates / unanchored URL patterns (`F07`).

The project requires a strategy achievable by a single maintainer within an
estimated 60–100 hour implementation budget that restores end-to-end crime
reporting, moves the system onto a supported platform, preserves existing URLs
and legacy data without loss, and provides verifiable proof of behavioural
equivalence.

## Options Considered

Eight candidate evolution strategies were evaluated across effort, technical
risk, and long-term maintenance value:

| ID | Strategy | Description in This Project | Estimated Effort | Risk | Outcome |
|---|---|---|---|---|---|
| A | Do nothing / freeze | Leave the 2009 codebase unmodified | 0 h | High (unpatched vulnerabilities; core reporting remains non-functional) | Rejected |
| B | Wrap / containerise | Encapsulate Python 2.7.18 and Django 1.1.4 inside Docker behind a reverse proxy | ~8 h | Low | Rejected as target architecture; retained solely as the legacy test harness and behavioural oracle |
| C | Patch in place on Django 1.1 | Backport Leaflet maps, CSRF tokens, and password hashing onto Python 2.7 / Django 1.1.4 | ~30 h | Low to medium | Rejected (all fixes remain on an end-of-life interpreter and framework with 46 unpatchable advisories) |
| D | Incremental upgrade ladder | Step through intermediate releases (`1.1 -> 1.3/1.4 -> 1.8 -> 1.11` on Python 2, migrate to Python 3, then `2.2 -> 3.2 -> 4.2 -> 5.2`) | 80–100 h (~8 hops) | Medium | Rejected after time-boxed spike (`spike/ladder-1.3`) |
| E | Re-engineer by direct vertical-slice port | Initialize a clean Django 5.2 LTS skeleton; port models, forms, views, URLs, a unified template set, and scripted data import slice by slice against a shared black-box test suite | 60–70 h | Medium (mitigated by equivalence tests and row checksums) | **Selected** (validated by `spike/direct-port`) |
| F | Strangler fig | Run legacy and modern runtimes concurrently behind an HTTP proxy, migrating one route at a time | ~90 h | Medium to high | Rejected (dual runtimes sharing one SQLite database create incompatible password-hashing, timezone, and `content_type_id` states; operational overhead exceeds a ~520-line app) |
| G | Replace with off-the-shelf platform | Migrate data into a generic crowd-mapping package (e.g., Ushahidi) | 40–80 h | Medium | Rejected (discards custom password-based edit workflow, URL compatibility, and software maintenance traceability) |
| H | Rewrite in a different stack | Rebuild from scratch in another framework (e.g., FastAPI + SPA frontend) | 100+ h | High | Rejected (discards working Django ORM schema and form logic, severing structural traceability and increasing regression risk) |

## Evidence from Time-Boxed Spikes

Strategies D and E are the only options that eliminate platform obsolescence
while retaining domain continuity. To compare them objectively rather than by
estimation alone, two 3-hour time-boxed spikes were executed on isolated,
unmerged branches:

1. **`spike/ladder-1.3` (2026-11-11):** Upgraded the legacy baseline from Django
   1.1.4 to Django 1.3.7 on Python 2.7.18 and ran the 31-scenario verification
   suite plus cookie-backed POST checks.
2. **`spike/direct-port` (2026-11-16):** Ported a complete vertical slice
   (`Crime` model, `/crime/show/<id>/`, `base.html`, Markdown sanitisation, and
   comment preview/post flows) onto Python 3.13.17 and Django 5.2.20, evaluated
   against the running 2009 application across 51 scenarios and tested against a
   copy of the 2009 SQLite database.

### Measured Spike Comparison

| Metric | Strategy D Spike (`spike/ladder-1.3`) | Strategy E Spike (`spike/direct-port`) |
|---|---|---|
| Scope completed | Whole app across 1 of ~8 required hops | `Crime` model + detail/comment slice (1 of 4 pages) on final stack |
| Resulting runtime | Python 2.7.18 + Django 1.3.7 (EOL since 2013) | Python 3.13.17 + Django 5.2.20 LTS (supported until April 2028) |
| Elapsed time (3 h cap) | 1 h 45 min | 2 h 35 min |
| Hard breakages encountered | 1 (`contrib.comments` POST returning 403 without CSRF) | 2 (unquoted `{% url %}` syntax; comment POST returning 403 without CSRF) |
| Silent behavioural changes | 2 (`PasswordInput` `render_value` default; `_post_clean` instance mutation) | 3 (relative static CSS path; Markdown raw-HTML handling; naive/aware `timesince` mismatch) + 1 cosmetic (`link_rel`) |
| Code diff size | +32 / -21 lines across 8 files | 111 Python lines across 5 files + 16 settings lines; +8 / -7 template lines (excluding generated `startproject` boilerplate) |
| Remaining deprecations | 6 categories resolved for 1.4/1.5; major removals still ahead at 1.6, 1.7, 1.8, and 2.0 | 0 in project code (1 upstream Django 6.0 warning inside `django_comments`) |
| Defects caught by existing unit tests | 0 of 9 | Not applicable (legacy test runner requires Python 2) |
| Defects caught by baseline comparison | 3 of 3 runtime regressions | 5 of 6 issues (1 surfaced immediately on initial HTTP request) |
| Remaining effort to target state | ~7 further version hops plus Python 2-to-3 transition | 3 remaining page slices (`/`, `/crime/create/`, `/crime/update/<id>/`), Leaflet integration, and `import_legacy` command |

### Key Findings Driving the Decision

- **Disproportionate multi-hop churn in Strategy D:** Completing a single minor
  hop (1.1 to 1.3) already required 8 modified files and 2 fix iterations while
  leaving the application on Python 2.7 and seven hops short of Django 5.2.
  Intermediate hops force repeated edits to configuration, URLs, and contrib
  integrations (`contrib.markup` removed in 1.7, `contrib.comments` removed in
  1.8) that must subsequently be rewritten again. For a ~520-line codebase,
  eight sequential migrations cost more effort than porting directly once.
- **Controlled per-slice cost in Strategy E:** Porting the `Crime` model,
  Markdown filter (`Markdown 3 + nh3`), comments integration
  (`django-contrib-comments 2.2.0`), and `show` template to Django 5.2 took
  2 h 35 min and achieved 36/51 exact matches, 3 intended security differences
  (anchored URLs and CSRF protection), 12 harmless HTML serialization
  differences, 0 regressions, and 0/16 active XSS payloads.
- **Direct SQLite schema compatibility:** Attaching the 2009 SQLite database to
  Django 5.2 confirmed identical column layouts for `crime_crime` and
  `django_comments`, identifying upfront the three transformations needed in a
  scripted `import_legacy` command: converting naive `Asia/Kuala_Lumpur`
  timestamps, remapping `content_type_id` by `(app_label, model)`, and hashing
  plain-text passwords.
- **Critical role of black-box comparison:** Existing unit tests missed 100% of
  runtime breakages in `spike/ladder-1.3` because `crime/tests/__init__.py`
  blanks `TEMPLATE_DIRS`. Retaining Strategy B (containerised Python 2.7 /
  Django 1.1.4) as an automated test oracle allows an HTTP-level equivalence
  suite to verify both systems side by side.

## Decision

We adopt **Strategy E (Re-engineering by direct vertical-slice port to Django
5.2 LTS)**, paired with **Strategy B** solely as a containerised legacy test
oracle (`v0-legacy-2009`).

Following Byrne's software reengineering model, execution proceeds in three
disciplined stages:

1. **Reverse engineering:** Document request flows, pin legacy runtime behaviour
   in a framework-independent HTTP black-box suite (including cookie- and
   CSRF-aware POST clients, as identified in both spikes), and record baseline
   metrics.
2. **Restructuring:** Consolidate the duplicated template trees (`templates/` vs
   `crime/templates/`) into a single tested template set, move coordinate and
   date validation into forms, and replace inline JavaScript string
   interpolation with `json_script` data blocks.
3. **Forward engineering:** Port vertical slices onto Python 3.13 and Django 5.2
   LTS (foundation, model and `import_legacy` data migration with SHA-256 field
   checksums, views/forms, Leaflet + OpenStreetMap replacement for Maps v2,
   comments, and security hardening).

Under **ISO/IEC 14764**, the primary driver is **adaptive maintenance**
(responding to external platform and API obsolescence), accompanied by
**corrective maintenance** (fixing broken report submission, missing error
rendering, CSRF exposure, plain-text passwords, JS injection, N+1/count bugs,
and `lat=nan` crashes) and **preventive maintenance** (eliminating duplicate
templates, adding real-template black-box and mutation testing, and automating
CI checks). Every pull request will carry an explicit maintenance-type label and
branch prefix (`adapt/`, `fix/`, `restructure/`, `test/`, `ci/`, `docs/`).

## Consequences

### Positive

- Lands directly on a long-term supported stack (Django 5.2 LTS, security
  support through April 2028) without wasted intermediate-version work.
- Preserves existing URL structure, database semantics, and functional behaviour,
  with every intentional divergence (such as HTTP 403 on missing CSRF tokens or
  404 on unanchored URL prefixes) explicitly documented and linked to an issue
  or ADR.
- Enables clean, auditable per-slice pull requests where impact analysis and
  equivalence test results can be reviewed independently.

### Negative and Mitigations

- **Temporary dual-environment testing overhead:** CI must run the legacy Python
  2.7 container alongside the Python 3.13 / Django 5.2 service until migration
  is complete. *Mitigation:* isolate legacy dependencies in a pinned Docker
  harness used exclusively by the black-box equivalence suite.
- **Subtle framework defaults can alter behaviour silently** (e.g., timezone
  handling in `timesince` and `ModelForm._post_clean` instance mutation observed
  during the spikes). *Mitigation:* enforce side-by-side HTTP equivalence checks
  on every slice and pin target configuration choices in [ADR-002](002-target-versions.md).
