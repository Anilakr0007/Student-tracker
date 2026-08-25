import secrets
from urllib.parse import urlencode

import requests
from django.contrib.auth import get_user_model

User = get_user_model()


class SSOError(Exception):
    """Raised for anything that goes wrong talking to the identity
    provider — a bad response, a missing claim, whatever. The view turns
    this into a plain-language error page rather than a 500.
    """


def new_state_token():
    return secrets.token_urlsafe(32)


def build_authorization_url(connection, redirect_uri, state):
    params = {
        "response_type": "code",
        "client_id": connection.client_id,
        "redirect_uri": redirect_uri,
        "scope": connection.scope,
        "state": state,
    }
    return f"{connection.authorization_endpoint}?{urlencode(params)}"


def exchange_code_for_tokens(connection, code, redirect_uri, timeout=10):
    response = requests.post(
        connection.token_endpoint,
        data={
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "client_id": connection.client_id,
            "client_secret": connection.client_secret,
        },
        headers={"Accept": "application/json"},
        timeout=timeout,
    )
    if not response.ok:
        raise SSOError(f"Token exchange failed ({response.status_code}): {response.text[:300]}")
    data = response.json()
    if "access_token" not in data:
        raise SSOError("The identity provider did not return an access token.")
    return data


def fetch_userinfo(connection, access_token, timeout=10):
    response = requests.get(
        connection.userinfo_endpoint,
        headers={"Authorization": f"Bearer {access_token}"},
        timeout=timeout,
    )
    if not response.ok:
        raise SSOError(f"Userinfo request failed ({response.status_code}): {response.text[:300]}")
    claims = response.json()
    if not claims.get("email"):
        raise SSOError("The identity provider did not return an email address.")
    return claims


def provision_user(organization, claims):
    """Get-or-create a user for these OIDC claims, scoped to the org that
    owns the SSO connection this came through. SSO users get an unusable
    password — they can only ever authenticate via SSO, matching how an
    enterprise IdP-managed account normally works.
    """
    email = claims["email"].strip().lower()
    user = User.objects.filter(organization=organization, email__iexact=email).first()
    if user:
        return user

    user = User(
        username=_unique_username(email),
        email=email,
        first_name=claims.get("given_name", "") or "",
        last_name=claims.get("family_name", "") or "",
        role=User.Role.STUDENT,
        organization=organization,
    )
    user.set_unusable_password()
    user.save()
    return user


def _unique_username(email):
    base = (email.split("@")[0][:140] or "user").lower()
    username = base
    suffix = 1
    while User.objects.filter(username=username).exists():
        suffix += 1
        username = f"{base}{suffix}"
    return username
