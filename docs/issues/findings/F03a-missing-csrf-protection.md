## Summary

No CSRF protection is enabled anywhere in the application: `CsrfViewMiddleware`
is absent, create and update forms have no CSRF token, and comment submission
relies on a non-session-bound `security_hash` derived from the committed
placeholder `SECRET_KEY`.

## Location

- `settings_default.py:59` (committed placeholder `SECRET_KEY`)
- `settings_default.py:68-72` (`MIDDLEWARE_CLASSES` omits `CsrfViewMiddleware`)
- `templates/crime/create.html:54`, `templates/crime/update.html` (forms omit CSRF tokens)
- `templates/crime/show.html:50,79-85` (comment form hidden fields)
- `django/contrib/comments/forms.py:56,84-86` (`security_hash` valid for 2 hours and not tied to user session)

## Evidence

Verified via `scripts/verify/verify_code_reading.py`:

```text
command: POST /crime/create/, /crime/update/1/, and /comments/post/ with Origin/Referer https://evil.example and no cookies
output:
  Create: POST /crime/create/ returned 302 (report count 1 -> 2).
  Update: POST /crime/update/1/ with edit password returned 302 (headline updated to 'Forged update').
  Comment: POST /comments/post/ with copied hidden fields returned 302.
```

## Impact

- **Affected users / scope:** All users and report data; third-party pages can trigger unauthorised report creation, comment posting, or report modification
- **Severity:** high
- **Assessment reference:** issue #3a

## Verification Status

- [x] Hypothesis (identified through static code reading; not yet reproduced)
- [x] Confirmed against the legacy runtime
- [ ] Covered by a black-box test case: `pending (Stage 2 black-box suite)`

## Proposed Resolution

- **Maintenance type:** corrective
- **Related PR / branch:** Deferred to Stage 2/3 (`fix/csrf-protection`); documented in Stage 1 by `docs/code-reading` and `test/code-reading-verification`
