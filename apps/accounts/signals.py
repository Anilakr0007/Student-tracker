from django.contrib.auth.signals import user_logged_in, user_logged_out
from django.dispatch import receiver
from django.utils import timezone

from apps.tracking.models import ActivityLog, LoginSession
from apps.tracking.utils import get_client_ip


@receiver(user_logged_in)
def on_user_logged_in(sender, request, user, **kwargs):
    session = LoginSession.objects.create(
        user=user,
        ip_address=get_client_ip(request),
        user_agent=request.META.get("HTTP_USER_AGENT", "")[:512],
    )
    request.session["login_session_id"] = session.id
    ActivityLog.objects.create(user=user, event_type=ActivityLog.EventType.LOGIN)


@receiver(user_logged_out)
def on_user_logged_out(sender, request, user, **kwargs):
    if user is None:
        return
    session_id = request.session.get("login_session_id")
    if session_id:
        LoginSession.objects.filter(id=session_id, logout_at__isnull=True).update(logout_at=timezone.now())
    ActivityLog.objects.create(user=user, event_type=ActivityLog.EventType.LOGOUT)
