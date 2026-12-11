# -*- coding: utf-8 -*-
"""
Python 2.7 / Django 1.1.4 in-process helper for verify_code_reading.py.

Executes inside the legacy application environment to inspect internal state
not observable over HTTP: form.errors, SQL query counts, and raw HTML output
from the markdown:"safe" template filter. Writes a single JSON payload to stdout.

Usage:
    python2 legacy_inprocess.py <app_dir> <command> [args...]

Note: <app_dir> must be a checkout directory named "malaysiacrime".
"""
import json
import os
import sys

app_dir = os.path.abspath(sys.argv[1])
command = sys.argv[2]

# Match manage.py import layout: project package "malaysiacrime" plus top-level apps.
sys.path.insert(0, os.path.dirname(app_dir))
sys.path.insert(0, app_dir)
os.environ['DJANGO_SETTINGS_MODULE'] = 'malaysiacrime.settings'

from django.db import connection  # noqa: E402
from django.test.client import Client  # noqa: E402


def form_errors(data):
    from crime.forms import CrimeCreateForm
    form = CrimeCreateForm(data)
    form.is_valid()
    return dict((k, [unicode(e) for e in v]) for k, v in form.errors.items())


def home_query_count():
    from django.conf import settings
    assert settings.DEBUG, 'DEBUG must be enabled to record connection.queries'
    connection.queries = []
    response = Client().get('/')
    return {'status': response.status_code, 'queries': len(connection.queries)}


def markdown_safe(payloads):
    from django.template import Context, Template
    template = Template('{% load markup %}{{ value|markdown:"safe" }}')
    return [template.render(Context({'value': p})) for p in payloads]


if command == 'form-errors':
    result = form_errors(json.loads(sys.argv[3]))
elif command == 'home-queries':
    result = home_query_count()
elif command == 'markdown':
    result = markdown_safe(json.loads(sys.argv[3]))
else:
    raise SystemExit('Unknown command: %s' % command)

print(json.dumps(result))
