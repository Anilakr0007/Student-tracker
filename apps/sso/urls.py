from django.urls import path

from . import views

app_name = "sso"

urlpatterns = [
    path("<slug:org_slug>/start/", views.start, name="start"),
    path("callback/", views.callback, name="callback"),
]
