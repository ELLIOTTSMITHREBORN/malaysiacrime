# Malaysia Crime (legacy, 2009)

A small Django web app where members of the public can **report crimes in
Malaysia and see them on a map**. Originally written by Kegan Gan in
April–May 2009 and hosted at `www.malaysiacrime.com`.

Features:

- **Home page** (`/`): the 200 most recent crime reports, newest first, plus
  a Google Map with a marker per report.
- **Report a crime** (`/crime/create/`): headline, date, location, a map pin
  (lat/lng/zoom), Markdown details, author name and an *edit password*.
- **View a report** (`/crime/show/<id>/`): details rendered from Markdown,
  plus public comments (`django.contrib.comments`).
- **Update a report** (`/crime/update/<id>/`): anyone who knows the report's
  edit password can change it. There are no user accounts.
- **Django admin** (`/admin/`).

| Part | Where |
| --- | --- |
| Crime model, forms, views, URLs | `crime/` |
| Home page view (`main.views.index`) | `main/` |
| Templates | `templates/` (project), `crime/templates/` (used by crime tests) |
| CSS (Blueprint) | `static/stylesheets/` |
| Sample data | `crime/fixtures/crimes.json` (1 report) |
| Settings template | `settings_default.py` → copy to `settings.py` (gitignored) |

This README documents the app **as it is**: the setup steps below are the ones
that were verified to work, not a modernised version.

---

## Requirements

- **Python 2.7**: Python 3 does **not** work (see Known problems).
- **Django 1.1.4** and **Markdown 2.0.3**, pinned in `requirements-legacy.txt`.
- SQLite (built into Python), so no database server is needed.

The easiest way to get Python 2.7 today is the official Docker image
`python:2.7` (Python 2.7.18), which is what these steps use. `pyenv install
2.7.18` + a virtualenv also works; run the same commands from step 3 onwards.

## Setup (verified 2026-12-07)

### 1. Clone the repository into a folder named `malaysiacrime`

```bash
git clone https://github.com/ELLIOTTSMITHREBORN/malaysiacrime.git
```

```bash
cd malaysiacrime
```

The folder name matters: `settings.py` sets `ROOT_URLCONF =
'malaysiacrime.urls'`, and Django 1.1's `manage.py` imports the project as a
Python package named after its folder.

### 2. Start a Python 2.7 container with the code mounted

```bash
docker run -it --rm -p 8000:8000 -v "$PWD":/app/malaysiacrime -w /app/malaysiacrime python:2.7 bash
```

- `-v "$PWD":/app/malaysiacrime` shares your checkout with the container
  (again under the name `malaysiacrime`), so edits on your machine are seen
  inside it. On Windows PowerShell use `${PWD}` instead of `"$PWD"`.
- `-p 8000:8000` lets your browser reach the dev server.
- `--rm` throws the container away on exit. Your code and `dev.db` stay,
  because they live in the mounted folder. Installed packages do not, so
  repeat step 3 each time.

All remaining commands run **inside** the container.

### 3. Install the dependencies

```bash
pip install -r requirements-legacy.txt
```

The file contains `--no-binary Django`, which makes pip run Django's own
`setup.py` instead of building a wheel. Without it, pip installs Django's
templates to the wrong place (`/usr/local/django/...`), and `/admin/` and 16
of Django's built-in tests fail with `TemplateDoesNotExist`.

### 4. Create a local `settings.py`

`settings.py` is gitignored. Every developer copies the template and fills in
their own database settings:

```bash
cp settings_default.py settings.py
```

Then change these five lines in `settings.py` (edit by hand, or run the `sed`
command below inside the container):

| Setting | Template value | Local value | Why |
| --- | --- | --- | --- |
| `DEBUG` | `False` | `True` | error pages; also makes `urls.py` serve `/static/` |
| `TEMPLATE_DEBUG` | `False` | `DEBUG` | template error details |
| `DATABASE_ENGINE` | `''` | `'sqlite3'` | no DB server needed |
| `DATABASE_NAME` | `''` | `os.path.join(PROJECT_DIR, 'dev.db')` | DB file in the project (gitignored) |
| `MEDIA_URL` | `''` | `'/static/'` | otherwise the CSS link is `stylesheets/base.css` → 404 |

```bash
sed -i -e "s/^DEBUG = False/DEBUG = True/" -e "s/^TEMPLATE_DEBUG = False/TEMPLATE_DEBUG = DEBUG/" -e "s/^DATABASE_ENGINE = .*/DATABASE_ENGINE = 'sqlite3'/" -e "s|^DATABASE_NAME = .*|DATABASE_NAME = os.path.join(PROJECT_DIR, 'dev.db')|" -e "s|^MEDIA_URL = .*|MEDIA_URL = '/static/'|" settings.py
```

### 5. Create the database and load sample data

```bash
python manage.py syncdb --noinput
```

```bash
python manage.py loaddata crime/fixtures/crimes.json
```

`syncdb` (Django 1.1's ancestor of `migrate`) creates every table from the
models. There are no migrations in this project. `--noinput` skips the "create
a superuser?" prompt. To use `/admin/`, create one later with `python manage.py
createsuperuser`. `loaddata` inserts one sample report ("Terrible Crime").

### 6. Run the tests

```bash
python manage.py test crime main
```

Expected: `Ran 16 tests ... OK` (7 crime tests + 9 home page tests).

`python manage.py test` with no app names also runs Django's own tests for
every installed contrib app. Expected: `Ran 53 tests ... OK`.

### 7. Run the development server

```bash
python manage.py runserver 0.0.0.0:8000
```

Open <http://localhost:8000/>. `0.0.0.0` is needed inside Docker so the server
listens on the container's network interface, not only its own localhost.

Verified working (HTTP 200): `/`, `/crime/show/1/`, `/crime/create/`,
`/crime/update/1/`, `/admin/`, `/static/stylesheets/base.css`.

**The map area is an empty box. This is expected**: see Known problems.

---

## Known problems

Each of these was reproduced on the setup above.

### Platform / environment

1. **Python 2 only.** On Python 3, `manage.py` fails immediately:
   `django.core.management.execute_manager` (removed in Django 1.6) and
   `django.conf.urls.defaults` (removed in Django 1.6) no longer exist. The code
   also uses Python 2 syntax and APIs. Python 2.7 itself has been end-of-life
   since 1 January 2020, and Django 1.1 has had no security fixes since 2011.
2. **The map never loads.** `templates/base.html` loads the Google Maps
   JavaScript API **v2** (`GMap2`, `GLatLng`, ...), which Google shut down
   in 2021, and `markermanager.js` from `gmaps-utility-library.googlecode.com`
   (Google Code closed in 2016). The map `<div>` stays empty, and creating a
   report has no working map to place the pin (`lat`/`lng`/`zoom` are hidden
   fields filled by map JavaScript).
3. **Undeclared dependencies.** There was no requirements file. Besides
   Django, `crime/show.html` and the comment templates use the `markdown`
   filter. Without the `Markdown` package, `/crime/show/<id>/` returns
   **500** when `DEBUG = True`. Both are now pinned in `requirements-legacy.txt`.
4. **Settings bugs in `settings_default.py`:**
   - `MEDIA_URL = ''` breaks the stylesheet link (see setup step 4).
   - `TEMPLATE_DIRS = (os.path.join(...))` is missing a trailing comma, so it
     is a *string*, not a tuple. It only works because Django 1.1's settings
     loader silently wraps a `str` `TEMPLATE_DIRS` in a tuple. Any code that
     reads the raw `settings` module (or a later Django) gets the string.
   - `crime/tests/__init__.py` sets `settings.TEMPLATE_DIRS = ()` globally
     when imported. This affects every test that runs afterwards (`main/tests.py`
     works around it).

### Security

5. **No CSRF protection.** `MIDDLEWARE_CLASSES` has no
   `CsrfViewMiddleware`, and the forms have no CSRF token. Any website can
   make a visitor's browser submit or *update* crime reports.
6. **Edit passwords stored in plain text.** `Crime.password` is a plain
   `CharField(max_length=20)`. The value typed into the form is saved as-is
   (e.g. `u'secret'`) and compared with `!=` in `CrimeUpdateForm`. Anyone
   with database or admin access can read every password.
7. Hard-coded secrets in the repo: a placeholder `SECRET_KEY` in
   `settings_default.py` and a Google Maps API key in `templates/base.html`.

### Functional bugs

8. **Future dates are accepted.** `CrimeCreateForm` validates only the date
   format. A crime dated 10 years in the future is accepted and saved, and
   the home page then shows "0 minutes ago" for it.
9. **"Showing N of N" count bug.** `templates/main/index.html` prints
   `{{ crimes.count }}` *twice*, and `crimes` is already sliced to 200 by
   the view. With 252 reports in the database the page says
   **"Showing 200 of 200 Crime Reports"**, so the real total is never shown.

### Tests

10. **2 placeholder tests.** `main/tests.py` originally contained only the
    Django-generated `1 + 1 == 2` unittest and doctest, so the home page
    had no tests at all. On this branch they have been replaced by real
    characterization tests for `main.views.index` (status code, template,
    context, ordering, 200-report cap, POST redirect).
