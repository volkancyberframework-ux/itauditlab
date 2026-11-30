from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import FileResponse, Http404, HttpResponse, HttpResponseBadRequest, HttpResponseForbidden
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods

from .grc_answer_keys import DOWNLOAD_CONFIRMATION, deliver_download_notice, key_path, matching_step, student_path
from .models import GRCAnswerKeyAccess, GRCAnswerKeyDownload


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
    if request.method == 'GET':
        return redirect(f"{reverse('course_single', args=[pk])}#grc-answer-key")
    asset = key_path(step.order)
    if not asset.is_file():
        raise Http404
    action = request.POST.get('action')
    if action == 'declare' and request.POST.get('submitted') == 'yes' and not staff:
        GRCAnswerKeyAccess.objects.get_or_create(user=user, course_id=pk)
        return HttpResponse(status=204)
    if action != 'download' or request.POST.get('confirmation', '').strip() != DOWNLOAD_CONFIRMATION:
        return HttpResponseBadRequest('İndirmek için onay cümlesini eksiksiz yazın.')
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
        event = GRCAnswerKeyDownload.objects.create(user=user, course=step.course)
        transaction.on_commit(lambda: deliver_download_notice(event.pk), robust=True)
        return FileResponse(stream, as_attachment=True, filename=asset.name, content_type='application/pdf')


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
