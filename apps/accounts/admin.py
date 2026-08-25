from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from apps.organizations.mixins import OrgScopedAdminMixin

from .models import User


@admin.register(User)
class UserAdmin(OrgScopedAdminMixin, DjangoUserAdmin):
    list_display = ("username", "email", "first_name", "last_name", "role", "organization", "is_staff")
    list_filter = ("role", "organization", "is_staff", "is_active")
    fieldsets = DjangoUserAdmin.fieldsets + (
        ("Role & organization", {"fields": ("role", "organization")}),
    )
