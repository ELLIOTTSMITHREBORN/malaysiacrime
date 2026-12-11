"""Root URL configuration for MalaysiaCrime (Django 5.2 LTS)."""
from django.conf import settings
from django.contrib import admin
from django.contrib.staticfiles.urls import staticfiles_urlpatterns
from django.http import HttpResponse
from django.urls import include, path


def not_ported_yet(request, *args, **kwargs):
    """Temporary HTTP 501 placeholder until CR02/CR03 port domain models and views."""
    return HttpResponse(
        'Route registered in config.urls; view implementation scheduled for CR03.',
        status=501,
        content_type='text/plain; charset=utf-8',
    )


urlpatterns = [
    path('', not_ported_yet, name='main-index'),
    path('crime/show/<int:id>/', not_ported_yet, name='crime-show'),
    path('crime/create/', not_ported_yet, name='crime-create'),
    path('crime/update/<int:id>/', not_ported_yet, name='crime-update'),
    path('comments/', include('django_comments.urls')),
    path('admin/', admin.site.urls),
]

if settings.DEBUG:
    urlpatterns += staticfiles_urlpatterns()
