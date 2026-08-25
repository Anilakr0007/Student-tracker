from django.urls import path

from . import views

app_name = "certificates"

urlpatterns = [
    path("<int:enrollment_id>/download/", views.download, name="download"),
]
