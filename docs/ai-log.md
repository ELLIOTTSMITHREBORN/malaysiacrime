# AI Usage Log

This log records substantive AI assistance used during the MalaysiaCrime
modernisation project. All AI-assisted suggestions are treated as unverified
until checked against the legacy source code or runtime behaviour.

- **Decision:** `accepted`, `modified`, `rejected`, or `pending` (awaiting verification).
- **Evidence:** Commit, PR, issue, test script, or report verifying the outcome.
- **Metrics policy:** Quantitative figures cited in project reports are taken from
  verified script outputs (`metrics/*.json` or verification logs) and primary
  sources rather than AI-generated estimates.

## Activity Log

| # | Date | Task | Tool | Scope of Prompt | Summary of Output | Verification | Decision | Evidence |
|---|---|---|---|---|---|---|---|---|
| 1 | 2026-10-19 | Initial risk and issue review (W1) | Claude | Review draft evolution issues and suggest potential legacy defects and migration risks | Candidate defect list covering form validation gaps, CSRF exposure, plain-text passwords, and Markdown rendering risks | Audited manually line by line against commit `29feb37` and tested against the running legacy app; two inaccurate claims (`create.html` missing-error count and Markdown safe-mode exploitability) were corrected | modified | `docs/notes/code-reading.md`, `docs/notes/code-reading-verification.md` |
| 2 | 2026-10-27 | Edge-case payloads and verification script drafting | Claude Code | Suggest XSS/escaping test payloads and help draft HTTP/Node checks for runtime verification | Candidate JS string-breakout cases, 16-payload Markdown corpus, and initial HTTP/Node check structure | Script reviewed and executed locally on Python 2.7.18 / Django 1.1.4 / Markdown 2.0.3 (31 checks: 28 confirmed, 2 refuted, 1 observed); trailing-backslash claim disproved, newline breakout and `lat=nan` 500 error confirmed; pending re-run in the `python:2.7` container | modified | `scripts/verify/verify_code_reading.py`, `docs/notes/code-reading-verification.md` |
| 3 | 2026-11-27 | Legacy data migration edge-case review (`CR02`) | Claude Code | Check edge cases for `import_legacy` (read-only SQLite URI, preserving `auto_now` timestamps, `content_type_id` remapping, and SHA-256 checksums) | Checklist covering `QuerySet.update()` for historical timestamps, `sqlite_sequence` sync, idempotent password-hash checks, and per-row canonical JSON digest | Implemented in `import_legacy.py` and verified via 5 unit tests (`tests/test_crime_model_data.py`) plus live import of the 2009 `dev.db` (100% checksum match, 0 plain-text passwords) | modified | `crime/management/commands/import_legacy.py`, `tests/test_crime_model_data.py` |
| 4 | 2026-12-10 | Leaflet client script and browser check drafting (`CR04`) | Claude Code | Draft initial Leaflet 1.9.4 pin/popup handler (`static/js/maps.js`) using DOM `textContent` nodes and a Playwright browser verification script | Initial `maps.js` event/popup logic and 6-check Playwright script (`C1`–`C6`) covering pin placement and live XSS control | Reviewed `maps.js` for zero HTML string construction (`tests/test_leaflet_maps.py`), executed all 6 Playwright checks against Chromium (6/6 passing) and full unit suite (51/51 passing), and manually corrected two ripple impacts missed by symbol-based SIS grep | modified | `static/js/maps.js`, `scripts/verify/leaflet_browser_check.py`, `docs/impact/cr04-leaflet-maps.md` |
| 5 | 2026-12-22 | Markdown sanitiser and Malaysia coordinate bounds review (`CR06`, `CR08`) | Claude Code | Check `nh3` allowlist interaction with Markdown 3.11 raw-HTML handling and review bounding values covering Peninsular Malaysia, Sabah, and Sarawak | Candidate `nh3` tag/attribute allowlist and coordinate bounds (`0.8..7.5` N, `99.5..119.5` E) plus non-finite float checks | Tested against 16-payload XSS corpus (0/16 active payloads), added `_RemoveRawHtml` subclassing `RawHtmlPostprocessor` to keep `[HTML_REMOVED]` behaviour for `BB20`, and verified East Malaysia coordinates and 25/25 black-box scenarios | modified | `crime/templatetags/markup.py`, `crime/forms.py`, `tests/test_safe_markdown.py`, `tests/test_input_validation.py` |

## Documented AI Inaccuracies

Instances where AI-generated hypotheses were disproved during source inspection
or runtime verification.

| # | AI Claim | Verified Behaviour | How Identified |
|---|---|---|---|
| 1 | `create.html` omits error messages for 3 fields (`lat`, `lng`, `zoom`) (log #1) | Error display is omitted for 4 fields: `details` has no error output either (`templates/crime/create.html:78-90`, same in `update.html`) | Manual line-by-line review of the template, later confirmed by an empty-`details` POST returning HTTP 200 with zero rendered error spans |
| 2 | A `headline` ending with `\` escapes the closing quote of the home page JS string and breaks all map markers (log #2) | The script still executes because `</a>` follows the headline inside the same string literal, so the trailing backslash only escapes `<`. An embedded newline is what triggers a `SyntaxError` | Executing the served `initialize()` function in Node.js with stubbed Google Maps v2 objects |
| 3 | The `markdown:"safe"` template filter represents a likely active XSS vulnerability in the legacy app (log #1) | Markdown 2.0.3 safe mode neutralised all 16 tested payloads (static HTML inspection). The practical security risk arises during migration, as Markdown 3 removed safe mode | Running the 16-payload corpus through Django 1.1.4's `markdown:"safe"` filter (browser rendering still to be confirmed) |
| 4 | Initial symbol-grep starting impact set (SIS) for CR04 covered all affected files by searching Maps v2 symbols (log #4) | Symbol search missed `tests/test_views_forms.py:263` (which asserted the `// 2 comments` output string produced by the old inline popup) as well as the `Crime.map_point()` guard needed because Python `json.dumps(inf)` produces invalid JSON for `JSON.parse` | Running the full Django test suite (`51/51`) and testing non-finite legacy coordinates against `json_script` / `JSON.parse` |
| 5 | Wrapping `markdown.markdown(value)` with `nh3.clean()` alone reproduces Django 1.1 `markdown:"safe"` output (log #5) | `nh3.clean()` strips disallowed tags silently instead of emitting `[HTML_REMOVED]` and can retain raw tag inner text unless handled explicitly; subclassing `RawHtmlPostprocessor` (`_RemoveRawHtml`) before `nh3.clean()` was required to match the legacy marker | Failing assertions in `tests/test_safe_markdown.py` and `BB20` when raw HTML payloads were rendered before adding `_RemoveRawHtml` |
