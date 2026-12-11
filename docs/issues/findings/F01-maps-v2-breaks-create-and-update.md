## Summary

Creating and updating crime reports both fail silently in a browser because the
retired Google Maps JavaScript API v2 script never populates the hidden
`lat`, `lng`, and `zoom` fields, and neither template displays validation errors
for `lat`, `lng`, `zoom`, or `details`.

## Location

- `templates/base.html:9-10` (loads deprecated Google Maps v2 and `markermanager.js`)
- `templates/crime/create.html:3-48` (`initialize()` sets `id_lat`, `id_lng`, `id_zoom`)
- `templates/crime/create.html:57,63,69,76,78-90,94,100,105` (omits error display for `details`, `lat`, `lng`, `zoom`)
- `templates/crime/update.html:3-49` and `58,64,70,95,101` (same dependency and omitted error fields)
- `crime/forms.py:7-26` (`lat`, `lng`, `zoom` required as hidden inputs)

## Evidence

Verified via `scripts/verify/verify_code_reading.py` against Python 2.7.18 / Django 1.1.4 (baseline `29feb37`):

```text
command: python scripts/verify/verify_code_reading.py --app-dir <checkout> --py2 <python2.7> --out docs/notes/code-reading-verification.md
output:
  POST /crime/create/ with empty lat, lng, zoom returned 200.
  form.errors: {"lat": ["This field is required."], "lng": ["This field is required."], "zoom": ["This field is required."]}
  Rendered error spans: 0

  POST /crime/create/ with empty details returned 200.
  form.errors: {"details": ["This field is required."]}
  Rendered error spans: 0
```

## Impact

- **Affected users / scope:** All visitors attempting to submit or edit a crime report via a browser
- **Severity:** critical
- **Assessment reference:** issue #1

## Verification Status

- [x] Hypothesis (identified through static code reading; not yet reproduced)
- [x] Confirmed against the legacy runtime
- [ ] Covered by a black-box test case: `pending (Stage 2 black-box suite)`

## Proposed Resolution

- **Maintenance type:** adaptive / corrective
- **Related PR / branch:** Deferred to Stage 2/3 (`adapt/maps-leaflet` and `fix/form-error-display`); documented in Stage 1 by `docs/code-reading` and `test/code-reading-verification`
