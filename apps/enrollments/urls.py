from django.urls import path

from . import views

app_name = "enrollments"

urlpatterns = [
    path("my-courses/", views.my_courses, name="my_courses"),
    path("enroll/<slug:slug>/", views.enroll, name="enroll"),
    path("<int:enrollment_id>/lesson/<int:lesson_id>/", views.lesson_player, name="lesson_player"),
    path("lesson/<int:lesson_id>/heartbeat/", views.heartbeat, name="heartbeat"),
    path("lesson/<int:lesson_id>/complete/", views.mark_document_complete, name="mark_document_complete"),
    path("lesson/<int:lesson_id>/quiz-submit/", views.quiz_submit, name="quiz_submit"),
]
