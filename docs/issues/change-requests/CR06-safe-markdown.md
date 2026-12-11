## Requested Change

Replace the removed `django.contrib.markup` package with a custom `markup`
template tag library (`crime/templatetags/markup.py`) backed by `Markdown 3.11`
and `nh3` allowlist HTML sanitisation, retaining `[HTML_REMOVED]` raw-HTML
substitution and compatibility with existing `{% load markup %}` /
`|markdown:"safe"` template invocations.

## Rationale

`django.contrib.markup` was removed in Django 1.7 (`F02`), and Python-Markdown
3.x removed Markdown 2.0's `safe_mode` (`F03d`). Stage 1 and `spike/direct-port`
showed that while Markdown 2.0.3 neutralised all 16 XSS payloads on the 2009
baseline, calling `markdown.markdown()` directly in Markdown 3 would leave all
16 payloads active, and running `nh3` alone without a raw-HTML postprocessor
would turn `<img src=x onerror=...>` into `<img src="x">` instead of legacy
`[HTML_REMOVED]` (`P4`).

Related findings: F02, F03d

## Maintenance Classification

adaptive / preventive

## Impact Analysis

Adding `crime/templatetags/markup.py` preserves the exact `{% load markup %}` and
`|markdown:"safe"` template interface across `crime/show.html`,
`comments/preview.html`, and `comments/posted.html`, avoiding template churn
while centrally governing HTML output safety for both report `details` and
user comments.

| Location (file:line) | Impact Type (direct / ripple) | Reason | Verification Method |
|---|---|---|---|
| `crime/templatetags/markup.py` | direct | Implement `markdown` filter with `RawHtmlPostprocessor` (`[HTML_REMOVED]`) followed by `nh3.clean()` allowlist (`http`, `https`, `mailto` schemes; safe tags/attributes) | Unit tests covering formatting + 16-payload XSS corpus |
| `templates/crime/show.html:34,45` | ripple | Renders `crime.details` and `comment.comment` through the new filter with no template syntax change | Detail page HTML and browser XSS check |
| `templates/comments/preview.html:12`, `posted.html:11` | ripple | Renders preview and posted comment bodies through the same sanitised filter | Comment preview/post XSS check |

## Risks

- Over-restricting `nh3` tags or attributes could break legitimate Markdown
  constructs (paragraphs, emphasis, lists, headings, links, images); validate
  against both the 8 standard formatting cases and the 16 XSS payloads from
  `spike/direct-port`.

## Acceptance Criteria

- [ ] `AC4`: Standard Markdown formatting (`_italic_`, `__bold__`, lists, headings, links, images, escaped `<`/`&`) matches legacy rendering
- [ ] `AC7`: 0 of 16 payloads in the Markdown XSS regression corpus produce active content in static inspection and real-browser execution

## Planning

- **Order / Dependencies:** Step 6 (depends on CR02 and CR03; exercised by `show.html` and CR05 comment templates)
- **Estimated effort (hours):** 3.5
- **Target branch:** `fix/safe-markdown`
