from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from apps.organizations.models import Organization

from . import services
from .models import SSOConnection

User = get_user_model()


class ProvisionUserTests(TestCase):
    def setUp(self):
        self.org = Organization.objects.create(name="Test Org")

    def test_creates_new_user_with_unusable_password(self):
        user = services.provision_user(
            self.org, {"email": "new.hire@test-org.com", "given_name": "New", "family_name": "Hire"}
        )
        self.assertEqual(user.organization, self.org)
        self.assertEqual(user.role, User.Role.STUDENT)
        self.assertFalse(user.has_usable_password())
        self.assertEqual(user.first_name, "New")

    def test_reuses_existing_user_by_email_in_same_org(self):
        existing = User.objects.create(
            username="existing", email="person@test-org.com", organization=self.org, role=User.Role.STUDENT
        )
        user = services.provision_user(self.org, {"email": "Person@Test-Org.com"})
        self.assertEqual(user.id, existing.id)

    def test_username_collision_gets_suffixed(self):
        User.objects.create(username="alex", email="other@x.com", organization=self.org)
        user = services.provision_user(self.org, {"email": "alex@test-org.com"})
        self.assertNotEqual(user.username, "alex")
        self.assertTrue(user.username.startswith("alex"))


class SSOFlowTests(TestCase):
    def setUp(self):
        self.org = Organization.objects.create(name="Test Org", slug="test-org")
        self.connection = SSOConnection.objects.create(
            organization=self.org,
            is_enabled=True,
            authorization_endpoint="https://idp.example.com/authorize",
            token_endpoint="https://idp.example.com/token",
            userinfo_endpoint="https://idp.example.com/userinfo",
            client_id="client123",
            client_secret="secret123",
        )
        self.client = Client()

    def test_start_redirects_to_idp_with_state(self):
        response = self.client.get(reverse("sso:start", args=[self.org.slug]))
        self.assertEqual(response.status_code, 302)
        self.assertIn("https://idp.example.com/authorize", response.url)
        self.assertIn("client_id=client123", response.url)
        self.assertIn("state=", response.url)

    def test_start_404s_when_no_connection_configured(self):
        other_org = Organization.objects.create(name="No SSO Org")
        response = self.client.get(reverse("sso:start", args=[other_org.slug]))
        self.assertEqual(response.status_code, 404)

    @patch("apps.sso.services.requests.get")
    @patch("apps.sso.services.requests.post")
    def test_callback_full_round_trip_with_mocked_idp(self, mock_post, mock_get):
        mock_post.return_value = MagicMock(ok=True, json=lambda: {"access_token": "atoken123"})
        mock_get.return_value = MagicMock(ok=True, json=lambda: {"email": "jordan@test-org.com", "given_name": "Jordan"})

        start_response = self.client.get(reverse("sso:start", args=[self.org.slug]))
        state = start_response.url.split("state=")[1].split("&")[0]

        callback_response = self.client.get(reverse("sso:callback"), {"code": "authcode123", "state": state})
        self.assertEqual(callback_response.status_code, 302)
        self.assertEqual(callback_response.url, reverse("courses:catalog"))

        user = User.objects.get(email="jordan@test-org.com")
        self.assertEqual(user.organization, self.org)
        self.assertFalse(user.has_usable_password())

        # Session should now be authenticated as that user.
        response = self.client.get(reverse("enrollments:my_courses"))
        self.assertEqual(response.status_code, 200)

    def test_callback_rejects_mismatched_state(self):
        self.client.get(reverse("sso:start", args=[self.org.slug]))
        response = self.client.get(reverse("sso:callback"), {"code": "x", "state": "wrong-state"})
        self.assertEqual(response.status_code, 400)

    @patch("apps.sso.services.requests.post")
    def test_callback_handles_idp_error_response_gracefully(self, mock_post):
        mock_post.return_value = MagicMock(ok=False, status_code=400, text="invalid_grant")
        start_response = self.client.get(reverse("sso:start", args=[self.org.slug]))
        state = start_response.url.split("state=")[1].split("&")[0]
        response = self.client.get(reverse("sso:callback"), {"code": "badcode", "state": state})
        self.assertEqual(response.status_code, 400)
