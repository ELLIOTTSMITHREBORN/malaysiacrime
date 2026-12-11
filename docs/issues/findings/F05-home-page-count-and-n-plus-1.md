## Summary

The home page exhibits three defects: when more than 200 reports exist, the
summary counter displays `Showing 200 of 200` instead of the total count; loading
200 reports triggers 402 SQL queries (N+1 comment counts); and `HEAD /` returns
HTTP 302 while reports sharing the same date have unspecified ordering.

## Location

- `main/views.py:15-18` (redirects non-GET including `HEAD` with 302; queries `Crime.objects.all().order_by('-date')[:200]`)
- `templates/main/index.html:21,50` (`get_comment_count` called twice per crime report)
- `templates/main/index.html:45` (`Showing {{ crimes.count }} of {{ crimes.count }}`)

## Evidence

Verified via `scripts/verify/verify_code_reading.py` and `scripts/verify/legacy_inprocess.py`:

```text
command: insert 250 bulk reports (254 total) and 3 same-date reports, then request HEAD / and GET /
output:
  HEAD / returned 302, Location: http://127.0.0.1:8765/
  254 reports in database; rendered counter: "Showing 200 of 200"
  GET / returned 200 with 402 total SQL queries (DEBUG connection.queries)
  Three reports dated 2001-02-03 rendered as tie-A, tie-B, tie-C (SQLite storage order; no secondary sort key)
```

## Impact

- **Affected users / scope:** Visitors viewing `/` and database load under growing report counts
- **Severity:** medium
- **Assessment reference:** issue #5

## Verification Status

- [x] Hypothesis (identified through static code reading; not yet reproduced)
- [x] Confirmed against the legacy runtime
- [ ] Covered by a black-box test case: `pending (Stage 2 black-box suite)`

## Proposed Resolution

- **Maintenance type:** corrective / perfective
- **Related PR / branch:** Deferred to Stage 2/3 (`fix/home-count-and-queries`); documented in Stage 1 by `docs/code-reading` and `test/code-reading-verification`
