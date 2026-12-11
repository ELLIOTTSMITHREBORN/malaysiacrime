## Requested Change

Port `main` and `crime` views, forms, and URL configurations to Django 5.2,
consolidate the duplicated template trees (`templates/` and `crime/templates/`)
into a single tested template directory, surface missing form errors for
`details`, `lat`, `lng`, and `zoom`, fix the home-page count/N+1/HEAD defects,
anchor `/crime/` routes, and add proper `404.html` / `500.html` handling.

## Rationale

This slice restores HTTP route parity across `/`, `/crime/show/<id>/`,
`/crime/create/`, and `/crime/update/<id>/` while resolving structural defects
documented during Stage 1: unquoted `{% url %}` tags (`F02`), silent validation
failures on 4 fields (`F01`), untested production templates (`F04`), inaccurate
`"Showing 200 of 200"` count and 402-query N+1 overhead (`F05`), unanchored URL
prefixes and missing `500.html` (`F07`), and password comparison/hashing in
create/update forms (`F03b`).

Related findings: F01, F02, F03b, F04, F05, F07

## Maintenance Classification

adaptive / corrective / preventive

## Impact Analysis

Updating views, forms, URLs, and templates touches every user-facing HTML route.
Removing `crime/templates/crime/*` and the `TEMPLATE_DIRS = ()` override in
`crime/tests/__init__.py` forces all tests to render the production templates in
`templates/`, which in turn requires static asset tags (`{% load static %}`),
quoted `{% url %}` names, and CSRF tokens across forms. Fixing `ModelForm`
behaviour on invalid update POSTs must also explicitly define whether re-rendered
map coordinates use stored or submitted values (documented in Stage 1 Section 3.4).

| Location (file:line) | Impact Type (direct / ripple) | Reason | Verification Method |
|---|---|---|---|
| `main/views.py:1-24`, `main/urls.py:1-7` | direct | Port to `render()` and `path()`; allow `GET` and `HEAD` (200); pass unsliced `total_count` and annotate comment counts to eliminate 402-query N+1 | Home page unit and black-box tests |
| `crime/views.py:1-62`, `crime/urls.py:1-10` | direct | Port explicit relative imports, `render()`, and anchored `path()` routes (`/crime/xcreate/` returns 404) | View and routing equivalence tests |
| `crime/forms.py:1-45` | direct | Hash password via `make_password` in `CrimeCreateForm.save()`; verify via `check_password` in `CrimeUpdateForm.clean_password()`; use `PasswordInput(render_value=False)` | Form unit tests and update flow tests |
| `templates/main/index.html:21,45,50` | direct | Quote `{% url %}`; render actual total in `"Showing X of Y"`; read annotated comment count instead of twice-per-row tag queries | Query-count assertion and HTML check |
| `templates/crime/create.html:54-106`, `update.html:55-108` | direct | Add `{% csrf_token %}`, quote `{% url %}`, and render field error spans for `details`, `lat`, `lng`, `zoom` | POST empty fields and assert visible error spans |
| `templates/base.html:7-8,13`, `templates/404.html`, `templates/500.html` | direct | Use `{% static %}`; remove dead `/stylesheets/blueprint/ie.css`; guard `initialize()` so 404/comment pages do not throw `ReferenceError`; add `500.html` | `DEBUG=False` 404 and 500 checks |
| `crime/templates/crime/*`, `crime/tests/__init__.py:7` | ripple | Delete duplicate skeleton templates and `TEMPLATE_DIRS` override so tests exercise real templates | Test suite and coverage report |

## Risks

- Changing `HEAD /` (302 to 200), unanchored URLs (200 to 404), total count
  output, and visible form error spans intentionally diverges from 2009 bugs;
  each must be marked as an intended difference in the black-box equivalence
  matrix referencing F01, F05, and F07.

## Acceptance Criteria

- [ ] `AC4`: Black-box equivalence suite passes across `/`, `show`, `create`, and `update` (with documented intended differences linked to F01, F03b, F05, F07)
- [ ] `AC8`: Create hashes passwords with PBKDF2; update verifies against hashed passwords and never echoes failed password input
- [ ] `AC10`: Single template set (`crime/templates/` removed); all view/form tests render real templates

## Planning

- **Order / Dependencies:** Step 3 (depends on CR01 and CR02; blocks CR04, CR07, CR08)
- **Estimated effort (hours):** 8.0
- **Target branch:** `adapt/views-forms`
