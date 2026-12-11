## Requested Change

Add strict server-side input validation to `CrimeCreateForm` and
`CrimeUpdateForm`: reject non-finite floats (`NaN`, `inf`), enforce Malaysia
geographic bounding-box limits on `lat` and `lng`, restrict `zoom` to `0–18`,
reject future `date` values, and preserve support for legacy human-readable
dates such as `21 Mar 2009`.

## Rationale

Stage 1 runtime verification (`F06`) confirmed that the legacy forms accept
arbitrary coordinates (`lat=999`, `lat=inf`, `zoom=-5`) and future dates
(`2036-01-01`), while `lat=nan` bypasses `FloatField` validation and crashes
with an unhandled SQLite `IntegrityError` (HTTP 500). Meanwhile, the form help
text advertises `21 Mar 2009`, which succeeded in Django 1.1 and must continue
to be accepted for equivalence (`AC4`).

Related findings: F01, F04, F06

## Maintenance Classification

corrective

## Impact Analysis

Adding field validators in `crime/forms.py` affects both `/crime/create/` and
`/crime/update/<id>/` submissions, relying on the error spans restored in CR03
(`create.html` and `update.html`) so rejected coordinates or dates display clear
user-facing messages rather than failing silently. As a ripple effect on
existing tests, `crime/tests/create_tests.py:31-32` previously submitted
`lat=80, lng=60` (outside Malaysia) expecting HTTP 302; that test fixture must
be updated to valid Malaysian coordinates while adding dedicated negative tests
for out-of-bounds coordinates, `NaN`/`inf`, invalid zoom, and future dates.

| Location (file:line) | Impact Type (direct / ripple) | Reason | Verification Method |
|---|---|---|---|
| `crime/forms.py:7-45` | direct | Add shared validation for finite floats (`math.isfinite`), Malaysia bounding box (`lat` `0.8..7.5`, `lng` `99.5..119.5`), `zoom` `0..18`, `date <= timezone.localdate()`, and explicit `DATE_INPUT_FORMATS` including `'%d %b %Y'` | Unit tests for boundary, invalid, `NaN`, `inf`, and valid inputs |
| `templates/crime/create.html`, `update.html` | ripple | Display validation error messages for `lat`, `lng`, `zoom`, and `date` (wired in CR03) | HTTP POST tests checking rendered `.errors` spans |
| `crime/tests/create_tests.py:31-32` | ripple | Existing test uses `lat=80, lng=60`; update valid test payload to Malaysian coordinates and add negative test cases | Test suite execution |
| `crime/fixtures/crimes.json` | ripple | Verify baseline fixture (`Ipoh, Perak`: `lat=3.1, lng=101.1, zoom=13, date=2009-03-30`) falls cleanly inside bounds | Fixture load and update test |

## Risks

- Setting the Malaysia bounding box too tightly could reject legitimate border
  or East Malaysia (Sabah/Sarawak) reports; cover Peninsular Malaysia, Sarawak,
  and Sabah (`lat` `0.8` to `7.5`, `lng` `99.5` to `119.5`) and test edge points
  in Johor, Perlis, Kuching, and Kudat/Sabah.

## Acceptance Criteria

- [ ] `AC9`: `lat` outside `0.8–7.5`, `lng` outside `99.5–119.5`, `NaN`/`inf`, `zoom` outside `0–18`, and future dates return HTTP 200 with visible validation errors (never HTTP 500 or silent reload)
- [ ] `AC4`: Valid Malaysian reports and `date=21 Mar 2009` continue to be accepted and saved identically

## Planning

- **Order / Dependencies:** Step 8 (depends on CR02 and CR03)
- **Estimated effort (hours):** 3.5
- **Target branch:** `fix/input-validation`
