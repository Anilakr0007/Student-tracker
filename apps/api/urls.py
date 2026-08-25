from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from . import views

app_name = "api"

urlpatterns = [
    path("auth/token/", TokenObtainPairView.as_view(), name="token_obtain"),
    path("auth/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("courses/", views.CourseListView.as_view(), name="course_list"),
    path("courses/<int:id>/", views.CourseDetailView.as_view(), name="course_detail"),
    path("courses/<int:id>/enroll/", views.EnrollView.as_view(), name="course_enroll"),
    path("enrollments/mine/", views.MyEnrollmentsView.as_view(), name="my_enrollments"),
    path("lessons/<int:id>/heartbeat/", views.HeartbeatView.as_view(), name="lesson_heartbeat"),
    path("lessons/<int:id>/complete/", views.MarkCompleteView.as_view(), name="lesson_complete"),
    path("lessons/<int:id>/quiz-submit/", views.QuizSubmitView.as_view(), name="lesson_quiz_submit"),
]
