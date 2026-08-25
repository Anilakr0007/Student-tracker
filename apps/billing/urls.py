from django.urls import path

from . import views

app_name = "billing"

urlpatterns = [
    path("checkout/<slug:slug>/", views.checkout, name="checkout"),
    path("success/", views.checkout_success, name="success"),
    path("webhook/", views.webhook, name="webhook"),
]
