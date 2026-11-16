from django.urls import path

from . import views

urlpatterns = [
    path('show/<int:id>/', views.show, name='crime-show'),
    # Spike only: linked from base.html and show.html, not ported yet.
    path('create/', views.not_ported, name='crime-create'),
    path('update/<int:id>/', views.not_ported, name='crime-update'),
]
