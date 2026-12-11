## Requested Change

Complete application-wide security and privacy hardening: verify CSRF rejection
across all state-changing endpoints, remove dead/legacy third-party scripts
(Google Analytics `ga.js` and legacy HTTP script references) and hardcoded keys
from templates and settings, enforce production security headers and cookie
flags when `DEBUG = False`, and add automated `check --deploy`, `pip-audit`, and
secret scanning checks.

## Rationale

Beyond individual slice fixes (password hashing in CR02/CR03, `json_script` in
CR04, and `nh3` Markdown sanitisation in CR06), the legacy baseline contains
committed keys in `settings_default.py` and `templates/base.html`, loads
unencrypted `http://` Google Analytics `ga.js` on every page, and lacks
deployment security headers (`HSTS`, `X-Content-Type-Options`, secure cookies,
`X-Frame-Options`).

Related findings: F02, F03a, F03b, F03c, F03d

## Maintenance Classification

corrective / preventive

## Impact Analysis

Removing `ga.js` and legacy third-party script tags in `templates/base.html`
affects the HTML footer of every rendered page, eliminating external network
requests and mixed-content blocks under HTTPS. Hardening `config/settings.py`
with deployment flags (`SECURE_SSL_REDIRECT`, `SESSION_COOKIE_SECURE`,
`CSRF_COOKIE_SECURE`, `SECURE_HSTS_SECONDS`) affects non-debug runtime HTTP
responses and therefore must remain configurable via environment variables when
running local HTTP black-box container tests.

| Location (file:line) | Impact Type (direct / ripple) | Reason | Verification Method |
|---|---|---|---|
| `templates/base.html:9-10,38-46` | direct | Confirm removal of hardcoded Maps API key and remove legacy `ga.js` Google Analytics snippet | Browser network log on all pages (0 third-party tracker/dead-host requests) |
| `config/settings.py` | direct | Configure `CSRF_COOKIE_HTTPONLY`, `SECURE_CONTENT_TYPE_NOSNIFF`, `X_FRAME_OPTIONS = 'DENY'`, and env-togglable HTTPS/HSTS flags for production | `python manage.py check --deploy` |
| `crime/views.py`, `django_comments` POST routes | ripple | End-to-end verification that POST without CSRF token to `/crime/create/`, `/crime/update/<id>/`, and `/comments/post/` returns HTTP 403 | Automated CSRF regression tests |
| `requirements.txt` | ripple | Verify 0 vulnerable packages in dependency tree | `pip-audit` in CI |

## Risks

- Forcing `SECURE_SSL_REDIRECT = True` during local Docker HTTP equivalence
  runs would redirect test HTTP requests to HTTPS; gate SSL redirect and secure
  cookies on an explicit `DJANGO_SECURE_SSL` environment variable (enabled in
  production `--deploy` checks, off for local HTTP container tests).

## Acceptance Criteria

- [ ] `AC1`: `python manage.py check --deploy` reports 0 errors and 0 warnings under production environment configuration
- [ ] `AC2`: `pip-audit` reports 0 known vulnerabilities (down from 46)
- [ ] `AC6`: Cross-site POST without CSRF token returns HTTP 403 on all 3 POST endpoints (`create`, `update`, `comments/post`)
- [ ] `AC11`: Zero requests to Maps v2, `googlecode.com`, or `google-analytics.com`; zero secrets detected in active tree (`gitleaks`)

## Planning

- **Order / Dependencies:** Step 7 (depends on CR01–CR06)
- **Estimated effort (hours):** 4.5
- **Target branch:** `fix/security-hardening`
