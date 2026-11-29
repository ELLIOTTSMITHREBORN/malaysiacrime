"""Root URL configuration for MalaysiaCrime (Django 5.2 LTS)."""
from django.conf import settings
from django.contrib import admin
from django.contrib.staticfiles.urls import staticfiles_urlpatterns
from django.urls import include, path

urlpatterns = [
    path('', include('main.urls')),
    path('crime/', include('crime.urls')),
    path('comments/', include('django_comments.urls')),
    path('admin/', admin.site.urls),
]

if settings.DEBUG:
    urlpatterns += staticfiles_urlpatterns()
