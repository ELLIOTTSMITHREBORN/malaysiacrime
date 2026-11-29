from django.urls import path

from . import views

urlpatterns = [
    path('show/<int:id>/', views.show, name='crime-show'),
    path('create/', views.create, name='crime-create'),
    path('update/<int:id>/', views.update, name='crime-update'),
]
