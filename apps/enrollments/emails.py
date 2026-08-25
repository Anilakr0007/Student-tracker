from django.conf import settings
from django.core.mail import send_mail


def _send(enrollment, subject, message):
    if not enrollment.user.email:
        return
    send_mail(
        subject=subject,
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[enrollment.user.email],
        fail_silently=True,
    )


def send_enrollment_email(enrollment):
    name = enrollment.user.first_name or enrollment.user.username
    _send(
        enrollment,
        subject=f"You're enrolled in {enrollment.course.title}",
        message=(
            f"Hi {name},\n\n"
            f'You\'re enrolled in "{enrollment.course.title}". Log in to Transcript '
            "to pick up where you left off.\n"
        ),
    )


def send_completion_email(enrollment):
    name = enrollment.user.first_name or enrollment.user.username
    _send(
        enrollment,
        subject=f"You completed {enrollment.course.title}",
        message=(
            f"Hi {name},\n\n"
            f'Congratulations — you\'ve completed "{enrollment.course.title}". '
            "Your certificate is ready to download from My Courses.\n"
        ),
    )


def send_reminder_email(enrollment):
    name = enrollment.user.first_name or enrollment.user.username
    _send(
        enrollment,
        subject=f"Pick back up on {enrollment.course.title}",
        message=(
            f"Hi {name},\n\n"
            f'You\'re {enrollment.completion_pct}% through "{enrollment.course.title}". '
            "Jump back in when you have a few minutes.\n"
        ),
    )
