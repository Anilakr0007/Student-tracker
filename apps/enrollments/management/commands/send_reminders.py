from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.enrollments.models import Enrollment
from apps.enrollments.tasks import send_reminder_email_task
from apps.tracking.models import ActivityLog


class Command(BaseCommand):
    help = "Emails students whose in-progress enrollments have had no activity in a while."

    def handle(self, *args, **options):
        days = getattr(settings, "REMINDER_INACTIVITY_DAYS", 5)
        cutoff = timezone.now() - timedelta(days=days)
        sent = 0

        for enrollment in Enrollment.objects.filter(completed_at__isnull=True).select_related("user", "course"):
            last_activity = (
                ActivityLog.objects.filter(user=enrollment.user, lesson__section__course=enrollment.course)
                .order_by("-created_at")
                .values_list("created_at", flat=True)
                .first()
                or enrollment.enrolled_at
            )
            if last_activity <= cutoff:
                send_reminder_email_task.delay(enrollment.id)
                sent += 1

        self.stdout.write(self.style.SUCCESS(f"Sent {sent} reminder email(s) (inactive {days}+ days)."))
