# Code Reading Notes: Request Flow and Legacy Behaviour

- **Baseline:** `29feb37` (15 May 2009), tag `v0-legacy-2009`
- **Date:** 2026-10-30
- **Verification environment:** Python 2.7.18, Django 1.1.4, Markdown 2.0.3 (portable Windows Python 2.7 build; to be re-run inside the `python:2.7` Docker container once the legacy container harness is in place)

These notes document how requests move through the legacy MalaysiaCrime
application, combining static source-code inspection with runtime verification.
All cited line numbers refer to commit `29feb37`.

Observations are separated into:

- **Static analysis:** behaviour derived directly from the cited source lines.
- **Runtime verification:** hypotheses tested against the running legacy server
  via `scripts/verify/verify_code_reading.py`, with full outputs recorded in
  [code-reading-verification.md](code-reading-verification.md). Each item is
  classified as **confirmed**, **refuted**, or **observed**; refuted hypotheses
  are retained alongside the measured behaviour.

---

## 1. Request Processing Overview

```text
Browser request
  └─ Middleware (settings_default.py:68-72)
       CommonMiddleware -> SessionMiddleware -> AuthenticationMiddleware
       (CsrfViewMiddleware is not enabled)
  └─ ROOT_URLCONF = 'malaysiacrime.urls' (settings_default.py:80)
       urls.py:8     ^          -> main.urls
       urls.py:9     ^crime/    -> crime.urls
       urls.py:10    ^comments/ -> django.contrib.comments.urls
       urls.py:17    ^admin/    -> admin.site.urls
       urls.py:22-25 ^static/   -> django.views.static.serve (DEBUG=True only)
  └─ View function
       Constructs RequestContext(request, {...})
       Returns render_to_response(template_name, context)
  └─ Template layer
       {% extends "base.html" %} overrides map_script, title, and content
       base.html loads Google Maps v2 and markermanager (base.html:9-10),
       invokes initialize() via <body onload> (base.html:13),
       and loads Google Analytics ga.js (base.html:38-46)
```

Template resolution order (`settings_default.py:62-66`, `82-84`):

1. Project-level `templates/` via the filesystem loader.
2. Application-level `<app>/templates/` via the `app_directories` loader.

Consequently, `crime/show.html` resolves at runtime to `templates/crime/show.html`,
and the minimal templates under `crime/templates/crime/` are never rendered by the
live application. The existing test suite clears `TEMPLATE_DIRS` in
`crime/tests/__init__.py:7`, causing tests to render only the minimal templates
(see Section 5).

Enabled template context processors are `auth`, `debug`, and `media`
(`settings_default.py:74-78`). The `media` processor supplies `MEDIA_URL`, which
`base.html:7` uses for the main stylesheet link.

## 2. URL Routing Summary

| URL Pattern | Name | View | Supported Methods | Form | Template |
|---|---|---|---|---|---|
| `/` | `main-index` | `main.views.index` | GET (other methods redirect 302 to `request.path`) | None | `main/index.html` |
| `/crime/show/<id>/` | `crime-show` | `crime.views.show` | GET (other methods redirect 302 to `request.path`) | Contrib comment form | `crime/show.html` |
| `/crime/create/` | `crime-create` | `crime.views.create` | GET, POST (other methods redirect 302) | `CrimeCreateForm` | `crime/create.html` |
| `/crime/update/<id>/` | `crime-update` | `crime.views.update` | GET, POST (other methods redirect 302 after 404 lookup) | `CrimeUpdateForm` | `crime/update.html` |
| `/comments/post/` | (contrib) | `contrib.comments.views.comments.post_comment` | POST | Contrib `CommentForm` | `comments/preview.html` (on preview or error) |
| `/comments/posted/` | (contrib) | `contrib.comments.views.comments.comment_done` | GET | None | `comments/posted.html` |
| `/comments/flag/...`, `/delete/...`, `/approve/...` | (contrib) | Contrib moderation views | Login required | None | Contrib defaults (not overridden) |
| `/admin/...` | (admin) | `admin.site` | Admin defaults | `CrimeAdmin` (`crime/admin.py`) | Django admin |
| `/static/<path>` | — | `django.views.static.serve` | GET | None | None (`DEBUG = True` only) |
| Unmatched paths | — | `handler404` | — | None | `templates/404.html` |

All templates use Django 1.1's unquoted `{% url crime-show crime.id %}` tag
syntax, which was removed in Django 1.5 and must be updated during migration.

---

## 3. Endpoint Walkthroughs

### 3.1 `GET /` (Home Page)

1. Routed via `urls.py:8` and `main/urls.py:7` (`^$`) to `index` (`main/views.py:11`).
2. Method check (`main/views.py:15-18`): any HTTP method other than GET redirects
   with HTTP 302 to `request.path`.
3. Database query (`main/views.py:16`): `Crime.objects.all().order_by('-date')[:200]`.
   Because ordering is defined solely by `date`, the relative order of reports
   sharing the same date is unspecified.
4. Context variables: `crimes` (sliced queryset) and `now` (`datetime.now()`).
5. Template (`templates/main/index.html`):
   - `map_script` (`index.html:4-39`) defines `initialize()`, iterating
     `{% for crime in crimes reversed %}` (oldest to newest) to construct map
     markers. `headline` and `location` are interpolated into double-quoted
     JavaScript string literals with HTML escaping only (`index.html:24-25`),
     while `lat` and `lng` are output as unquoted numeric literals (`index.html:30`).
   - `get_comment_count` is invoked once per report inside the script block
     (`index.html:21`) and a second time per report in the HTML list
     (`index.html:50`).
   - The summary counter displays `Showing {{ crimes.count }} of {{ crimes.count }}`
     (`index.html:45`), repeating the same sliced count for both figures.
   - Report headlines link to `crime-show` (`index.html:49-60`).

**Runtime verification**

- **Confirmed:** `HEAD /` returns HTTP 302 rather than 200 because `main/views.py:15`
  checks specifically for `request.method == 'GET'`.
- **Confirmed:** With 254 reports in SQLite, the summary line reads
  `Showing 200 of 200`.
- **Confirmed:** Rendering 200 reports executes 402 SQL queries per page load due
  to N+1 comment-count lookups.
- **Observed:** Three reports sharing the same date are returned in insertion
  order on SQLite. Because the queryset has no secondary sort field, this
  depends on database storage order rather than an explicit contract.
- **Confirmed (issue 3c):** A headline containing `\x3cimg src=x onerror=alert(1)\x3e`
  passes Django's HTML escaping unchanged. When `initialize()` is executed in
  Node.js with stubbed Maps v2 objects, the HTML string passed to `bindInfoWindow`
  evaluates to `<img src=x onerror=alert(1)>`. This vulnerability is currently
  dormant only because the Maps v2 script no longer loads.
- **Refuted:** A headline ending in `\` does not break the JavaScript block,
  because `</a>` immediately follows the headline within the same string literal,
  causing the backslash to escape `<` rather than the closing quote.
- **Confirmed:** A headline containing a newline character (submitted via direct
  POST) triggers `SyntaxError: Invalid or unexpected token`, preventing all map
  markers on the home page from initialising.

### 3.2 `GET /crime/show/<id>/` (Report Detail)

1. Routed via `urls.py:9` and `crime/urls.py:7` to `show` (`crime/views.py:12`).
2. Non-GET requests return HTTP 302 to `request.path` (`crime/views.py:16-19`).
3. Loads the report via `get_object_or_404(Crime, pk=id)` (`crime/views.py:17`),
   returning 404 for unknown IDs.
4. Context variables: `crime` and `now`.
5. Template (`templates/crime/show.html`):
   - `map_script` (`show.html:5-18`) centres the map at `crime.lat`, `crime.lng`
     using `crime.zoom`.
   - `details` is rendered through `markdown:"safe"` (`show.html:34`) using
     `django.contrib.markup` and Markdown 2.0.3.
   - Comments are fetched with `get_comment_list` (`show.html:40`) and each
     comment body is rendered through `markdown:"safe"` (`show.html:45`).
   - The comment form (`get_comment_form for crime`, `show.html:50`) posts to
     `/comments/post/` (`{% comment_form_target %}`), including hidden fields
     `honeypot`, `content_type`, `object_pk`, `timestamp`, and `security_hash`
     (`show.html:79-85`). Validation errors are not rendered on this page because
     failed submissions redirect to the comment preview page (Section 3.5).

**Runtime verification**

- **Refuted (issue 3d):** Static HTML inspection of 16 XSS payloads passed through
  Markdown 2.0.3's safe mode found 0 active payloads. Raw HTML tags are replaced
  with `[HTML_REMOVED]`, and `javascript:` / `data:` links (including mixed-case,
  entity-encoded, and reference-style variants) are emptied (for example,
  `[x](javascript:alert(1))` renders as `<a href="">x</a>`). Attribute-breakout
  attempts remain quoted. Real-browser verification remains to be performed.
- **Migration implication:** While the legacy Markdown 2.0.3 filter neutralises
  these payloads, Markdown 3 removed safe mode. A direct port using
  `markdown.markdown()` without HTML sanitisation would expose all 16 payloads.
  The modernised target must pair Markdown rendering with an allowlist sanitiser
  (e.g., `nh3`) verified against this 16-payload regression corpus.

### 3.3 `/crime/create/` (Create Report)

**GET handling**

1. Routed via `crime/urls.py:8` to `create` (`crime/views.py:27`).
2. Instantiates an unbound `CrimeCreateForm()` (`crime/views.py:37`) and renders
   `templates/crime/create.html`.

**Form definition (`CrimeCreateForm`, `crime/forms.py:7-26`)**

A `ModelForm` for `Crime` excluding `created_at` and `updated_at`:

| Field | Definition | Widget | Validation |
|---|---|---|---|
| `headline` | Model `CharField(100)` | Text input | Required, max 100 chars |
| `date` | Model `DateField` | Text input | Required, Django 1.1 date input formats |
| `location` | Model `CharField(300)` | Text input | Required, max 300 chars |
| `lat`, `lng` | Form override `FloatField` | Hidden input | Required, any valid float |
| `zoom` | Form override `IntegerField` | Hidden input | Required, any valid integer |
| `details` | Model `TextField` | Textarea | Required |
| `author` | Model `CharField(50)` | Text input | Required, max 50 chars |
| `password` | Form override `CharField(20)` | Password input | Required |
| `password2` | Form-only field | Password input | `clean_password2` checks equality with `password` (`forms.py:17-22`) |

There are no range bounds on `lat`, `lng`, or `zoom`, and no constraint preventing
future dates (issue 6).

**Template (`templates/crime/create.html`)**

- `map_script` (`create.html:3-48`) initialises a Google Maps v2 map centred at
  `(3.0, 102.2)` with zoom level 9, then writes those values into hidden inputs
  `id_lat`, `id_lng`, and `id_zoom` (`create.html:35-44`). No server-side default
  or visible form control populates these fields.
- `<form action="." method="post">` (`create.html:54`) submits back to `/crime/create/`.
- Validation errors are rendered for `headline`, `date`, `location`, `author`,
  `password`, and `password2` (`create.html:57,63,69,94,100,105`). No error block
  is rendered for `details`, `lat`, `lng`, or `zoom`.
- Hidden inputs are placed at `create.html:76`.

**POST handling**

1. Binds `CrimeCreateForm(request.POST)` (`crime/views.py:32`).
2. On valid input, calls `form.save()` (storing `password` in plain text per
   `crime/models.py:17`) and redirects with HTTP 302 to `crime-show` for the
   newly created ID (`crime/views.py:33-35`).
3. On invalid input, re-renders `create.html` with HTTP 200 and the bound form
   (`crime/views.py:41-44`).

**Root cause of creation failure (issue 1):** Because the Google Maps v2 library
at `base.html:9` is no longer served, `initialize()` raises a JavaScript error
before populating `id_lat`, `id_lng`, and `id_zoom`. Submissions therefore fail
validation on those three hidden fields and re-render the form without displaying
any visible error message. Leaving `details` blank produces the same silent
re-render.

**Runtime verification**

- **Confirmed (issue 1):** POST without `lat`, `lng`, and `zoom` returns HTTP 200;
  `form.errors` contains exactly those three keys, while the rendered HTML has 0
  error spans.
- **Confirmed:** POST with empty `details` returns HTTP 200; `form.errors`
  contains `details`, and the rendered HTML has 0 error spans.
- **Confirmed (issue 6):** `lat=999`, `lat=inf`, `zoom=-5`, and a future date
  (`2036-01-01`) are all accepted and stored verbatim.
- **Additional finding:** `lat=nan` passes Django form validation, but SQLite
  coerces `NaN` to `NULL`, triggering `IntegrityError: NOT NULL constraint failed:
  crime_crime.lat` and returning HTTP 500.
- **Confirmed:** `date=21 Mar 2009` (matching the form help text) is accepted and
  stored as `2009-03-21`. This format should be retained in the black-box suite,
  as Django 5.2's default `DATE_INPUT_FORMATS` may differ.
- **Confirmed (issue 3a):** Cross-site POST requests without cookies or CSRF
  tokens (with external `Origin` and `Referer` headers) succeed with HTTP 302 for
  both report creation and report updates (given the edit password).
- **Confirmed:** `GET /crime/create` returns HTTP 301 redirecting to `/crime/create/`.

### 3.4 `/crime/update/<id>/` (Update Report)

1. Routed via `crime/urls.py:9` to `update` (`crime/views.py:46`).
2. `get_object_or_404` executes before the HTTP method check (`crime/views.py:50`).
   Consequently, an unknown ID returns 404 for all HTTP methods, whereas a valid
   ID accessed with an unsupported method returns 302.

**GET handling**

- Sets `crime.password = ""` in memory (`crime/views.py:58`) without saving, then
  instantiates `CrimeUpdateForm(instance=crime)`. Clearing this attribute prevents
  the stored password from being rendered into the HTML response, because Django
  1.1's `PasswordInput` defaults to `render_value=True`
  (`django/forms/widgets.py:230`).
- Context variables: `crime` and `form`.

**Form definition (`CrimeUpdateForm`, `crime/forms.py:28-45`)**

Contains the same fields as `CrimeCreateForm` except `password2`. `clean_password`
(`forms.py:37-41`) validates the submitted password via a plain-text equality check
against `self.instance.password` (issue 3b). No mechanism exists to change a
report's password after creation.

**POST handling**

1. Binds `CrimeUpdateForm(request.POST, instance=crime)` (`crime/views.py:53`).
2. On valid input, saves the updated instance and returns HTTP 302 to `crime-show`.
3. On invalid input (including an incorrect password), returns HTTP 200 and
   re-renders the form (displaying `"The password is incorrect."` when password
   verification fails).

**Template (`templates/crime/update.html`)**

- `map_script` (`update.html:3-49`) centres the map on the stored `crime.lat`,
  `crime.lng`, and `crime.zoom`, then copies them into the hidden inputs
  (`update.html:36-44`). Because Maps v2 fails to load, the hidden inputs remain
  empty and update submissions fail validation even with the correct password.
- Shares the same error-rendering omission as `create.html`: no error output for
  `details`, `lat`, `lng`, or `zoom` (`update.html:58,64,70,95,101`).
- The cancel button links back to `crime-show` (`update.html:107`).

**Migration note:** Under Django 1.1, model instance fields are updated only inside
`form.save()`, so a failed POST re-renders the map script using the stored database
coordinates while the hidden inputs contain the submitted values. In modern Django,
`ModelForm._post_clean()` mutates the instance during validation, which would cause
the map script to reflect the submitted values instead. This divergence should be
explicitly resolved in the equivalence suite.

**Runtime verification**

- **Confirmed:** Unknown ID returns 404 for GET and POST; `PUT /crime/update/1/`
  returns 302.
- **Confirmed:** GET on the update page does not leak the stored password into the
  HTML response.
- **Confirmed:** Submitting an incorrect password returns HTTP 200 with
  `"The password is incorrect."`.
- **Confirmed:** After a failed POST, the password input renders
  `value="wrongpw"`, echoing the submitted password back in the HTML.
- **Confirmed:** After an invalid POST, the map script retains the stored point
  (`3.1, 101.1`, zoom `13`), while the hidden inputs hold the submitted values
  (`5.5, 100.5`, zoom `7`).

### 3.5 `/comments/post/` and `/comments/posted/` (Comments)

Comment handling is delegated entirely to `django.contrib.comments` (Django 1.1);
only the templates are customised locally.

1. The form in `show.html` posts to `/comments/post/` with `name`, `email`, `url`,
   `comment`, hidden metadata (`content_type`, `object_pk`, `timestamp`,
   `security_hash`), and either `post` or `preview`.
2. `contrib.comments` validates the target object, timestamp, security hash, and
   empty honeypot field. Missing or tampered hashes return HTTP 400.
3. Preview requests or validation failures render `templates/comments/preview.html`,
   passing comment text through `markdown:"safe"` (`preview.html:12`) and showing
   errors for `name`, `email`, `url`, and `comment` (`preview.html:19-35`).
4. Valid submissions save the comment and redirect (HTTP 302) to
   `/comments/posted/?c=<id>`, where `templates/comments/posted.html` renders the
   comment through `markdown:"safe"` (`posted.html:11`) alongside a link back to
   the report (`posted.html:15`).

**Runtime verification**

- **Confirmed (source):** `contrib.comments` resolves preview templates in the
  order `comments/crime_crime_preview.html`, `comments/crime_preview.html`, and
  `comments/preview.html` (`django/contrib/comments/views/comments.py:82-84`), and
  uses `comments/posted.html` after posting (`:126`).
- **Confirmed:** Submitting a modified `security_hash` returns HTTP 400.
- **Confirmed:** Preview returns HTTP 200 with Markdown rendered (`_italic_` becomes
  `<em>italic</em>`); posting returns HTTP 302 to `/comments/posted/?c=1`, which
  returns HTTP 200 with the same rendered Markdown.
- **Confirmed (source):** `security_hash` is computed from `content_type`,
  `object_pk`, `timestamp`, and `SECRET_KEY` (`django/contrib/comments/forms.py:84-86`).
  Deployments using the committed placeholder `SECRET_KEY` (`settings_default.py:59`)
  allow anyone to forge valid hashes.
- **Confirmed (issue 3a):** A cross-site comment POST using hidden fields copied
  from the page (without cookies and with an external `Origin` header) returns
  HTTP 302. Because the hash is not bound to a user session and remains valid for
  2 hours (`forms.py:56`), comment submission also lacks CSRF protection.

### 3.6 `/admin/`

`admin.autodiscover()` (`urls.py:5`) registers `CrimeAdmin` (`crime/admin.py`),
providing list filters on `date` and `updated_at`, ordering by `headline`, and
search over `headline`. The admin edit form exposes `password` as a plain text
input.

### 3.7 `/static/<path>`

Static file serving is registered only when `DEBUG` is enabled (`urls.py:22-25`).
`base.html:7` references `{{ MEDIA_URL }}stylesheets/base.css`, whereas
`settings_default.py:51` defaults `MEDIA_URL` to `''`. Under the default setting,
stylesheet paths become relative and fail on all routes below `/` (the legacy
README sets `MEDIA_URL = '/static/'`). In addition, `base.html:8` hard-codes
`/stylesheets/blueprint/ie.css`, which does not match any configured URL route.

### 3.8 Error Pages (404 and 500)

- **404:** `templates/404.html` extends `base.html` without defining
  `initialize()`, causing `<body onload="initialize()">` (`base.html:13`) to throw
  a `ReferenceError` on every 404 response. The same defect affects
  `comments/preview.html` and `comments/posted.html`, and existed in the 2009
  codebase prior to the Maps v2 shutdown.
- **500:** No `500.html` template exists. **Confirmed:** with `DEBUG = False`,
  `GET /crime/show/99999999999999999999/` raises `OverflowError` (integer exceeds
  SQLite's 64-bit signed limit), after which Django's 500 handler raises
  `TemplateDoesNotExist: 500.html`. The development server responds with a raw
  traceback; a production web server would return a generic 500 page.
- **Confirmed:** The rendered 404 HTML includes `onload="initialize()"` with no
  `function initialize` declaration (browser console capture pending).

---

## 4. Implicit Legacy Behaviours and Quirks

- `TEMPLATE_DIRS = (os.path.join(...))` (`settings_default.py:82-84`) omits a
  trailing comma, evaluating to a `str` rather than a tuple. It functions only
  because Django 1.1's settings loader automatically wraps a string `TEMPLATE_DIRS`
  into a 1-tuple (`django/conf/__init__.py:79-84`).
- The URL patterns in `crime/urls.py:7-9` omit a leading `^` anchor. Because
  Django 1.1 resolves patterns with `regex.search`
  (`django/core/urlresolvers.py:116`), arbitrary prefixes still match.
  **Confirmed:** `/crime/xcreate/` serves the create form and
  `/crime/anything/show/1/` serves report 1.
- `ROOT_URLCONF = 'malaysiacrime.urls'` requires the checkout directory itself to
  be named `malaysiacrime` (as noted in the legacy README).
- `crime/views.py:8-9`, `crime/admin.py:3`, `crime/forms.py:4`, `main/urls.py:3`,
  and `crime/urls.py:3` rely on Python 2 implicit relative imports
  (`from forms import ...`).

## 5. Existing Test Suite Coverage and Gaps

- Tests in `crime/tests/*` override `urls = 'crime.urls'`, exercising `/create/`
  rather than `/crime/create/` and never loading the root `urls.py`, comment
  routes, or admin routes.
- `crime/tests/__init__.py:7` clears `TEMPLATE_DIRS`, so tests render the minimal
  templates in `crime/templates/crime/` instead of `templates/crime/`. Those
  minimal templates omit error rendering and map scripts, meaning none of the
  project templates described in Sections 3.1–3.8 are covered by tests (issue 4).
- `create_tests.py:31-32` submits `lat=80, lng=60` (far outside Malaysia) and
  asserts acceptance, effectively encoding the absence of coordinate bounds in the
  existing test suite.
- `main/tests.py` on `master` contains only Django's default placeholder test
  (`1 + 1 == 2`); the 9 home-page characterisation tests reside on
  `legacy-baseline`.

## 6. Candidate Black-Box Equivalence Scenarios

All 20 runtime hypotheses from initial code reading were verified on 2026-10-28
(detailed evidence in [code-reading-verification.md](code-reading-verification.md)).
The table below maps these findings to candidate scenarios for
`test/blackbox-suite`. Items marked **intended difference** represent proposed
behavioural changes that should be tracked via dedicated issues or Architecture
Decision Records (ADRs) before implementation.

| Scenario | Legacy Behaviour | Target Behaviour (Proposed) |
|---|---|---|
| `HEAD /` | HTTP 302 redirect | Intended difference: HTTP 200 |
| Summary counter with >200 reports | Displays "Showing 200 of 200" | Intended difference: display actual total |
| Ordering of reports with identical `date` | SQLite insertion order (implicit) | Same, made deterministic via secondary sort key |
| Home page SQL query count (200 reports) | 402 queries (N+1) | Intended difference: constant query count |
| Headline containing `\x3cimg ...\x3e` in map popup | Rendered as active HTML | Intended difference: safely serialised (`json_script`) |
| Headline ending with `\` | Map script executes normally | Same |
| Headline containing a newline | Home page JS `SyntaxError` | Intended difference: script executes normally |
| Markdown XSS corpus (16 payloads) | 0 active payloads | Same: 0 active payloads |
| Create POST omitting `lat`/`lng`/`zoom` | HTTP 200, no errors displayed | Intended difference: display validation errors |
| Create POST with empty `details` | HTTP 200, no error displayed | Intended difference: display validation error |
| `lat=999`, `inf`, `zoom=-5`, future date | Accepted and saved | Intended difference: rejected with visible error |
| `lat=nan` | HTTP 500 (`IntegrityError`) | Intended difference: rejected with visible error |
| `date=21 Mar 2009` | Accepted (`2009-03-21`) | Same |
| Cross-site POST to create, update, or comment | Accepted (HTTP 302) | Intended difference: rejected (HTTP 403) |
| `GET /crime/create` (no trailing slash) | HTTP 301 to `/crime/create/` | Same |
| Update with unknown ID | HTTP 404 (GET and POST) | Same |
| Update with wrong password | HTTP 200, "The password is incorrect." | Same |
| Update GET response contains stored password | No | Same |
| Failed update echoes submitted password | Yes | Intended difference: no |
| Failed update map coordinates | Retains stored values | To be decided |
| Comment POST with tampered `security_hash` | HTTP 400 | Same |
| Comment preview and posted pages | Markdown rendered | Same |
| 404 page | Renders `templates/404.html` | Same, without `ReferenceError` |
| Unhandled error with `DEBUG = False` | `TemplateDoesNotExist: 500.html` | Intended difference: provide `500.html` |
| `GET /crime/xcreate/` | Serves create form (200) | Intended difference: HTTP 404 |
