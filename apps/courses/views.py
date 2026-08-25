from django.shortcuts import get_object_or_404, render

from apps.enrollments.models import Enrollment

from .models import Course


def catalog(request):
    courses = Course.objects.filter(status=Course.Status.PUBLISHED).select_related("instructor")
    enrolled_ids = set()
    if request.user.is_authenticated:
        enrolled_ids = set(
            Enrollment.objects.filter(user=request.user, course__in=courses).values_list("course_id", flat=True)
        )
    return render(request, "courses/catalog.html", {"courses": courses, "enrolled_ids": enrolled_ids})


def detail(request, slug):
    course = get_object_or_404(Course, slug=slug, status=Course.Status.PUBLISHED)
    sections = course.sections.prefetch_related("lessons")
    enrollment = None
    if request.user.is_authenticated:
        enrollment = Enrollment.objects.filter(user=request.user, course=course).first()
    return render(
        request,
        "courses/course_detail.html",
        {"course": course, "sections": sections, "enrollment": enrollment},
    )
