from django.conf import settings
from django.shortcuts import render

from apps.accounts.decorators import instructor_or_admin_required
from apps.courses.models import Course
from apps.enrollments.models import Enrollment
from apps.tracking.middleware import is_online
from apps.tracking.models import ActivityLog


@instructor_or_admin_required
def overview(request):
    courses = Course.objects.all()
    if request.user.role == request.user.Role.INSTRUCTOR:
        courses = courses.filter(instructor=request.user)

    enrollments = (
        Enrollment.objects.filter(course__in=courses)
        .select_related("user", "course")
        .order_by("course__title", "-completion_pct")
    )

    window = getattr(settings, "ONLINE_WINDOW_MINUTES", 5)
    roster = []
    online_count = 0
    for enrollment in enrollments:
        online = is_online(enrollment.user_id, window)
        if online:
            online_count += 1
        roster.append({"enrollment": enrollment, "online": online})

    recent_activity = (
        ActivityLog.objects.filter(user__enrollments__course__in=courses)
        .select_related("user", "lesson")
        .distinct()
        .order_by("-created_at")[:50]
    )

    total = enrollments.count()
    completed = enrollments.filter(completed_at__isnull=False).count()
    completion_rate = round(completed / total * 100, 1) if total else 0

    return render(
        request,
        "dashboard/overview.html",
        {
            "courses": courses,
            "roster": roster,
            "online_count": online_count,
            "recent_activity": recent_activity,
            "total_enrollments": total,
            "completed_enrollments": completed,
            "completion_rate": completion_rate,
        },
    )
