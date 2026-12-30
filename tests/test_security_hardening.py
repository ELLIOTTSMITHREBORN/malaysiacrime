"""CR07 (fix/security-hardening): legacy tracker removal, headers, and secret hygiene."""
import subprocess
import sys
from pathlib import Path

from django.conf import settings
from django.template.loader import render_to_string
from django.test import TestCase

from tests.test_views_forms import make_crime

BANNED_SNIPPETS = (
    'google-analytics.com',
    'ga.js',
    '_gat',
    'UA-1450651',
    'ABQIAAAA',
    'maps.google.com',
    'googlecode.com',
    '/stylesheets/blueprint/ie.css',
)


class SecurityHardeningTests(TestCase):
    def setUp(self):
        self.crime = make_crime()

    def test_no_dead_third_party_or_tracker_references(self):
        pages = [
            '/',
            f'/crime/show/{self.crime.pk}/',
            '/crime/create/',
            f'/crime/update/{self.crime.pk}/',
            '/no-such-page/',
        ]
        for path in pages:
            resp = self.client.get(path)
            body = resp.content.decode('utf-8', errors='replace')
            with self.subTest(path=path):
                for snippet in BANNED_SNIPPETS:
                    self.assertNotIn(snippet, body)

        error_500 = render_to_string('500.html')
        for snippet in BANNED_SNIPPETS:
            self.assertNotIn(snippet, error_500)

    def test_baseline_security_headers_and_csrf_cookie_flags(self):
        response = self.client.get('/crime/create/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers.get('X-Content-Type-Options'), 'nosniff')
        self.assertEqual(response.headers.get('X-Frame-Options'), 'DENY')
        self.assertTrue(response.cookies['csrftoken']['httponly'])

    def test_default_osm_tile_url_drops_legacy_subdomain_placeholder(self):
        self.assertNotIn('{s}.', settings.OSM_TILE_URL)

    def test_check_no_secrets_script_passes(self):
        script = Path(settings.BASE_DIR) / 'scripts' / 'verify' / 'check_no_secrets.py'
        res = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, check=False)
        self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)
