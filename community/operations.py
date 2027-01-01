from threading import Event, Thread
import logging
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import close_old_connections, connections, transaction
from django.utils.timezone import now
from .models import Member, Session, Limit
from .invites import send_next


@transaction.atomic
def community_access(email, enabled):
    email = email.lower().strip()
    try:
        validate_email(email)
    except ValidationError:
        return "Kullanım: disable topluluk eposta@ornek.com"
    u = Member.objects.select_for_update().filter(email=email, admin=False).first()
    if not u:
        return "Bu adresle bir topluluk öğrencisi bulunamadı."
    if u.suspended == enabled:
        u.suspended = not enabled
        u.version += 1
        u.queued = False
        u.seen = None
        u.save(update_fields=["suspended", "version", "queued", "seen"])
        Session.objects.filter(user=u).delete()
    return (
        f"{email} · Topluluk üyeliği "
        + ("açık." if enabled else "askıda.")
        + " Eğitim hesabı değişmedi."
    )


def start_worker():
    stop = Event()

    def run():
        counter = 0
        try:
            while not stop.wait(5):
                try:
                    close_old_connections()
                    if counter % 720 == 0:
                        Limit.objects.filter(expires__lt=now()).delete()
                        Session.objects.filter(expires__lt=now()).delete()
                    counter += 1
                    for _ in range(10):
                        if stop.is_set() or not send_next() or stop.wait(2):
                            break
                except Exception as exc:
                    logging.getLogger(__name__).error(
                        "community_invites %s", type(exc).__name__
                    )
                    stop.wait(30)
        finally:
            connections.close_all()

    thread = Thread(target=run, name="community-invites", daemon=True)
    thread.start()
    return stop, thread
