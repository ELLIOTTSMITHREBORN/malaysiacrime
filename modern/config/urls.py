from django.contrib import admin
from django.urls import include, path

from crime.views import not_ported

urlpatterns = [
    # Spike only: the home page is not ported yet.
    path('', not_ported, name='main-index'),
    path('crime/', include('crime.urls')),
    path('comments/', include('django_comments.urls')),
    path('admin/', admin.site.urls),
]
