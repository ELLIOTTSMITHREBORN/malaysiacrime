## Summary

The existing test suite bypasses all production project templates and root URL
routing: `crime/tests/__init__.py` empties `TEMPLATE_DIRS` globally, `crime/tests/*`
overrides `urls = 'crime.urls'`, and `main/tests.py` on `master` contains only
Django's default placeholder test (`1 + 1 == 2`).

## Location

- `crime/tests/__init__.py:7` (clears `settings.TEMPLATE_DIRS`, forcing skeleton templates under `crime/templates/crime/`)
- `crime/tests/create_tests.py:31-32` (posts `lat=80, lng=60` and asserts acceptance; uses `urls = 'crime.urls'`)
- `crime/tests/show_tests.py`, `crime/tests/update_tests.py` (use `urls = 'crime.urls'`, bypassing root `urls.py`, `/comments/`, and `/admin/`)
- `main/tests.py` (placeholder `1 + 1 == 2` test on `master`; 9 characterisation tests exist only on `legacy-baseline`)

## Evidence

Static code inspection of baseline `29feb37` (`docs/notes/code-reading.md`, Section 5):

```text
command: inspect crime/tests/__init__.py, crime/tests/create_tests.py, and main/tests.py on 29feb37
output:
  crime/tests/__init__.py:7 clears TEMPLATE_DIRS globally on import.
  Skeleton templates in crime/templates/crime/ omit map scripts and form error spans,
  so template defects (F01, F03c, F05, F07) are completely invisible to existing tests.
  create_tests.py:31-32 expects (lat=80, lng=60) to succeed.
```

## Impact

- **Affected users / scope:** Maintainers and refactoring safety; regressions in `templates/`, root routing, comments, and error pages go undetected by `manage.py test`
- **Severity:** high
- **Assessment reference:** issue #4

## Verification Status

- [x] Hypothesis (identified through static code reading; not yet reproduced)
- [x] Confirmed against the legacy runtime
- [ ] Covered by a black-box test case: `pending (Stage 2 black-box equivalence suite)`

## Proposed Resolution

- **Maintenance type:** preventive
- **Related PR / branch:** Deferred to Stage 2 (`test/blackbox-suite` and `test/template-coverage`); documented in Stage 1 by `docs/code-reading`
