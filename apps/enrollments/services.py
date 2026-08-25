from django.conf import settings
from django.utils import timezone

from apps.courses.models import Lesson
from apps.tracking.models import ActivityLog

from .models import Enrollment, LessonProgress, QuizAttempt

WATCH_THRESHOLD = getattr(settings, "COMPLETION_WATCH_THRESHOLD", 90)


def get_or_create_progress(enrollment, lesson):
    progress, created = LessonProgress.objects.get_or_create(enrollment=enrollment, lesson=lesson)
    if created or progress.first_accessed_at is None:
        progress.first_accessed_at = timezone.now()
        if progress.status == LessonProgress.Status.NOT_STARTED:
            progress.status = LessonProgress.Status.IN_PROGRESS
        progress.save(update_fields=["first_accessed_at", "status"])
    return progress


def _complete_progress(progress):
    progress.status = LessonProgress.Status.COMPLETED
    progress.watched_pct = 100
    progress.completed_at = timezone.now()


def record_heartbeat(enrollment, lesson, position_seconds):
    progress = get_or_create_progress(enrollment, lesson)
    duration = lesson.duration_seconds or 0
    if duration:
        watched_pct = min(100.0, round(position_seconds / duration * 100, 1))
        progress.watched_pct = max(progress.watched_pct, watched_pct)
    progress.last_position_seconds = max(progress.last_position_seconds, position_seconds)

    if progress.status != LessonProgress.Status.COMPLETED and progress.watched_pct >= WATCH_THRESHOLD:
        _complete_progress(progress)
    progress.save()

    ActivityLog.objects.create(
        user=enrollment.user,
        lesson=lesson,
        event_type=ActivityLog.EventType.VIDEO_HEARTBEAT,
        metadata={"position_seconds": position_seconds, "watched_pct": progress.watched_pct},
    )
    recompute_course_completion(enrollment)
    return progress


def mark_document_read(enrollment, lesson):
    progress = get_or_create_progress(enrollment, lesson)
    _complete_progress(progress)
    progress.save()

    ActivityLog.objects.create(user=enrollment.user, lesson=lesson, event_type=ActivityLog.EventType.DOC_COMPLETE)
    recompute_course_completion(enrollment)
    return progress


def submit_quiz(enrollment, lesson, answers):
    """answers: dict mapping question id (str) -> chosen choice id (str)."""
    quiz = lesson.quiz
    questions = list(quiz.questions.prefetch_related("choices"))
    correct = 0
    for question in questions:
        chosen_id = answers.get(str(question.id))
        if chosen_id and question.choices.filter(id=chosen_id, is_correct=True).exists():
            correct += 1
    score_pct = round(correct / len(questions) * 100, 1) if questions else 0
    passed = score_pct >= quiz.passing_score_pct

    progress = get_or_create_progress(enrollment, lesson)
    attempt = QuizAttempt.objects.create(lesson_progress=progress, score_pct=score_pct, passed=passed)
    if passed:
        _complete_progress(progress)
    progress.save()

    ActivityLog.objects.create(
        user=enrollment.user,
        lesson=lesson,
        event_type=ActivityLog.EventType.QUIZ_SUBMIT,
        metadata={"score_pct": score_pct, "passed": passed},
    )
    recompute_course_completion(enrollment)
    return attempt


def recompute_course_completion(enrollment):
    total = Lesson.objects.filter(section__course=enrollment.course).count()
    if total == 0:
        return
    completed = LessonProgress.objects.filter(
        enrollment=enrollment, status=LessonProgress.Status.COMPLETED
    ).count()
    pct = round(completed / total * 100, 1)

    just_completed = pct >= 100 and enrollment.completed_at is None
    enrollment.completion_pct = pct
    if just_completed:
        enrollment.completed_at = timezone.now()
    enrollment.save(update_fields=["completion_pct", "completed_at"])

    if just_completed:
        from apps.certificates.tasks import issue_certificate_task

        issue_certificate_task.delay(enrollment.id)


def next_incomplete_lesson(enrollment):
    progress_by_lesson = {
        p.lesson_id: p for p in LessonProgress.objects.filter(enrollment=enrollment)
    }
    for section in enrollment.course.sections.prefetch_related("lessons"):
        for lesson in section.lessons.all():
            progress = progress_by_lesson.get(lesson.id)
            if progress is None or progress.status != LessonProgress.Status.COMPLETED:
                return lesson
    return None
