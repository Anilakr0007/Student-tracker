from django.contrib import admin

from apps.organizations.mixins import OrgScopedAdminMixin

from .models import SSOConnection


@admin.register(SSOConnection)
class SSOConnectionAdmin(OrgScopedAdminMixin, admin.ModelAdmin):
    org_lookup = "organization"
    list_display = ("organization", "is_enabled", "display_name", "client_id")

    def get_fields(self, request, obj=None):
        fields = list(super().get_fields(request, obj))
        if not request.user.is_superuser and "organization" in fields:
            fields.remove("organization")
        return fields

    def save_model(self, request, obj, form, change):
        if not request.user.is_superuser:
            obj.organization = request.user.organization
        super().save_model(request, obj, form, change)
