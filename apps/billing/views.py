import stripe
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from apps.courses.models import Course

from . import services
from .models import Order


def _org_scoped_courses(user):
    qs = Course.objects.filter(status=Course.Status.PUBLISHED)
    if user.is_superuser:
        return qs
    return qs.filter(organization=user.organization)


@login_required
def checkout(request, slug):
    course = get_object_or_404(_org_scoped_courses(request.user), slug=slug)

    if not course.is_paid:
        return redirect("enrollments:enroll", slug=course.slug)

    try:
        session = services.create_checkout_session(request.user, course, request)
    except services.BillingNotConfigured as exc:
        messages.error(request, str(exc))
        return redirect(course.get_absolute_url())

    return redirect(session.url)


@login_required
def checkout_success(request):
    session_id = request.GET.get("session_id", "")
    order = Order.objects.filter(stripe_checkout_session_id=session_id, user=request.user).first()
    return render(request, "billing/success.html", {"order": order})


@csrf_exempt
@require_POST
def webhook(request):
    """Stripe calls this directly (no CSRF token, not a browser request) —
    signature verification via STRIPE_WEBHOOK_SECRET is what stands in for
    CSRF protection here.
    """
    try:
        event = services.verify_and_parse_webhook(request.body, request.META.get("HTTP_STRIPE_SIGNATURE", ""))
    except services.BillingNotConfigured as exc:
        return HttpResponse(str(exc), status=503)
    except (stripe.error.SignatureVerificationError, ValueError) as exc:
        return HttpResponse(f"Invalid webhook: {exc}", status=400)

    if event["type"] == "checkout.session.completed":
        session = event["data"]["object"]
        order_id = (session.get("metadata") or {}).get("order_id")
        if order_id:
            order = Order.objects.filter(id=order_id).first()
            if order:
                order.stripe_payment_intent_id = session.get("payment_intent") or ""
                order.save(update_fields=["stripe_payment_intent_id"])
                services.fulfill_order(order)

    return HttpResponse(status=200)
