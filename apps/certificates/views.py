from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404

from apps.enrollments.models import Enrollment

from .models import Certificate


@login_required
def download(request, enrollment_id):
    enrollment = get_object_or_404(Enrollment, id=enrollment_id, user=request.user)
    certificate = get_object_or_404(Certificate, enrollment=enrollment)
    if not certificate.pdf_file:
        raise Http404("Certificate file not available.")
    return FileResponse(certificate.pdf_file.open("rb"), as_attachment=True, filename=f"{certificate.serial_number}.pdf")
