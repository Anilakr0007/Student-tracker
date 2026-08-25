from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.courses.models import Course, Lesson
from apps.discussions.models import Comment
from apps.tracking.models import ActivityLog

from . import services
from .models import Enrollment, LessonProgress
from .tasks import send_enrollment_email_task


@login_required
def enroll(request, slug):
    courses = Course.objects.filter(status=Course.Status.PUBLISHED)
    if not request.user.is_superuser:
        courses = courses.filter(organization=request.user.organization)
    course = get_object_or_404(courses, slug=slug)
    enrollment, created = Enrollment.objects.get_or_create(user=request.user, course=course)
    if created:
        messages.success(request, f"You're enrolled in {course.title}.")
        send_enrollment_email_task.delay(enrollment.id)
    return redirect("enrollments:my_courses")


@login_required
def my_courses(request):
    enrollments = Enrollment.objects.filter(user=request.user).select_related("course")
    rows = []
    for enrollment in enrollments:
        next_lesson = None if enrollment.is_completed else services.next_incomplete_lesson(enrollment)
        rows.append({"enrollment": enrollment, "next_lesson": next_lesson})
    return render(request, "enrollments/my_courses.html", {"rows": rows})


def _get_enrollment_and_lesson(request, lesson_id):
    lesson = get_object_or_404(Lesson, id=lesson_id)
    enrollment = get_object_or_404(Enrollment, user=request.user, course=lesson.course)
    return enrollment, lesson


@login_required
def lesson_player(request, enrollment_id, lesson_id):
    enrollment = get_object_or_404(Enrollment, id=enrollment_id, user=request.user)
    lesson = get_object_or_404(Lesson, id=lesson_id, section__course=enrollment.course)

    services.get_or_create_progress(enrollment, lesson)
    ActivityLog.objects.create(user=request.user, lesson=lesson, event_type=ActivityLog.EventType.LESSON_VIEW)

    progress_map = {p.lesson_id: p for p in LessonProgress.objects.filter(enrollment=enrollment)}
    sections = enrollment.course.sections.prefetch_related("lessons")

    quiz_attempts = []
    if lesson.content_type == Lesson.ContentType.QUIZ:
        progress = progress_map.get(lesson.id)
        if progress:
            quiz_attempts = list(progress.quiz_attempts.all())

    comments = Comment.objects.filter(lesson=lesson).select_related("user")

    return render(
        request,
        "enrollments/lesson_player.html",
        {
            "enrollment": enrollment,
            "lesson": lesson,
            "sections": sections,
            "progress_map": progress_map,
            "quiz_attempts": quiz_attempts,
            "quiz_result": quiz_attempts[0] if quiz_attempts else None,
            "comments": comments,
        },
    )


@login_required
@require_POST
def heartbeat(request, lesson_id):
    enrollment, lesson = _get_enrollment_and_lesson(request, lesson_id)
    try:
        position = int(request.POST.get("position_seconds", 0))
    except (TypeError, ValueError):
        position = 0
    progress = services.record_heartbeat(enrollment, lesson, position)
    return JsonResponse(
        {"status": progress.status, "watched_pct": progress.watched_pct, "course_completion_pct": enrollment.completion_pct}
    )


@login_required
@require_POST
def mark_document_complete(request, lesson_id):
    enrollment, lesson = _get_enrollment_and_lesson(request, lesson_id)
    progress = services.mark_document_read(enrollment, lesson)
    return JsonResponse({"status": progress.status, "course_completion_pct": enrollment.completion_pct})


@login_required
@require_POST
def quiz_submit(request, lesson_id):
    enrollment, lesson = _get_enrollment_and_lesson(request, lesson_id)
    answers = {
        key.removeprefix("question_"): value
        for key, value in request.POST.items()
        if key.startswith("question_")
    }
    attempt = services.submit_quiz(enrollment, lesson, answers)
    return JsonResponse(
        {
            "score_pct": attempt.score_pct,
            "passed": attempt.passed,
            "course_completion_pct": enrollment.completion_pct,
        }
    )
