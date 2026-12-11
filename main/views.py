from django.http import HttpResponseRedirect
from django.shortcuts import render

from crime.models import Crime


def index(request, template_name='main/index.html'):
    """Home page: the 200 most recent reports, newest first."""
    if request.method not in ('GET', 'HEAD'):
        return HttpResponseRedirect(request.path)

    crimes = list(Crime.objects.with_comment_count().order_by('-date', 'pk')[:200])
    return render(request, template_name, {
        'crimes': crimes,
        'total_count': Crime.objects.count(),
    })
