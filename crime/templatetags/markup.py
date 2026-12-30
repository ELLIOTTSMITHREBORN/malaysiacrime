"""
Interim stand-in for django.contrib.markup's ``markdown`` filter (removed in
Django 1.7), so ``{% load markup %}`` and ``|markdown:"safe"`` keep working in
the show, comment preview and comment posted templates.

It renders the text as escaped plain text with line breaks: no Markdown, and
no user HTML can reach the page. CR06 (fix/safe-markdown) replaces it with
Markdown 3 + nh3 under the same name and signature.
"""
from django import template
from django.template.defaultfilters import linebreaks
from django.utils.html import escape

register = template.Library()


# django killed contrib.markup in 1.7 and markdown 3 killed safe_mode so enjoy this sad little placeholder until CR06
@register.filter(is_safe=True)
def markdown(value, arg=''):
    return linebreaks(escape(value))
