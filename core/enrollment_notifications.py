"""Notify only after a student's enrollment has actually committed."""
import logging
from functools import partial
from datetime import timedelta
from threading import Event, Thread
from django.db import connections, close_old_connections
from django.utils import timezone
from .models import EnrollmentDelivery
import requests
from django.conf import settings
from django.db import transaction

logger = logging.getLogger('django.enrollment')


def schedule_notification(enrollment_id, user_id, course_id, using):
    transaction.on_commit(
        partial(send_committed_notification, enrollment_id, user_id, course_id, using),
        using=using,
    )


def send_committed_notification(enrollment_id, user_id, course_id, using):
    from .models import Enrollment
    try:
        enrollment = Enrollment.objects.using(using).select_related('user', 'course').filter(
            pk=enrollment_id, user_id=user_id, course_id=course_id, is_automatic=False, is_archived=False,
        ).first()
        if enrollment is None:
            return
        logger.info('enrollment_committed enrollment_id=%s user_id=%s course_id=%s database=%s',
                    enrollment_id, user_id, course_id, using)
        token = getattr(settings, 'TELEGRAM_BOT_TOKEN', '')
        chat_id = getattr(settings, 'TELEGRAM_CHAT_ID', '')
        if not token or not chat_id:
            return
        response = requests.post(
            f'https://api.telegram.org/bot{token}/sendMessage',
            data={'chat_id': chat_id, 'text': (
                '🎓 Yeni Enrollment\n\n'
                f'👤 Kullanıcı:\n{enrollment.user.email}\n\n'
                f'📚 Kurs:\n{enrollment.course.turkish_name}\n\n'
                f'🆔 Course ID:\n{course_id}\n'
                f'🧾 Enrollment ID: {enrollment_id}\n'
                f'👤 User ID: {user_id}\n\n'
                '✅ Öğrencinin kaydı veritabanına kaydedildi.\n'
                f'https://www.grcustasi.com/bulamazsinki/core/customuser/{user_id}/change/'
            )}, timeout=5,
        )
        response.raise_for_status()
    except Exception:
        # A delivery failure must never undo a committed student enrollment.
        logger.exception('enrollment_notification_failed enrollment_id=%s user_id=%s course_id=%s',
                         enrollment_id, user_id, course_id)


def send_student_receipt(enrollment,using):
    from html import escape
    from django.core.mail import EmailMultiAlternatives, get_connection
    from django.urls import reverse
    from django.utils.html import linebreaks
    from landing.models import AcademyOffer
    from .program_automation import _display_name, _email_shell, _from_email

    config = AcademyOffer.objects.using(using).first() or AcademyOffer()
    if not config.enrollment_email_enabled:
        return
    user, course = enrollment.user, enrollment.course
    name = _display_name(user)
    title = ' '.join((course.turkish_name or course.english_name or str(course)).split())
    subject = f'Ders kaydınız tamamlandı · {title}'
    url = 'https://www.grcustasi.com'+reverse('course_single',args=[course.pk])
    body = config.enrollment_email_body.strip()
    intro = f'“{title}” dersine kaydınız tamamlandı.'
    text = f'Merhaba {name},\n\n{intro}\n\n{body}\n\nDerse git — {url}\n\nİyi çalışmalar,\nVolkan Güler\nGRC Ustası'
    content = (f'<p>{escape(intro)}</p>'+linebreaks(body, autoescape=True)
               +f'<p><a style="display:inline-block;padding:12px 20px;background:#1d4ed8;color:white;border-radius:8px;text-decoration:none" href="{url}">Derse git</a></p>')
    html = _email_shell('Ders kaydınız tamamlandı',name,content).replace(
        'eğitim programındaki ilerleme planına göre','ders kaydınız üzerine')
    message = EmailMultiAlternatives(subject,text,_from_email(),[user.email.strip()],
        reply_to=['volkan@grcustasi.com'],connection=get_connection(timeout=8))
    message.attach_alternative(html,'text/html')
    if message.send()!=1:
        raise RuntimeError('Delivery not accepted')


def process_one(using='default'):
    # An atomic conditional update leases the job without holding locks during SMTP.
    jobs = EnrollmentDelivery.objects.using(using)
    now = timezone.now()
    job = jobs.filter(due__lte=now, attempts__lt=5).order_by('due', 'pk').first()
    if not job:
        return False
    lease = now + timedelta(minutes=5)
    attempt = job.attempts + 1
    if not jobs.filter(pk=job.pk, due=job.due, attempts=job.attempts).update(
            due=lease, attempts=attempt):
        return True
    owned = jobs.filter(pk=job.pk, due=lease, attempts=attempt)
    current = owned.select_related('enrollment__user', 'enrollment__course').first()
    if not current:
        return True
    item = current.enrollment
    try:
        if (not item.is_archived and not item.is_automatic and not item.restored_from_access
                and item.user.is_active and item.user.email):
            send_student_receipt(item, using)
    except Exception as exc:
        owned.update(due=timezone.now()+timedelta(seconds=30 * 2**(attempt-1)))
        logger.error('enrollment_delivery_failed job=%s attempt=%s error=%s',
                     job.pk, attempt, type(exc).__name__)
    else:
        owned.delete()
    return True


def start_worker():
    stop = Event()

    def run():
        try:
            while not stop.is_set():
                try:
                    close_old_connections()
                    if process_one():
                        continue
                except Exception as exc:
                    logger.error('enrollment_worker_error %s', type(exc).__name__)
                stop.wait(4)
        finally:
            connections.close_all()

    thread = Thread(target=run, name='enrollment-outbox', daemon=True)
    thread.start()
    return stop, thread
