from django.contrib.auth import login
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView

from apps.organizations.models import Organization

from .forms import StudentSignUpForm


class RegisterView(CreateView):
    """Registration is always scoped to one organization, taken from the
    URL — never a form field a visitor could tamper with to join a tenant
    they don't belong to.
    """

    form_class = StudentSignUpForm
    template_name = "accounts/register.html"
    success_url = reverse_lazy("courses:catalog")

    def dispatch(self, request, *args, **kwargs):
        self.organization = get_object_or_404(Organization, slug=kwargs["org_slug"], is_active=True)
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["organization"] = self.organization
        return context

    def form_valid(self, form):
        form.instance.organization = self.organization
        response = super().form_valid(form)
        login(self.request, self.object)
        return response


def register_redirect(request):
    """Legacy /accounts/register/ (no org) — send visitors to pick one."""
    return redirect("organizations:picker")
