from celery import shared_task


@shared_task
def issue_certificate_task(enrollment_id):
    from apps.enrollments.models import Enrollment

    from .services import issue_certificate

    issue_certificate(Enrollment.objects.get(id=enrollment_id))
