## Summary

Report edit passwords are stored in plain text in the database, compared via
plain string equality (`!=`), exposed in Django admin, and echoed back in the
HTML `value` attribute when an update attempt fails validation.

## Location

- `crime/models.py:17` (`password = models.CharField(max_length=20)`)
- `crime/forms.py:37-41` (`CrimeUpdateForm.clean_password` checks `!= self.instance.password`)
- `crime/views.py:58` (blanks `crime.password = ""` only on GET)
- `crime/admin.py` (renders `password` as plain text in admin change form)
- `django/forms/widgets.py:230` (`PasswordInput` defaults to `render_value=True`)

## Evidence

Verified via `scripts/verify/verify_code_reading.py`:

```text
command: GET /crime/update/1/ followed by POST /crime/update/1/ with password="wrongpw"
output:
  GET /crime/update/1/: stored password "123456" not present in HTML (False).
  POST with password="wrongpw": returned 200 with "The password is incorrect."
  Rendered password input after failed POST:
    {"id": "id_password", "type": "password", "name": "password", "value": "wrongpw", "maxlength": "20"}
```

## Impact

- **Affected users / scope:** Report authors (anyone with database or admin access can read every edit password; failed submissions echo passwords in page source)
- **Severity:** high
- **Assessment reference:** issue #3b

## Verification Status

- [x] Hypothesis (identified through static code reading; not yet reproduced)
- [x] Confirmed against the legacy runtime
- [ ] Covered by a black-box test case: `pending (Stage 2 black-box suite)`

## Proposed Resolution

- **Maintenance type:** corrective
- **Related PR / branch:** Deferred to Stage 2/3 (`fix/hash-edit-passwords`); documented in Stage 1 by `docs/code-reading` and `test/code-reading-verification`
