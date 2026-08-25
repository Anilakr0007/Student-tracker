from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def instructor_or_admin_required(view_func):
    """Anonymous users are redirected to login (like login_required).
    Authenticated users without course-management rights get a 403,
    rather than being bounced back to the login page in a loop.
    """

    @wraps(view_func)
    def _check_role(request, *args, **kwargs):
        if not request.user.can_manage_courses:
            raise PermissionDenied("You don't have access to this page.")
        return view_func(request, *args, **kwargs)

    return login_required(_check_role)
