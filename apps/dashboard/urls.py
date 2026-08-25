from django.urls import path

from . import views

app_name = "dashboard"

urlpatterns = [
    path("", views.overview, name="overview"),
    path("analytics/", views.analytics, name="analytics"),
    path("bulk-enroll/", views.bulk_enroll_picker, name="bulk_enroll_picker"),
    path("bulk-enroll/<slug:slug>/", views.bulk_enroll, name="bulk_enroll"),
]
