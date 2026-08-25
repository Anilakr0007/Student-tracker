from django.contrib import admin

from apps.organizations.mixins import OrgScopedAdminMixin

from .models import Order


@admin.register(Order)
class OrderAdmin(OrgScopedAdminMixin, admin.ModelAdmin):
    org_lookup = "organization"
    list_display = ("user", "course", "amount_cents", "currency", "status", "created_at", "paid_at")
    list_filter = ("status", "organization")
    search_fields = ("user__username", "user__email", "course__title", "stripe_checkout_session_id")
    readonly_fields = (
        "user", "course", "organization", "amount_cents", "currency", "stripe_checkout_session_id",
        "stripe_payment_intent_id", "created_at", "paid_at",
    )
