from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

from apps.accounts.models import User
from apps.enrollments.models import Enrollment

from .models import Course


def _org_scoped(request, courses):
    """Superusers (platform operators) can browse across every tenant;
    everyone else only ever sees their own organization's courses.
    """
    if request.user.is_superuser:
        return courses
    return courses.filter(organization=request.user.organization)


def catalog(request):
    # No org context to scope a catalog by yet — send anonymous visitors to
    # pick their organization first (see apps.organizations for the public,
    # pre-login course preview).
    if not request.user.is_authenticated or (
        request.user.organization_id is None and not request.user.is_superuser
    ):
        return redirect("organizations:picker")

    courses = _org_scoped(request, Course.objects.filter(status=Course.Status.PUBLISHED)).select_related(
        "instructor", "organization"
    )

    query = request.GET.get("q", "").strip()
    if query:
        courses = courses.filter(Q(title__icontains=query) | Q(description__icontains=query))

    instructor_id = request.GET.get("instructor", "").strip()
    if instructor_id.isdigit():
        courses = courses.filter(instructor_id=instructor_id)

    enrolled_ids = set(
        Enrollment.objects.filter(user=request.user, course__in=courses).values_list("course_id", flat=True)
    )

    instructor_pool = _org_scoped(request, Course.objects.filter(status=Course.Status.PUBLISHED))
    instructors = User.objects.filter(
        role__in=[User.Role.INSTRUCTOR, User.Role.ADMIN], courses_taught__in=instructor_pool
    ).distinct()

    return render(
        request,
        "courses/catalog.html",
        {
            "courses": courses,
            "enrolled_ids": enrolled_ids,
            "query": query,
            "instructors": instructors,
            "selected_instructor": instructor_id,
        },
    )


def detail(request, slug):
    if not request.user.is_authenticated or (
        request.user.organization_id is None and not request.user.is_superuser
    ):
        return redirect("organizations:picker")

    courses = _org_scoped(request, Course.objects.filter(status=Course.Status.PUBLISHED))
    course = get_object_or_404(courses, slug=slug)
    sections = course.sections.prefetch_related("lessons")
    enrollment = Enrollment.objects.filter(user=request.user, course=course).first()
    return render(
        request,
        "courses/course_detail.html",
        {"course": course, "sections": sections, "enrollment": enrollment},
    )
