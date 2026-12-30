"""
CR04 (adapt/leaflet-maps): Leaflet + OpenStreetMap, map data through json_script.

F03c: in 2009 the home page pasted headline and location into a JavaScript
string. Django's HTML escaping does not stop "\\x3cimg ...\\x3e", which the JS
string literal turns back into "<img ...>" inside the info window. Now the
data goes through json_script and maps.js puts it in the popup with
textContent, so the payload is only text.
"""
import json
import re
from datetime import date

from django.contrib.staticfiles import finders
from django.test import TestCase, override_settings

from crime.models import Crime
from tests.test_views_forms import VALID, make_crime

PAYLOAD = '\\x3cimg src=x onerror=alert(1)\\x3e'
PAGES = ('/', '/crime/create/', '/crime/show/{pk}/', '/crime/update/{pk}/')


def json_script(response, element_id):
    html = response.content.decode()
    match = re.search(
        r'<script id="%s" type="application/json">(.*?)</script>' % re.escape(element_id), html, re.S)
    assert match, f'no json_script #{element_id}'
    return json.loads(match.group(1))


class NoGoogleMapsTests(TestCase):
    def setUp(self):
        self.crime = make_crime()

    def test_pages_load_leaflet_and_not_maps_v2(self):
        for path in PAGES:
            response = self.client.get(path.format(pk=self.crime.pk))
            with self.subTest(path=path):
                self.assertEqual(response.status_code, 200)
                for old in ('maps.google.com', 'markermanager', 'GMap2', 'GLatLng',
                            'onload="initialize()"', 'GUnload', 'ABQIAAAA'):
                    self.assertNotContains(response, old)
                self.assertContains(response, 'vendor/leaflet-1.9.4/leaflet.js')
                self.assertContains(response, 'vendor/leaflet-1.9.4/leaflet.css')
                self.assertContains(response, 'js/maps.js')
                self.assertContains(response, 'data-map=')

    def test_static_files_exist(self):
        for path in ('vendor/leaflet-1.9.4/leaflet.js', 'vendor/leaflet-1.9.4/leaflet.css',
                     'vendor/leaflet-1.9.4/images/marker-icon.png', 'js/maps.js'):
            self.assertIsNotNone(finders.find(path), path)

    @override_settings(OSM_TILE_URL='https://tiles.example/{z}/{x}/{y}.png', OSM_TILE_ATTRIBUTION='Example')
    def test_tile_server_comes_from_settings(self):
        tiles = json_script(self.client.get('/'), 'map-tiles')
        self.assertEqual(tiles, {'url': 'https://tiles.example/{z}/{x}/{y}.png', 'attribution': 'Example'})


class MapDataTests(TestCase):
    def test_index_markers_oldest_first(self):
        old = make_crime(headline='Old', date=date(2009, 1, 1), lat=1.5, lng=103.5)
        new = make_crime(headline='New', date=date(2009, 3, 1), lat=3.1, lng=101.6)
        markers = json_script(self.client.get('/'), 'map-data')
        self.assertEqual([m['headline'] for m in markers], ['Old', 'New'])
        self.assertEqual(markers[0]['url'], f'/crime/show/{old.pk}/')
        self.assertEqual((markers[1]['lat'], markers[1]['lng']), (3.1, 101.6))
        self.assertEqual(set(markers[0]), {'lat', 'lng', 'url', 'headline', 'location', 'ago', 'comments'})
        self.assertNotIn('password', json.dumps(markers))
        self.assertEqual(new.pk, Crime.objects.latest('date').pk)

    def test_show_and_update_get_the_stored_point(self):
        crime = make_crime(lat=3.1, lng=101.1, zoom=13)
        for path in (f'/crime/show/{crime.pk}/', f'/crime/update/{crime.pk}/'):
            with self.subTest(path=path):
                self.assertEqual(json_script(self.client.get(path), 'map-data'),
                                 {'lat': 3.1, 'lng': 101.1, 'zoom': 13})

    def test_non_finite_coordinates_do_not_break_the_page(self):
        # json.dumps(inf) gives "Infinity", which JSON.parse rejects.
        bad = make_crime(headline='Broken', lat=float('inf'), lng=101.1)
        make_crime(headline='Fine')
        markers = json_script(self.client.get('/'), 'map-data')
        self.assertEqual([m['headline'] for m in markers], ['Fine'])
        self.assertIsNone(json_script(self.client.get(f'/crime/show/{bad.pk}/'), 'map-data'))

    def test_create_form_rejects_non_finite_coordinates(self):
        response = self.client.post('/crime/create/', dict(VALID, lat='inf'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Please mark the location of the crime on the map.')


class InjectionTests(TestCase):
    def setUp(self):
        self.crime = make_crime(headline=f'Robbery {PAYLOAD}', location=f'Jalan {PAYLOAD}"</script>')

    def test_payload_is_not_inside_inline_javascript(self):
        html = self.client.get('/').content.decode()
        for script in re.findall(r'<script(?![^>]*application/json)[^>]*>(.*?)</script>', html, re.S):
            self.assertNotIn('Robbery', script)
            self.assertNotIn('Jalan', script)

    def test_payload_survives_as_text_in_json(self):
        response = self.client.get('/')
        self.assertNotContains(response, '"</script>')   # json_script escapes < > &
        marker = json_script(response, 'map-data')[0]
        self.assertEqual(marker['headline'], f'Robbery {PAYLOAD}')
        self.assertEqual(marker['location'], f'Jalan {PAYLOAD}"</script>')

    def test_maps_js_never_builds_html_strings(self):
        source = open(finders.find('js/maps.js'), encoding='utf-8').read()
        code = re.sub(r'/\*.*?\*/|//[^\n]*', '', source, flags=re.S)
        self.assertNotIn('innerHTML', code)
        self.assertNotIn('insertAdjacentHTML', code)
        self.assertNotIn('document.write', code)
        self.assertIn('textContent', code)


class MapHintTests(TestCase):
    def test_pages_explain_how_to_mark_the_location(self):
        crime = make_crime()
        for path in ('/crime/create/', f'/crime/update/{crime.pk}/'):
            with self.subTest(path=path):
                self.assertContains(self.client.get(path), 'Click the map to mark where it happened.')

    def test_missing_hidden_fields_show_the_map_error(self):
        for field in ('lat', 'lng', 'zoom'):
            data = {k: v for k, v in VALID.items() if k != field}
            with self.subTest(field=field):
                response = self.client.post('/crime/create/', data)
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, 'Please mark the location of the crime on the map.')
        self.assertEqual(Crime.objects.count(), 0)
