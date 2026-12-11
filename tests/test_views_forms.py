"""
CR03 (adapt/views-forms): views, forms, URLs and the single template set.

The first group ports the seven 2009 tests in crime/tests/ (create, show,
update). Those ran against skeleton templates because crime/tests/__init__.py
emptied TEMPLATE_DIRS; these run against the real templates in templates/.
"""
from datetime import date

from django.contrib.auth.hashers import check_password, make_password
from django.contrib.contenttypes.models import ContentType
from django.contrib.sites.models import Site
from django.template.loader import render_to_string
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone
from django_comments.models import Comment

from crime.models import Crime

VALID = {
    'headline': 'Terrible Crime',
    'date': '2009-12-31',
    'location': 'Ipoh, Perak',
    'lat': '4.6',
    'lng': '101.1',
    'zoom': '13',
    'details': 'Stealing of power.',
    'author': 'Nizar',
    'password': '123456',
    'password2': '123456',
}


def make_crime(**overrides):
    fields = dict(
        headline='Terrible Crime', date=date(2009, 3, 30), location='Ipoh, Perak',
        lat=3.1, lng=101.1, zoom=13, details='Stealing of power by force.',
        author='Nizar', password=make_password('123456'),
    )
    fields.update(overrides)
    return Crime.objects.create(**fields)


def update_data(**overrides):
    data = {k: v for k, v in VALID.items() if k != 'password2'}
    data.update(overrides)
    return data


# --------------------------------------------------------------------------
# Ported 2009 tests (crime/tests/create_tests.py, show_tests.py, update_tests.py)
# --------------------------------------------------------------------------

class CreateTests(TestCase):
    def test_get_create(self):
        response = self.client.get('/crime/create/')
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'crime/create.html')
        self.assertContains(response, '<h1>Report a Crime</h1>')  # the real template

    def test_post_create(self):
        response = self.client.post('/crime/create/', VALID)
        crime = Crime.objects.latest('created_at')
        self.assertRedirects(response, f'/crime/show/{crime.pk}/')
        self.assertEqual(crime.headline, VALID['headline'])
        self.assertEqual(crime.date, date(2009, 12, 31))
        self.assertEqual(crime.location, VALID['location'])
        self.assertAlmostEqual(crime.lat, 4.6)
        self.assertAlmostEqual(crime.lng, 101.1)
        self.assertEqual(crime.zoom, 13)
        self.assertEqual(crime.details, VALID['details'])
        self.assertEqual(crime.author, VALID['author'])
        # 2009 stored '123456' as typed; now only a hash is stored.
        self.assertNotEqual(crime.password, '123456')
        self.assertTrue(check_password('123456', crime.password))

    def test_post_create_password_not_match(self):
        response = self.client.post('/crime/create/', dict(VALID, password2='abcdef'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'crime/create.html')
        self.assertFormError(response.context['form'], 'password2', 'The passwords do not match.')
        self.assertFalse(Crime.objects.exists())


class ShowTests(TestCase):
    def setUp(self):
        self.crime = make_crime()

    def test_get_show(self):
        response = self.client.get(f'/crime/show/{self.crime.pk}/')
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'crime/show.html')
        self.assertEqual(response.context['crime'].pk, self.crime.pk)
        self.assertEqual(response.context['crime'].headline, 'Terrible Crime')
        self.assertContains(response, '<h1>Terrible Crime</h1>')

    def test_unknown_id_is_404(self):
        self.assertEqual(self.client.get('/crime/show/99999/').status_code, 404)

    def test_post_redirects_to_same_path(self):
        response = self.client.post(f'/crime/show/{self.crime.pk}/')
        self.assertRedirects(response, f'/crime/show/{self.crime.pk}/', fetch_redirect_response=False)


class UpdateTests(TestCase):
    def setUp(self):
        self.crime = make_crime()
        self.url = f'/crime/update/{self.crime.pk}/'

    def test_get_update(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'crime/update.html')
        self.assertEqual(response.context['crime'].pk, self.crime.pk)
        self.assertEqual(response.context['crime'].headline, 'Terrible Crime')

    def test_post_update(self):
        stored_hash = self.crime.password
        response = self.client.post(self.url, update_data(headline='Terrible Crime Updated'))
        self.assertRedirects(response, f'/crime/show/{self.crime.pk}/')
        self.crime.refresh_from_db()
        self.assertEqual(self.crime.headline, 'Terrible Crime Updated')
        # The edit password is checked, never re-saved from the form.
        self.assertEqual(self.crime.password, stored_hash)

    def test_post_update_password_unmatch(self):
        response = self.client.post(self.url, update_data(headline='Changed', password='aaaaaa'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'crime/update.html')
        self.assertFormError(response.context['form'], 'password', 'The password is incorrect.')
        self.crime.refresh_from_db()
        self.assertEqual(self.crime.headline, 'Terrible Crime')


# --------------------------------------------------------------------------
# New behaviour in CR03
# --------------------------------------------------------------------------

class UrlTests(TestCase):
    def test_paths_and_names_unchanged_from_2009(self):
        self.assertEqual(reverse('main-index'), '/')
        self.assertEqual(reverse('crime-create'), '/crime/create/')
        self.assertEqual(reverse('crime-show', args=[7]), '/crime/show/7/')
        self.assertEqual(reverse('crime-update', args=[7]), '/crime/update/7/')

    def test_prefixes_no_longer_match(self):
        # 2009 patterns had no ^, so /crime/xcreate/ served the create form.
        self.assertEqual(self.client.get('/crime/xcreate/').status_code, 404)
        self.assertEqual(self.client.get('/crime/anything/show/1/').status_code, 404)

    def test_missing_slash_redirects(self):
        response = self.client.get('/crime/create')
        self.assertRedirects(response, '/crime/create/', status_code=301, fetch_redirect_response=False)


class PasswordHandlingTests(TestCase):
    def setUp(self):
        self.crime = make_crime()
        self.url = f'/crime/update/{self.crime.pk}/'

    def test_update_page_does_not_contain_the_hash_or_a_value(self):
        response = self.client.get(self.url)
        self.assertNotContains(response, self.crime.password)
        self.assertNotContains(response, 'pbkdf2_sha256')
        self.assertNotContains(response, 'name="password" value=')

    def test_failed_update_does_not_echo_the_typed_password(self):
        response = self.client.post(self.url, update_data(password='wrongpw'))
        self.assertNotContains(response, 'wrongpw')

    def test_failed_update_keeps_both_locations_in_page(self):
        # 2009: the Maps v2 script reset the hidden fields to the stored point
        # after an error. CR04 (Leaflet) keeps the point the user picked in the
        # hidden fields; maps.js reads those first and falls back to the stored
        # point, which is still sent as map-data.
        response = self.client.post(self.url, update_data(password='wrongpw', lat='5.5', lng='100.5', zoom='7'))
        self.assertContains(response, '"lat": 3.1, "lng": 101.1, "zoom": 13')
        self.assertContains(response, 'name="lat" value="5.5"')
        self.assertContains(response, 'name="lng" value="100.5"')


class CsrfTests(TestCase):
    def setUp(self):
        self.crime = make_crime()
        self.csrf_client = Client(enforce_csrf_checks=True)

    def test_forms_carry_a_token(self):
        for path in ('/crime/create/', f'/crime/update/{self.crime.pk}/', f'/crime/show/{self.crime.pk}/'):
            with self.subTest(path=path):
                self.assertContains(self.csrf_client.get(path), 'name="csrfmiddlewaretoken"')

    def test_post_without_token_is_rejected(self):
        self.assertEqual(self.csrf_client.post('/crime/create/', VALID).status_code, 403)
        response = self.csrf_client.post(f'/crime/update/{self.crime.pk}/', update_data())
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Crime.objects.exclude(pk=self.crime.pk).exists())

    def test_post_with_token_is_accepted(self):
        page = self.csrf_client.get('/crime/create/')
        token = page.context['csrf_token']
        response = self.csrf_client.post('/crime/create/', dict(VALID, csrfmiddlewaretoken=str(token)))
        self.assertEqual(response.status_code, 302)


class VisibleErrorTests(TestCase):
    """2009 printed no error for details, lat, lng or zoom: the page just reloaded."""

    def test_missing_map_location_is_shown(self):
        response = self.client.post('/crime/create/', dict(VALID, lat='', lng='', zoom=''))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Please mark the location of the crime on the map.')

    def test_empty_details_is_shown(self):
        response = self.client.post('/crime/create/', dict(VALID, details=''))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '<span class="errors">This field is required.</span>')

    def test_update_shows_the_same_errors(self):
        crime = make_crime()
        response = self.client.post(f'/crime/update/{crime.pk}/', update_data(details='', lat=''))
        self.assertContains(response, 'Please mark the location of the crime on the map.')
        self.assertContains(response, '<span class="errors">This field is required.</span>')


class HomePageTests(TestCase):
    def test_head_is_a_read(self):
        self.assertEqual(self.client.head('/').status_code, 200)

    def test_post_redirects_to_same_path(self):
        self.assertRedirects(self.client.post('/'), '/', fetch_redirect_response=False)

    def test_shows_real_total_beyond_the_200_cap(self):
        Crime.objects.bulk_create([
            Crime(headline=f'r{i}', date=date(2009, 1, 1), location='x', lat=3.0, lng=101.0,
                  zoom=9, details='x', author='a', password='!')
            for i in range(205)
        ])
        response = self.client.get('/')
        self.assertEqual(len(response.context['crimes']), 200)
        self.assertContains(response, 'Showing <strong>200</strong> of <strong>205</strong> Crime Reports')

    def test_newest_first_with_stable_order_for_equal_dates(self):
        a = make_crime(headline='same-day A', date=date(2009, 5, 1))
        b = make_crime(headline='same-day B', date=date(2009, 5, 1))
        make_crime(headline='older', date=date(2009, 1, 1))
        crimes = list(self.client.get('/').context['crimes'])
        self.assertEqual([c.headline for c in crimes], ['same-day A', 'same-day B', 'older'])
        self.assertLess(a.pk, b.pk)

    def test_comment_counts_without_a_query_per_report(self):
        crimes = [make_crime(headline=f'c{i}') for i in range(30)]
        ct = ContentType.objects.get_for_model(Crime)
        site = Site.objects.get_current()
        for _ in range(2):
            Comment.objects.create(content_type=ct, object_pk=str(crimes[0].pk), site=site,
                                   user_name='n', comment='c', submit_date=timezone.now())
        Comment.objects.create(content_type=ct, object_pk=str(crimes[1].pk), site=site,
                               user_name='n', comment='hidden', submit_date=timezone.now(),
                               is_public=False)
        with self.assertNumQueries(2):  # the reports with their counts, and the total
            response = self.client.get('/')
        self.assertContains(response, '// 2 comments', count=1)  # list; the popup text is built by maps.js (CR04)
        self.assertEqual({m['url']: m['comments'] for m in response.context['map_markers']}[f'/crime/show/{crimes[0].pk}/'], 2)
        counts = {c.pk: c.comment_count for c in response.context['crimes']}
        self.assertEqual(counts[crimes[0].pk], 2)
        self.assertEqual(counts[crimes[1].pk], 0)  # non-public comments are not counted


class TemplateSetTests(TestCase):
    def test_500_page_renders_without_context(self):
        html = render_to_string('500.html')
        self.assertIn('Something went wrong', html)

    def test_custom_404_page(self):
        response = self.client.get('/no-such-page/')
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, 'Whatever you are looking for, it is not here.', status_code=404)

    def test_stylesheet_uses_static_url(self):
        self.assertContains(self.client.get('/'), 'href="/static/stylesheets/base.css"')
