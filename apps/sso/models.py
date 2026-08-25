from django.db import models


class SSOConnection(models.Model):
    """One organization's enterprise identity provider, configured against
    the generic OpenID Connect authorization-code flow — this covers Okta,
    Azure AD / Entra ID, Google Workspace, Auth0, and most other enterprise
    IdPs without provider-specific code, since they all speak OIDC.

    SECURITY NOTE: client_secret is stored in plaintext in the database.
    That's acceptable for getting the flow working and reviewed, but before
    any real IdP secret goes in here, put this behind field-level encryption
    (e.g. django-encrypted-model-fields) or a secrets manager — don't treat
    this table as production-ready for real credentials as-is.
    """

    organization = models.OneToOneField(
        "organizations.Organization", related_name="sso_connection", on_delete=models.CASCADE
    )
    is_enabled = models.BooleanField(default=False)
    display_name = models.CharField(
        max_length=100, default="Log in with SSO", help_text="Button label shown to this org's users"
    )

    # Standard OIDC authorization-code flow endpoints — copy these from your
    # IdP's OIDC discovery document (usually at
    # https://<your-idp>/.well-known/openid-configuration).
    authorization_endpoint = models.URLField()
    token_endpoint = models.URLField()
    userinfo_endpoint = models.URLField()
    client_id = models.CharField(max_length=255)
    client_secret = models.CharField(max_length=255)
    scope = models.CharField(max_length=255, default="openid email profile")

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"SSO for {self.organization.name}"
