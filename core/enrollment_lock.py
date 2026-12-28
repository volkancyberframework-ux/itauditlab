"""Temporary access lock for bursts of distinct manual course registrations."""
import logging
from datetime import timedelta
from functools import partial
from zoneinfo import ZoneInfo

from requests import RequestException

from django.contrib.auth import logout
from django.db import transaction
from django.shortcuts import redirect
from django.utils import timezone

from .models import Enrollment

logger = logging.getLogger(__name__)

LOCK_MESSAGE = (
    'Son 1 saat içinde 3 farklı derse kayıt oldunuz. '
    'Hesabınız geçici olarak kilitlendi. '
    '1 saat sonra tekrar giriş yapınız.'
)


def is_enrollment_locked(user, *, at=None):
    until = user.enrollment_locked_until
    return until is not None and until > (at or timezone.now())


def notify_enrollment_lock(user_id, student_name, until):
    from skool.services import send_telegram

    opens_at = timezone.localtime(until, ZoneInfo("Europe/Istanbul"))
    try:
        send_telegram(
            f"🔒 Hızlı kayıt kilidi\nÖğrenci: {student_name}\n"
            f"Kilit açılışı: {opens_at:%d.%m.%Y %H:%M:%S} (Türkiye saati)",
            idempotency_key=f"enrollment-lock:{user_id}:{until.isoformat()}",
        )
    except RequestException:
        logger.warning("Hızlı kayıt kilidi Telegram bildirimi gönderilemedi (kullanıcı kimliği: %s).", user_id)


def enroll_student(user, course):
    """Called only by student views, inside an atomic block holding the user row."""
    if is_enrollment_locked(user):
        return True
    item, created = Enrollment.objects.select_for_update().get_or_create(user=user, course=course)
    now = timezone.now()
    if item.is_automatic or item.is_archived:
        item.is_automatic = False
        item.is_archived = False
        item.restored_from_access = False
        item.enrolled_at = now
        item.save(update_fields=["is_automatic", "enrolled_at", "is_archived", "restored_from_access"])
    elif not created:
        return False
    if user.is_staff or user.is_superuser:
        return False

    timestamp = now.timestamp()
    # Legacy numeric keys recorded attempts, including unsuccessful requests.
    attempts = {
        key: registered_at
        for key, registered_at in user.enrollment_attempt_window.items()
        if key.startswith("enrolled:") and registered_at > timestamp - 3600
    }
    attempts[f"enrolled:{course.pk}"] = timestamp
    if len(attempts) >= 3:
        user.enrollment_locked_until = now + timedelta(hours=1)
        user.enrollment_attempt_window = {}
        user.save(update_fields=['enrollment_locked_until', 'enrollment_attempt_window'])
        student_name = ' '.join(user.get_full_name().split()) or user.get_username()
        transaction.on_commit(
            partial(notify_enrollment_lock, user.pk, student_name, user.enrollment_locked_until),
            robust=True,
        )
        return True

    if attempts != user.enrollment_attempt_window:
        user.enrollment_attempt_window = attempts
        user.save(update_fields=['enrollment_attempt_window'])
    return False


def enrollment_lock_response(request, until):
    logout(request)
    request.session['enrollment_lock_notice'] = until.timestamp()
    return redirect('login')


class EnrollmentLockMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated and is_enrollment_locked(request.user):
            return enrollment_lock_response(request, request.user.enrollment_locked_until)
        return self.get_response(request)
