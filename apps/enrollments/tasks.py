from celery import shared_task

from . import emails


@shared_task
def send_enrollment_email_task(enrollment_id):
    from .models import Enrollment

    emails.send_enrollment_email(Enrollment.objects.get(id=enrollment_id))


@shared_task
def send_reminder_email_task(enrollment_id):
    from .models import Enrollment

    emails.send_reminder_email(Enrollment.objects.get(id=enrollment_id))
