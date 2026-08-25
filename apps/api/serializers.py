from rest_framework import serializers

from apps.courses.models import Course, Lesson, Section
from apps.enrollments.models import Enrollment, LessonProgress


class LessonSerializer(serializers.ModelSerializer):
    class Meta:
        model = Lesson
        fields = ["id", "title", "content_type", "order", "duration_seconds"]


class SectionSerializer(serializers.ModelSerializer):
    lessons = LessonSerializer(many=True, read_only=True)

    class Meta:
        model = Section
        fields = ["id", "title", "order", "lessons"]


class CourseListSerializer(serializers.ModelSerializer):
    instructor = serializers.StringRelatedField()
    total_lessons = serializers.ReadOnlyField()

    class Meta:
        model = Course
        fields = ["id", "title", "slug", "description", "instructor", "total_lessons"]


class CourseDetailSerializer(CourseListSerializer):
    sections = SectionSerializer(many=True, read_only=True)

    class Meta(CourseListSerializer.Meta):
        fields = CourseListSerializer.Meta.fields + ["sections"]


class EnrollmentSerializer(serializers.ModelSerializer):
    course = CourseListSerializer(read_only=True)
    has_certificate = serializers.SerializerMethodField()

    class Meta:
        model = Enrollment
        fields = ["id", "course", "cohort", "enrolled_at", "completed_at", "completion_pct", "has_certificate"]

    def get_has_certificate(self, obj):
        return hasattr(obj, "certificate")


class LessonProgressSerializer(serializers.ModelSerializer):
    lesson_id = serializers.IntegerField(source="lesson_id")
    lesson_title = serializers.CharField(source="lesson.title")

    class Meta:
        model = LessonProgress
        fields = ["lesson_id", "lesson_title", "status", "watched_pct", "last_position_seconds"]
