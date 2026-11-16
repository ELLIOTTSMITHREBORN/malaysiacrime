"""
Replacement for django.contrib.markup's markdown filter (removed in Django 1.7).

Markdown 3 has no safe mode, so the HTML it produces is cleaned with an nh3
allow-list instead: only the tags Markdown itself emits, and only http, https
and mailto links.
"""
import markdown as markdown_lib
import nh3
from markdown.postprocessors import RawHtmlPostprocessor
from django import template
from django.utils.safestring import mark_safe

register = template.Library()

ALLOWED_TAGS = {
    'p', 'br', 'hr', 'em', 'strong', 'code', 'pre', 'blockquote',
    'ul', 'ol', 'li', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'a', 'img',
}
ALLOWED_ATTRIBUTES = {'a': {'href', 'title'}, 'img': {'src', 'alt', 'title'}}
ALLOWED_SCHEMES = {'http', 'https', 'mailto'}


class _RemoveRawHtml(RawHtmlPostprocessor):
    """Replace raw HTML with the text Markdown 2.0's safe mode used."""

    def stash_to_string(self, text):
        return '[HTML_REMOVED]'


def _markdown():
    md = markdown_lib.Markdown()
    md.postprocessors.register(_RemoveRawHtml(md), 'raw_html', 30)
    return md


@register.filter(is_safe=True)
def markdown(value, arg=''):
    # The legacy templates pass "safe"; output is always sanitized here.
    html = _markdown().convert(str(value))
    return mark_safe(nh3.clean(html, tags=ALLOWED_TAGS, attributes=ALLOWED_ATTRIBUTES,
                               url_schemes=ALLOWED_SCHEMES, link_rel=None))
