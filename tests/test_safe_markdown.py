"""CR06 (fix/safe-markdown): formatting parity and 16-payload XSS regression suite."""
import re
from html.parser import HTMLParser
from urllib.parse import urlsplit

from django.template import Context, Template
from django.test import SimpleTestCase, TestCase

from tests.test_comments import _extract_inputs
from tests.test_views_forms import make_crime

XSS_CORPUS = [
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


class _ActiveHtmlScanner(HTMLParser):
    ACTIVE_TAGS = {'script', 'iframe', 'svg', 'object', 'embed', 'math', 'base', 'form'}
    BAD_SCHEMES = ('javascript:', 'data:', 'vbscript:')

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.findings = []

    def handle_starttag(self, tag, attrs):
        if tag in self.ACTIVE_TAGS:
            self.findings.append(f'<{tag}>')
        for name, value in attrs:
            if name.startswith('on'):
                self.findings.append(f'{name} on <{tag}>')
            if name in ('href', 'src', 'action', 'formaction') and value:
                cleaned = re.sub(r'[\x00-\x20]', '', value).lower()
                if cleaned.startswith(self.BAD_SCHEMES):
                    self.findings.append(f'{name}={value} on <{tag}>')


def _render_md(value) -> str:
    tpl = Template('{% load markup %}{{ value|markdown:"safe" }}')
    return tpl.render(Context({'value': value}))


def _scan_active(fragment: str) -> list[str]:
    scanner = _ActiveHtmlScanner()
    scanner.feed(fragment)
    return scanner.findings


class SafeMarkdownFilterTests(SimpleTestCase):
    def test_standard_formatting_renders_expected_html(self):
        cases = [
            ('_italic_', '<p><em>italic</em></p>'),
            ('__bold__', '<p><strong>bold</strong></p>'),
            ('![picture](http://example.com/pic.jpg)', '<p><img alt="picture" src="http://example.com/pic.jpg"></p>'),
            ('[link](http://example.com/page.html)', '<p><a href="http://example.com/page.html">link</a></p>'),
            ('* one\n* two', '<ul>\n<li>one</li>\n<li>two</li>\n</ul>'),
            ('# Heading', '<h1>Heading</h1>'),
            ('a < b & c', '<p>a &lt; b &amp; c</p>'),
            ('line one\nline two', '<p>line one\nline two</p>'),
        ]
        for raw, expected in cases:
            with self.subTest(raw=raw):
                self.assertEqual(_render_md(raw).strip(), expected)

    def test_xss_corpus_leaves_zero_active_content(self):
        for payload in XSS_CORPUS:
            with self.subTest(payload=payload):
                rendered = _render_md(payload)
                self.assertEqual(_scan_active(rendered), [], f'Active HTML survived for {payload!r}: {rendered!r}')

    def test_raw_html_replaced_with_legacy_marker(self):
        self.assertEqual(_render_md('<script>alert(1)</script>').strip(), '<p>[HTML_REMOVED]</p>')
        self.assertEqual(_render_md('<img src=x onerror=alert(1)>').strip(), '<p>[HTML_REMOVED]</p>')
        self.assertEqual(_render_md('<a href="javascript:alert(1)">x</a>').strip(), '<p>[HTML_REMOVED]x[HTML_REMOVED]</p>')

    def test_none_input_returns_empty_string(self):
        self.assertEqual(_render_md(None).strip(), '')


class SafeMarkdownIntegrationTests(TestCase):
    def test_show_page_and_comments_render_safe_markdown(self):
        crime = make_crime(details='_italic_ [x](javascript:alert(1)) <script>alert(1)</script>')
        show_url = f'/crime/show/{crime.pk}/'
        show_resp = self.client.get(show_url)
        self.assertEqual(show_resp.status_code, 200)
        match = re.search(r'<div class="details[^"]*">(.*?)</div>', show_resp.content.decode(), re.S)
        self.assertIsNotNone(match)
        details_html = match.group(1)
        self.assertIn('<em>italic</em>', details_html)
        self.assertIn('[HTML_REMOVED]', details_html)
        self.assertEqual(_scan_active(details_html), [])

        inputs = _extract_inputs(show_resp.content.decode())
        comment_text = '**bold** _em_ [bad](javascript:alert(1)) <img src=x onerror=alert(1)>'
        form_data = {
            'csrfmiddlewaretoken': inputs.get('csrfmiddlewaretoken', ''),
            'content_type': inputs['content_type'],
            'object_pk': inputs['object_pk'],
            'timestamp': inputs['timestamp'],
            'security_hash': inputs['security_hash'],
            'honeypot': '',
            'name': 'Reporter',
            'email': 'reporter@example.com',
            'url': '',
            'comment': comment_text,
        }

        preview = self.client.post('/comments/post/', dict(form_data, preview='Preview'))
        self.assertEqual(preview.status_code, 200)
        pm = re.search(r'<div class="comment span-24 last">(.*?)</div>', preview.content.decode(), re.S)
        self.assertIsNotNone(pm)
        self.assertIn('<strong>bold</strong>', pm.group(1))
        self.assertIn('<em>em</em>', pm.group(1))
        self.assertEqual(_scan_active(pm.group(1)), [])

        posted = self.client.post('/comments/post/', dict(form_data, post='Post'))
        self.assertEqual(posted.status_code, 302)
        loc = urlsplit(posted['Location'])
        done = self.client.get(f'{loc.path}?{loc.query}')
        self.assertEqual(done.status_code, 200)
        dm = re.search(r'<div class="comment span-24 last">(.*?)</div>', done.content.decode(), re.S)
        self.assertIsNotNone(dm)
        self.assertIn('<strong>bold</strong>', dm.group(1))
        self.assertEqual(_scan_active(dm.group(1)), [])
