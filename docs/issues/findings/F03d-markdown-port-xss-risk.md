## Summary

Legacy templates render user-supplied `details` and comments via
`django.contrib.markup`'s `markdown:"safe"` filter (Markdown 2.0.3). Static
testing refuted immediate XSS on the legacy runtime (0 of 16 payloads remained
active), but Markdown 3 removed safe mode, so a direct migration without an HTML
sanitiser would introduce stored XSS.

## Location

- `templates/crime/show.html:34,45` (`crime.details|markdown:"safe"`, `comment.comment|markdown:"safe"`)
- `templates/comments/preview.html:12` (`comment|markdown:"safe"`)
- `templates/comments/posted.html:11` (`comment.comment|markdown:"safe"`)

## Evidence

Verified via `scripts/verify/verify_code_reading.py` and `scripts/verify/legacy_inprocess.py` against Markdown 2.0.3:

```text
command: run 16-payload XSS corpus through {% load markup %}{{ value|markdown:"safe" }}
output:
  0 of 16 payloads produced active HTML under static parser inspection.
  Raw HTML tags replaced with [HTML_REMOVED]; javascript:/data: URLs emptied
  (e.g. [x](javascript:alert(1)) -> <p><a href="">x</a></p>).
  Real-browser verification remains to be performed.
```

## Impact

- **Affected users / scope:** Report readers and commenters on the modernised target if Markdown rendering is ported without allowlist sanitisation
- **Severity:** medium (preventive migration risk; refuted as active legacy defect)
- **Assessment reference:** issue #3d

## Verification Status

- [x] Hypothesis (identified through static code reading; not yet reproduced)
- [x] Confirmed against the legacy runtime (legacy XSS refuted; migration risk confirmed)
- [ ] Covered by a black-box test case: `pending (retain 16-payload regression corpus in Stage 2)`

## Proposed Resolution

- **Maintenance type:** preventive / adaptive
- **Related PR / branch:** Deferred to Stage 2/3 (`adapt/markdown-nh3-sanitizer`); documented in Stage 1 by `docs/code-reading` and `test/code-reading-verification`
