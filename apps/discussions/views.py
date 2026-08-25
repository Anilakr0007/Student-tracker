from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from apps.courses.models import Lesson
from apps.enrollments.models import Enrollment

from .models import Comment


def _can_comment(user, lesson):
    course = lesson.course
    if user.can_manage_courses and (course.instructor_id == user.id or user.is_admin_role or user.is_staff):
        return True
    return Enrollment.objects.filter(user=user, course=course).exists()


@login_required
@require_POST
def post_comment(request, lesson_id):
    lesson = get_object_or_404(Lesson, id=lesson_id)
    if not _can_comment(request.user, lesson):
        raise PermissionDenied("Enroll in this course to join the discussion.")

    body = request.POST.get("body", "").strip()
    if body:
        Comment.objects.create(lesson=lesson, user=request.user, body=body[:2000])
    else:
        messages.error(request, "Comment can't be empty.")

    next_url = request.POST.get("next", "")
    if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        next_url = "/"
    return redirect(next_url)
