"""
Spike: compare the show page of the 2009 app (Django 1.1) with the Django 5.2
port, scenario by scenario.

Usage:
  python compare_show.py --legacy http://127.0.0.1:8765 --modern http://127.0.0.1:8785
      --verify <path to verify_code_reading.py> --py2 <python2.7> --legacy-app <dir>
      --modern-python <venv python> --modern-app <modern dir>

Both apps must hold the same data: the crimes.json fixture and nothing else.
"""
import argparse
import html
import http.cookiejar
import importlib.util
import json
import re
import subprocess
import urllib.error
import urllib.parse
import urllib.request

FORMATTING = [
    '_italic_',
    '__bold__',
    '![picture name](http://example.com/pic.jpg)',
    '[link name](http://example.com/link.html)',
    'line one\nline two',
    '* one\n* two',
    '# Heading',
    'a < b & c',
]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def client():
    jar = http.cookiejar.CookieJar()
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar), NoRedirect)


def fetch(opener, base, path, method='GET', data=None):
    body = urllib.parse.urlencode(data).encode() if data is not None else None
    req = urllib.request.Request(base + path, data=body, method=method)
    try:
        r = opener.open(req)
        return r.status, r.headers.get('Location', ''), r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get('Location', ''), e.read().decode('utf-8', 'replace')


def norm(s):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', s))).strip()


def parts(page):
    def grab(pattern, raw=False):
        m = re.search(pattern, page, re.S)
        return (m.group(1).strip() if raw else norm(m.group(1))) if m else None
    return {
        'title': grab(r'<title>(.*?)</title>'),
        'headline': grab(r'<div class="headline span-24 last"><h1>(.*?)</h1>'),
        'subline': grab(r'<div class="subline span-24 last">(.*?)</div>'),
        'details html': grab(r'<div class="details span-24 last">(.*?)</div>', raw=True),
        'update link': grab(r'<div class="update span-24 last">\s*<a href="([^"]*)"', raw=True),
        'map point': grab(r'point = new GLatLng\(([^)]*)\)', raw=True),
        'map zoom': grab(r'map\.setCenter\(point, ([^)]*)\)', raw=True),
        'stylesheet href': grab(r'<link href="([^"]*)" rel="stylesheet"', raw=True),
        'comment form action': grab(r'<form action="([^"]*)" method="post">', raw=True),
        'comment form fields': ' '.join(sorted(set(re.findall(r'name="(\w+)"', page)) - {'csrfmiddlewaretoken'})),
        'csrf token in form': str('csrfmiddlewaretoken' in page),
        'comment count line': grab(r'(// \d+ comments?)'),
        'comments html': ' || '.join(m.strip() for m in re.findall(
            r'<div class="comment span-24 last">(.*?)</div>', page, re.S)) or None,
    }


def form_fields(page):
    f = {m.group(1): m.group(2) for m in re.finditer(r"name=['\"](\w+)['\"] value=['\"]([^'\"]*)['\"]", page)}
    f.pop('post', None)
    f.pop('preview', None)
    return f


def markdown_outputs(args, payloads):
    legacy = json.loads(subprocess.run(
        [args.py2, args.legacy_helper, args.legacy_app, 'markdown', json.dumps(payloads)],
        capture_output=True, text=True, check=True, cwd=args.legacy_app).stdout.strip().splitlines()[-1])
    code = ('import json,sys;from django.template import Template,Context;'
            't=Template(\'{% load markup %}{{ v|markdown:"safe" }}\');'
            'print(json.dumps([t.render(Context({"v":p})) for p in json.loads(sys.stdin.read())]))')
    modern = json.loads(subprocess.run(
        [args.modern_python, 'manage.py', 'shell', '-c', code], input=json.dumps(payloads),
        capture_output=True, text=True, check=True, cwd=args.modern_app).stdout.strip().splitlines()[-1])
    return legacy, modern


def main():
    ap = argparse.ArgumentParser()
    for a in ('--legacy', '--modern', '--verify', '--py2', '--legacy-app', '--modern-python',
              '--modern-app', '--out'):
        ap.add_argument(a, required=True)
    args = ap.parse_args()
    args.legacy_helper = args.verify.replace('verify_code_reading.py', 'legacy_inprocess.py')
    spec = importlib.util.spec_from_file_location('verify', args.verify)
    verify = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(verify)

    rows = []

    def row(group, scenario, old, new):
        rows.append((group, scenario, old, new, 'same' if old == new else 'DIFF'))

    # 1. HTTP-level scenarios
    for label, path, method in [
        ('GET existing report', '/crime/show/1/', 'GET'),
        ('GET unknown id', '/crime/show/999/', 'GET'),
        ('GET without trailing slash', '/crime/show/1', 'GET'),
        ('GET with extra prefix (unanchored regex)', '/crime/x/show/1/', 'GET'),
        ('HEAD existing report', '/crime/show/1/', 'HEAD'),
        ('POST to show (no token)', '/crime/show/1/', 'POST'),
    ]:
        out = []
        for base in (args.legacy, args.modern):
            s, loc, _ = fetch(client(), base, path, method, {} if method == 'POST' else None)
            out.append('%s %s' % (s, urllib.parse.urlsplit(loc).path) if loc else str(s))
        row('HTTP', label, *out)

    # 2. Page content
    pages = [fetch(client(), b, '/crime/show/1/')[2] for b in (args.legacy, args.modern)]
    old, new = parts(pages[0]), parts(pages[1])
    for k in old:
        row('Page', k, old[k], new[k])

    # 3. Comment flow, as a browser does it (cookie + token when offered)
    results = []
    for base in (args.legacy, args.modern):
        op = client()
        _, _, page = fetch(op, base, '/crime/show/1/')
        f = dict(form_fields(page), name='Commenter', email='c@example.com', url='',
                 comment='_italic_ comment', honeypot='')
        p = fetch(op, base, '/comments/post/', 'POST', dict(f, preview='Preview'))
        q = fetch(op, base, '/comments/post/', 'POST', dict(f, post='Post'))
        loc = urllib.parse.urlsplit(q[1])
        r = fetch(op, base, loc.path + ('?' + loc.query if loc.query else '')) if q[1] else (None, '', '')
        _, _, after = fetch(op, base, '/crime/show/1/')
        results.append({
            'preview status': str(p[0]),
            'preview renders markdown': str('<em>italic</em>' in p[2]),
            'post status': '%s %s' % (q[0], loc.path),
            'posted page status': str(r[0]),
            'posted page back link': (re.search(r'Back to <a href="([^"]*)"', r[2]) or [None, None])[1],
            'show page comment count': parts(after)['comment count line'],
            'show page comment html': parts(after)['comments html'],
        })
    for k in results[0]:
        row('Comments', k, results[0][k], results[1][k])

    # 4. Markdown: formatting and the XSS corpus, through the template filter
    legacy_fmt, modern_fmt = markdown_outputs(args, FORMATTING)
    for p, o, n in zip(FORMATTING, legacy_fmt, modern_fmt):
        row('Markdown formatting', p.replace('\n', '\\n'), o.strip(), n.strip())
    corpus = verify.Verifier.MARKDOWN_CORPUS
    legacy_x, modern_x = markdown_outputs(args, corpus)
    active_old = sum(bool(verify.active_content(o)) for o in legacy_x)
    active_new = sum(bool(verify.active_content(n)) for n in modern_x)
    for p, o, n in zip(corpus, legacy_x, modern_x):
        row('Markdown XSS corpus', p.replace('\n', '\\n'), o.strip(), n.strip())
    row('Markdown XSS corpus', 'payloads with active content (static check)',
        '%d of %d' % (active_old, len(corpus)), '%d of %d' % (active_new, len(corpus)))

    same = sum(r[4] == 'same' for r in rows)
    with open(args.out, 'w', encoding='utf-8', newline='\n') as f:
        f.write('| Group | Scenario | Django 1.1 (2009) | Django 5.2 port | Result |\n|---|---|---|---|---|\n')
        for g, s, o, n, v in rows:
            cell = lambda x: ('`%s`' % re.sub(r'\s+', ' ', str(x)).replace('|', '\\|').replace('`', "'")) if x not in (None, '') else '(none)'
            f.write('| %s | %s | %s | %s | **%s** |\n' % (g, s.replace('|', '\\|'), cell(o), cell(n), v))
        f.write('\n%d of %d scenarios the same.\n' % (same, len(rows)))
    print('%d of %d same' % (same, len(rows)))
    for g, s, o, n, v in rows:
        if v != 'same':
            print('DIFF [%s] %s\n   1.1: %s\n   5.2: %s' % (g, s, str(o)[:200], str(n)[:200]))


if __name__ == '__main__':
    main()
