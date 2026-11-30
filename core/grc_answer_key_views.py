from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import FileResponse, Http404, HttpResponseForbidden
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods

from .grc_answer_keys import SUBMISSION_EMAIL, deliver_notice, key_path, matching_step, student_path
from .models import GRCAnswerKeyAccess


@never_cache
@login_required
@require_http_methods(['GET', 'POST'])
def answer_key(request, pk):
    step = matching_step(pk)
    if step is None:
        raise Http404
    user = request.user
    staff = user.is_staff or user.is_superuser
    if not user.is_active or not (staff or user.has_course_access(step.course)):
        return HttpResponseForbidden()
    from .progress_views import guard_response

    warning = guard_response(request, step.course)
    if warning is not None:
        return warning
    asset = key_path(step.order)
    available = asset.is_file()
    record = GRCAnswerKeyAccess.objects.filter(user=user, course_id=pk).first()
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'declare' and request.POST.get('submitted') == 'yes' and available and not staff:
            GRCAnswerKeyAccess.objects.get_or_create(user=user, course_id=pk)
            return redirect('grc_answer_key', pk=pk)
        if action == 'download' and available:
            with transaction.atomic():
                if not staff:
                    record = GRCAnswerKeyAccess.objects.select_for_update().filter(user=user, course_id=pk).first()
                    if not record or not record.submitted_at or not record.verified_by_id:
                        return HttpResponseForbidden('İndirme için e-posta tesliminin doğrulanması gerekir.')
                try:
                    stream = asset.open('rb')
                except FileNotFoundError:
                    raise Http404 from None
                if not staff and not record.downloaded_at:
                    record.downloaded_at = timezone.now()
                    record.save(update_fields=['downloaded_at'])
                    transaction.on_commit(lambda: deliver_notice(record.pk), robust=True)
                return FileResponse(stream, as_attachment=True, filename=asset.name, content_type='application/pdf')
        messages.error(request, 'Cevap anahtarı işlemi tamamlanamadı.')
    return render(request, 'grc-answer-key.html', {
        'course': step.course, 'available': available, 'record': record, 'staff_preview': staff,
        'email': SUBMISSION_EMAIL,
    })


@never_cache
@login_required
@require_GET
def student_pdf(request, pk):
    step = matching_step(pk)
    if step is None:
        raise Http404
    user = request.user
    if not user.is_active or not (user.is_staff or user.is_superuser or user.has_course_access(step.course)):
        return HttpResponseForbidden()
    from .progress_views import guard_response

    warning = guard_response(request, step.course)
    if warning is not None:
        return warning
    asset = student_path(step.order)
    try:
        stream = asset.open('rb')
    except FileNotFoundError:
        raise Http404 from None
    return FileResponse(stream, as_attachment=True, filename=asset.name, content_type='application/pdf')
