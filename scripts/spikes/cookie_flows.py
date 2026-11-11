"""Verify cookie- and CSRF-token-backed browser flows for the Django 1.3 spike."""
import http.cookiejar
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

base = sys.argv[1]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def make_client():
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(jar),
        NoRedirect,
    )
    return opener, jar


def extract_fields(page):
    return {
        m.group(1): m.group(2)
        for m in re.finditer(r"name=['\"](\w+)['\"] value=['\"]([^'\"]*)['\"]", page)
    }


def post_form(opener, path, data):
    encoded = urllib.parse.urlencode(data).encode()
    try:
        resp = opener.open(base + path, encoded)
        return resp.status, resp.headers.get('Location'), resp.read().decode()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.headers.get('Location'), ''


def main():
    opener, jar = make_client()
    page = opener.open(base + '/crime/show/1/').read().decode()
    fields = extract_fields(page)
    print(
        'show: csrf cookie set:', any(c.name == 'csrftoken' for c in jar),
        '| token in comment form:', 'csrfmiddlewaretoken' in fields,
    )

    fields.pop('post', None)
    fields.pop('preview', None)
    comment_data = dict(
        fields,
        name='C',
        email='c@example.com',
        url='',
        comment='_italic_',
        honeypot='',
    )
    status, loc, body = post_form(opener, '/comments/post/', dict(comment_data, preview='Preview'))
    print('comment preview:', status, '| <em> rendered:', '<em>italic</em>' in body)

    status, loc, _ = post_form(opener, '/comments/post/', dict(comment_data, post='Post'))
    print('comment post:', status, loc)

    create_page = opener.open(base + '/crime/create/').read().decode()
    create_fields = extract_fields(create_page)
    report_data = {
        'headline': 'Cookie flow',
        'date': '2009-05-01',
        'location': 'KL',
        'lat': '3.1',
        'lng': '101.6',
        'zoom': '9',
        'details': 'x',
        'author': 'a',
        'password': 'p',
        'password2': 'p',
        'csrfmiddlewaretoken': create_fields.get('csrfmiddlewaretoken', ''),
    }
    status, loc, _ = post_form(opener, '/crime/create/', report_data)
    print('create with token:', status, loc)

    anon_opener, _ = make_client()
    status, _, _ = post_form(anon_opener, '/crime/create/', dict(report_data, csrfmiddlewaretoken=''))
    print('create without cookie/token:', status)


if __name__ == '__main__':
    main()
