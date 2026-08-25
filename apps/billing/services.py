import stripe
from django.conf import settings
from django.urls import reverse
from django.utils import timezone

from apps.enrollments.models import Enrollment
from apps.enrollments.tasks import send_enrollment_email_task

from .models import Order


class BillingNotConfigured(Exception):
    """Raised when a paid course is checked out but STRIPE_SECRET_KEY /
    STRIPE_WEBHOOK_SECRET aren't set. Views turn this into a plain message
    instead of a 500 — a course having a price shouldn't be able to crash
    the page for everyone before Stripe is actually wired up.
    """


def _client():
    if not settings.STRIPE_SECRET_KEY:
        raise BillingNotConfigured("Payments aren't configured yet — set STRIPE_SECRET_KEY to accept payments.")
    stripe.api_key = settings.STRIPE_SECRET_KEY
    return stripe


def create_checkout_session(user, course, request):
    client = _client()
    order = Order.objects.create(
        user=user, course=course, amount_cents=course.price_cents, currency=course.currency
    )

    session = client.checkout.Session.create(
        mode="payment",
        payment_method_types=["card"],
        customer_email=user.email or None,
        line_items=[
            {
                "price_data": {
                    "currency": course.currency,
                    "unit_amount": course.price_cents,
                    "product_data": {"name": course.title},
                },
                "quantity": 1,
            }
        ],
        success_url=request.build_absolute_uri(reverse("billing:success")) + "?session_id={CHECKOUT_SESSION_ID}",
        cancel_url=request.build_absolute_uri(course.get_absolute_url()),
        metadata={"order_id": str(order.id)},
    )
    order.stripe_checkout_session_id = session.id
    order.save(update_fields=["stripe_checkout_session_id"])
    return session


def fulfill_order(order):
    """The webhook is the source of truth for a paid enrollment — never the
    success-page redirect, since that URL could be visited without having
    actually paid. Safe to call more than once (Stripe retries webhooks).
    """
    if order.status == Order.Status.PAID:
        return

    order.status = Order.Status.PAID
    order.paid_at = timezone.now()
    order.save(update_fields=["status", "paid_at"])

    enrollment, created = Enrollment.objects.get_or_create(user=order.user, course=order.course)
    if created:
        send_enrollment_email_task.delay(enrollment.id)


def verify_and_parse_webhook(payload, sig_header):
    client = _client()
    if not settings.STRIPE_WEBHOOK_SECRET:
        raise BillingNotConfigured("STRIPE_WEBHOOK_SECRET isn't set — can't verify webhook signatures.")
    return client.Webhook.construct_event(payload, sig_header, settings.STRIPE_WEBHOOK_SECRET)
