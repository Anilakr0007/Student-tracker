from django.contrib import admin

from apps.organizations.mixins import OrgScopedAdminMixin

from .models import Certificate


@admin.register(Certificate)
class CertificateAdmin(OrgScopedAdminMixin, admin.ModelAdmin):
    org_lookup = "enrollment__organization"
    list_display = ("serial_number", "enrollment", "issued_at")
    search_fields = ("serial_number", "enrollment__user__username")
