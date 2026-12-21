"""Enforce an absolute lifetime for authenticated website sessions."""
import logging
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import logout
from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver
from django.utils import timezone

logger = logging.getLogger(__name__)
DEADLINE_KEY = "web_login_deadline"


def set_web_session_deadline(request, *, login_at=None):
    deadline = (login_at or timezone.now()) + timedelta(seconds=settings.SESSION_COOKIE_AGE)
    request.session[DEADLINE_KEY] = deadline.timestamp()
    request.session.set_expiry(deadline)


@receiver(user_logged_in, dispatch_uid="core.absolute_web_session")
def start_web_session(sender, request, user, **kwargs):
    if request is not None:
        set_web_session_deadline(request)


class WebSessionLifetimeMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            # Existing sessions have no marker; use their recorded last login.
            if DEADLINE_KEY not in request.session:
                set_web_session_deadline(request, login_at=request.user.last_login or timezone.now())
            if request.session[DEADLINE_KEY] <= timezone.now().timestamp():
                logout(request)
        return self.get_response(request)


def notify_student_login(user):
    """One notice per successful credential-based login, using the existing GRC bot."""
    from skool.services import send_telegram

    heading = "🎓 Bir öğrenci ilk kez giriş yaptı" if user.is_first_login else "✅ GRC Ustası öğrenci girişi"
    try:
        send_telegram(
            f"{heading}\n"
            f"Ad: {user.get_full_name() or user.get_username()}\n"
            f"E-posta: {user.email}\n"
            f"Zaman: {timezone.localtime():%d.%m.%Y %H:%M:%S} (Türkiye saati)"
        )
    except Exception:
        # The notification provider must never prevent a successful login.
        logger.warning("Öğrenci giriş bildirimi gönderilemedi (kullanıcı: %s).", user.pk)
