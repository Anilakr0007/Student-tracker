from django.conf import settings
from django.db import models

from apps.courses.models import Course, Lesson


class Enrollment(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="enrollments", on_delete=models.CASCADE)
    course = models.ForeignKey(Course, related_name="enrollments", on_delete=models.CASCADE)
    # Denormalized from course.organization at save time. Redundant on
    # purpose — it's what lets every tenant-scoped query here filter on one
    # indexed column instead of joining through course, and it's a second
    # line of defense against a cross-org enrollment ever being created.
    organization = models.ForeignKey(
        "organizations.Organization", related_name="enrollments", on_delete=models.CASCADE, editable=False
    )
    cohort = models.CharField(max_length=100, blank=True, help_text="Optional batch/cohort label, e.g. 'Cohort 04'")
    enrolled_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    completion_pct = models.FloatField(default=0)

    class Meta:
        unique_together = ("user", "course")
        ordering = ["-enrolled_at"]

    def __str__(self):
        return f"{self.user} → {self.course}"

    @property
    def is_completed(self):
        return self.completed_at is not None

    def save(self, *args, **kwargs):
        if self.user.organization_id != self.course.organization_id:
            raise ValueError("A student can only enroll in courses from their own organization.")
        self.organization_id = self.course.organization_id
        super().save(*args, **kwargs)


class LessonProgress(models.Model):
    class Status(models.TextChoices):
        NOT_STARTED = "not_started", "Not started"
        IN_PROGRESS = "in_progress", "In progress"
        COMPLETED = "completed", "Completed"

    enrollment = models.ForeignKey(Enrollment, related_name="lesson_progress", on_delete=models.CASCADE)
    lesson = models.ForeignKey(Lesson, related_name="progress_records", on_delete=models.CASCADE)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.NOT_STARTED)
    watched_pct = models.FloatField(default=0)
    last_position_seconds = models.PositiveIntegerField(default=0)
    first_accessed_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ("enrollment", "lesson")

    def __str__(self):
        return f"{self.enrollment.user} — {self.lesson} ({self.status})"


class QuizAttempt(models.Model):
    lesson_progress = models.ForeignKey(LessonProgress, related_name="quiz_attempts", on_delete=models.CASCADE)
    score_pct = models.FloatField()
    passed = models.BooleanField()
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-submitted_at"]

    def __str__(self):
        return f"{self.lesson_progress} — {self.score_pct}%"
