# CR: Store crime-report edit passwords as salted hashes, accept passwords longer than 20 characters, and stop showing them in the admin site

**Student:** Liang Bohao (23065783) · **Branch:** `assignment_bohao` · **Baseline:** `master` of ELLIOTTSMITHREBORN/malaysiacrime (fork of zuLazman/malaysiacrime), Python 2 / Django 1.1

Evidence (graphs, tool-output images, Graphviz sources) is committed in `docs/impact-analysis/23065783/`. The terminal images were rendered from the exact output of the commands shown in them. This PR contains the analysis only; no application code is changed.

---

## A1. Describe and classify the CR

**CR (self-written, no upstream issue; the original tracker has none for this):** Anyone who reports a crime sets an edit password, which is stored and compared in plain text (`crime/models.py:17`, `crime/forms.py:39`). The system should store it as a salted hash, check the typed password against that hash, accept passwords longer than 20 characters, and stop showing the password in the Django admin.

**What will work differently when the system runs:**
- A reporter who types a 25-character password now gets *"Ensure this value has at most 20 characters (it has 25)."* (`forms.py:14,35`); after the change it is accepted.
- An administrator opening a crime report in `/admin/` now sees and can edit the password in clear text (`crime/admin.py` has no `exclude`); after the change the field is not shown.
- The value saved in `crime_crime.password` (and in `dumpdata` output) becomes `sha1$<salt>$<hash>` instead of the real password. Editing with the right password still works and a wrong one is still rejected.

**Classification: preventive** (ISO/IEC 14764). No user has reported a failure, but plain-text storage is a latent fault: one database leak, backup copy or admin login exposes every reporter's password, which people often reuse elsewhere. The change removes that fault before it becomes an operational failure, which is what preventive maintenance means. It has a small perfective side (longer passwords allowed), but the reason for the change is the latent security fault.

## A2. Position impact analysis in the maintenance process

Using **ISO/IEC 14764**, impact analysis takes place in the **Problem and Modification Analysis** activity (in IEEE 1219 this is the **Analysis** phase, after Problem Identification and before Design).

- **Input:** the validated modification request (this CR), the current code base (`master`), what documentation exists (none in `master`; only code, tests, fixtures and git history) and the environment constraints (Django 1.1, no schema migrations).
- **Decision it supports:** whether to approve and schedule this CR, and how: which components must change, which only need retesting, how big the effort is and how risky it is. For this CR the key decision is that it cannot be shipped as a code-only change: it needs a database column change and a one-off script to hash existing passwords, and these must be approved and planned together with the code change.

## A3. Define the impact sets

| Set | Definition (own words) | For this CR |
|---|---|---|
| **SIS** – Starting Impact Set | The components I expect to change directly, found from the CR before tracing any dependencies. | `Crime.password` and new `set_password()`/`check_password()` in `crime/models.py`, `CrimeCreateForm` and `CrimeUpdateForm` in `crime/forms.py`, column `crime_crime.password`. |
| **CIS** – Candidate Impact Set | The SIS plus everything my analysis says *might* be affected through call, data, inheritance, configuration or co-change links. | The 18 rows of the B3 table (views, admin, fixture, templates, tests, URLs, settings, existing rows). |
| **AIS** – Actual Impact Set | What really gets changed once the CR is implemented. Only known after the change. | Expected: models, both forms, admin, fixture, `create_tests.py`, the column and the data script. |
| **FPIS** – False Positive Impact Set | Items in the CIS that turn out not to be affected (CIS − AIS). | Expected: `main/views.py index()`, `templates/main/index.html`, `settings_default.py SECRET_KEY`, the pyan edge from tests to `Crime.date`. |
| **DIS** – Discovered Impact Set | Items that had to change but were not in the CIS (AIS − CIS). | Possible: existing plain-text rows/backups, any `dumpdata` JSON outside the repo, the `render_value` behaviour of `PasswordInput` (see B4). |

## A4. Traceability versus dependency analysis

- **Traceability analysis** follows links *between different kinds of artefacts* across the life cycle, for example requirement → design → code → test case, to see which documents and tests a change reaches.
- **Dependency analysis** follows links *between program entities in the code itself*: calls, data use, inheritance, configuration and imports, to see how far a change ripples through the program.

**I rely mainly on dependency analysis.** `master` has no requirements, design documents, README or issue history; the only artefacts besides code are the unit tests, a JSON fixture and 45 commit messages from 2009. The only traceability I can use is test ↔ view (tests post to `/create/` and `/update/1/`) and commit messages, so the analysis has to come from the code.

---

## B1. Identify the SIS

| # | Component | File path | Why it changes | How I found it |
|---|---|---|---|---|
| S1 | `Crime.password` field (max_length 20 → 128) + new `Crime.set_password(raw)` / `Crime.check_password(raw)` | `crime/models.py:17` | The column has to hold `sha1$salt$hash` and the model should own hashing | Reading the CR, then `grep -rn password` (B2 screenshot 2) |
| S2 | `CrimeCreateForm` (`password`, `password2` max_length; hash the password before saving) | `crime/forms.py:7-26` | Creates the stored value; today it saves the raw password through `ModelForm.save()` | Tracing the UI: `/crime/create/` → `crime/urls.py:8` → `views.create` → `CrimeCreateForm` |
| S3 | `CrimeUpdateForm.clean_password` and its `Meta` | `crime/forms.py:28-45` | Line 39 compares `password != self.instance.password`; must call `check_password`. `Meta` only excludes timestamps, so `save()` would write the typed raw password over the hash | Tracing `/crime/update/<id>/` → `views.update` → `CrimeUpdateForm`; reading `ModelForm` behaviour |
| S4 | Database column `crime_crime.password varchar(20)` | created by `manage.py syncdb` from S1 | Must be widened to 128; Django 1.1 has no migrations and `syncdb` never alters an existing table | Reading the model and Django 1.1.4 `syncdb.py:62` |

## B2. Dependency analysis with tools

I used four techniques; pyan and grep are static analysis.

**1. pyan3 2.9.0 – static call/use graph (static).** Run on all Python modules of `crime/` and `main/` (command in the screenshot). Because the code uses Python 2 implicit relative imports (`from models import Crime`), pyan could not resolve names, so I ran it on a scratch copy where only those import lines were rewritten to absolute imports (`from crime.models import Crime`); no other code was changed.

![pyan text output](https://github.com/ELLIOTTSMITHREBORN/malaysiacrime/raw/assignment_bohao/docs/impact-analysis/23065783/b2-1-pyan-text.png)
![pyan call graph](https://github.com/ELLIOTTSMITHREBORN/malaysiacrime/raw/assignment_bohao/docs/impact-analysis/23065783/b2-1-pyan-callgraph.png)

*What it shows:* `Crime` (S1) is used by both form `Meta` classes, `crime.views.show` and `update`, `crime.admin`, `main.views` and the create/update tests. `views.create` uses `CrimeCreateForm` and `views.update` uses `CrimeUpdateForm`; `crime.urls` reaches all three crime views. It also draws an edge from the test methods to `Crime.date`, which is wrong (see B4).

**2. grep – data dependency on the `password` field (static).**

![grep password](https://github.com/ELLIOTTSMITHREBORN/malaysiacrime/raw/assignment_bohao/docs/impact-analysis/23065783/b2-2-grep-password.png)

*What it shows:* where the value is **written** (`forms.py` via `ModelForm.save`, `views.py:58` `crime.password = ""`, `fixtures/crimes.json:11`) and **read** (`forms.py:39`, the four templates that render `form.password`, and `create_tests.py:50`). None of the template, fixture or test lines appear in the call graph.

**3. grep – Find Usages of the SIS classes (static).**

![grep usages](https://github.com/ELLIOTTSMITHREBORN/malaysiacrime/raw/assignment_bohao/docs/impact-analysis/23065783/b2-3-grep-usages.png)

*What it shows:* every module that imports or instantiates `Crime`, `CrimeCreateForm`, `CrimeUpdateForm` or `CrimeAdmin`. It confirms the pyan edges and adds `admin.site.register(Crime, CrimeAdmin)` (`admin.py:10`), which builds an admin form from all model fields.

**4. git log – version history / co-change.**

![git co-change](https://github.com/ELLIOTTSMITHREBORN/malaysiacrime/raw/assignment_bohao/docs/impact-analysis/23065783/b2-4-git-cochange.png)

*What it shows:* the closest past change to ours is adding the `zoom` field on 2009-05-15. One model change (`8750f30`) was followed the same day by changes to `crime/forms.py` and the skeleton templates (`7016e7c`), the tests (`aeaf04a`) and the designer templates (`29feb37`). That is the same ripple path I expect here: model → forms → templates → tests. `templates/main/index.html` also co-changed with `crime/models.py` (the `author` change), but it never uses the password.

**5. AI coding assistant (Claude) – used as an extra tool, not the only one.** An AI assistant helped with this analysis. Below are the items it suggested beyond what pyan and grep showed, each checked by hand against the code or the Django 1.1.4 source; they are marked **[AI]** in the CIS table.

> **Prompt** *(screenshot of the AI chat to be added here)*:
> "You are a software maintenance analyst. Repository: malaysiacrime (Python 2, Django 1.1). Change request: store each crime report's edit password as a salted hash instead of plain text, allow passwords longer than 20 characters, and stop showing the password in the admin site. The starting impact set is crime/models.py (Crime.password), crime/forms.py (CrimeCreateForm, CrimeUpdateForm) and the crime_crime.password column. List every other file, class, function, data file, setting or database object that depends on these and may need to change or be retested, with file path, line, dependency type and reason. Include things a call graph would miss."

| # | AI suggestion | Checked against | Result |
|---|---|---|---|
| 1 | `CrimeAdmin` builds its form from all `Crime` fields, so the admin shows and edits the password in plain text | `crime/admin.py:6-10` (no `exclude`) | Confirmed |
| 2 | Fixture `"password": "123456"` breaks `check_password()`, which splits on `$` | `crime/fixtures/crimes.json:11`, Django 1.1.4 `auth/models.py:44` | Confirmed |
| 3 | `CrimeUpdateForm.save()` writes the typed raw password back over the hash | `crime/forms.py:43-45` (`Meta` only excludes timestamps) | Confirmed |
| 4 | `create_tests.py` asserts the stored password equals the raw one | `crime/tests/create_tests.py:50` | Confirmed |
| 5 | `syncdb` never alters an existing table, so the column and existing rows need a manual change | Django 1.1.4 `syncdb.py:62`; no migrations in 1.1 | Confirmed |
| 6 | `SECRET_KEY` is used to hash the passwords | Django 1.1.4 `get_hexdigest()` uses a random salt only | **Rejected** (false positive) |

## B3. CIS with ripple levels

| Component | Dependency type | Ripple level | How found | Action |
|---|---|---|---|---|
| `crime/models.py` `Crime.password`, new `set_password`/`check_password` | — (SIS) | 0 | CR, grep | **Modify** |
| `crime/forms.py` `CrimeCreateForm` | — (SIS) | 0 | UI trace, grep | **Modify** |
| `crime/forms.py` `CrimeUpdateForm.clean_password` + `Meta` | — (SIS) | 0 | UI trace, grep | **Modify** |
| DB column `crime_crime.password` | — (SIS) | 0 | model reading | **Modify** (ALTER TABLE) |
| `crime/views.py` `create()` | call | 1 | pyan, grep usages | Retest |
| `crime/views.py` `update()` (incl. line 58 `crime.password = ""`) | call + data | 1 | pyan, grep password | Retest (keep line 58) |
| `crime/admin.py` `CrimeAdmin` **[AI]** | data (auto ModelAdmin form over Crime fields) | 1 | grep usages, AI | **Modify** (`exclude = ('password',)`; `readonly_fields` does not exist in Django 1.1) |
| `crime/fixtures/crimes.json` line 11 **[AI]** | data (loaded into the column) | 1 | grep password, AI | **Modify** (store a hashed value) |
| `django.contrib.auth.models.get_hexdigest`/`check_password`, `'django.contrib.auth'` in `INSTALLED_APPS` | configuration (new dependency of the SIS) | 1 | Django 1.1.4 source | Retest (already installed) |
| Existing rows in `crime_crime` **[AI]** | data | 1 | AI | **Modify** (one-off hashing script) |
| `main/views.py` `index()` | data (reads Crime, not password) | 1 | pyan, grep usages | Retest only (likely FPIS) |
| `templates/main/index.html` | co-change | 1 | git log | Retest only (likely FPIS) |
| `settings_default.py` `SECRET_KEY` **[AI]** | configuration | 1 | AI | None (rejected, FPIS) |
| `templates/crime/create.html`, `crime/templates/crime/create.html` | data (`form.password`, `form.password2`) | 2 | grep password | Retest |
| `templates/crime/update.html`, `crime/templates/crime/update.html` | data (`form.password`) | 2 | grep password | Retest |
| `crime/tests/create_tests.py` `test_post_create` (line 50) **[AI]** | call (POST /create/) + data | 2 | grep, pyan, AI | **Modify** (assert hash, not raw) |
| `crime/tests/update_tests.py` `test_post_update`, `test_post_update_password_unmatch` | call (POST /update/1/) + data (fixture) | 2 | grep, pyan | Retest |
| `crime/tests/show_tests.py`, `crime/urls.py` | data (fixture) / call | 2 | grep, pyan | Retest |

**Ripple graph** (arrows point from a component to what it depends on; red = modify, blue = retest, grey dashed = likely false positive, orange = possible missing item):

![ripple graph](https://github.com/ELLIOTTSMITHREBORN/malaysiacrime/raw/assignment_bohao/docs/impact-analysis/23065783/b3-ripple-graph.png)

## B4. Check the estimate

**Hand trace, SIS → level 2:**
1. **Level 0:** `crime/models.py:17` `password = models.CharField(max_length=20)`; the change stores a hash here.
2. **Level 1:** `crime/forms.py:37-41` `CrimeUpdateForm.clean_password()` reads `self.instance.password` (line 39) and compares it with the typed text using `!=`. With a hash stored, this comparison is always false, so it must call `check_password()`.
3. **Level 2:** `crime/views.py:46-56` `update()` builds `CrimeUpdateForm(request.POST, instance=crime)` (line 53) and calls `form.is_valid()` (line 54), which runs `clean_password()`. On success, `form.save()` (line 55) writes every model field in the form, including `password`, so the typed raw password would overwrite the hash. `update()` itself does not need new code, but its result changes, so it must be retested; this is also why `Meta` in S3 must stop saving `password`.
4. Continuing one step: `crime/tests/update_tests.py:42` posts to `/update/1/` with the fixture row, whose stored password is `"123456"`. Django 1.1.4's `check_password()` does `enc_password.split('$')` (`auth/models.py:44`, screenshot below), which raises `ValueError` on a plain value, so the fixture must hold a hashed value.

![Django 1.1.4 source](https://github.com/ELLIOTTSMITHREBORN/malaysiacrime/raw/assignment_bohao/docs/impact-analysis/23065783/b4-django114-source.png)

**Likely false positives (FPIS):**
- `main/views.py index()` and `templates/main/index.html`: pyan, grep and git co-change all link them to `Crime`, but they only read `headline`, `date`, `location`, `lat`, `lng` and `author` (`index.html:24-55`), never `password`.
- The pyan edge from the four test methods to `Crime.date`: it is the name `date` from `datetime`, not the model field; pyan matched by name.
- `SECRET_KEY` (suggested by the AI): `get_hexdigest()` uses a random salt and `sha1`, not the secret key.

**Possible missing items (DIS):**
- **Existing data outside the code:** real `crime_crime` rows, database backups and any `dumpdata` JSON files keep plain-text passwords; none of them is in the repository, so no code tool can find them.
- **Widget configuration:** Django 1.1's `PasswordInput` has `render_value=True` by default (`forms/widgets.py:230`). `views.py:58` blanks the password before showing the update form, so it is never written into the HTML. If someone "cleans up" that line, the hash would be rendered into the page. No tool flagged this link; I found it by reading the framework.
- **Template help text:** `templates/crime/create.html:101` tells users the password is for editing later; it may need wording about the new length limit.

## B5. Effort, risk and tool reflection

**Size:** 7 items to modify (models, 2 form classes, admin, fixture, `create_tests.py`, DB column + hashing script) and about 11 to retest (2 views, 4 templates, update and show tests, URLs, the home-page view and template). Roughly one day including writing the data script and running the 9 existing tests.

**Risk: medium.** The code change is small and the create/update flows already have tests. But it changes how edits are authorised, and it needs a manual database change: if the column is not widened or existing rows are not hashed, every existing report becomes impossible to edit (or raises `ValueError`), and there is no migration tool in Django 1.1 to do it safely.

| Tool | Strength | Limitation |
|---|---|---|
| pyan3 (static call/use graph) | Automatic, gives every use with file and line, and a graph for the whole app | Matches names, not types: Python 2 implicit relative imports were unresolved until I rewrote them, and it made a false edge to `Crime.date`; it cannot see templates, fixtures or the database |
| grep (data dependency / Find Usages) | Finds every read and write of `password`, including templates, JSON fixtures and tests | Pure text: matches strings like `"Terrible Crime"`, and misses implicit framework links such as the admin form and `ModelForm.save()` |
| git log co-change | Shows how a similar change (the `zoom` field) really rippled in this project | Only 45 commits, all from 2009, and the author split one change into several commits, so they must be grouped by day; it also points at files that changed together by chance |
| AI coding assistant | Found framework-level dependencies the other tools missed (admin auto-form, `ModelForm.save`, `syncdb`) | One of six suggestions was wrong (`SECRET_KEY`), so every item had to be checked against the code and the Django source |
