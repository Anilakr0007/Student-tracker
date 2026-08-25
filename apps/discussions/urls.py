from django.urls import path

from . import views

app_name = "discussions"

urlpatterns = [
    path("lesson/<int:lesson_id>/comment/", views.post_comment, name="post_comment"),
]
