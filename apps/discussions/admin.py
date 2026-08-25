from django.contrib import admin

from apps.organizations.mixins import OrgScopedAdminMixin

from .models import Comment


@admin.register(Comment)
class CommentAdmin(OrgScopedAdminMixin, admin.ModelAdmin):
    org_lookup = "lesson__section__course__organization"
    list_display = ("user", "lesson", "created_at")
    search_fields = ("body", "user__username")
    list_filter = ("created_at",)
