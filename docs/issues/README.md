# Stage 1 Issue Tracker (Local Records)

This directory stores versioned issue records drafted during Stage 1 (legacy
assessment, code reading, and runtime verification) prior to pushing branches to
GitHub. Each Markdown file matches the corresponding template under
`.github/ISSUE_TEMPLATE/` and can be published directly via `gh issue create`.

During Stage 1, pull requests document and verify legacy behaviour without
modifying application code:

- **Task issues (`T01`–`T04`)** are closed by Stage 1 PRs (`Closes #...`).
- **Finding issues (`F01`–`F07`)** are referenced by Stage 1 PRs (`Refs #...`)
  and remain open until resolved in Stage 2/3 fix or adaptation PRs.

## Tasks

| Local ID | Proposed Issue Title | Label | Target Branch / PR | Stage 1 Outcome | Draft |
|---|---|---|---|---|---|
| `T01` | `[Task] Set up GitHub issue and pull request templates` | `task` | `docs/github-templates` | Closed by PR | [T01](tasks/T01-github-workflow-templates.md) |
| `T02` | `[Task] Complete legacy codebase request-flow analysis` | `task` | `docs/code-reading` | Closed by PR | [T02](tasks/T02-legacy-code-reading.md) |
| `T03` | `[Task] Verify code-reading hypotheses against legacy runtime` | `task` | `test/code-reading-verification` | Closed by PR | [T03](tasks/T03-runtime-verification-harness.md) |
| `T04` | `[Task] Maintain Stage 1 AI usage and inaccuracy log` | `task` | `docs/ai-log` | Closed by PR | [T04](tasks/T04-ai-usage-log.md) |

## Findings

| Local ID | Proposed Issue Title | Label | Severity | Status | Stage 1 Reference | Draft |
|---|---|---|---|---|---|---|
| `F01` | `[Finding] Maps v2 shutdown and omitted error display break report creation and updates` | `finding` | critical | Confirmed (open) | `docs/code-reading`, `test/code-reading-verification` | [F01](findings/F01-maps-v2-breaks-create-and-update.md) |
| `F02` | `[Finding] Application depends on EOL Python 2.7 / Django 1.1.4 and legacy template/settings syntax` | `finding` | critical | Confirmed (open) | `docs/code-reading` | [F02](findings/F02-legacy-runtime-py2-django11.md) |
| `F03a` | `[Finding] Missing CSRF protection on create, update, and comment endpoints` | `finding` | high | Confirmed (open) | `docs/code-reading`, `test/code-reading-verification` | [F03a](findings/F03a-missing-csrf-protection.md) |
| `F03b` | `[Finding] Edit passwords stored in plain text and echoed on failed update` | `finding` | high | Confirmed (open) | `docs/code-reading`, `test/code-reading-verification` | [F03b](findings/F03b-plaintext-edit-passwords.md) |
| `F03c` | `[Finding] Unescaped JS string interpolation in home page map script allows injection and syntax breaks` | `finding` | high | Confirmed (open) | `docs/code-reading`, `test/code-reading-verification` | [F03c](findings/F03c-home-map-js-injection.md) |
| `F03d` | `[Finding] Markdown 3 safe-mode removal creates stored XSS risk during migration` | `finding` | medium | Legacy refuted; migration risk open | `docs/code-reading`, `test/code-reading-verification` | [F03d](findings/F03d-markdown-port-xss-risk.md) |
| `F04` | `[Finding] Existing test suite bypasses project templates and root URL routing` | `finding` | high | Confirmed (open) | `docs/code-reading` | [F04](findings/F04-test-suite-template-and-url-gaps.md) |
| `F05` | `[Finding] Home page shows incorrect total count, runs 402 N+1 queries, and returns 302 on HEAD` | `finding` | medium | Confirmed (open) | `docs/code-reading`, `test/code-reading-verification` | [F05](findings/F05-home-page-count-and-n-plus-1.md) |
| `F06` | `[Finding] Missing coordinate and date validation accepts invalid data and crashes with 500 on lat=nan` | `finding` | medium | Confirmed (open) | `docs/code-reading`, `test/code-reading-verification` | [F06](findings/F06-unvalidated-coordinates-and-dates.md) |
| `F07` | `[Finding] 404 ReferenceError, missing 500.html template, and unanchored crime URL patterns` | `finding` | low | Confirmed (open) | `docs/code-reading`, `test/code-reading-verification` | [F07](findings/F07-error-pages-and-unanchored-urls.md) |

## Publishing Sequence (When Pushing to GitHub)

1. Ensure repository labels (`task`, `finding`, `change-request`, `adaptive`,
   `corrective`, `preventive`, `perfective`) exist on GitHub.
2. Create GitHub issues from `docs/issues/tasks/` and `docs/issues/findings/`
   using `gh issue create --title "..." --label <label> --body-file <path>` and
   record the assigned GitHub issue numbers.
3. Push each Stage 1 topic branch in order without pre-merging locally:
   - `docs/github-templates` (PR: `Closes #<T01>`)
   - `test/code-reading-verification` (PR: `Closes #<T03>`, `Refs #<F01>...#<F07>`)
   - `docs/code-reading` (PR: `Closes #<T02>`, `Refs #<F01>...#<F07>`)
   - `docs/ai-log` (PR: `Closes #<T04>`)
   - `docs/stage1-issues` (PR linking all created Stage 1 issues)
4. Merge each PR using a standard merge commit so topic branch history remains
   visible.
