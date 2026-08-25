import csv
import io
from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.db.models import Count
from django.db.models.functions import TruncDate
from django.shortcuts import get_object_or_404, render
from django.utils import timezone

from apps.accounts.decorators import instructor_or_admin_required
from apps.accounts.models import User
from apps.courses.models import Course, Lesson
from apps.enrollments.models import Enrollment, LessonProgress
from apps.enrollments.tasks import send_enrollment_email_task
from apps.tracking.middleware import is_online
from apps.tracking.models import ActivityLog


def _managed_courses(request):
    """Courses this staff user is allowed to see/manage: a superuser (platform
    operator) gets everything, an org admin gets their whole organization, an
    instructor gets only the courses they teach.
    """
    if request.user.is_superuser:
        courses = Course.objects.all()
    else:
        courses = Course.objects.filter(organization=request.user.organization)
        if request.user.role == User.Role.INSTRUCTOR:
            courses = courses.filter(instructor=request.user)
    return courses


@instructor_or_admin_required
def overview(request):
    courses = _managed_courses(request)

    enrollments = (
        Enrollment.objects.filter(course__in=courses)
        .select_related("user", "course")
        .order_by("course__title", "-completion_pct")
    )

    cohort = request.GET.get("cohort", "").strip()
    if cohort:
        enrollments = enrollments.filter(cohort=cohort)
    cohorts = (
        Enrollment.objects.filter(course__in=courses)
        .exclude(cohort="")
        .values_list("cohort", flat=True)
        .distinct()
        .order_by("cohort")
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
            "cohorts": cohorts,
            "selected_cohort": cohort,
        },
    )


@instructor_or_admin_required
def bulk_enroll_picker(request):
    return render(request, "dashboard/bulk_enroll_picker.html", {"courses": _managed_courses(request)})


@instructor_or_admin_required
def bulk_enroll(request, slug):
    course = get_object_or_404(_managed_courses(request), slug=slug)

    results = None
    if request.method == "POST":
        csv_file = request.FILES.get("csv_file")
        default_cohort = request.POST.get("cohort", "").strip()
        if not csv_file:
            messages.error(request, "Choose a CSV file first.")
        else:
            results = _process_bulk_enroll(course, csv_file, default_cohort)

    return render(request, "dashboard/bulk_enroll.html", {"course": course, "results": results})


@instructor_or_admin_required
def analytics(request):
    courses = _managed_courses(request)

    course_id = request.GET.get("course", "").strip()
    selected_course = None
    if course_id.isdigit():
        selected_course = courses.filter(id=course_id).first()
    if selected_course is None:
        selected_course = courses.filter(status=Course.Status.PUBLISHED).first()

    funnel = []
    if selected_course:
        total_enrolled = Enrollment.objects.filter(course=selected_course).count()
        lessons = Lesson.objects.filter(section__course=selected_course).order_by("section__order", "order")
        for lesson in lessons:
            progress_qs = LessonProgress.objects.filter(lesson=lesson, enrollment__course=selected_course)
            reached = progress_qs.count()
            completed = progress_qs.filter(status=LessonProgress.Status.COMPLETED).count()
            funnel.append(
                {
                    "lesson": lesson,
                    "reached": reached,
                    "completed": completed,
                    "reached_pct": round(reached / total_enrolled * 100, 1) if total_enrolled else 0,
                    "completed_pct": round(completed / total_enrolled * 100, 1) if total_enrolled else 0,
                }
            )

    since = timezone.now() - timedelta(days=13)
    daily_counts = (
        ActivityLog.objects.filter(user__enrollments__course__in=courses, created_at__gte=since)
        .annotate(day=TruncDate("created_at"))
        .values("day")
        .annotate(count=Count("user", distinct=True))
    )
    daily_map = {row["day"]: row["count"] for row in daily_counts}
    today = timezone.localdate()
    series = [
        {"day": today - timedelta(days=offset), "count": daily_map.get(today - timedelta(days=offset), 0)}
        for offset in range(13, -1, -1)
    ]

    chart = _build_sparkline(series)

    return render(
        request,
        "dashboard/analytics.html",
        {
            "courses": courses,
            "selected_course": selected_course,
            "funnel": funnel,
            "series": series,
            "chart": chart,
        },
    )


def _build_sparkline(series, width=560, height=120, padding=12):
    max_count = max((row["count"] for row in series), default=0) or 1
    n = len(series)
    step = (width - 2 * padding) / (n - 1) if n > 1 else 0

    points = []
    for i, row in enumerate(series):
        x = round(padding + i * step, 1)
        y = round(height - padding - (row["count"] / max_count) * (height - 2 * padding), 1)
        points.append({"x": x, "y": y, "day": row["day"], "count": row["count"]})

    return {
        "width": width,
        "height": height,
        "polyline": " ".join(f"{p['x']},{p['y']}" for p in points),
        "points": points,
        "last": points[-1] if points else None,
        "grid_y": [padding, height / 2, height - padding],
    }


def _process_bulk_enroll(course, csv_file, default_cohort):
    """CSV format: one username or email per line, optional second column
    for a per-row cohort label (falls back to the form's cohort field).
    Only enrolls existing accounts in the *same organization* as the course
    — bulk enrollment never creates users and never crosses tenants.
    """
    decoded = csv_file.read().decode("utf-8-sig", errors="ignore")
    reader = csv.reader(io.StringIO(decoded))

    org_users = User.objects.filter(organization=course.organization)
    enrolled, already_enrolled, not_found = [], [], []
    for row in reader:
        if not row or not row[0].strip():
            continue
        identifier = row[0].strip()
        if identifier.lower() in ("username", "email"):
            continue  # skip an optional header row

        row_cohort = row[1].strip() if len(row) > 1 and row[1].strip() else default_cohort
        user = org_users.filter(username=identifier).first() or org_users.filter(
            email__iexact=identifier
        ).first()
        if not user:
            not_found.append(identifier)
            continue

        enrollment, created = Enrollment.objects.get_or_create(
            user=user, course=course, defaults={"cohort": row_cohort}
        )
        if created:
            enrolled.append(identifier)
            send_enrollment_email_task.delay(enrollment.id)
        else:
            already_enrolled.append(identifier)

    return {"enrolled": enrolled, "already_enrolled": already_enrolled, "not_found": not_found}
