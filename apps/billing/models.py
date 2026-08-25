from django.conf import settings
from django.db import models

from apps.courses.models import Course


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PAID = "paid", "Paid"
        FAILED = "failed", "Failed"
        REFUNDED = "refunded", "Refunded"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="orders", on_delete=models.CASCADE)
    course = models.ForeignKey(Course, related_name="orders", on_delete=models.CASCADE)
    organization = models.ForeignKey(
        "organizations.Organization", related_name="orders", on_delete=models.CASCADE, editable=False
    )
    amount_cents = models.PositiveIntegerField()
    currency = models.CharField(max_length=3)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    stripe_checkout_session_id = models.CharField(max_length=255, blank=True)
    stripe_payment_intent_id = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user} — {self.course} ({self.status})"

    def save(self, *args, **kwargs):
        if not self.organization_id:
            self.organization_id = self.course.organization_id
        super().save(*args, **kwargs)
