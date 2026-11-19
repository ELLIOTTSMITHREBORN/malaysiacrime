## Requested Change

Replace the removed `django.contrib.comments` package with
`django-contrib-comments 2.2.x` (`django_comments`), mount `/comments/` in
`config/urls.py`, add CSRF tokens to comment forms, fix the naive/aware
`timesince` template call on comments, and verify comment row migration via
`content_type_id` remapping.

## Rationale

`django.contrib.comments` was removed from Django in release 1.8 (`F02`), and
legacy comment submission lacked CSRF protection (`F03a`). Furthermore,
`spike/direct-port` discovered two subtle integration issues on Django 5.2:
passing a naive `now` to `{{ comment.submit_date|timesince:now }}` produces an
empty duration under `USE_TZ = True` (`P6`), and `content_type_id` for
`crime.crime` differs between the 2009 database (`11`) and a fresh Django 5.2
database (`10`).

Related findings: F02, F03a, F07

## Maintenance Classification

adaptive / corrective

## Impact Analysis

Integrating `django_comments` touches settings (`INSTALLED_APPS`, `SITE_ID = 1`),
root URL routing (`/comments/`), comment templates (`comments/preview.html`,
`comments/posted.html`), and the report detail template (`crime/show.html`), as
well as home-page comment count queries (`main/views.py`) and legacy comment
import (`import_legacy` in CR02). Because `CsrfViewMiddleware` protects
`/comments/post/`, both the detail-page comment form and the preview-page retry
form must render `{% csrf_token %}`.

| Location (file:line) | Impact Type (direct / ripple) | Reason | Verification Method |
|---|---|---|---|
| `config/settings.py`, `config/urls.py` | direct | Configure `'django_comments'` and `SITE_ID = 1`; mount `path('comments/', include('django_comments.urls'))` | `manage.py migrate` and URL check |
| `templates/crime/show.html:40-87` | direct | Load `comments`; add `{% csrf_token %}`; render `{{ comment.submit_date\|timesince }}` without naive `now` | Comment preview and post equivalence tests |
| `templates/comments/preview.html:1-38` | direct | Add `{% csrf_token %}`; retain Markdown preview and field error rendering without `<body onload>` `ReferenceError` | Preview POST and bad-hash 400 check |
| `templates/comments/posted.html:1-16` | direct | Quote `{% url %}` / back link to report detail; render comment Markdown cleanly | Redirect 302 -> `/comments/posted/?c=<id>` check |
| `crime/management/commands/import_legacy.py` | ripple | Verify `django_comments` rows map `content_type_id` dynamically to `ContentType.objects.get_for_model(Crime).id` | Legacy DB import test |
| `main/views.py` | ripple | Ensure home-page comment count annotation queries `django_comments` by `Crime` `ContentType` without N+1 queries | Query-count test on `/` |

## Risks

- Forgetting `{% csrf_token %}` on `comments/preview.html` causes submitting
  from the preview page to fail with HTTP 403 even when the initial `show.html`
  form has a token; test the two-step `preview -> post` sequence explicitly.

## Acceptance Criteria

- [ ] `AC4`: Comment listing, preview, post redirect (`/comments/posted/?c=<id>`), and tampered `security_hash` HTTP 400 match legacy behaviour
- [ ] `AC5`: Legacy comments attach to the right `Crime` records after `content_type_id` remapping and timezone conversion
- [ ] `AC6`: Cross-site comment POST without a valid CSRF cookie/token returns HTTP 403

## Planning

- **Order / Dependencies:** Step 5 (depends on CR01, CR02, and CR03; coordinates with CR06 for comment Markdown filtering)
- **Estimated effort (hours):** 4.5
- **Target branch:** `adapt/comments`
