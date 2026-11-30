"""Temporary access lock for bursts of distinct manual course registrations."""
from datetime import timedelta

from django.contrib.auth import logout
from django.shortcuts import redirect
from django.utils import timezone

from .models import Enrollment

LOCK_MESSAGE = (
    'Bir dersi tamamlamadan diğerine çok hızlı şekilde katıldınız. '
    'Dersleri tamamlayarak ilerlemeliydiniz. Hesabınız 1 saat boyunca pasif olmuştur. '
    '1 saat sonra tekrar giriş yapınız.'
)


def is_enrollment_locked(user, *, at=None):
    until = user.enrollment_locked_until
    return until is not None and until > (at or timezone.now())


def register_attempt(user, course):
    """Record an attempt while the caller holds the user's database row lock."""
    if user.is_staff or user.is_superuser:
        return False
    now = timezone.now()
    if is_enrollment_locked(user, at=now):
        return True
    if Enrollment.objects.filter(user=user, course=course, is_automatic=False, is_archived=False).exists():
        return False

    timestamp = now.timestamp()
    attempts = {
        course_id: attempted_at
        for course_id, attempted_at in user.enrollment_attempt_window.items()
        if attempted_at > timestamp - 60
    }
    attempts.setdefault(str(course.pk), timestamp)
    if len(attempts) > 4:
        user.enrollment_locked_until = now + timedelta(hours=1)
        user.enrollment_attempt_window = {}
        user.save(update_fields=['enrollment_locked_until', 'enrollment_attempt_window'])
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
