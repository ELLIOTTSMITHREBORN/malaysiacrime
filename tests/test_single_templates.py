"""
restructure/single-templates: one template set, and the tests see the real one.

In 2009, crime/templates/crime/{create,show,update}.html were skeleton copies
of the real pages in templates/crime/, and crime/tests/__init__.py emptied
TEMPLATE_DIRS so the tests rendered the skeletons. These tests keep the
duplicate count at 0.
"""
from collections import defaultdict
from pathlib import Path

from django.conf import settings
from django.template import engines
from django.test import SimpleTestCase, TestCase

PROJECT_TEMPLATES = Path(settings.BASE_DIR) / 'templates'
OUR_APPS = ('crime', 'main')


def repo_template_names():
    """Template name -> every file in the repository that provides it."""
    names = defaultdict(list)
    roots = [PROJECT_TEMPLATES] + [Path(settings.BASE_DIR) / app / 'templates' for app in OUR_APPS]
    for root in roots:
        for path in root.rglob('*.html') if root.is_dir() else ():
            names[path.relative_to(root).as_posix()].append(path)
    return names


class SingleTemplateSetTests(SimpleTestCase):
    def test_no_template_name_is_provided_twice(self):
        duplicates = {name: paths for name, paths in repo_template_names().items() if len(paths) > 1}
        self.assertEqual(duplicates, {})

    def test_our_apps_have_no_template_folders(self):
        for app in OUR_APPS:
            with self.subTest(app=app):
                self.assertFalse((Path(settings.BASE_DIR) / app / 'templates').exists())

    def test_every_template_resolves_to_the_project_copy(self):
        engine = engines['django'].engine
        for name in repo_template_names():
            with self.subTest(template=name):
                template, origin = engine.find_template(name)
                self.assertEqual(Path(origin.name).resolve(), (PROJECT_TEMPLATES / name).resolve())

    def test_template_dirs_point_at_the_project_folder(self):
        dirs = [Path(d).resolve() for d in settings.TEMPLATES[0]['DIRS']]
        self.assertEqual(dirs, [PROJECT_TEMPLATES.resolve()])


class RealPagesAreTestedTests(TestCase):
    """Markers that exist only in the real templates, never in the 2009 skeletons."""

    fixtures = ['crimes']

    def test_pages_render_the_real_templates(self):
        pages = {
            '/': ('main/index.html', 'Crime Reports'),
            '/crime/show/1/': ('crime/show.html', 'Update this Crime Report'),
            '/crime/create/': ('crime/create.html', '<h1>Report a Crime</h1>'),
            '/crime/update/1/': ('crime/update.html', '<h1>Update Crime Report</h1>'),
        }
        for path, (template, marker) in pages.items():
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertTemplateUsed(response, template)
                self.assertTemplateUsed(response, 'base.html')
                self.assertContains(response, marker)
