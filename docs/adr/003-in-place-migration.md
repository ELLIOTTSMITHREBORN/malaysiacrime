# ADR-003: In-Place Migration Within the Existing Repository

- **Status:** Accepted
- **Date:** 2026-11-19
- **Related records:** [ADR-001](001-evolution-strategy.md), [ADR-002](002-target-versions.md), `spike/direct-port`

## Context

Under Strategy E ([ADR-001](001-evolution-strategy.md)), the application is
re-engineered onto a clean Django 5.2 LTS project structure ([ADR-002](002-target-versions.md))
while using the 2009 Django 1.1.4 system (`29feb37`) as a containerised test
oracle. Before beginning `adapt/django52-foundation`, we must decide where the
modernised codebase lives in version control and how it coexists with the 2009
baseline:

- In `spike/direct-port`, the prototype Django 5.2 skeleton was placed inside a
  `modern/` subdirectory so both versions could be compared quickly on a single
  throwaway branch.
- Alternatively, teams porting legacy applications often create a brand-new
  repository for the modernised stack and archive the legacy repository.

Because this project must demonstrate traceable software maintenance—linking
verified legacy findings to change requests, impact analyses, maintenance-typed
pull requests, side-by-side equivalence tests, and reproducible before/after
metrics—repository layout directly affects auditability, CI automation, and Git
history integrity.

## Options Considered

| Option | Description | Pros | Cons | Outcome |
|---|---|---|---|---|
| 1. Separate new repository | Create a fresh Git repository for the Django 5.2 port; keep the 2009 repository read-only | Zero legacy files in initial commit; completely fresh branch/tag space | Severs the 2009 commit graph; splits issues, PRs, CI workflows, fixtures, and equivalence tests across two repositories; turns adapted files into an untraceable bulk import | Rejected |
| 2. Permanent dual-tree (`legacy/` + `modern/`) in one repository | Keep the 2009 code at root (or move it to `legacy/`) and maintain the Django 5.2 port permanently under `modern/` | Both runtimes visible simultaneously in a single working tree | Breaks `git log` / `git blame` continuity across ported modules (`crime/`, `main/`, `templates/`); duplicates fixtures and templates; complicates root tooling and single-command `docker compose up` (`AC12`) | Rejected (used only for the unmerged `spike/direct-port` experiment) |
| **3. In-place migration in the existing repository** | Anchor the 2009 baseline with tag `v0-legacy-2009` (`29feb37`); evolve the repository root onto Django 5.2 via typed topic branches and PRs while CI checks out `v0-legacy-2009` for the legacy oracle container | Preserves unbroken 2009-to-2026 commit lineage and per-file diffs; keeps all issues, PRs, ADRs, CI jobs, fixtures, and metrics in one repo; produces a clean top-level Django 5.2 layout | Legacy Python 2.7 files are replaced on `master` once `adapt/django52-foundation` lands, requiring CI or developers to run the legacy container from the `v0-legacy-2009` tag / worktree | **Selected** |

## Decision

We perform the migration **in place within the existing `malaysiacrime`
repository**, governed by four repository rules:

1. **Immutable baseline anchor (`v0-legacy-2009`):**
   Commit `29feb37` (15 May 2009) is tagged `v0-legacy-2009`. Upstream 2009
   experimental branches (`dev1`, `dev2`, `dev3`, `dev5`) remain untouched for
   historical reference and are excluded from the baseline. Whenever CI or a
   developer runs the legacy Python 2.7 / Django 1.1.4 oracle container, it
   builds from `v0-legacy-2009` (with the verified legacy container harness) so
   the 2009 behaviour remains permanently reproducible without keeping duplicate
   source trees on `master`.
2. **In-place root layout transition:**
   Rather than nesting the target app under `modern/`, `adapt/django52-foundation`
   transitions the repository root to the Django 5.2 layout while retaining the
   existing `crime/`, `main/`, `templates/`, and `static/` module paths wherever
   feasible. Preserving paths allows Git rename and line-history tracking
   (`git log --follow`, `git diff v0-legacy-2009..HEAD`) to show exact structural
   and line-level changes from 2009 to 2026, and ensures template consolidation
   (`templates/` vs `crime/templates/`, `AC10`) is visible as an explicit diff.
3. **Single-repository traceability and merge policy:**
   `master` changes exclusively via pull requests from typed topic branches
   (`adapt/`, `fix/`, `restructure/`, `test/`, `ci/`, `docs/`). Pull requests are
   merged with standard merge commits (`--no-ff`) rather than squash merges so
   individual commit history and branch topology remain auditable. Time-boxed
   exploratory branches (`spike/ladder-1.3`, `spike/direct-port`) are kept as
   historical evidence and never merged into `master`.
4. **Unified equivalence suite and metrics pipeline:**
   The framework-independent HTTP black-box equivalence suite (`test/blackbox-suite`),
   fixture data (`crime/fixtures/crimes.json`), and metrics generator
   (`scripts/metrics.py` producing `metrics/baseline.json` and `metrics/after.json`)
   reside in the same repository, allowing a single GitHub Actions workflow to
   start both the `v0-legacy-2009` container and the `HEAD` Django 5.2 service
   and compare them on every pull request.

## Consequences

### Positive

- **End-to-end provenance:** The commit graph continuously connects Kegan Gan's
  April–May 2009 implementation (`29feb37`) to the 2026 Django 5.2 evolution,
  making software evolution directly inspectable through standard Git tooling.
- **Zero cross-repository synchronisation drift:** Issues, change-request impact
  analyses, ADRs, pull requests, CI logs, black-box tests, and metrics artefacts
  share one issue tracker and commit SHA namespace.
- **Clean operator experience (`AC12`):** At completion (`v2.0.0`), cloning the
  repository and running `docker compose up` at the repository root starts the
  modernised application directly without navigating nested `modern/` folders or
  carrying dead Python 2 files in the active tree.

### Negative and Mitigations

- **Running legacy and modern side by side locally requires two checkouts or a
  tagged container build:** Once `master` advances to Django 5.2, the working
  tree no longer contains `manage.py` from Django 1.1. *Mitigation:* build the
  legacy test-oracle Docker image directly from `git worktree` / `git archive`
  of `v0-legacy-2009` (or pinned legacy harness files under `docker/legacy/`),
  so CI and local developers can start both containers simultaneously with a
  single command.
- **Large structural diff during foundation setup:** Replacing `settings_default.py`
  and legacy `manage.py` with Django 5.2 project configuration touches root
  files in one step. *Mitigation:* keep `adapt/django52-foundation` strictly
  scoped to project scaffolding and settings/routing setup before porting
  domain logic, data migration, and templates in subsequent focused PRs.
