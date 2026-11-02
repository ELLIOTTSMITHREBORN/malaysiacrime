## Summary

`CrimeCreateForm` and `CrimeUpdateForm` accept out-of-range coordinates
(`lat=999`, `zoom=-5`), infinite floats (`lat=inf`), and future dates
(`2036-01-01`). Submitting `lat=nan` passes form validation and crashes with an
unhandled SQLite `IntegrityError` (HTTP 500).

## Location

- `crime/forms.py:7-26` (`CrimeCreateForm` defines `lat`/`lng` as unbounded `FloatField`, `zoom` as unbounded `IntegerField`, no upper bound on `date`)
- `crime/forms.py:28-45` (`CrimeUpdateForm` shares the same lack of bounds)
- `crime/views.py:32-35` (calls `form.save()` directly without guarding non-finite floats)

## Evidence

Verified via `scripts/verify/verify_code_reading.py`:

```text
command: POST /crime/create/ with lat=999, lat=inf, lat=nan, zoom=-5, and date=2036-01-01
output:
  lat=999 returned 302 (stored 999.0)
  lat=inf returned 302 (stored inf)
  lat=nan returned 500 (IntegrityError at /crime/create/: NOT NULL constraint failed: crime_crime.lat)
  zoom=-5 returned 302 (stored -5)
  date=2036-01-01 returned 302
```

## Impact

- **Affected users / scope:** Data integrity of stored crime reports and availability (500 error on `NaN` input)
- **Severity:** medium
- **Assessment reference:** issue #6

## Verification Status

- [x] Hypothesis (identified through static code reading; not yet reproduced)
- [x] Confirmed against the legacy runtime
- [ ] Covered by a black-box test case: `pending (Stage 2 black-box suite)`

## Proposed Resolution

- **Maintenance type:** corrective
- **Related PR / branch:** Deferred to Stage 2/3 (`fix/coordinate-and-date-validation`); documented in Stage 1 by `docs/code-reading` and `test/code-reading-verification`
