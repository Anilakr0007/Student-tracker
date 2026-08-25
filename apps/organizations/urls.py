from django.urls import path

from . import views

app_name = "organizations"

urlpatterns = [
    path("", views.picker, name="picker"),
    path("<slug:slug>/", views.org_home, name="org_home"),
]
