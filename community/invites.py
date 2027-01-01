import csv, io
from django.core import signing
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from django.core.mail import EmailMessage, get_connection
from django.db import transaction
from django.utils.timezone import now
from core.program_automation import _from_email
from .models import Member


def parse(raw):
    rows = {}
    bad = []
    duplicates = 0
    raw = raw.lstrip("\ufeff").strip()
    first = raw.split("\n", 1)[0]
    delimiter = ";" if first.count(";") > first.count(",") else ","
    for i, line in enumerate(csv.reader(io.StringIO(raw), delimiter=delimiter), 1):
        if not line:
            continue
        email = line[0].strip().lower()
        if i == 1 and email in ("email", "e-posta", "eposta"):
            continue
        try:
            validate_email(email)
        except ValidationError:
            bad.append(f"{i}. satır • {email[:100]}")
            continue
        if email in rows:
            duplicates += 1
        else:
            rows[email] = " ".join(line[1:3]).strip()[:120] or "Üye"
    if len(rows) > 5000:
        raise ValueError
    existing = set(
        Member.objects.filter(email__in=rows).values_list("email", flat=True)
    )
    return (
        [(k, v) for k, v in rows.items() if k not in existing],
        bad,
        duplicates,
        len(existing),
    )


def token(user):
    return signing.dumps(
        [user.pk, user.version, bool(user.password)], salt="community.access"
    )


def deliver(user):
    label = "Şifrenizi yenileyin" if user.password else "Hesabınızı etkinleştirin"
    validity = "30 dakika" if user.password else "48 saat"
    body = (
        f"Merhaba {user.name},\n\n{label}. Bu bağlantı yalnızca bir kez ve {validity} boyunca kullanılabilir.\n\nhttps://www.grcustasi.com/topluluk/aktivasyon/#"
        + token(user)
        + "\n\nBu isteği siz yapmadıysanız e-postayı dikkate almayın.\nGRC Ustası"
    )
    if not EmailMessage(
        "GRC Ustası Topluluk • " + label,
        body,
        _from_email(),
        [user.email],
        connection=get_connection(timeout=10),
    ).send():
        raise RuntimeError


@transaction.atomic
def send_next():
    user = (
        Member.objects.select_for_update(skip_locked=True)
        .filter(queued=True, suspended=False, password="")
        .order_by("id")
        .first()
    )
    if not user:
        return False
    user.version += 1
    try:
        deliver(user)
    except Exception:
        user.failed = True
        user.version -= 1
    else:
        user.failed = False
        user.invited = now()
    user.queued = False
    user.save(update_fields=["version", "failed", "invited", "queued"])
    return True
