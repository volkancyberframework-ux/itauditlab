from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .models import ContactChangeNotice


WHATSAPP_NOTICE_PENDING = "whatsapp_notice_pending"


class ContactNoticeMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        user = request.user
        match = request.resolver_match
        if not request.session.get(WHATSAPP_NOTICE_PENDING) or not user.is_authenticated or not user.is_active:
            return None
        if 'admin' in match.namespaces or request.path_info.startswith(('/api/', '/static/', '/media/', '/healthz/')):
            return None
        if getattr(request, 'urlconf', None) == 'mobile_web.urls':
            return None
        if match.view_name in {'contact_change_notice', 'logout', 'login', 'force_password_change_popup', 'first_login_service_consent', 'landing:legal', 'terms_and_conditions'}:
            return None
        if ContactChangeNotice.objects.filter(user=user, whatsapp_acknowledged_at__isnull=False).exists():
            request.session.pop(WHATSAPP_NOTICE_PENDING, None)
            return None
        return redirect('contact_change_notice')


@login_required
@never_cache
@require_http_methods(['GET', 'POST'])
def contact_notice(request):
    if not request.user.is_active:
        return redirect('dashboard_student')
    notices = ContactChangeNotice.objects.filter(user=request.user)
    if notices.filter(whatsapp_acknowledged_at__isnull=False).exists():
        request.session.pop(WHATSAPP_NOTICE_PENDING, None)
        return redirect('dashboard_student')
    error = False
    if request.method == 'POST':
        if request.POST.get('understood') == 'yes':
            ContactChangeNotice.objects.get_or_create(user=request.user)
            notices.filter(whatsapp_acknowledged_at__isnull=True).update(whatsapp_acknowledged_at=timezone.now())
            request.session.pop(WHATSAPP_NOTICE_PENDING, None)
            return redirect('dashboard_student')
        error = True
    return render(request, 'contact-change-notice.html', {'notice_error': error}, status=400 if error else 200)
