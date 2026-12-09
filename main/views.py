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
    """Marker data for the home page map, passed to JavaScript with json_script.

    Oldest first, as in 2009, so the newest marker is drawn on top. The text
    stays plain text: the script puts it into the popup with textContent.
    """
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
