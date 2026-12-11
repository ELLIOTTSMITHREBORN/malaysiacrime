## Summary

The home page template interpolates `crime.headline` and `crime.location`
directly into double-quoted JavaScript string literals with HTML escaping only.
JavaScript hex escape sequences become active HTML inside the map info window,
and an embedded newline causes a `SyntaxError` that breaks all markers.

## Location

- `templates/main/index.html:24-25` (JS string interpolation of `headline` and `location`)
- `templates/main/index.html:30` (unquoted `lat` and `lng` numeric output)

## Evidence

Verified via `scripts/verify/verify_code_reading.py` (HTTP POST + Node.js execution of served `initialize()` with stubbed Maps v2 objects):

```text
command: POST /crime/create/ with payload headlines, then evaluate GET / initialize() in Node.js
output:
  1. headline = "\x3cimg src=x onerror=alert(1)\x3e" (POST -> 302)
     HTML passed to bindInfoWindow:
     <span class='headlineinfo'><a href='/crime/show/2/'><img src=x onerror=alert(1)></a></span>...
  2. headline = "line one\nline two" (POST -> 302)
     Node.js evaluation: SyntaxError: Invalid or unexpected token
  3. (Refuted hypothesis) headline ending in "\" did not break the script because "</a>" follows it in the same string literal.
```

## Impact

- **Affected users / scope:** All visitors loading `/`; dormant today only because Maps v2 fails to load, but immediately exploitable once maps are restored
- **Severity:** high
- **Assessment reference:** issue #3c

## Verification Status

- [x] Hypothesis (identified through static code reading; not yet reproduced)
- [x] Confirmed against the legacy runtime
- [ ] Covered by a black-box test case: `pending (Stage 2 black-box suite)`

## Proposed Resolution

- **Maintenance type:** corrective / preventive
- **Related PR / branch:** Deferred to Stage 2/3 (`fix/map-json-script` using Django `json_script` and safe DOM construction); documented in Stage 1 by `docs/code-reading` and `test/code-reading-verification`
