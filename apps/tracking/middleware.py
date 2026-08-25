from django.core.cache import cache
from django.utils import timezone

LAST_SEEN_KEY = "last_seen:{user_id}"
LAST_SEEN_TIMEOUT = 60 * 30  # 30 minutes


class LastSeenMiddleware:
    """Stamps a cheap "last seen" timestamp per authenticated user on every
    request, independent of the lesson-player heartbeat. Lets the dashboard
    show who's currently online without hitting the database per request.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.user.is_authenticated:
            cache.set(LAST_SEEN_KEY.format(user_id=request.user.id), timezone.now(), LAST_SEEN_TIMEOUT)
        return response


def is_online(user_id, window_minutes):
    last_seen = cache.get(LAST_SEEN_KEY.format(user_id=user_id))
    if not last_seen:
        return False
    return (timezone.now() - last_seen).total_seconds() <= window_minutes * 60
