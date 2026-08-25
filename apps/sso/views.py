from django.contrib.auth import login
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET

from apps.organizations.models import Organization

from . import services
from .models import SSOConnection

STATE_SESSION_KEY = "sso_state"
CONNECTION_SESSION_KEY = "sso_connection_id"


@require_GET
def start(request, org_slug):
    organization = get_object_or_404(Organization, slug=org_slug, is_active=True)
    connection = get_object_or_404(SSOConnection, organization=organization, is_enabled=True)

    state = services.new_state_token()
    request.session[STATE_SESSION_KEY] = state
    request.session[CONNECTION_SESSION_KEY] = connection.id

    redirect_uri = request.build_absolute_uri(reverse("sso:callback"))
    return redirect(services.build_authorization_url(connection, redirect_uri, state))


@require_GET
def callback(request):
    error = request.GET.get("error")
    if error:
        message = request.GET.get("error_description", error)
        return render(request, "sso/error.html", {"message": message}, status=400)

    expected_state = request.session.pop(STATE_SESSION_KEY, None)
    connection_id = request.session.pop(CONNECTION_SESSION_KEY, None)
    state = request.GET.get("state")
    code = request.GET.get("code")

    if not code or not state or not connection_id or state != expected_state:
        return render(
            request,
            "sso/error.html",
            {"message": "This sign-in link is invalid or has expired. Start over from your organization's login page."},
            status=400,
        )

    connection = get_object_or_404(SSOConnection, id=connection_id, is_enabled=True)
    redirect_uri = request.build_absolute_uri(reverse("sso:callback"))

    try:
        tokens = services.exchange_code_for_tokens(connection, code, redirect_uri)
        claims = services.fetch_userinfo(connection, tokens["access_token"])
        user = services.provision_user(connection.organization, claims)
    except services.SSOError as exc:
        return render(request, "sso/error.html", {"message": str(exc)}, status=400)

    login(request, user)
    return redirect("courses:catalog")
