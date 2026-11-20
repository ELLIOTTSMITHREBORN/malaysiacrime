"""Root URL configuration for MalaysiaCrime (Django 5.2 LTS)."""
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('comments/', include('django_comments.urls')),
    path('admin/', admin.site.urls),
    # Application routes ('main.urls' at '' and 'crime.urls' at 'crime/')
    # are attached in CR03 once views and forms are ported to Python 3.
]
