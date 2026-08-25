from django.conf import settings
from django.db import models

from apps.courses.models import Lesson


class Comment(models.Model):
    """A flat (non-threaded) question/answer entry on a lesson. Kept simple
    on purpose — threading can follow if Q&A volume ever justifies it.
    """

    lesson = models.ForeignKey(Lesson, related_name="comments", on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="comments", on_delete=models.CASCADE)
    body = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.user} on {self.lesson}: {self.body[:40]}"
