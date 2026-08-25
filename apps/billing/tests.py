from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from apps.courses.models import Course
from apps.enrollments.models import Enrollment
from apps.organizations.models import Organization

from . import services
from .models import Order

User = get_user_model()


class BillingSetupMixin:
    def setUp(self):
        self.org = Organization.objects.create(name="Test Org", slug="test-org")
        self.instructor = User.objects.create(username="inst", organization=self.org, role=User.Role.INSTRUCTOR)
        self.student = User.objects.create(
            username="stu", email="stu@test-org.com", organization=self.org, role=User.Role.STUDENT
        )
        self.free_course = Course.objects.create(
            title="Free Course", organization=self.org, instructor=self.instructor, status=Course.Status.PUBLISHED
        )
        self.paid_course = Course.objects.create(
            title="Paid Course",
            organization=self.org,
            instructor=self.instructor,
            status=Course.Status.PUBLISHED,
            price_cents=4900,
        )


class CheckoutViewTests(BillingSetupMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.client = Client()
        self.client.force_login(self.student)

    def test_free_course_checkout_redirects_to_plain_enroll(self):
        response = self.client.get(reverse("billing:checkout", args=[self.free_course.slug]))
        # enroll() itself redirects on to My Courses, so the immediate
        # target here is a 302, not a 200 — check the redirect chain, not
        # just the final page.
        self.assertRedirects(
            response,
            reverse("enrollments:enroll", args=[self.free_course.slug]),
            target_status_code=302,
        )

    @override_settings(STRIPE_SECRET_KEY="")
    def test_paid_course_checkout_without_stripe_configured_shows_message_not_crash(self):
        response = self.client.get(reverse("billing:checkout", args=[self.paid_course.slug]), follow=True)
        self.assertEqual(response.status_code, 200)
        messages = list(response.context["messages"])
        self.assertTrue(any("configured" in str(m) for m in messages))
        self.assertEqual(Order.objects.count(), 0)

    @override_settings(STRIPE_SECRET_KEY="sk_test_fake")
    @patch("apps.billing.services.stripe.checkout.Session.create")
    def test_paid_course_checkout_creates_order_and_redirects_to_stripe(self, mock_create):
        mock_create.return_value = MagicMock(id="cs_test_123", url="https://checkout.stripe.com/pay/cs_test_123")

        response = self.client.get(reverse("billing:checkout", args=[self.paid_course.slug]))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, "https://checkout.stripe.com/pay/cs_test_123")

        order = Order.objects.get()
        self.assertEqual(order.user, self.student)
        self.assertEqual(order.course, self.paid_course)
        self.assertEqual(order.amount_cents, 4900)
        self.assertEqual(order.status, Order.Status.PENDING)
        self.assertEqual(order.stripe_checkout_session_id, "cs_test_123")

        # Verify Stripe was actually called with the real course price, not a fabricated one.
        _, kwargs = mock_create.call_args
        self.assertEqual(kwargs["line_items"][0]["price_data"]["unit_amount"], 4900)
        self.assertEqual(kwargs["metadata"]["order_id"], str(order.id))


class WebhookTests(BillingSetupMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.client = Client()
        self.order = Order.objects.create(user=self.student, course=self.paid_course, amount_cents=4900, currency="usd")

    @override_settings(STRIPE_WEBHOOK_SECRET="", STRIPE_SECRET_KEY="sk_test_fake")
    def test_webhook_without_secret_configured_returns_503_not_500(self):
        response = self.client.post(reverse("billing:webhook"), data="{}", content_type="application/json")
        self.assertEqual(response.status_code, 503)

    @override_settings(STRIPE_WEBHOOK_SECRET="whsec_fake", STRIPE_SECRET_KEY="sk_test_fake")
    def test_webhook_rejects_bad_signature(self):
        response = self.client.post(
            reverse("billing:webhook"),
            data="{}",
            content_type="application/json",
            HTTP_STRIPE_SIGNATURE="bogus",
        )
        self.assertEqual(response.status_code, 400)

    @override_settings(STRIPE_WEBHOOK_SECRET="whsec_fake", STRIPE_SECRET_KEY="sk_test_fake")
    @patch("apps.billing.services.stripe.Webhook.construct_event")
    def test_webhook_completed_event_fulfills_order_and_enrolls(self, mock_construct):
        mock_construct.return_value = {
            "type": "checkout.session.completed",
            "data": {"object": {"metadata": {"order_id": str(self.order.id)}, "payment_intent": "pi_123"}},
        }
        response = self.client.post(
            reverse("billing:webhook"),
            data="{}",
            content_type="application/json",
            HTTP_STRIPE_SIGNATURE="whatever-mocked",
        )
        self.assertEqual(response.status_code, 200)

        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.PAID)
        self.assertTrue(Enrollment.objects.filter(user=self.student, course=self.paid_course).exists())

    def test_fulfill_order_is_idempotent(self):
        services.fulfill_order(self.order)
        services.fulfill_order(self.order)  # simulate Stripe retry-delivering the same webhook
        self.assertEqual(Enrollment.objects.filter(user=self.student, course=self.paid_course).count(), 1)
