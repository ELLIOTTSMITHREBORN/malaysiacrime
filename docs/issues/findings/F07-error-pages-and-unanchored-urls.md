## Summary

Three secondary routing and error-handling defects exist in the legacy app:
`templates/404.html` (and comment preview/posted pages) inherit
`<body onload="initialize()">` without defining `initialize()`; no `500.html`
template exists when `DEBUG = False`; and URL patterns in `crime/urls.py` omit
leading `^` anchors, matching arbitrary path prefixes.

## Location

- `templates/base.html:13` (`<body onload="initialize()">`)
- `templates/404.html`, `templates/comments/preview.html`, `templates/comments/posted.html` (extend `base.html` without defining `initialize()`)
- `templates/` (missing `500.html`)
- `crime/urls.py:7-9` (unanchored patterns matched via `regex.search` in `django/core/urlresolvers.py:116`)

## Evidence

Verified via `scripts/verify/verify_code_reading.py` against `DEBUG = True` and `DEBUG = False` servers:

```text
command: GET /no-such-page/ (DEBUG=False), GET /crime/show/99999999999999999999/ (DEBUG=False), GET /crime/xcreate/, GET /crime/anything/show/1/
output:
  GET /no-such-page/ returned 404; onload="initialize()" present: True; function initialize present: False.
  GET /crime/show/99999999999999999999/ (DEBUG=False) returned 500; TemplateDoesNotExist: 500.html logged: True.
  GET /crime/xcreate/ returned 200 (create form matched: True).
  GET /crime/anything/show/1/ returned 200 (report 1 matched: True).
```

## Impact

- **Affected users / scope:** Visitors hitting 404/500 pages or malformed `/crime/...` URLs
- **Severity:** low
- **Assessment reference:** issue #7

## Verification Status

- [x] Hypothesis (identified through static code reading; not yet reproduced)
- [x] Confirmed against the legacy runtime
- [ ] Covered by a black-box test case: `pending (Stage 2 black-box suite)`

## Proposed Resolution

- **Maintenance type:** corrective
- **Related PR / branch:** Deferred to Stage 2/3 (`fix/error-pages-and-url-anchors`); documented in Stage 1 by `docs/code-reading` and `test/code-reading-verification`
