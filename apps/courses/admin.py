from django.contrib import admin

from .models import Choice, Course, Lesson, Question, Quiz, Section


class SectionInline(admin.TabularInline):
    model = Section
    extra = 1
    fields = ("title", "order")


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("title", "instructor", "status", "total_lessons", "created_at")
    list_filter = ("status",)
    search_fields = ("title", "description")
    prepopulated_fields = {"slug": ("title",)}
    inlines = [SectionInline]


class LessonInline(admin.TabularInline):
    model = Lesson
    extra = 1
    fields = ("title", "content_type", "order")


@admin.register(Section)
class SectionAdmin(admin.ModelAdmin):
    list_display = ("title", "course", "order")
    list_filter = ("course",)
    inlines = [LessonInline]


class QuizInline(admin.StackedInline):
    model = Quiz
    extra = 0


@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    list_display = ("title", "section", "content_type", "order")
    list_filter = ("content_type", "section__course")
    inlines = [QuizInline]


class QuestionInline(admin.TabularInline):
    model = Question
    extra = 1


@admin.register(Quiz)
class QuizAdmin(admin.ModelAdmin):
    list_display = ("lesson", "passing_score_pct")
    inlines = [QuestionInline]


class ChoiceInline(admin.TabularInline):
    model = Choice
    extra = 4


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ("text", "quiz")
    list_filter = ("quiz",)
    inlines = [ChoiceInline]
