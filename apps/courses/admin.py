from django.contrib import admin

from apps.accounts.models import User
from apps.organizations.mixins import OrgScopedAdminMixin

from .models import Choice, Course, Lesson, Question, Quiz, Section


class SectionInline(admin.TabularInline):
    model = Section
    extra = 1
    fields = ("title", "order")


@admin.register(Course)
class CourseAdmin(OrgScopedAdminMixin, admin.ModelAdmin):
    org_lookup = "organization"
    list_display = ("title", "organization", "instructor", "status", "total_lessons", "created_at")
    list_filter = ("status", "organization")
    search_fields = ("title", "description")
    prepopulated_fields = {"slug": ("title",)}
    inlines = [SectionInline]

    def get_fields(self, request, obj=None):
        fields = list(super().get_fields(request, obj))
        # Non-superusers work within their own org only — don't show a
        # dropdown that could let them reassign a course to another tenant.
        if not request.user.is_superuser and "organization" in fields:
            fields.remove("organization")
        return fields

    def save_model(self, request, obj, form, change):
        if not request.user.is_superuser:
            obj.organization = request.user.organization
        super().save_model(request, obj, form, change)

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "instructor" and not request.user.is_superuser:
            kwargs["queryset"] = User.objects.filter(
                organization=request.user.organization, role__in=[User.Role.INSTRUCTOR, User.Role.ADMIN]
            )
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


class LessonInline(admin.TabularInline):
    model = Lesson
    extra = 1
    fields = ("title", "content_type", "order")


@admin.register(Section)
class SectionAdmin(OrgScopedAdminMixin, admin.ModelAdmin):
    org_lookup = "course__organization"
    list_display = ("title", "course", "order")
    list_filter = ("course",)
    inlines = [LessonInline]

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "course" and not request.user.is_superuser:
            kwargs["queryset"] = Course.objects.filter(organization=request.user.organization)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


class QuizInline(admin.StackedInline):
    model = Quiz
    extra = 0


@admin.register(Lesson)
class LessonAdmin(OrgScopedAdminMixin, admin.ModelAdmin):
    org_lookup = "section__course__organization"
    list_display = ("title", "section", "content_type", "order")
    list_filter = ("content_type", "section__course")
    inlines = [QuizInline]

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "section" and not request.user.is_superuser:
            kwargs["queryset"] = Section.objects.filter(course__organization=request.user.organization)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


class QuestionInline(admin.TabularInline):
    model = Question
    extra = 1


@admin.register(Quiz)
class QuizAdmin(OrgScopedAdminMixin, admin.ModelAdmin):
    org_lookup = "lesson__section__course__organization"
    list_display = ("lesson", "passing_score_pct")
    inlines = [QuestionInline]


class ChoiceInline(admin.TabularInline):
    model = Choice
    extra = 4


@admin.register(Question)
class QuestionAdmin(OrgScopedAdminMixin, admin.ModelAdmin):
    org_lookup = "quiz__lesson__section__course__organization"
    list_display = ("text", "quiz")
    list_filter = ("quiz",)
    inlines = [ChoiceInline]
