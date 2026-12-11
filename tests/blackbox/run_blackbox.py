"""
Framework-independent HTTP black-box test runner for MalaysiaCrime.

Executes 25 end-to-end HTTP scenarios against a running server URL in either
'modern' target mode (Django 5.2 acceptance behaviour) or 'legacy' baseline mode
(2009 Django 1.1 behaviour). Uses only the Python 3 standard library.

Usage:
    python tests/blackbox/run_blackbox.py --base-url http://127.0.0.1:8000 \
        --mode modern --allow-failures --json-out blackbox-results.json
"""
import argparse
import html.parser
import http.cookiejar
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date


VALID_REPORT = {
    'headline': 'Blackbox verification report',
    'date': '2009-05-01',
    'location': 'Jalan 9/1 Bandar Puteri, Puchong, Selangor',
    'lat': '3.04',
    'lng': '101.62',
    'zoom': '12',
    'details': 'Report details with _italic_ text.',
    'author': 'Tester',
    'password': 'secret1',
    'password2': 'secret1',
}


class NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    # urllib auto follows 301/302 with no flag to turn it off so here is an entire handler class just to return None what the hell python
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class InputParser(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.inputs = {}

    def handle_starttag(self, tag, attrs):
        if tag == 'input':
            attr_map = dict(attrs)
            name = attr_map.get('name')
            if name:
                self.inputs[name] = attr_map


class ActiveHtmlChecker(html.parser.HTMLParser):
    ACTIVE_TAGS = {'script', 'iframe', 'svg', 'object', 'embed'}
    BAD_SCHEMES = ('javascript:', 'data:', 'vbscript:')

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.findings = []

    def handle_starttag(self, tag, attrs):
        if tag in self.ACTIVE_TAGS:
            self.findings.append(f'<{tag}>')
        for name, val in attrs:
            if name.startswith('on'):
                self.findings.append(f'{name} on <{tag}>')
            if name in ('href', 'src', 'action') and val:
                cleaned = re.sub(r'[\x00-\x20]', '', val).lower()
                if cleaned.startswith(self.BAD_SCHEMES):
                    self.findings.append(f'{name}={val} on <{tag}>')


def parse_inputs(body: str) -> dict[str, dict[str, str]]:
    parser = InputParser()
    parser.feed(body)
    return parser.inputs


def find_active_html(fragment: str) -> list[str]:
    checker = ActiveHtmlChecker()
    checker.feed(fragment)
    return checker.findings


def error_spans(body: str) -> list[str]:
    return re.findall(r'<span class="errors">(.*?)</span>', body, re.S)


class HttpSession:
    def __init__(self, base_url: str, use_cookies: bool = True):
        self.base_url = base_url.rstrip('/')
        handlers = [NoRedirectHandler]
        if use_cookies:
            self.jar = http.cookiejar.CookieJar()
            handlers.insert(0, urllib.request.HTTPCookieProcessor(self.jar))
        else:
            self.jar = None
        self.opener = urllib.request.build_opener(*handlers)

    def request(self, method: str, path: str, form: dict | None = None,
                headers: dict | None = None) -> tuple[int, dict[str, str], str]:
        url = self.base_url + path
        req_headers = dict(headers or {})
        data = None
        if form is not None:
            data = urllib.parse.urlencode(form).encode('utf-8')
            req_headers['Content-Type'] = 'application/x-www-form-urlencoded'
        req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
        try:
            resp = self.opener.open(req, timeout=15)
            body = resp.read().decode('utf-8', 'replace')
            return resp.status, dict(resp.headers.items()), body
        except urllib.error.HTTPError as exc:
            body = exc.read().decode('utf-8', 'replace') if exc.fp else ''
            return exc.code, dict(exc.headers.items()) if exc.headers else {}, body

    def form_post(self, form_get_path: str, post_path: str, payload: dict) -> tuple[int, dict[str, str], str, int]:
        """GET form_get_path to obtain CSRF cookie/token (if rendered), then POST payload."""
        get_status, _, get_body = self.request('GET', form_get_path)
        form_data = dict(payload)
        inputs = parse_inputs(get_body)
        if 'csrfmiddlewaretoken' in inputs:
            form_data.setdefault('csrfmiddlewaretoken', inputs['csrfmiddlewaretoken'].get('value', ''))
        status, headers, body = self.request(
            'POST',
            post_path,
            form=form_data,
            headers={'Referer': self.base_url + form_get_path},
        )
        return status, headers, body, get_status


class SuiteRunner:
    def __init__(self, base_url: str, mode: str):
        self.base_url = base_url.rstrip('/')
        self.mode = mode
        self.results = []

    def record(self, scenario_id: str, title: str, target_cr: str, passed: bool, detail: str):
        self.results.append({
            'id': scenario_id,
            'title': title,
            'target_cr': target_cr,
            'passed': bool(passed),
            'detail': detail,
        })

    def run_all(self):
        anon = HttpSession(self.base_url, use_cookies=False)
        hostile_headers = {
            'Origin': 'https://evil.example',
            'Referer': 'https://evil.example/attack.html',
        }

        # BB01: Home page GET
        s, _, body = anon.request('GET', '/')
        self.record(
            'BB01', 'GET / returns 200 and renders Malaysia Crime home page', 'CR03',
            s == 200 and 'Malaysia Crime' in body,
            f'GET / -> {s}',
        )

        # BB02: Home page HEAD
        s, h, _ = anon.request('HEAD', '/')
        expected_head = 200 if self.mode == 'modern' else 302
        self.record(
            'BB02', f'HEAD / returns {expected_head}', 'CR03',
            s == expected_head,
            f'HEAD / -> {s} (Location: {h.get("Location", "-")})',
        )

        # BB03: Static stylesheet
        s, _, body = anon.request('GET', '/static/stylesheets/base.css')
        self.record(
            'BB03', 'GET /static/stylesheets/base.css serves stylesheet (200)', 'CR01',
            s == 200 and '.header' in body,
            f'GET /static/stylesheets/base.css -> {s} ({len(body)} bytes)',
        )

        # BB04: Admin login page
        s, _, body = anon.request('GET', '/admin/login/')
        self.record(
            'BB04', 'GET /admin/login/ renders Django admin login (200)', 'CR01',
            s == 200 and 'password' in body.lower(),
            f'GET /admin/login/ -> {s}',
        )

        # BB05: Trailing slash redirect
        s, h, _ = anon.request('GET', '/crime/create')
        loc = h.get('Location', '')
        self.record(
            'BB05', 'GET /crime/create redirects 301 to /crime/create/', 'CR01',
            s == 301 and loc.endswith('/crime/create/'),
            f'GET /crime/create -> {s} (Location: {loc or "-"})',
        )

        # BB06: Unanchored URL prefix check
        s, _, _ = anon.request('GET', '/crime/xcreate/')
        expected_unanchored = 404 if self.mode == 'modern' else 200
        self.record(
            'BB06', f'GET /crime/xcreate/ returns {expected_unanchored}', 'CR01/CR03',
            s == expected_unanchored,
            f'GET /crime/xcreate/ -> {s}',
        )

        # BB07: Custom 404 without undefined initialize() onload hook
        s, _, body = anon.request('GET', '/no-such-page/')
        has_custom_text = 'Whatever you are looking for, it is not here.' in body
        bad_onload = 'onload="initialize()"' in body and 'function initialize' not in body
        if self.mode == 'modern':
            ok_404 = s == 404 and has_custom_text and not bad_onload
        else:
            ok_404 = s == 404
        self.record(
            'BB07', 'GET /no-such-page/ renders custom 404 without JS ReferenceError', 'CR03/CR04',
            ok_404,
            f'GET /no-such-page/ -> {s}, custom_404={has_custom_text}, missing_initialize={bad_onload}',
        )

        # BB08-BB10: Cross-site POST without CSRF cookie/token
        s_c, _, _ = anon.request('POST', '/crime/create/', form=VALID_REPORT, headers=hostile_headers)
        expected_csrf = 403 if self.mode == 'modern' else 302
        self.record(
            'BB08', f'Cross-site POST /crime/create/ without CSRF returns {expected_csrf}', 'CR01/CR07',
            s_c == expected_csrf,
            f'POST /crime/create/ (no CSRF) -> {s_c}',
        )

        upd_data = {k: v for k, v in VALID_REPORT.items() if k != 'password2'}
        s_u, _, _ = anon.request('POST', '/crime/update/1/', form=upd_data, headers=hostile_headers)
        self.record(
            'BB09', f'Cross-site POST /crime/update/1/ without CSRF returns {expected_csrf}', 'CR01/CR07',
            s_u == expected_csrf,
            f'POST /crime/update/1/ (no CSRF) -> {s_u}',
        )

        s_cm, _, _ = anon.request('POST', '/comments/post/', form={'comment': 'x'}, headers=hostile_headers)
        expected_cm_csrf = 403 if self.mode == 'modern' else 400
        self.record(
            'BB10', f'Cross-site POST /comments/post/ without CSRF returns {expected_cm_csrf}', 'CR01/CR05',
            s_cm == expected_cm_csrf,
            f'POST /comments/post/ (no CSRF) -> {s_cm}',
        )

        # BB11: Show existing report
        s, _, body = anon.request('GET', '/crime/show/1/')
        self.record(
            'BB11', 'GET /crime/show/1/ returns 200 and displays fixture report', 'CR02/CR03',
            s == 200 and 'Terrible Crime' in body,
            f'GET /crime/show/1/ -> {s}',
        )

        # BB12: Show unknown report
        s, _, _ = anon.request('GET', '/crime/show/99999/')
        self.record(
            'BB12', 'GET /crime/show/99999/ returns 404', 'CR03',
            s == 404,
            f'GET /crime/show/99999/ -> {s}',
        )

        # BB13: Create form GET
        sess = HttpSession(self.base_url, use_cookies=True)
        s, _, body = sess.request('GET', '/crime/create/')
        ins = parse_inputs(body)
        required_inputs = {'headline', 'date', 'location', 'lat', 'lng', 'zoom', 'author', 'password', 'password2'}
        self.record(
            'BB13', 'GET /crime/create/ returns 200 with report form fields', 'CR03',
            s == 200 and required_inputs.issubset(set(ins.keys())),
            f'GET /crime/create/ -> {s}, matched_inputs={len(required_inputs & set(ins.keys()))}/9',
        )

        # BB14: Valid create with "21 Mar 2009" date format
        sess = HttpSession(self.base_url, use_cookies=True)
        s, h, _, gs = sess.form_post(
            '/crime/create/', '/crime/create/',
            dict(VALID_REPORT, date='21 Mar 2009'),
        )
        loc = h.get('Location', '')
        created_match = re.search(r'/crime/show/(\d+)/$', loc)
        self.record(
            'BB14', 'POST /crime/create/ accepts "21 Mar 2009" and redirects 302 to detail page', 'CR03/CR08',
            s == 302 and bool(created_match),
            f'GET form -> {gs}, POST /crime/create/ -> {s} (Location: {loc or "-"})',
        )

        # BB15: Create missing lat/lng/zoom
        sess = HttpSession(self.base_url, use_cookies=True)
        missing_coords = dict(VALID_REPORT, lat='', lng='', zoom='')
        s, _, body, _ = sess.form_post('/crime/create/', '/crime/create/', missing_coords)
        spans = error_spans(body)
        ok_bb15 = (s == 200 and len(spans) >= 1) if self.mode == 'modern' else (s == 200 and len(spans) == 0)
        self.record(
            'BB15', 'POST /crime/create/ without lat/lng/zoom returns 200 with visible errors', 'CR03',
            ok_bb15,
            f'POST -> {s}, error_spans={len(spans)}',
        )

        # BB16: Create empty details
        sess = HttpSession(self.base_url, use_cookies=True)
        s, _, body, _ = sess.form_post('/crime/create/', '/crime/create/', dict(VALID_REPORT, details=''))
        spans = error_spans(body)
        ok_bb16 = (s == 200 and len(spans) >= 1) if self.mode == 'modern' else (s == 200 and len(spans) == 0)
        self.record(
            'BB16', 'POST /crime/create/ with empty details returns 200 with visible error', 'CR03',
            ok_bb16,
            f'POST -> {s}, error_spans={len(spans)}',
        )

        # BB17: Out-of-range coordinates and future date
        future_date = date(date.today().year + 5, 1, 1).isoformat()
        sess = HttpSession(self.base_url, use_cookies=True)
        s1, _, b1, _ = sess.form_post('/crime/create/', '/crime/create/', dict(VALID_REPORT, lat='999', zoom='-5'))
        s2, _, b2, _ = sess.form_post('/crime/create/', '/crime/create/', dict(VALID_REPORT, date=future_date))
        if self.mode == 'modern':
            ok_bb17 = s1 == 200 and bool(error_spans(b1)) and s2 == 200 and bool(error_spans(b2))
        else:
            ok_bb17 = s1 == 302 and s2 == 302
        self.record(
            'BB17', 'Out-of-bounds coordinates and future dates are rejected with visible errors', 'CR08',
            ok_bb17,
            f'lat=999/zoom=-5 -> {s1}, future_date -> {s2}',
        )

        # BB18: lat=nan handling
        sess = HttpSession(self.base_url, use_cookies=True)
        s, _, body, _ = sess.form_post('/crime/create/', '/crime/create/', dict(VALID_REPORT, lat='nan'))
        ok_bb18 = (s == 200 and bool(error_spans(body))) if self.mode == 'modern' else (s == 500)
        self.record(
            'BB18', 'POST /crime/create/ with lat=nan returns 200 validation error instead of 500', 'CR08',
            ok_bb18,
            f'POST lat=nan -> {s}, error_spans={len(error_spans(body))}',
        )

        # BB19: Home page special headline serialization (\x3cimg..., trailing \, newline)
        sess = HttpSession(self.base_url, use_cookies=True)
        s_inj, h_inj, _, _ = sess.form_post(
            '/crime/create/', '/crime/create/',
            dict(VALID_REPORT, headline=r'\x3cimg src=x onerror=alert(1)\x3e'),
        )
        s_home, _, home_body = sess.request('GET', '/')
        raw_js_injection = r'\x3cimg src=x onerror=alert(1)\x3e' in home_body and 'application/json' not in home_body
        ok_bb19 = s_inj == 302 and s_home == 200 and not raw_js_injection
        self.record(
            'BB19', 'Home page serializes map marker text safely without inline JS injection', 'CR04',
            ok_bb19,
            f'create -> {s_inj}, GET / -> {s_home}, unsafe_inline_js={raw_js_injection}',
        )

        # BB20: Markdown formatting and XSS sanitisation on detail page
        sess = HttpSession(self.base_url, use_cookies=True)
        md_payload = '_italic_ [x](javascript:alert(1)) <script>alert(1)</script>'
        s_md, h_md, _, _ = sess.form_post(
            '/crime/create/', '/crime/create/',
            dict(VALID_REPORT, details=md_payload),
        )
        md_loc = urllib.parse.urlsplit(h_md.get('Location', '')).path
        if s_md == 302 and md_loc:
            s_show, _, show_body = sess.request('GET', md_loc)
            m = re.search(r'<div class="details[^"]*">(.*?)</div>', show_body, re.S)
            frag = m.group(1) if m else ''
            active = find_active_html(frag)
            ok_bb20 = s_show == 200 and '<em>italic</em>' in frag and not active
            detail_bb20 = f'GET {md_loc} -> {s_show}, em={"<em>italic</em>" in frag}, active={active}'
        else:
            ok_bb20 = False
            detail_bb20 = f'POST create -> {s_md} (detail page unreachable)'
        self.record(
            'BB20', 'Detail page renders Markdown formatting and neutralises XSS payloads', 'CR06',
            ok_bb20,
            detail_bb20,
        )

        # BB21: Update GET does not leak stored password
        sess = HttpSession(self.base_url, use_cookies=True)
        s, _, body = sess.request('GET', '/crime/update/1/')
        pw_val = parse_inputs(body).get('password', {}).get('value', '')
        self.record(
            'BB21', 'GET /crime/update/1/ returns 200 and does not leak stored password', 'CR03',
            s == 200 and not pw_val and '123456' not in body,
            f'GET /crime/update/1/ -> {s}, password_value={pw_val!r}',
        )

        # BB22: Update unknown ID returns 404 on GET and POST
        sess = HttpSession(self.base_url, use_cookies=True)
        s_get, _, _ = sess.request('GET', '/crime/update/99999/')
        # Obtain a valid CSRF cookie/token from /admin/login/ if update form itself is 404
        _, headers_post, _, _ = sess.form_post('/admin/login/', '/crime/update/99999/', upd_data)
        s_post, _, _, _ = sess.form_post('/admin/login/', '/crime/update/99999/', upd_data)
        self.record(
            'BB22', 'GET and POST /crime/update/99999/ return 404', 'CR03',
            s_get == 404 and s_post == 404,
            f'GET -> {s_get}, POST -> {s_post}',
        )

        # BB23: Update with wrong password returns error and does not echo password
        sess = HttpSession(self.base_url, use_cookies=True)
        wrong_upd = dict(upd_data, password='wrongpw')
        s, _, body, _ = sess.form_post('/crime/update/1/', '/crime/update/1/', wrong_upd)
        has_msg = 'The password is incorrect.' in body
        echoed = parse_inputs(body).get('password', {}).get('value') == 'wrongpw'
        ok_bb23 = (s == 200 and has_msg and not echoed) if self.mode == 'modern' else (s == 200 and has_msg)
        self.record(
            'BB23', 'POST /crime/update/1/ with wrong password shows error without echoing password', 'CR03/CR07',
            ok_bb23,
            f'POST -> {s}, msg={has_msg}, echoed={echoed}',
        )

        # BB24 & BB25: Comment tampered hash (400), preview (200), and post (302 -> 200)
        sess = HttpSession(self.base_url, use_cookies=True)
        s_show, _, show_body = sess.request('GET', '/crime/show/1/')
        show_inputs = parse_inputs(show_body)
        comment_keys = {'content_type', 'object_pk', 'timestamp', 'security_hash'}
        if s_show == 200 and comment_keys.issubset(set(show_inputs.keys())):
            base_comment = {k: show_inputs[k].get('value', '') for k in comment_keys}
            if 'csrfmiddlewaretoken' in show_inputs:
                base_comment['csrfmiddlewaretoken'] = show_inputs['csrfmiddlewaretoken'].get('value', '')
            base_comment.update({
                'name': 'Verifier',
                'email': 'verifier@example.com',
                'url': '',
                'comment': '_italic_ comment [x](javascript:alert(1))',
                'honeypot': '',
            })
            ref_hdr = {'Referer': self.base_url + '/crime/show/1/'}
            s_bad, _, _ = sess.request(
                'POST', '/comments/post/',
                form=dict(base_comment, security_hash='0' * 40, post='Post'),
                headers=ref_hdr,
            )
            self.record(
                'BB24', 'POST /comments/post/ with tampered security_hash returns 400', 'CR05',
                s_bad == 400,
                f'POST tampered hash -> {s_bad}',
            )

            s_prev, _, prev_body = sess.request(
                'POST', '/comments/post/',
                form=dict(base_comment, preview='Preview'),
                headers=ref_hdr,
            )
            s_post, h_post, _ = sess.request(
                'POST', '/comments/post/',
                form=dict(base_comment, post='Post'),
                headers=ref_hdr,
            )
            posted_loc = h_post.get('Location', '')
            if s_post == 302 and '/comments/posted/' in posted_loc:
                parsed_loc = urllib.parse.urlsplit(posted_loc)
                rel = parsed_loc.path + (f'?{parsed_loc.query}' if parsed_loc.query else '')
                s_done, _, done_body = sess.request('GET', rel)
            else:
                s_done, done_body = 0, ''
            ok_bb25 = (
                s_prev == 200 and '<em>italic</em>' in prev_body
                and s_post == 302 and s_done == 200
            )
            self.record(
                'BB25', 'Comment preview (200) and comment post (302 -> posted 200) render Markdown', 'CR05/CR06',
                ok_bb25,
                f'preview -> {s_prev}, post -> {s_post}, posted -> {s_done}',
            )
        else:
            self.record(
                'BB24', 'POST /comments/post/ with tampered security_hash returns 400', 'CR05',
                False,
                f'GET /crime/show/1/ -> {s_show} (comment form metadata unavailable)',
            )
            self.record(
                'BB25', 'Comment preview (200) and comment post (302 -> posted 200) render Markdown', 'CR05/CR06',
                False,
                f'GET /crime/show/1/ -> {s_show} (comment form metadata unavailable)',
            )


def main():
    parser = argparse.ArgumentParser(description='Run HTTP black-box scenarios against MalaysiaCrime.')
    parser.add_argument('--base-url', default='http://127.0.0.1:8000')
    parser.add_argument('--mode', choices=('modern', 'legacy'), default='modern')
    parser.add_argument('--json-out', help='Optional JSON path for structured results')
    parser.add_argument('--allow-failures', action='store_true',
                        help='Exit 0 even when scenarios fail (used for baseline tracking)')
    args = parser.parse_args()

    runner = SuiteRunner(args.base_url, args.mode)
    runner.run_all()

    passed = sum(1 for r in runner.results if r['passed'])
    failed = len(runner.results) - passed

    print(f'Black-box suite ({args.mode}) against {args.base_url}: {passed}/{len(runner.results)} passed, {failed} failed')
    for r in runner.results:
        status_label = 'PASS' if r['passed'] else 'FAIL'
        print(f"  [{status_label}] {r['id']} ({r['target_cr']}): {r['title']} -- {r['detail']}")

    if args.json_out:
        payload = {
            'base_url': args.base_url,
            'mode': args.mode,
            'total': len(runner.results),
            'passed': passed,
            'failed': failed,
            'scenarios': runner.results,
        }
        with open(args.json_out, 'w', encoding='utf-8', newline='\n') as fh:
            json.dump(payload, fh, indent=2)
            fh.write('\n')

    if failed and not args.allow_failures:
        sys.exit(1)


if __name__ == '__main__':
    main()
