from django.contrib import admin

from apps.organizations.mixins import OrgScopedAdminMixin

from .models import ActivityLog, LoginSession


@admin.register(LoginSession)
class LoginSessionAdmin(OrgScopedAdminMixin, admin.ModelAdmin):
    org_lookup = "user__organization"
    list_display = ("user", "login_at", "logout_at", "ip_address")
    list_filter = ("login_at",)
    search_fields = ("user__username", "user__email", "ip_address")
    date_hierarchy = "login_at"


@admin.register(ActivityLog)
class ActivityLogAdmin(OrgScopedAdminMixin, admin.ModelAdmin):
    org_lookup = "user__organization"
    list_display = ("user", "event_type", "lesson", "created_at")
    list_filter = ("event_type", "created_at")
    search_fields = ("user__username", "user__email")
    date_hierarchy = "created_at"
