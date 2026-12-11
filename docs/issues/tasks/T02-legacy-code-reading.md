## Objective

Document end-to-end HTTP request flows, URL routing, forms, templates, legacy
quirks, and test-suite gaps for the `29feb37` (`v0-legacy-2009`) baseline, and
derive candidate black-box equivalence scenarios for subsequent stages.

## Schedule Reference

- **Week:** Weeks 1–3
- **Milestone:** Stage 1 — Legacy Assessment and Baseline
- **Branch:** `docs/code-reading`

## Action Items

- [x] Trace middleware, `ROOT_URLCONF`, template loader order, and context processors
- [x] Walk through `/`, `/crime/show/<id>/`, `/crime/create/`, `/crime/update/<id>/`, `/comments/*`, `/admin/`, `/static/*`, and 404/500 paths with exact `file:line` citations
- [x] Cross-check runtime hypotheses against verification results from `test/code-reading-verification`
- [x] Draft the candidate black-box equivalence scenario matrix (same behaviour vs. intended differences)

## Deliverable

- `docs/notes/code-reading.md`

Closed by PR from branch `docs/code-reading`. References findings `F01`–`F07`.

## Effort

- **Estimated (hours):** 5.0
- **Actual (hours):** 5.5
