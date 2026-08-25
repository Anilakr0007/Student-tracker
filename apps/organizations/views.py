from django.shortcuts import get_object_or_404, render

from apps.courses.models import Course

from .models import Organization


def picker(request):
    organizations = Organization.objects.filter(is_active=True)
    return render(request, "organizations/picker.html", {"organizations": organizations})


def org_home(request, slug):
    organization = get_object_or_404(Organization, slug=slug, is_active=True)
    courses = Course.objects.filter(organization=organization, status=Course.Status.PUBLISHED)
    return render(request, "organizations/org_home.html", {"organization": organization, "courses": courses})
