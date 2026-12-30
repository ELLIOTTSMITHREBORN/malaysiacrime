"""
Replacement for django.contrib.markup's markdown filter (removed in Django 1.7).

Markdown 3 removed safe_mode, so raw HTML is replaced with [HTML_REMOVED] via a
postprocessor and the rendered output is cleaned with an nh3 allowlist.
"""
import markdown as markdown_lib
import nh3
from django import template
from django.utils.safestring import mark_safe
from markdown.postprocessors import RawHtmlPostprocessor

register = template.Library()

ALLOWED_TAGS = {
    'p', 'br', 'hr', 'em', 'strong', 'code', 'pre', 'blockquote',
    'ul', 'ol', 'li', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'a', 'img',
}
ALLOWED_ATTRIBUTES = {'a': {'href', 'title'}, 'img': {'src', 'alt', 'title'}}
ALLOWED_SCHEMES = {'http', 'https', 'mailto'}


# markdown 3 dropped safe_mode and told everyone to bring their own sanitizer
# so we subclass RawHtmlPostprocessor to keep the 2009 [HTML_REMOVED] behavior
# instead of letting <img src=x onerror=...> turn into a real <img> tag
class _RemoveRawHtml(RawHtmlPostprocessor):
    def stash_to_string(self, text):
        return '[HTML_REMOVED]'


def _build_markdown():
    md = markdown_lib.Markdown()
    md.postprocessors.register(_RemoveRawHtml(md), 'raw_html', 30)
    return md


@register.filter(is_safe=True)
def markdown(value, arg=''):
    text = '' if value is None else str(value)
    html = _build_markdown().convert(text)
    cleaned = nh3.clean(
        html,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        url_schemes=ALLOWED_SCHEMES,
        link_rel=None,
    )
    return mark_safe(cleaned)
