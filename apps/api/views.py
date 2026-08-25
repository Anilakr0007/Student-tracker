from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.courses.models import Course, Lesson
from apps.enrollments import services
from apps.enrollments.models import Enrollment
from apps.enrollments.tasks import send_enrollment_email_task

from .serializers import CourseDetailSerializer, CourseListSerializer, EnrollmentSerializer


def _org_scoped_courses(user):
    """Same tenant boundary as the web app's catalog — a mobile client
    authenticated as an org's user only ever sees that org's courses.
    """
    qs = Course.objects.filter(status=Course.Status.PUBLISHED)
    if user.is_superuser:
        return qs
    return qs.filter(organization=user.organization)


class CourseListView(generics.ListAPIView):
    serializer_class = CourseListSerializer

    def get_queryset(self):
        return _org_scoped_courses(self.request.user).select_related("instructor")


class CourseDetailView(generics.RetrieveAPIView):
    serializer_class = CourseDetailSerializer
    lookup_field = "id"

    def get_queryset(self):
        return _org_scoped_courses(self.request.user).prefetch_related("sections__lessons")


class EnrollView(APIView):
    def post(self, request, id):
        course = get_object_or_404(_org_scoped_courses(request.user), id=id)
        enrollment, created = Enrollment.objects.get_or_create(user=request.user, course=course)
        if created:
            send_enrollment_email_task.delay(enrollment.id)
        return Response(
            EnrollmentSerializer(enrollment).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class MyEnrollmentsView(generics.ListAPIView):
    serializer_class = EnrollmentSerializer

    def get_queryset(self):
        return Enrollment.objects.filter(user=self.request.user).select_related("course", "course__instructor")


def _get_enrollment_and_lesson(user, lesson_id):
    lesson = get_object_or_404(Lesson, id=lesson_id)
    enrollment = get_object_or_404(Enrollment, user=user, course=lesson.course)
    return enrollment, lesson


class HeartbeatView(APIView):
    def post(self, request, id):
        enrollment, lesson = _get_enrollment_and_lesson(request.user, id)
        try:
            position = int(request.data.get("position_seconds", 0))
        except (TypeError, ValueError):
            position = 0
        progress = services.record_heartbeat(enrollment, lesson, position)
        return Response(
            {
                "status": progress.status,
                "watched_pct": progress.watched_pct,
                "course_completion_pct": enrollment.completion_pct,
            }
        )


class MarkCompleteView(APIView):
    def post(self, request, id):
        enrollment, lesson = _get_enrollment_and_lesson(request.user, id)
        progress = services.mark_document_read(enrollment, lesson)
        return Response({"status": progress.status, "course_completion_pct": enrollment.completion_pct})


class QuizSubmitView(APIView):
    def post(self, request, id):
        enrollment, lesson = _get_enrollment_and_lesson(request.user, id)
        answers = request.data.get("answers", {})
        if not isinstance(answers, dict):
            return Response({"detail": "answers must be an object of question_id -> choice_id."}, status=400)
        attempt = services.submit_quiz(enrollment, lesson, {str(k): str(v) for k, v in answers.items()})
        return Response(
            {
                "score_pct": attempt.score_pct,
                "passed": attempt.passed,
                "course_completion_pct": enrollment.completion_pct,
            }
        )
