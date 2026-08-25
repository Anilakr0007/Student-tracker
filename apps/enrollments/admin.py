from django.contrib import admin

from apps.organizations.mixins import OrgScopedAdminMixin

from .models import Enrollment, LessonProgress, QuizAttempt


class LessonProgressInline(admin.TabularInline):
    model = LessonProgress
    extra = 0
    readonly_fields = ("lesson", "status", "watched_pct", "last_position_seconds", "completed_at")
    can_delete = False


@admin.register(Enrollment)
class EnrollmentAdmin(OrgScopedAdminMixin, admin.ModelAdmin):
    org_lookup = "organization"
    list_display = ("user", "course", "cohort", "completion_pct", "enrolled_at", "completed_at")
    list_filter = ("course", "cohort", "completed_at")
    search_fields = ("user__username", "user__email", "course__title")
    inlines = [LessonProgressInline]


@admin.register(QuizAttempt)
class QuizAttemptAdmin(OrgScopedAdminMixin, admin.ModelAdmin):
    org_lookup = "lesson_progress__enrollment__organization"
    list_display = ("lesson_progress", "score_pct", "passed", "submitted_at")
    list_filter = ("passed",)
