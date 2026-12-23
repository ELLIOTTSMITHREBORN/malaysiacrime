"""CR08 (fix/input-validation): Malaysia bounding box, zoom range, finite floats, and dates."""
from datetime import date, timedelta

from django.test import TestCase
from django.utils import timezone

from crime.models import Crime
from tests.test_views_forms import VALID, make_crime, update_data


class CoordinateAndDateValidationTests(TestCase):
    def test_valid_points_across_peninsular_and_east_malaysia(self):
        points = [
            ('Johor Bahru', '1.4927', '103.7414', '12'),
            ('Kangar, Perlis', '6.4414', '100.1986', '13'),
            ('Kuching, Sarawak', '1.5533', '110.3592', '14'),
            ('Kudat, Sabah', '6.8831', '116.8466', '11'),
        ]
        for label, lat, lng, zoom in points:
            with self.subTest(place=label):
                resp = self.client.post(
                    '/crime/create/',
                    dict(VALID, headline=f'Report {label}', lat=lat, lng=lng, zoom=zoom),
                )
                self.assertEqual(resp.status_code, 302)

        crime = make_crime()
        update_resp = self.client.post(
            f'/crime/update/{crime.pk}/',
            update_data(lat='1.5533', lng='110.3592', zoom='15'),
        )
        self.assertEqual(update_resp.status_code, 302)

    def test_out_of_bounds_coordinates_rejected_with_visible_errors(self):
        cases = [
            {'lat': '80', 'lng': '60'},    # old 2009 test posted Arctic coordinates
            {'lat': '999'},
            {'lat': '0.5'},
            {'lng': '95.0'},
            {'lng': '125.0'},
        ]
        for overrides in cases:
            with self.subTest(overrides=overrides):
                resp = self.client.post('/crime/create/', dict(VALID, **overrides))
                self.assertEqual(resp.status_code, 200)
                self.assertContains(resp, '<span class="errors">')
                self.assertEqual(Crime.objects.count(), 0)

        crime = make_crime()
        for overrides in ({'lat': '999'}, {'lng': '130.0'}):
            with self.subTest(update=overrides):
                resp = self.client.post(f'/crime/update/{crime.pk}/', update_data(**overrides))
                self.assertEqual(resp.status_code, 200)
                self.assertContains(resp, '<span class="errors">')

    def test_non_finite_coordinates_return_200_not_500(self):
        for overrides in ({'lat': 'nan'}, {'lat': 'inf'}, {'lng': '-inf'}):
            with self.subTest(overrides=overrides):
                resp = self.client.post('/crime/create/', dict(VALID, **overrides))
                self.assertEqual(resp.status_code, 200)
                self.assertContains(resp, 'Please mark the location of the crime on the map.')
                self.assertEqual(Crime.objects.count(), 0)

    def test_invalid_zoom_rejected_on_create_and_update(self):
        for bad_zoom in ('-5', '19'):
            with self.subTest(zoom=bad_zoom):
                resp = self.client.post('/crime/create/', dict(VALID, zoom=bad_zoom))
                self.assertEqual(resp.status_code, 200)
                self.assertContains(resp, 'Zoom level must be between 0 and 18.')

        crime = make_crime()
        resp = self.client.post(f'/crime/update/{crime.pk}/', update_data(zoom='25'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Zoom level must be between 0 and 18.')

    def test_future_dates_rejected_and_legacy_format_accepted(self):
        today = timezone.localdate()
        tomorrow = (today + timedelta(days=1)).isoformat()
        for bad_date in (tomorrow, '2036-01-01'):
            with self.subTest(date=bad_date):
                resp = self.client.post('/crime/create/', dict(VALID, date=bad_date))
                self.assertEqual(resp.status_code, 200)
                self.assertContains(resp, 'The crime date cannot be in the future.')

        r_today = self.client.post('/crime/create/', dict(VALID, date=today.isoformat()))
        self.assertEqual(r_today.status_code, 302)

        r_legacy = self.client.post('/crime/create/', dict(VALID, headline='Legacy fmt', date='21 Mar 2009'))
        self.assertEqual(r_legacy.status_code, 302)
        self.assertEqual(Crime.objects.get(headline='Legacy fmt').date, date(2009, 3, 21))
