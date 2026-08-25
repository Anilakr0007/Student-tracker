class OrgScopedAdminMixin:
    """Restricts a ModelAdmin's queryset to the logged-in staff user's own
    organization. Superusers (platform operators) see everything.

    Set `org_lookup` to the ORM path from this model to Organization, e.g.
    "organization" on Course itself, or "course__organization" on Section.
    """

    org_lookup = "organization"

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        return qs.filter(**{self.org_lookup: request.user.organization})
