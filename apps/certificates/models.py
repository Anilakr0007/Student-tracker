import uuid

from django.db import models

from apps.enrollments.models import Enrollment


def _serial():
    return uuid.uuid4().hex[:12].upper()


class Certificate(models.Model):
    enrollment = models.OneToOneField(Enrollment, related_name="certificate", on_delete=models.CASCADE)
    serial_number = models.CharField(max_length=40, unique=True, default=_serial)
    issued_at = models.DateTimeField(auto_now_add=True)
    pdf_file = models.FileField(upload_to="certificates/", blank=True, null=True)

    def __str__(self):
        return f"Certificate {self.serial_number} — {self.enrollment}"
