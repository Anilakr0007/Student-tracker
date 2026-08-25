from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("apps.accounts.urls")),
    path("dashboard/", include("apps.dashboard.urls")),
    path("certificates/", include("apps.certificates.urls")),
    path("discussions/", include("apps.discussions.urls")),
    path("learn/", include("apps.enrollments.urls")),
    path("api/", include("apps.api.urls")),
    path("o/", include("apps.organizations.urls")),
    path("sso/", include("apps.sso.urls")),
    path("billing/", include("apps.billing.urls")),
    path("", include("apps.courses.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
