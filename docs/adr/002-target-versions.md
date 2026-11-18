# ADR-002: Target Runtime, Framework, and Library Versions

- **Status:** Accepted
- **Date:** 2026-11-18
- **Related records:** [ADR-001](001-evolution-strategy.md), `spike/direct-port`

## Context

Having selected re-engineering by direct vertical-slice port ([ADR-001](001-evolution-strategy.md)),
we must pin the exact Python runtime, Django release series, replacement
packages for removed Django features (`django.contrib.comments`,
`django.contrib.markup`, and Google Maps v2), and core project settings
(`USE_TZ` and HTML sanitisation rules) before initializing the target
foundation branch (`adapt/django52-foundation`).

MalaysiaCrime is a low-churn public reporting application rather than a product
under continuous feature expansion. Its primary operational failure mode in 2009
was dependency decay after initial deployment. Selecting versions with longer
security maintenance windows and mature third-party package compatibility
directly reduces repeat bit-rot.

In addition, `spike/direct-port` surfaced two configuration decisions that must
be settled upfront:

1. **Markdown raw-HTML handling (`P4`):** Markdown 3 removed Markdown 2.0's
   `safe_mode`, and `bleach` has been deprecated upstream by Mozilla.
2. **Timezone awareness (`P6`):** Under Django's modern `USE_TZ = True` default,
   passing a naive `datetime.now()` to `{{ comment.submit_date|timesince:now }}`
   causes `timesince` to return an empty string, while legacy 2009 SQLite rows
   store naive `Asia/Kuala_Lumpur` timestamps.

## Options Considered

### 1. Django Release Series

| Option | Security Support End | Assessment |
|---|---|---|
| Django 4.2 LTS | April 2026 (already ended) | Rejected: no longer receives upstream security fixes |
| **Django 5.2 LTS** | **April 2028** | **Selected:** active Long-Term Support release with the longest verified maintenance window and clean third-party compatibility |
| Django 6.0 | April 2027 | Rejected: non-LTS standard release; security support expires one full year earlier than 5.2 LTS, and third-party packages carry unresolved 6.0 warnings |

**Why Django 5.2 LTS over Django 6.0:**

- **Longer security support window:** Under Django's release policy, standard
  releases such as 6.0 receive roughly 16 months of total support (ending April
  2027), whereas 5.2 LTS is supported with security patches through April 2028.
  For a maintenance-focused evolution project, an extra year of security
  longevity outweighs 6.0 feature additions that MalaysiaCrime does not use.
- **Verified ecosystem stability:** During `spike/direct-port` on Django 5.2.20,
  project code produced zero deprecation warnings, while `django-contrib-comments`
  2.2.0 emitted a warning tied specifically to Django 6.0 (`URLField` default
  scheme transition). Targeting 5.2 LTS avoids coupling the migration to
  unfinished third-party 6.0 adjustments.

### 2. Python Runtime

| Option | Security Support End | Assessment |
|---|---|---|
| Python 3.12 | October 2028 | Viable fallback, shorter remaining support window than 3.13 |
| **Python 3.13** | **October 2029** | **Selected:** supported across the entire Django 5.2 LTS lifecycle, prebuilt wheels available for all dependencies, and verified in `spike/direct-port` (3.13.17) |
| Python 3.14 | October 2030 | Rejected: requires Django 5.2.8+ at minimum and narrower third-party wheel maturity in CI tooling (`mutmut`, `bandit`, `pip-audit`) |

### 3. Replacement Libraries for Removed Dependencies

| Legacy Component (2009) | Replacement | Rationale and Spike Verification |
|---|---|---|
| `django.contrib.comments` (removed in Django 1.8) | `django-contrib-comments 2.2.x` | Official external successor maintaining the identical `django_comments` table layout, hidden security hash fields, and `/comments/post/` + `/comments/posted/` flow. Verified working on Django 5.2.20 in `spike/direct-port` (51-scenario comparison). |
| `django.contrib.markup` + `Markdown 2.0.3` `safe_mode` (removed in Django 1.7 / Markdown 3.0) | `Markdown 3.11.x` + `nh3 0.3.x` | Python-Markdown explicitly delegates HTML sanitisation to an external cleaner, and `bleach` is deprecated. `nh3` (Rust Ammonia bindings) provides fast, spec-compliant HTML allowlist cleaning. Verified in `spike/direct-port`: 0 of 16 XSS payloads remained active, matching legacy output. |
| Google Maps JS API v2 + `markermanager.js` (retired) | Leaflet 1.9.x + OpenStreetMap tiles | Requires no proprietary API key, supports click-to-place pins and marker popups directly, and eliminates external Google script failures (`AC3`, `AC11`). Map marker payloads will be passed via Django's `json_script` filter rather than inline JS string concatenation (`F03c`, `AC7`). |

### 4. Core Runtime Settings Resolved from `spike/direct-port`

- **Timezone configuration (`USE_TZ = True`, `TIME_ZONE = 'Asia/Kuala_Lumpur'`):**
  Rather than disabling timezone support (`USE_TZ = False`), we adopt Django 5.2's
  standard `USE_TZ = True` with `TIME_ZONE = 'Asia/Kuala_Lumpur'`. To prevent
  the naive/aware `timesince` conflict found in `spike/direct-port` (`P6`),
  comment templates will render `{{ comment.submit_date|timesince }}` (using
  Django's timezone-aware default comparison time), while `import_legacy` will
  interpret naive 2009 SQLite datetimes as `Asia/Kuala_Lumpur` before storing
  them in UTC.
- **Raw HTML policy in Markdown (`P4`):**
  To preserve behavioural equivalence with Markdown 2.0.3's `safe_mode` and ensure
  tags such as `<img src=x onerror=...>` do not leave partial `<img src="x">`
  elements behind, our custom `markup` filter will replace raw HTML blocks with
  `[HTML_REMOVED]` via a Markdown postprocessor before running `nh3.clean()` with
  an explicit tag/attribute/scheme allowlist (`http`, `https`, `mailto`).
- **Password hashing (`AC8`):**
  Use Django 5.2's built-in `make_password` and `check_password` (PBKDF2-SHA256
  default), replacing `Crime.password = CharField(max_length=20)` with a field
  sized for encoded Django password hashes (`max_length=128`) and hashing legacy
  plain-text passwords during `import_legacy`.

## Decision

We standardise the modernised target stack on:

- **Runtime:** Python `3.13.x`
- **Framework:** Django `>=5.2,<5.3` (Django 5.2 LTS)
- **Key packages:** `django-contrib-comments==2.2.*`, `Markdown==3.11.*`, `nh3==0.3.*`
- **Frontend map layer:** Leaflet `1.9.x` with configurable OpenStreetMap tile URL
- **Database:** SQLite 3 (preserving zero-server local setup and single-file deployment, `AC12`), migrated via scripted `import_legacy` with row counts and per-row SHA-256 field checksums (`AC5`)

All runtime dependencies will be pinned in `requirements.txt` and audited
automatically in CI via `pip-audit` (`AC2`: 46 baseline advisories reduced to 0).

## Consequences

### Positive

- Security support is guaranteed through April 2028 (Django 5.2 LTS) and October
  2029 (Python 3.13), satisfying `AC1` without premature major-version churn.
- Every selected package was empirically validated together in `spike/direct-port`
  against the 2009 baseline fixture and database schema.
- Retaining the `{% load markup %}` and `|markdown:"safe"` template filter
  interface minimises unnecessary template edits while enforcing modern allowlist
  sanitisation underneath.

### Negative and Mitigations

- **Schema expansion on `Crime.password`:** Increasing `max_length` from `20` to
  `128` to store PBKDF2 hashes diverges slightly from the raw 2009 column width,
  while form validation must continue enforcing the user-facing password input
  rules. *Mitigation:* keep form input validation explicit on `CrimeCreateForm` /
  `CrimeUpdateForm` and verify password verification through black-box create and
  update scenarios.
- **OpenStreetMap tile usage limits:** Public OSM tile servers prohibit heavy
  unattributed scraping. *Mitigation:* display required OSM attribution and load
  the tile URL template from Django settings so operators can point to a custom
  tile provider without code edits.
