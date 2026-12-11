from django.http import HttpResponseRedirect
from django.shortcuts import render
from django.urls import reverse
from django.utils.timesince import timesince

from crime.models import Crime


def index(request, template_name='main/index.html'):
    """Home page: the 200 most recent reports, newest first."""
    if request.method not in ('GET', 'HEAD'):
        return HttpResponseRedirect(request.path)

    crimes = list(Crime.objects.with_comment_count().order_by('-date', 'pk')[:200])
    return render(request, template_name, {
        'crimes': crimes,
        'total_count': Crime.objects.count(),
        'map_markers': map_markers(crimes),
    })


def map_markers(crimes):
    """Marker data for the home page map, passed to JavaScript with json_script."""
    # oldest first so newer pins sit on top same as 2009 also skipping whatever cursed inf/nan rows survived in the db
    markers = []
    for crime in reversed(crimes):
        point = crime.map_point()
        if point is None:
            continue
        markers.append({
            'lat': point['lat'],
            'lng': point['lng'],
            'url': reverse('crime-show', args=[crime.pk]),
            'headline': crime.headline,
            'location': crime.location,
            'ago': timesince(crime.date),
            'comments': crime.comment_count,
        })
    return markers
