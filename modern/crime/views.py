from datetime import datetime

from django.http import HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404, render

from .models import Crime


def show(request, id, template_name='crime/show.html'):
    """
    Show a reported crime.
    """
    if request.method == 'GET':
        crime = get_object_or_404(Crime, pk=id)
    else:
        return HttpResponseRedirect(request.path)

    return render(request, template_name, {
        'crime': crime,
        'now': datetime.now(),
    })


def not_ported(request, *args, **kwargs):
    """Spike only: stands in for views that base.html and show.html link to."""
    return HttpResponse('Not ported in this spike.', status=501, content_type='text/plain')
