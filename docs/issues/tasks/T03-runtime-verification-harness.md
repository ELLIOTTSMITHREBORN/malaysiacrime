## Objective

Verify all runtime hypotheses identified during legacy code reading against a
live Python 2.7.18 / Django 1.1.4 / Markdown 2.0.3 instance and produce a
reproducible verification report.

## Schedule Reference

- **Week:** Weeks 2–3
- **Milestone:** Stage 1 — Legacy Assessment and Baseline
- **Branch:** `test/code-reading-verification`

## Action Items

- [x] Write in-process Python 2.7 helper (`scripts/verify/legacy_inprocess.py`) for `form.errors`, SQL query counting, and `markdown:"safe"` output inspection
- [x] Write HTTP and Node.js runner (`scripts/verify/verify_code_reading.py`) covering all 31 verification checks and the 16-payload Markdown corpus
- [x] Run checks against both `DEBUG = True` and `DEBUG = False` legacy servers and capture output in `docs/notes/code-reading-verification.md`
- [ ] Re-run inside the `python:2.7` Docker container once the containerised legacy harness is added

## Deliverable

- `scripts/verify/legacy_inprocess.py`
- `scripts/verify/verify_code_reading.py`
- `docs/notes/code-reading-verification.md`

Closed by PR from branch `test/code-reading-verification`. References findings `F01`–`F07`.

## Effort

- **Estimated (hours):** 4.0
- **Actual (hours):** 4.5
