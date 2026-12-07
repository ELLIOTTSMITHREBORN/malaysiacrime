"""
Characterization tests for the home page view (main.views.index).

These tests pin down how the legacy home page behaves *today* so that any
refactoring or upgrade (e.g. to Python 3 / a modern Django) can be checked
against it. They describe current behaviour, not necessarily desired
behaviour.
"""
import os
from datetime import date, timedelta

from django.conf import settings
from django.core.urlresolvers import reverse
from django.test import TestCase

from crime.models import Crime


PROJECT_TEMPLATE_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'templates')


class IndexViewTestCase(TestCase):
    """
    Characterization tests for main.views.index (URL name 'main-index').
    """
    fixtures = ['crimes']

    def setUp(self):
        # main/index.html lives in the project-level templates/ directory.
        # crime/tests/__init__.py clears settings.TEMPLATE_DIRS globally when
        # it is imported, so restore it here and put it back afterwards.
        self._old_template_dirs = settings.TEMPLATE_DIRS
        settings.TEMPLATE_DIRS = (PROJECT_TEMPLATE_DIR,)
        self.url = reverse('main-index')

    def tearDown(self):
        settings.TEMPLATE_DIRS = self._old_template_dirs

    def _make_crimes(self, count, start=date(2009, 1, 1)):
        for i in range(count):
            Crime.objects.create(
                headline='Crime %d' % i, date=start + timedelta(days=i),
                location='Kuala Lumpur', lat=3.1, lng=101.7, zoom=7,
                details='details', author='tester', password='secret')

    def test_index_url_is_site_root(self):
        self.assertEqual(self.url, '/')

    def test_get_returns_200(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_get_uses_index_template(self):
        response = self.client.get(self.url)
        self.assertTemplateUsed(response, 'main/index.html')
        self.assertTemplateUsed(response, 'base.html')

    def test_context_contains_fixture_report(self):
        response = self.client.get(self.url)
        crimes = list(response.context['crimes'])
        self.assertEqual(len(crimes), 1)
        self.assertEqual(crimes[0].id, 1)
        self.assertEqual(crimes[0].headline, 'Terrible Crime')
        self.assertContains(response, 'Terrible Crime')

    def test_context_contains_now(self):
        response = self.client.get(self.url)
        # Django 1.1's ContextList is a plain list subclass, so `'now' in
        # response.context` checks list items; index lookup checks keys.
        self.assertTrue(response.context['now'] is not None)

    def test_reports_ordered_newest_date_first(self):
        self._make_crimes(3)
        response = self.client.get(self.url)
        dates = [c.date for c in response.context['crimes']]
        self.assertEqual(dates, sorted(dates, reverse=True))

    def test_reports_capped_at_200(self):
        self._make_crimes(205)  # plus 1 from the fixture = 206 in total
        response = self.client.get(self.url)
        self.assertEqual(Crime.objects.count(), 206)
        self.assertEqual(len(list(response.context['crimes'])), 200)

    def test_empty_database_still_returns_200(self):
        Crime.objects.all().delete()
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(list(response.context['crimes'])), 0)

    def test_post_redirects_back_to_same_path(self):
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response['Location'].endswith(self.url))
