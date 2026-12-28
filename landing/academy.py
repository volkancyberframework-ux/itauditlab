"""Public course previews and independent Kilit Kafa visitor verification."""
import json
import logging
import re
import secrets
from email.utils import formataddr, parseaddr
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.mail import get_connection, send_mail
from django.core.validators import validate_email
from django.db import transaction
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import redirect, render
from django.templatetags.static import static
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST, require_safe

from .models import AcademyOffer, KilitChallenge
from .enrollment import site_update_active

log = logging.getLogger(__name__)
PROGRAMS = json.loads(Path(__file__).with_name('academy_previews.json').read_text(encoding='utf8'))
GUEST = 'kilit_visitor'
PENDING = 'kilit_challenge'
LIFETIME = 30 * 86400
TTL = 600


def public_home(request):
    host = request.get_host().split(':')[0].lower()
    return (request.path == '/' and request.method in ('GET', 'HEAD')
            and (host in ('grcustasi.com', 'www.grcustasi.com')
                 or (settings.DEBUG and host in ('localhost', '127.0.0.1')))
            and 'bootcamp_session' not in request.GET)


from .enrollment import controls


def maintenance_active():
    override = controls().maintenance
    if override is not None:
        return override
    return settings.ACADEMY_MAINTENANCE and site_update_active()


@never_cache
def homepage(request):
    request.academy_public = True
    request.program_notice = True  # Standalone view, no old marketing overlays.
    if maintenance_active():
        order = [1, 3, 4, 2, 12, 13, 14, 15]
        programs = [(f'grc-akademi-v1/b{i}.jpg', PROGRAMS[i]) for i in order]
        other_programs = [(f'grc-akademi-v1/b{i}.jpg', p) for i, p in enumerate(PROGRAMS) if not p['bootcamp']]
        return render(request, 'landing/academy_maintenance.html', {
            'controls': controls(), 'bootcamps': programs, 'other_programs': other_programs,
        })
    return render(request, 'landing/academy.html', {'controls': controls(), 'academy_csrf': get_token(request)})


def digest(kind, value):
    return salted_hmac('grc.kilit.' + kind, value, algorithm='sha256').hexdigest()


def benefit(offer):
    if not offer.price_visible:
        return {'hidden':True}
    url = offer.discount_url
    return {'discount': offer.first_year_usd * 90, 'url': url if url.startswith('https://') else ''}


def visitor(request):
    return request.get_signed_cookie(GUEST, default='', salt=GUEST, max_age=LIFETIME)


@never_cache
@require_GET
def catalog(request):
    if maintenance_active():
        return JsonResponse({'mode': 'maintenance', 'programs': [
            {'name': p['name'], 'desc': p['desc'], 'bootcamp': True}
            for p in PROGRAMS if p['bootcamp']
        ]})
    offer = AcademyOffer.objects.first() or AcademyOffer()
    return JsonResponse({
        'mode': 'showcase', 'signedIn': request.user.is_authenticated, 'access': False, 'paid': False, 'phone': '', 'profile': None,
        'programs': PROGRAMS, 'amount': offer.first_year_usd * 100 if offer.price_visible else None,
        'renewal': offer.first_year_usd * 30 if offer.price_visible else None,
        'aiEnabled': offer.ai_enabled, 'popup':offer.popup_enabled,
        'kilit': benefit(offer) if offer.ai_enabled and visitor(request) else None,
    })


def error(message, status=400):
    return JsonResponse({'error': message}, status=status)


def set_cookie(response, name, value, age):
    response.set_signed_cookie(name, value, salt=name, max_age=age, httponly=True,
                               secure=not settings.DEBUG, samesite='Lax', path='/akademi-vitrin/')
    return response


def issue(request, address, key, now):
    client = digest('client', request.META.get('HTTP_CF_CONNECTING_IP') or
                    request.META.get('HTTP_X_FORWARDED_FOR', '').split(',')[-1].strip() or
                    request.META.get('REMOTE_ADDR', ''))
    records = KilitChallenge.objects
    records.filter(sent_at__lt=now - timedelta(days=1), verified_at__isnull=True).delete()
    records.filter(sent_at__lt=now - timedelta(days=30)).delete()
    if records.filter(client_key=client, sent_at__gte=now - timedelta(minutes=10)).count() >= 15:
        return error('Çok sayıda istek geldi. Lütfen daha sonra tekrar dene.', 429)
    nonce = secrets.token_urlsafe(24)
    code = f'{secrets.randbelow(1000000):06d}'
    token = digest('code', key + nonce + code)
    with transaction.atomic():
        row, created = records.select_for_update().get_or_create(
            address_key=key, defaults={'email': address, 'sent_at': now, 'client_key': client, 'token': token})
        if not created:
            if row.sent_at > now - timedelta(seconds=60):
                return error('Yeni kod için bir dakika bekle.', 429)
            row.attempts, row.client_key, row.sent_at, row.token = 0, client, now, token
            row.save(update_fields=['attempts', 'client_key', 'sent_at', 'token'])
    try:
        mailbox = parseaddr(settings.DEFAULT_FROM_EMAIL)[1] or settings.EMAIL_HOST_USER
        sender = formataddr(('GRC Ustası Volkan Güler', mailbox))
        sent = send_mail(
            'GRC Ustası · Kilit Kafa doğrulama kodun',
            f'Kilit Kafa doğrulama kodun {code}\n\nBu kodu 10 dakika içinde kodu istediğin tarayıcıda gir. '
            'Kodunu kimseyle paylaşma. Bu isteği sen yapmadıysan mesajı dikkate alma.\n\nGRC Ustası',
            sender, [address], connection=get_connection(timeout=10))
        if sent != 1:
            raise RuntimeError('Mail not accepted')
    except Exception as exc:
        log.warning('Kilit Kafa mail delivery failed (%s)', type(exc).__name__)
        records.filter(address_key=key, token=token).update(token='')
        return error('Kod gönderilemedi. Lütfen bir dakika sonra tekrar dene.', 503)
    return set_cookie(JsonResponse({'sent': True}), PENDING, nonce, TTL)


@never_cache
@require_POST
@csrf_protect
def verify(request):
    if not controls().ai_enabled:
        return error('Kilit Kafa kapalı.',403)
    if maintenance_active():
        return error('Güncelleme yapılmaktadır.', 503)
    if request.content_type != 'application/json' or len(request.body) > 1500:
        return error('Geçersiz istek.')
    try:
        data = json.loads(request.body)
        if not isinstance(data, dict) or not isinstance(data.get('email'), str):
            raise ValueError
        address = data['email'].strip().lower()
        if len(address) > 254:
            raise ValueError
        validate_email(address)
    except (ValueError, ValidationError):
        return error('Geçerli bir e-posta adresi gir.')
    key = digest('mail', address)
    now = timezone.now()
    if data.get('action') == 'send':
        return issue(request, address, key, now)
    code = data.get('code')
    nonce = request.get_signed_cookie(PENDING, default='', salt=PENDING, max_age=TTL)
    if not nonce or data.get('action') != 'check' or not isinstance(code, str) or not re.fullmatch('[0-9]{6}', code):
        return error('Kodu istediğin tarayıcıda altı haneli kodu gir veya yeni kod iste.')
    with transaction.atomic():
        row = KilitChallenge.objects.select_for_update().filter(address_key=key).first()
        if not row or not row.token or row.sent_at <= now - timedelta(seconds=TTL) or row.attempts >= 5:
            return error('Lütfen yeni bir doğrulama kodu iste.')
        if not constant_time_compare(row.token, digest('code', key + nonce + code)):
            row.attempts += 1
            row.save(update_fields=['attempts'])
            return error('Kod geçersiz. Altı haneyi kontrol et.')
        row.verified_at, row.token = now, ''
        row.save(update_fields=['verified_at', 'token'])
    transaction.on_commit(lambda: notify_owner('kilit', address))
    offer = AcademyOffer.objects.first() or AcademyOffer()
    response = JsonResponse({'verified': True, 'kilit': benefit(offer)})
    response.delete_cookie(PENDING, path='/akademi-vitrin/', samesite='Lax')
    return set_cookie(response, GUEST, secrets.token_urlsafe(24), LIFETIME)


def notify_owner(source, email, program=None):
    """Reuse the GRC Ustası admin route. Never include codes, cookies, or a chat transcript."""
    from skool.models import NotificationLog
    from skool.services import send_telegram
    key = f'academy:{source}:{digest("lead", email)}'
    labels = {'waitlist': 'Yeni bekleme listesi kaydı', 'kilit': 'Kilit Kafa e-postası doğrulandı'}
    message = f'🔐 GRC Ustası · {labels[source]}\n📧 {email}'
    if program is not None:
        message += '\n📚 ' + PROGRAMS[program]['name']
        key += f':{program}'
    try:
        if send_telegram(message, idempotency_key=key):
            return True
        return NotificationLog.objects.filter(key=key, detail__status='sent').exists()
    except Exception as exc:
        log.warning('Academy owner notification failed (%s)', type(exc).__name__)
        return False


@never_cache
@require_POST
@csrf_protect
def waitlist(request):
    if maintenance_active():
        return error('Güncelleme yapılmaktadır.', 503)
    from django.core.cache import cache
    from .models import WaitingList
    if request.content_type != 'application/json' or len(request.body) > 1500:
        return error('Geçersiz istek.')
    try:
        fields = json.loads(request.body)
        if not isinstance(fields, dict) or not isinstance(fields.get('email'), str) or fields.get('website'):
            raise ValueError
        email = fields['email'].strip().lower()
        if len(email) > 254:
            raise ValueError
        validate_email(email)
    except (ValueError, ValidationError):
        return error('Geçerli bir e-posta adresi gir.')
    program = fields.get('program')
    if program is not None and (type(program) is not int or not 0 <= program < len(PROGRAMS)):
        return error('Geçersiz program.')
    if fields.get('consent') is not True:
        return error('Bekleme listesi için iletişim iznini onayla.')
    client = request.META.get('HTTP_CF_CONNECTING_IP') or request.META.get('REMOTE_ADDR', '')
    limit = 'academy-wait:' + digest('client', client)
    cache.add(limit, 0, 120)
    if cache.incr(limit) > 8:
        return error('Lütfen biraz sonra tekrar dene.', 429)
    # The visitor has only supplied an email. Preserve any existing name and phone.
    with transaction.atomic():
        row, _ = WaitingList.objects.select_for_update().get_or_create(
            email=email, defaults={'name': '', 'consent': True})
        if not row.consent:
            row.consent = True
            row.save(update_fields=['consent'])
    sent = notify_owner('waitlist', email, program)
    if not sent:
        log.warning('Academy waitlist entry %s saved, owner notification pending', row.pk)
    return JsonResponse({'ok': True, 'pending': not sent}, status=200 if sent else 202)


@require_safe
def favicon(request):
    return redirect(static('img/favicon.ico'))
