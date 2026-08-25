from django.contrib import admin

from .models import Enrollment, LessonProgress, QuizAttempt


class LessonProgressInline(admin.TabularInline):
    model = LessonProgress
    extra = 0
    readonly_fields = ("lesson", "status", "watched_pct", "last_position_seconds", "completed_at")
    can_delete = False


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ("user", "course", "completion_pct", "enrolled_at", "completed_at")
    list_filter = ("course", "completed_at")
    search_fields = ("user__username", "user__email", "course__title")
    inlines = [LessonProgressInline]


@admin.register(QuizAttempt)
class QuizAttemptAdmin(admin.ModelAdmin):
    list_display = ("lesson_progress", "score_pct", "passed", "submitted_at")
    list_filter = ("passed",)
