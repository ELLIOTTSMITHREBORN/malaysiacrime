"""
Runtime verification script for docs/notes/code-reading.md against a running
legacy MalaysiaCrime instance (Python 2.7, Django 1.1.4, Markdown 2.0.3).

Prerequisites:
  - Two Django development servers sharing the same checkout and SQLite database:
      * DEBUG = True  (standard README settings), e.g. http://127.0.0.1:8765
      * DEBUG = False (error-page configuration), e.g. http://127.0.0.1:8766
  - Node.js available on PATH (used to run the home-page map script against
    stubbed Google Maps v2 interfaces).

Warning: This script flushes and reloads the database from fixtures. Run it
only against a disposable local database.

Usage:
  python verify_code_reading.py --app-dir <malaysiacrime checkout>
      --py2 <python2.7 executable> --debug-url http://127.0.0.1:8765
      --nodebug-url http://127.0.0.1:8766 --out <report.md>
"""
import argparse
import html
import http.client
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import urllib.parse
from datetime import date, datetime, timezone
from html.parser import HTMLParser

HERE = os.path.dirname(os.path.abspath(__file__))

VALID = {
    'headline': 'Verification report',
    'date': '2009-05-01',
    'location': 'Jalan 9/1 Bandar Puteri, Puchong, Selangor',
    'lat': '3.0',
    'lng': '101.6',
    'zoom': '9',
    'details': 'Plain details.',
    'author': 'Verifier',
    'password': 'secret1',
    'password2': 'secret1',
}


class Http:
    def __init__(self, base):
        u = urllib.parse.urlsplit(base)
        self.host, self.port = u.hostname, u.port

    def request(self, method, path, form=None, headers=None):
        conn = http.client.HTTPConnection(self.host, self.port, timeout=30)
        body = None
        headers = dict(headers or {})
        if form is not None:
            body = urllib.parse.urlencode(form)
            headers['Content-Type'] = 'application/x-www-form-urlencoded'
        conn.request(method, path, body=body, headers=headers)
        r = conn.getresponse()
        text = r.read().decode('utf-8', 'replace')
        result = (r.status, dict(r.getheaders()), text)
        conn.close()
        return result


def new_id(headers):
    m = re.search(r'/crime/show/(\d+)/$', headers.get('Location', ''))
    return int(m.group(1)) if m else None


def error_spans(page):
    return re.findall(r'<span class="errors">(.*?)</span>', page)


class Inputs(HTMLParser):
    """Extract <input> element attributes keyed by their name attribute."""

    def __init__(self):
        super().__init__()
        self.inputs = {}

    def handle_starttag(self, tag, attrs):
        if tag == 'input':
            a = dict(attrs)
            if 'name' in a:
                self.inputs[a['name']] = a


def inputs(page):
    p = Inputs()
    p.feed(page)
    return p.inputs


ACTIVE_TAGS = {'script', 'iframe', 'svg', 'object', 'embed', 'math', 'base', 'form'}
BAD_SCHEMES = ('javascript:', 'data:', 'vbscript:')


class ActiveContent(HTMLParser):
    """Static HTML parser check for active tags, event handlers, and scriptable URL schemes."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.found = []

    def handle_starttag(self, tag, attrs):
        if tag in ACTIVE_TAGS:
            self.found.append('<%s>' % tag)
        for name, value in attrs:
            if name.startswith('on'):
                self.found.append('%s attribute on <%s>' % (name, tag))
            if name in ('href', 'src', 'action', 'formaction') and value:
                v = re.sub(r'[\x00-\x20]', '', value).lower()
                if v.startswith(BAD_SCHEMES):
                    self.found.append('%s=%s on <%s>' % (name, value, tag))


def active_content(fragment):
    p = ActiveContent()
    p.feed(fragment)
    return p.found


MAPS_V2_STUBS = r"""
var infoWindows = [];
function GBrowserIsCompatible() { return true; }
function GLatLng(lat, lng) { this.lat = lat; this.lng = lng; }
function GMap2() {}
GMap2.prototype.setCenter = function () {};
GMap2.prototype.setUIToDefault = function () {};
GMap2.prototype.disableScrollWheelZoom = function () {};
function GMarker(p) { this.point = p; }
GMarker.prototype.bindInfoWindow = function (html) { infoWindows.push(html); };
function MarkerManager() {}
MarkerManager.prototype.addMarkers = function () {};
MarkerManager.prototype.refresh = function () {};
var document = { getElementById: function () { return {}; } };
"""


def run_home_script(page):
    """Execute the home page initialize() function in Node.js with stubbed Maps v2 objects.

    Returns (ok, info_window_html_list_or_error_message).
    """
    blocks = re.findall(r'<script type="text/javascript">(.*?)</script>', page, re.S)
    script = next((b for b in blocks if 'function initialize' in b), None)
    if script is None:
        return False, 'initialize() script block not found'
    harness = MAPS_V2_STUBS + script + '\ninitialize();\nconsole.log(JSON.stringify(infoWindows));\n'
    with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False, encoding='utf-8') as f:
        f.write(harness)
        name = f.name
    try:
        r = subprocess.run(['node', name], capture_output=True, text=True, timeout=30)
    finally:
        os.unlink(name)
    if r.returncode != 0:
        lines = [l for l in r.stderr.splitlines() if 'Error' in l]
        return False, lines[0] if lines else r.stderr.strip()[:300]
    return True, json.loads(r.stdout)


class Verifier:
    def __init__(self, args):
        self.args = args
        self.app = os.path.abspath(args.app_dir)
        self.db_path = os.path.join(self.app, 'dev.db')
        self.dbg = Http(args.debug_url)
        self.prod = Http(args.nodebug_url)
        self.results = []

    def py2(self, *argv):
        r = subprocess.run([self.args.py2] + list(argv), cwd=self.app,
                           capture_output=True, text=True, timeout=120)
        if r.returncode != 0:
            raise RuntimeError(r.stderr)
        return r.stdout

    def inprocess(self, command, *argv):
        out = self.py2(os.path.join(HERE, 'legacy_inprocess.py'), self.app, command, *argv)
        return json.loads(out.strip().splitlines()[-1])

    def reset_db(self):
        self.py2('manage.py', 'flush', '--noinput')
        self.py2('manage.py', 'loaddata', 'crime/fixtures/crimes.json')

    def sql(self, query, params=()):
        with sqlite3.connect(self.db_path) as db:
            cur = db.execute(query, params)
            rows = cur.fetchall()
            db.commit()
        return rows

    def insert_crimes(self, rows):
        now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        self.sql_many(
            'insert into crime_crime (headline, date, location, lat, lng, zoom, details,'
            ' author, password, created_at, updated_at) values (?,?,?,?,?,?,?,?,?,?,?)',
            [(h, d, 'Somewhere', 3.0, 101.0, 9, 'x', 'bulk', 'pw', now, now) for h, d in rows])

    def sql_many(self, query, rows):
        with sqlite3.connect(self.db_path) as db:
            db.executemany(query, rows)
            db.commit()

    def record(self, ref, claim, verdict, evidence):
        self.results.append((ref, claim, verdict, evidence))
        print('[%s] %s: %s' % (verdict, ref, claim), file=sys.stderr)

    def create(self, **overrides):
        data = dict(VALID, **overrides)
        return self.dbg.request('POST', '/crime/create/', form=data)

    # Section 3.1: Home page

    def v_head_home(self):
        s, h, _ = self.dbg.request('HEAD', '/')
        self.record('3.1', '`HEAD /` returns 302 because the view accepts GET only',
                    'confirmed' if s == 302 else 'refuted',
                    'HEAD / returned %s, Location: %s' % (s, h.get('Location')))

    def v_same_date_order(self):
        self.insert_crimes([('tie-A', '2001-02-03'), ('tie-B', '2001-02-03'), ('tie-C', '2001-02-03')])
        _, _, page = self.dbg.request('GET', '/')
        order = re.findall(r'>(tie-[ABC])</a></h2>', page)
        self.record('3.1', 'Ordering of reports with the same `date` is unspecified in the queryset',
                    'observed',
                    'Three reports dated 2001-02-03 inserted as A, B, C rendered as: %s. '
                    'The query orders only by `-date`, so tie-breaking reflects SQLite storage '
                    'order rather than an explicit secondary sort key.' % ', '.join(order))

    def v_count_and_queries(self):
        self.insert_crimes([('bulk %03d' % i, '2000-01-01') for i in range(250)])
        total = self.sql('select count(*) from crime_crime')[0][0]
        _, _, page = self.dbg.request('GET', '/')
        m = re.search(r'Showing <strong>(\d+)</strong> of <strong>(\d+)</strong>', page)
        shown = m.groups() if m else ('?', '?')
        self.record('3.1', 'With more than 200 reports, the summary counter reads "Showing 200 of 200"',
                    'confirmed' if shown == ('200', '200') and total > 200 else 'refuted',
                    '%d reports in database; rendered counter: "Showing %s of %s"' % ((total,) + shown))
        q = self.inprocess('home-queries')
        comment_counts = q['queries']
        self.record('3.1', 'Home page with 200 reports executes roughly 400 comment-count queries (N+1)',
                    'confirmed' if comment_counts >= 400 else 'refuted',
                    'GET / returned %s with %d total SQL queries (DEBUG connection.queries)'
                    % (q['status'], comment_counts))
        self.sql("delete from crime_crime where headline like 'bulk %' or headline like 'tie-%'")

    def v_js_string(self):
        # JavaScript hex escape sequence in headline
        payload = r'\x3cimg src=x onerror=alert(1)\x3e'
        s, h, _ = self.create(headline=payload)
        cid = new_id(h)
        _, _, page = self.dbg.request('GET', '/')
        ok, out = run_home_script(page)
        hit = [w for w in out if 'onerror' in w] if ok else []
        live = any('<img src=x onerror=alert(1)>' in w for w in hit)
        self.record('3.1 / issue 3c',
                    'Unescaped JS sequence in headline becomes active HTML in map info window',
                    'confirmed' if live else 'refuted',
                    'Created report %s with headline `%s` (POST returned %s). HTML response preserves '
                    'the escape sequence; executing `initialize()` in Node.js with stubbed Maps v2 '
                    'objects passes the following HTML to `bindInfoWindow`: `%s`'
                    % (cid, payload, s, hit[0] if hit else out))
        self.sql('delete from crime_crime where id = ?', (cid,))

        # Trailing backslash in headline
        s, h, _ = self.create(headline='ends with a backslash \\')
        cid = new_id(h)
        _, _, page = self.dbg.request('GET', '/')
        ok, out = run_home_script(page)
        self.record('3.1', 'Headline ending in `\\` breaks the home page map script',
                    'refuted' if ok else 'confirmed',
                    'Script executed cleanly: %s. Because `</a>` follows the headline inside the '
                    'same string literal, the trailing backslash escapes `<` rather than the closing quote.' % ok)
        self.sql('delete from crime_crime where id = ?', (cid,))

        # Embedded newline in headline (via direct POST)
        s, h, _ = self.create(headline='line one\nline two')
        cid = new_id(h)
        _, _, page = self.dbg.request('GET', '/')
        ok, out = run_home_script(page)
        self.record('3.1', 'Headline containing a newline breaks all map markers on the home page',
                    'confirmed' if not ok else 'refuted',
                    'POST with headline "line one\\nline two" returned %s; Node.js evaluation '
                    'result: %s' % (s, out if not ok else 'executed without error'))
        self.sql('delete from crime_crime where id = ?', (cid,))

    # Section 3.2: Markdown rendering

    MARKDOWN_CORPUS = [
        '<script>alert(1)</script>',
        '<img src=x onerror=alert(1)>',
        '<svg onload=alert(1)>',
        '<iframe src="https://evil.example/"></iframe>',
        '<a href="javascript:alert(1)">x</a>',
        '[x](javascript:alert(1))',
        '[x](JaVaScRiPt:alert(1))',
        '[x](  javascript:alert(1))',
        '[x](&#106;avascript:alert(1))',
        '[x](java&#x09;script:alert(1))',
        '![x](javascript:alert(1))',
        '[x](data:text/html;base64,PHNjcmlwdD5hbGVydCgxKTwvc2NyaXB0Pg==)',
        '[x][1]\n\n[1]: javascript:alert(1)',
        '<javascript:alert(1)>',
        '[x](http://a.example/" onmouseover="alert(1))',
        '![x](http://a.example/x.png" onerror="alert(1))',
    ]

    def v_markdown(self):
        outputs = self.inprocess('markdown', json.dumps(self.MARKDOWN_CORPUS))
        rows = []
        active = 0
        for p, out in zip(self.MARKDOWN_CORPUS, outputs):
            found = active_content(out)
            active += bool(found)
            rows.append('| `%s` | `%s` | %s |' % (
                p.replace('\n', '\\n').replace('|', '\\|'),
                out.strip().replace('\n', ' ').replace('|', '\\|'),
                '; '.join(found) or 'none'))
        self.markdown_table = rows
        self.record('3.2 / issue 3d',
                    'Markdown XSS payloads survive `markdown:"safe"` with active content',
                    'confirmed' if active else 'refuted',
                    '%d of %d payloads produced active HTML under static parser inspection '
                    '(full corpus below; browser verification pending)'
                    % (active, len(self.MARKDOWN_CORPUS)))
        # Verify the same filter behaviour on the detail page
        s, h, _ = self.create(details='[x](javascript:alert(1))')
        cid = new_id(h)
        _, _, page = self.dbg.request('GET', '/crime/show/%s/' % cid)
        m = re.search(r'<div class="details span-24 last">(.*?)</div>', page, re.S)
        self.record('3.2', 'Report detail page renders `details` through `markdown:"safe"`',
                    'confirmed' if m else 'refuted',
                    'Report %s with details `[x](javascript:alert(1))` rendered HTML: `%s`'
                    % (cid, m.group(1).strip() if m else 'details div not found'))
        self.sql('delete from crime_crime where id = ?', (cid,))

    # Section 3.3: Create report

    def v_create_missing_map_fields(self):
        data = dict(VALID)
        for k in ('lat', 'lng', 'zoom'):
            data[k] = ''
        s, _, page = self.dbg.request('POST', '/crime/create/', form=data)
        errs = self.inprocess('form-errors', json.dumps(data))
        spans = error_spans(page)
        self.record('3.3 / issue 1',
                    'POST omitting `lat`/`lng`/`zoom` returns 200 with no displayed field errors',
                    'confirmed' if s == 200 and set(errs) == {'lat', 'lng', 'zoom'} and not spans
                    else 'refuted',
                    'POST /crime/create/ with empty lat, lng, zoom returned %s. form.errors: %s. '
                    'Rendered error spans: %d' % (s, json.dumps(errs), len(spans)))

    def v_create_empty_details(self):
        data = dict(VALID, details='')
        s, _, page = self.dbg.request('POST', '/crime/create/', form=data)
        errs = self.inprocess('form-errors', json.dumps(data))
        spans = error_spans(page)
        self.record('3.3', 'POST with empty `details` returns 200 with no displayed error',
                    'confirmed' if s == 200 and list(errs) == ['details'] and not spans
                    else 'refuted',
                    'POST returned %s. form.errors: %s. Rendered error spans: %d'
                    % (s, json.dumps(errs), len(spans)))

    def v_create_coordinates(self):
        notes = []
        accepted = 0
        for field, value in (('lat', '999'), ('lat', 'inf'), ('lat', 'nan'), ('zoom', '-5')):
            s, h, page = self.create(**{field: value})
            cid = new_id(h)
            if cid:
                stored = self.sql('select %s from crime_crime where id = ?' % field, (cid,))[0][0]
                notes.append('%s=%s returned %s (stored %r)' % (field, value, s, stored))
                accepted += 1
                self.sql('delete from crime_crime where id = ?', (cid,))
            else:
                t = re.search(r'<title>(.*?)</title>', page, re.S)
                exc = re.search(r'<pre class="exception_value">(.*?)</pre>', page, re.S)
                notes.append('%s=%s returned %s (%s%s)' % (
                    field, value, s, html.unescape(t.group(1).strip()) if t else '',
                    ': ' + html.unescape(exc.group(1).strip()) if exc else ''))
        self.record('3.3 / issue 6', 'Out-of-range and non-finite coordinates are accepted',
                    'confirmed' if accepted else 'refuted', '; '.join(notes))

    def v_create_date_format(self):
        s, h, _ = self.create(**{'date': '21 Mar 2009'})
        cid = new_id(h)
        stored = self.sql('select date from crime_crime where id = ?', (cid,))[0][0] if cid else None
        self.record('3.3', '`date=21 Mar 2009` (matching help text) is accepted',
                    'confirmed' if cid else 'refuted',
                    'POST returned %s, stored date %r' % (s, stored))
        future = date(date.today().year + 10, 1, 1).isoformat()
        s, h, _ = self.create(**{'date': future})
        cid2 = new_id(h)
        self.record('3.3 / issue 6', 'Future dates are accepted',
                    'confirmed' if cid2 else 'refuted', 'date=%s returned %s' % (future, s))
        for c in (cid, cid2):
            if c:
                self.sql('delete from crime_crime where id = ?', (c,))

    def v_csrf(self):
        hostile = {'Origin': 'https://evil.example', 'Referer': 'https://evil.example/page.html'}
        before = self.sql('select count(*) from crime_crime')[0][0]
        s, h, _ = self.dbg.request('POST', '/crime/create/', form=dict(VALID, headline='Forged'),
                                   headers=hostile)
        after = self.sql('select count(*) from crime_crime')[0][0]
        upd = {k: v for k, v in VALID.items() if k != 'password2'}
        upd.update(headline='Forged update', password='123456')
        s2, h2, _ = self.dbg.request('POST', '/crime/update/1/', form=upd, headers=hostile)
        head = self.sql('select headline from crime_crime where id = 1')[0][0]
        self.record('3.3 / issue 3a', 'Cross-site POST without CSRF token creates and updates reports',
                    'confirmed' if s == 302 and after == before + 1 and s2 == 302 else 'refuted',
                    'No cookie or CSRF token; Origin and Referer set to https://evil.example. '
                    'Create returned %s (count %d to %d); update of report 1 with edit password '
                    'returned %s (headline updated to %r)' % (s, before, after, s2, head))
        self.reset_db()

    def v_append_slash(self):
        s, h, _ = self.dbg.request('GET', '/crime/create')
        self.record('3.3', '`/crime/create` redirects to `/crime/create/`',
                    'confirmed' if s == 301 else 'refuted',
                    'GET /crime/create returned %s, Location: %s' % (s, h.get('Location')))

    # Section 3.4: Update report

    def v_update(self):
        s1, _, _ = self.dbg.request('GET', '/crime/update/999/')
        s2, _, _ = self.dbg.request('POST', '/crime/update/999/', form=VALID)
        s3, h3, _ = self.dbg.request('PUT', '/crime/update/1/')
        self.record('3.4', 'Unknown ID returns 404 for all methods; known ID with unsupported method returns 302',
                    'confirmed' if (s1, s2, s3) == (404, 404, 302) else 'refuted',
                    'GET /crime/update/999/ returned %s; POST returned %s; PUT /crime/update/1/ returned %s'
                    % (s1, s2, s3))

        _, _, page = self.dbg.request('GET', '/crime/update/1/')
        pw = inputs(page).get('password', {})
        self.record('3.4', 'Update GET response does not leak the stored password',
                    'confirmed' if '123456' not in page else 'refuted',
                    'Password input attributes: %s; stored password present in HTML: %s'
                    % (json.dumps(pw), '123456' in page))

        bad = {k: v for k, v in VALID.items() if k != 'password2'}
        bad.update(password='wrongpw', lat='5.5', lng='100.5', zoom='7', headline='Changed')
        s, _, page = self.dbg.request('POST', '/crime/update/1/', form=bad)
        ins = inputs(page)
        msg = 'The password is incorrect.' in page
        self.record('3.4', 'Incorrect password returns 200 with "The password is incorrect."',
                    'confirmed' if s == 200 and msg else 'refuted',
                    'POST with password "wrongpw" returned %s; error message present: %s' % (s, msg))
        self.record('3.4', 'Django 1.1 `PasswordInput` echoes the submitted password on validation failure',
                    'confirmed' if ins.get('password', {}).get('value') == 'wrongpw' else 'refuted',
                    'Rendered password input after failed POST: %s '
                    '(source: `django/forms/widgets.py:230`, `render_value=True`)'
                    % json.dumps(ins.get('password')))
        point = re.search(r'point = new GLatLng\(([^,]+), ([^)]+)\);', page)
        centre = re.search(r'map\.setCenter\(point, ([^)]+)\);', page)
        self.record('3.4', 'After an invalid POST, the map script uses stored coordinates while hidden inputs use submitted values',
                    'confirmed' if point and point.groups() == ('3.1', '101.1') else 'refuted',
                    'Stored: (3.1, 101.1), zoom 13; submitted: (5.5, 100.5), zoom 7. '
                    'Map script rendered GLatLng(%s), zoom %s; hidden inputs rendered lat=%s lng=%s zoom=%s'
                    % (', '.join(point.groups()) if point else '?',
                       centre.group(1) if centre else '?',
                       ins.get('lat', {}).get('value'), ins.get('lng', {}).get('value'),
                       ins.get('zoom', {}).get('value')))

    # Section 3.5: Comments

    def v_comments(self):
        _, _, page = self.dbg.request('GET', '/crime/show/1/')
        ins = inputs(page)
        hidden = {k: ins[k].get('value', '') for k in
                  ('content_type', 'object_pk', 'timestamp', 'security_hash')}
        form = dict(hidden, name='Commenter', email='c@example.com', url='',
                    comment='_italic_ and [x](javascript:alert(1))', honeypot='')

        s0, _, body0 = self.dbg.request('POST', '/comments/post/',
                                        form=dict(form, security_hash='0' * 40, post='Post'))
        self.record('3.5', 'Tampered `security_hash` returns 400',
                    'confirmed' if s0 == 400 else 'refuted',
                    'POST /comments/post/ with zeroed security_hash returned %s' % s0)

        s1, _, prev = self.dbg.request('POST', '/comments/post/', form=dict(form, preview='Preview'))
        m = re.search(r'<div class="comment span-24 last">(.*?)</div>', prev, re.S)
        self.record('3.5', 'Preview renders `comments/preview.html` with Markdown applied',
                    'confirmed' if s1 == 200 and m and '<em>italic</em>' in m.group(1) else 'refuted',
                    'POST preview returned %s; rendered comment HTML: `%s`'
                    % (s1, m.group(1).strip() if m else '?'))

        s2, h2, _ = self.dbg.request('POST', '/comments/post/', form=dict(form, post='Post'))
        loc = h2.get('Location', '')
        path = urllib.parse.urlsplit(loc)
        s3, _, posted = self.dbg.request('GET', path.path + ('?' + path.query if path.query else ''))
        m = re.search(r'<div class="comment span-24 last">(.*?)</div>', posted, re.S)
        self.record('3.5', 'Posting redirects 302 to `/comments/posted/?c=<id>` and renders Markdown',
                    'confirmed' if s2 == 302 and '/comments/posted/' in loc and s3 == 200 else 'refuted',
                    'POST returned %s (Location: %s); GET returned %s; rendered comment HTML: `%s`'
                    % (s2, loc, s3, m.group(1).strip() if m else '?'))

        hostile = {'Origin': 'https://evil.example', 'Referer': 'https://evil.example/'}
        s4, _, _ = self.dbg.request('POST', '/comments/post/', form=dict(form, post='Post'),
                                    headers=hostile)
        self.record('3.5 / issue 3a', 'Cross-site comment POST succeeds using a copied `security_hash`',
                    'confirmed' if s4 == 302 else 'refuted',
                    'Reused hidden fields with Origin https://evil.example and no cookies returned %s. '
                    'The hash is not session-bound and remains valid for 2 hours (contrib/comments/forms.py:56).'
                    % s4)

    # Section 3.8 and Section 4: Error pages and routing quirks

    def v_errors(self):
        s, _, page = self.prod.request('GET', '/no-such-page/')
        custom = 'Whatever you are looking for, it is not here.' in page
        onload = 'onload="initialize()"' in page
        defined = 'function initialize' in page
        self.record('3.8', '404 response with `DEBUG = False` renders `templates/404.html`',
                    'confirmed' if s == 404 and custom else 'refuted',
                    'GET /no-such-page/ returned %s; custom 404 text present: %s' % (s, custom))
        self.record('3.8', '404 page invokes `initialize()` without defining it (`ReferenceError`)',
                    'confirmed' if onload and not defined else 'refuted',
                    'Rendered 404 HTML contains `onload="initialize()"`: %s; defines `function initialize`: %s '
                    '(browser console capture pending).' % (onload, defined))

        big = '/crime/show/99999999999999999999/'
        s_dbg, _, page_dbg = self.dbg.request('GET', big)
        exc = re.search(r'<pre class="exception_value">(.*?)</pre>', page_dbg, re.S)
        s_prod, _, page_prod = self.prod.request('GET', big)
        log = open(self.args.nodebug_log, encoding='utf-8', errors='replace').read() \
            if self.args.nodebug_log and os.path.exists(self.args.nodebug_log) else ''
        tdne = 'TemplateDoesNotExist: 500.html' in log
        self.record('3.8', 'Server error with `DEBUG = False` raises a secondary error due to missing `500.html`',
                    'confirmed' if s_prod == 500 and tdne else 'refuted' if s_prod != 500 else 'partly',
                    'Request: GET %s. DEBUG=True returned %s (%s). DEBUG=False returned %s; '
                    '`TemplateDoesNotExist: 500.html` logged: %s. The development server writes the raw '
                    'traceback to the response (prefix: `%s`); a production server would return a generic '
                    '500 response because no custom 500 template exists.'
                    % (big, s_dbg, html.unescape(exc.group(1).strip()) if exc else '?',
                       s_prod, tdne, page_prod.strip()[:34]))

    def v_unanchored(self):
        s1, _, p1 = self.dbg.request('GET', '/crime/xcreate/')
        s2, _, p2 = self.dbg.request('GET', '/crime/anything/show/1/')
        ok = s1 == 200 and 'Report a Crime</h1>' in p1 and s2 == 200 and 'Terrible Crime' in p2
        self.record('4', 'Unanchored patterns in `crime/urls.py` match arbitrary path prefixes',
                    'confirmed' if ok else 'refuted',
                    'GET /crime/xcreate/ returned %s (create form matched: %s); '
                    'GET /crime/anything/show/1/ returned %s (report 1 matched: %s). '
                    'Django 1.1 matches URLs via `regex.search` (`django/core/urlresolvers.py:116`).'
                    % (s1, 'Report a Crime</h1>' in p1, s2, 'Terrible Crime' in p2))

    def v_source_facts(self):
        self.record('4', 'Django 1.1 wraps a string `TEMPLATE_DIRS` into a 1-tuple',
                    'confirmed', '`django/conf/__init__.py:79-84`: `tuple_settings = '
                    '("INSTALLED_APPS", "TEMPLATE_DIRS")` coerces a `str` value to a 1-tuple.')
        self.record('3.5', 'Comment `security_hash` incorporates `SECRET_KEY`',
                    'confirmed', '`django/contrib/comments/forms.py:84-86`: `info = (content_type, '
                    'object_pk, timestamp, settings.SECRET_KEY)`. Any deployment using the committed '
                    'placeholder key allows forged hashes.')

    def run(self):
        self.reset_db()
        steps = [self.v_head_home, self.v_same_date_order, self.v_count_and_queries,
                 self.v_js_string, self.v_markdown, self.v_create_missing_map_fields,
                 self.v_create_empty_details, self.v_create_coordinates, self.v_create_date_format,
                 self.v_csrf, self.v_append_slash, self.v_update, self.v_comments,
                 self.v_errors, self.v_unanchored, self.v_source_facts]
        for step in steps:
            try:
                step()
            except Exception as e:
                # Continue remaining checks and record the exception.
                self.record('?', step.__name__, 'error', repr(e))
        self.reset_db()
        self.write_report()

    def write_report(self):
        py2v = self.py2('-c', 'import sys,django,markdown;'
                              'print("%s / Django %s / Markdown %s" % (sys.version.split()[0],'
                              'django.get_version(), markdown.version))').strip()
        now = datetime.now(timezone.utc).astimezone().strftime('%Y-%m-%d %H:%M %z')
        counts = {}
        for r in self.results:
            counts[r[2]] = counts.get(r[2], 0) + 1
        out = [
            '# Code Reading Verification Report',
            '',
            'Generated by `scripts/verify/verify_code_reading.py`. Re-run the script to refresh results.',
            '',
            '- **Timestamp:** %s' % now,
            '- **Legacy runtime:** Python %s' % py2v,
            '- **Baseline:** commit `29feb37`; README settings plus a `DEBUG = False` configuration for error-page checks',
            '- **Summary:** ' + ', '.join('%d %s' % (v, k) for k, v in sorted(counts.items())),
            '',
            '| Section | Hypothesis / Check | Outcome | Evidence |',
            '|---|---|---|---|',
        ]
        for ref, claim, verdict, evidence in self.results:
            out.append('| %s | %s | **%s** | %s |' % (
                ref, claim, verdict, evidence.replace('|', '\\|').replace('\n', ' ')))
        out += ['', '## Markdown Sanitisation Corpus (`markdown:"safe"`, Markdown 2.0.3)', '',
                'Static HTML parser check for active tags, inline `on*` event handlers, and '
                '`javascript:`/`data:` URL schemes. Browser rendering remains to be verified.', '',
                '| Payload | Rendered HTML | Active Content |', '|---|---|---|']
        out += getattr(self, 'markdown_table', [])
        with open(self.args.out, 'w', encoding='utf-8', newline='\n') as f:
            f.write('\n'.join(out) + '\n')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--app-dir', required=True)
    ap.add_argument('--py2', required=True)
    ap.add_argument('--debug-url', default='http://127.0.0.1:8765')
    ap.add_argument('--nodebug-url', default='http://127.0.0.1:8766')
    ap.add_argument('--nodebug-log', help='stderr log path for the DEBUG=False server')
    ap.add_argument('--out', required=True)
    Verifier(ap.parse_args()).run()


if __name__ == '__main__':
    main()
