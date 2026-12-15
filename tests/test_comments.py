"""CR05 (adapt/comments): comment preview, post, CSRF, and timezone checks."""
import re
from html.parser import HTMLParser
from urllib.parse import urlsplit

from django.contrib.contenttypes.models import ContentType
from django.contrib.sites.models import Site
from django.test import Client, TestCase
from django.utils import timezone
from django_comments.models import Comment

from tests.test_views_forms import make_crime


class _InputCollector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.values = {}

    def handle_starttag(self, tag, attrs):
        if tag == 'input':
            attr_map = dict(attrs)
            name = attr_map.get('name')
            if name:
                self.values[name] = attr_map.get('value', '')


def _extract_inputs(html: str) -> dict[str, str]:
    parser = _InputCollector()
    parser.feed(html)
    return parser.values


class CommentFlowTests(TestCase):
    def setUp(self):
        self.crime = make_crime()
        self.show_url = f'/crime/show/{self.crime.pk}/'

    def _base_comment_payload(self, client: Client, **overrides) -> dict[str, str]:
        page = client.get(self.show_url)
        self.assertEqual(page.status_code, 200)
        inputs = _extract_inputs(page.content.decode())
        payload = {
            'csrfmiddlewaretoken': inputs.get('csrfmiddlewaretoken', ''),
            'content_type': inputs['content_type'],
            'object_pk': inputs['object_pk'],
            'timestamp': inputs['timestamp'],
            'security_hash': inputs['security_hash'],
            'honeypot': '',
            'name': 'Witness',
            'email': 'witness@example.com',
            'url': '',
            'comment': 'Saw a white sedan leaving the junction.',
        }
        payload.update(overrides)
        return payload

    def test_detail_page_renders_comment_form_metadata(self):
        response = self.client.get(self.show_url)
        inputs = _extract_inputs(response.content.decode())
        for field in (
            'csrfmiddlewaretoken',
            'content_type',
            'object_pk',
            'timestamp',
            'security_hash',
        ):
            with self.subTest(field=field):
                self.assertIn(field, inputs)
                self.assertTrue(inputs[field])
        self.assertContains(response, 'name="honeypot"')
        self.assertContains(response, 'action="/comments/post/"')

    def test_preview_then_post_two_step_flow(self):
        # django_comments renders a fresh form on preview.html and it silently 403s
        # on the second submit if you forget csrf_token on preview too
        csrf_client = Client(enforce_csrf_checks=True)
        payload = self._base_comment_payload(csrf_client)

        preview = csrf_client.post('/comments/post/', dict(payload, preview='Preview'))
        self.assertEqual(preview.status_code, 200)
        self.assertTemplateUsed(preview, 'comments/preview.html')
        self.assertContains(preview, '<h1>Preview Your Comment</h1>')
        self.assertContains(preview, 'Saw a white sedan leaving the junction.')

        preview_inputs = _extract_inputs(preview.content.decode())
        self.assertTrue(preview_inputs.get('csrfmiddlewaretoken'))

        submit_payload = dict(
            payload,
            csrfmiddlewaretoken=preview_inputs['csrfmiddlewaretoken'],
            security_hash=preview_inputs['security_hash'],
            timestamp=preview_inputs['timestamp'],
            post='Post',
        )
        posted = csrf_client.post('/comments/post/', submit_payload)
        self.assertEqual(posted.status_code, 302)
        loc = urlsplit(posted['Location'])
        self.assertEqual(loc.path, '/comments/posted/')

        done = csrf_client.get(f'{loc.path}?{loc.query}')
        self.assertEqual(done.status_code, 200)
        self.assertTemplateUsed(done, 'comments/posted.html')
        self.assertContains(done, f'href="{self.show_url}"')
        self.assertEqual(Comment.objects.count(), 1)

        show_after = csrf_client.get(self.show_url)
        self.assertContains(show_after, '// 1 comment')
        self.assertContains(show_after, 'Saw a white sedan leaving the junction.')

        home_after = csrf_client.get('/')
        self.assertContains(home_after, '// 1 comment')

    def test_tampered_security_hash_returns_400(self):
        payload = self._base_comment_payload(self.client, security_hash='0' * 40, post='Post')
        response = self.client.post('/comments/post/', payload)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Comment.objects.count(), 0)

    def test_honeypot_blocks_comment_persistence(self):
        payload = self._base_comment_payload(self.client, honeypot='spam-bot', post='Post')
        response = self.client.post('/comments/post/', payload)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Comment.objects.count(), 0)

    def test_cross_site_post_without_csrf_returns_403(self):
        payload = self._base_comment_payload(self.client, post='Post')
        payload.pop('csrfmiddlewaretoken', None)
        strict = Client(enforce_csrf_checks=True)
        response = strict.post(
            '/comments/post/',
            payload,
            HTTP_ORIGIN='https://evil.example',
            HTTP_REFERER='https://evil.example/form.html',
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(Comment.objects.count(), 0)

    def test_posted_page_without_query_param_returns_200(self):
        response = self.client.get('/comments/posted/')
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'comments/posted.html')
        self.assertContains(response, 'Back to <a href="/">Home</a>')

    def test_aware_comment_submit_date_renders_non_empty_timesince(self):
        # spike P6: passing naive now into timesince made django swallow TypeError
        # and print "written about  ago" with nothing in the middle
        ct = ContentType.objects.get_for_model(self.crime)
        Comment.objects.create(
            content_type=ct,
            object_pk=str(self.crime.pk),
            site=Site.objects.get_current(),
            user_name='Reader',
            comment='Confirmed on site.',
            submit_date=timezone.now(),
        )
        response = self.client.get(self.show_url)
        html = response.content.decode()
        match = re.search(r'written about <strong>(.*?)</strong> ago', html)
        self.assertIsNotNone(match)
        self.assertTrue(match.group(1).strip())
