from django.conf import settings
from django.db import models


class LoginSession(models.Model):
    """A coarse record of one browser session: login to logout.

    Powers "who's logged in right now" / total time-on-platform reporting.
    Fine-grained per-action events live in ActivityLog instead, so this
    table stays small and fast to query.
    """

    user = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="login_sessions", on_delete=models.CASCADE)
    login_at = models.DateTimeField(auto_now_add=True)
    logout_at = models.DateTimeField(null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=512, blank=True)

    class Meta:
        ordering = ["-login_at"]

    def __str__(self):
        return f"{self.user} @ {self.login_at:%Y-%m-%d %H:%M}"


class ActivityLog(models.Model):
    """Fine-grained event stream: logins, lesson views, watch-progress
    heartbeats, quiz submissions. Drives progress calculation and doubles
    as the audit trail / analytics feed.
    """

    class EventType(models.TextChoices):
        LOGIN = "login", "Login"
        LOGOUT = "logout", "Logout"
        LESSON_VIEW = "lesson_view", "Lesson view"
        VIDEO_HEARTBEAT = "video_heartbeat", "Video heartbeat"
        DOC_COMPLETE = "doc_complete", "Document completed"
        QUIZ_SUBMIT = "quiz_submit", "Quiz submitted"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="activity_logs", on_delete=models.CASCADE)
    lesson = models.ForeignKey(
        "courses.Lesson", related_name="activity_logs", null=True, blank=True, on_delete=models.SET_NULL
    )
    event_type = models.CharField(max_length=30, choices=EventType.choices)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "created_at"])]

    def __str__(self):
        return f"{self.user} — {self.event_type} @ {self.created_at:%Y-%m-%d %H:%M:%S}"
