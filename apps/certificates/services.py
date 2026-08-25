import io

from django.core.files.base import ContentFile
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas

from apps.enrollments.emails import send_completion_email

from .models import Certificate

INK = HexColor("#1C231A")
ACCENT = HexColor("#8C2F2A")
RULE = HexColor("#C9D2C1")


def issue_certificate(enrollment):
    """Renders a one-page PDF certificate and attaches it to the
    enrollment. Runs synchronously — pilot scale doesn't need a queue for
    this; move it to a Celery task per ARCHITECTURE.md if certificate
    volume ever makes it worth doing async.
    """
    certificate, _ = Certificate.objects.get_or_create(enrollment=enrollment)

    buffer = io.BytesIO()
    width, height = landscape(A4)
    c = canvas.Canvas(buffer, pagesize=landscape(A4))

    c.setStrokeColor(RULE)
    c.setLineWidth(2)
    c.rect(28, 28, width - 56, height - 56)

    c.setFillColor(ACCENT)
    c.setFont("Helvetica", 11)
    c.drawCentredString(width / 2, height - 90, "TRANSCRIPT — CERTIFICATE OF COMPLETION")

    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 30)
    student_name = enrollment.user.get_full_name() or enrollment.user.username
    c.drawCentredString(width / 2, height - 165, student_name)

    c.setFont("Helvetica", 14)
    c.drawCentredString(width / 2, height - 205, "has successfully completed")

    c.setFillColor(ACCENT)
    c.setFont("Helvetica-Bold", 22)
    c.drawCentredString(width / 2, height - 245, enrollment.course.title)

    c.setFillColor(INK)
    c.setFont("Helvetica", 11)
    issued_date = enrollment.completed_at.strftime("%B %d, %Y") if enrollment.completed_at else ""
    c.drawCentredString(
        width / 2, height - 300, f"Issued {issued_date}   ·   Certificate No. {certificate.serial_number}"
    )

    c.showPage()
    c.save()
    buffer.seek(0)

    certificate.pdf_file.save(f"certificate_{certificate.serial_number}.pdf", ContentFile(buffer.read()), save=True)
    send_completion_email(enrollment)
    return certificate
