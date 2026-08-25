from django.contrib import admin

from .models import Certificate


@admin.register(Certificate)
class CertificateAdmin(admin.ModelAdmin):
    list_display = ("serial_number", "enrollment", "issued_at")
    search_fields = ("serial_number", "enrollment__user__username")
