from landing.enrollment import enrollment_required, site_update_active
from django.conf import settings as django_settings
from django.db import IntegrityError
from django.http import HttpResponseGone, JsonResponse
from django.shortcuts import redirect, render
from django.contrib.admin.views.decorators import staff_member_required
from django.urls import reverse
from django.utils import timezone
from django.utils.cache import add_never_cache_headers
from django.views.decorators.http import require_POST
import logging
import json
from pathlib import Path
from datetime import timedelta
import requests
from . import legal_registry
from . import business_network
from .jurisdictions import preference
from .forms import CorporateInquiryForm, LeadForm, PartnerApplicationForm, WaitingListForm
from .models import AssessmentSession, Certificate, JobMarketCount, NewsletterSubscriber, SiteSetting
from .traffic import period_page_views, period_unique_visitors, traffic_stats
from .curriculum import CURRICULUM, CURRICULUM_STATS
from .bootcamp_catalog import BOOTCAMPS, BOOTCAMPS_BY_KEY, OT_BOOTCAMP, GRC_PROGRAM, program_card, program_quote, PUBLIC_LANGUAGES

logger = logging.getLogger(__name__)


def _notify_telegram(message):
    token = getattr(django_settings, 'TELEGRAM_BOT_TOKEN', '')
    chat_id = getattr(django_settings, 'TELEGRAM_CHAT_ID', '')
    if not token or not chat_id:
        return
    try:
        requests.post(
            f'https://api.telegram.org/bot{token}/sendMessage',
            data={'chat_id': chat_id, 'text': message},
            timeout=5,
        ).raise_for_status()
    except requests.RequestException:
        logger.exception('Kariyer pusulası Telegram bildirimi gönderilemedi.')


def reconcile_bootcamp_return(request):
    # Reconcile return visits as well as signed webhooks; never trust query amounts.
    checkout_id=request.GET.get('bootcamp_session','')
    if checkout_id.startswith('cs_') and len(checkout_id)<=255 and django_settings.STRIPE_SECRET_KEY:
        try:
            import stripe
            from mobile_api.bootcamp_membership import fulfil
            session=stripe.checkout.Session.retrieve(checkout_id,api_key=django_settings.STRIPE_SECRET_KEY)
            if session.get('payment_status')=='paid' and (session.get('metadata') or {}).get('bootcamp_checkout_id'):
                fulfil(session)
        except Exception:
            logger.exception('Bootcamp üyeliği ödeme dönüşünde uzlaştırılamadı.')


def home(request):
    from . import academy
    if academy.public_home(request):
        return academy.homepage(request)
    reconcile_bootcamp_return(request)
    updating = site_update_active()
    if django_settings.STUDENT_LOGIN_ONLY and not updating:
        # Standalone announcement: omit the marketing scripts and consent overlay.
        request.program_notice = True
        response = render(request, 'landing/program_notice.html')
        add_never_cache_headers(response)
        return response
    site = SiteSetting.load()
    payment_url = site.payment_url or getattr(django_settings, 'PAYMENT_URL', '')
    language, _ = preference(request)
    request.program_prices_at = timezone.now()
    if updating:
        request.program_notice = True
    response = render(request, 'landing/index.html', {
        'site_updating': updating,
        'website_schema': {
            '@context': 'https://schema.org', '@type': 'WebSite', 'name': 'GRC Ustası',
            'url': django_settings.PUBLIC_BASE_URL.rstrip('/') + '/',
            'publisher': {'@type': 'Organization', 'name': 'GRC Ustası'},
        },
        'pricing_language': language,
        'price_updated': request.GET.get('fiyat_guncellendi') == '1',
        'site': site, 'payment_url': payment_url, 'jobs': JobMarketCount.objects.all(),
        'curriculum': CURRICULUM, 'curriculum_stats': CURRICULUM_STATS,
        'bootcamps': [program_card(product, language, request.program_prices_at) for product in BOOTCAMPS],
        'grc_program': program_card(GRC_PROGRAM, language, request.program_prices_at),
        'ot_bootcamp': program_card(OT_BOOTCAMP, language, request.program_prices_at),
        **legal_registry.context(request), **business_network.context(),
        'open_assessment': request.path.rstrip('/').endswith('kariyer-pusulasi'),
    })
    if updating:
        add_never_cache_headers(response)
    return response


def corporate_home(request):
    return HttpResponseGone('Bu sayfa yayından kaldırılmıştır.', content_type='text/plain; charset=utf-8')


def _save_form_and_notify(request, form_class, notification_title):
    form = form_class(request.POST)
    if not form.is_valid():
        return JsonResponse({'ok': False, 'errors': _errors(form)}, status=400)
    record = form.save()
    details = [notification_title]
    for field in form.Meta.fields:
        if field == 'consent':
            continue
        value = getattr(record, f'get_{field}_display', lambda: getattr(record, field, ''))()
        details.append(f'{form.fields[field].label}: {value}')
    _notify_telegram('\n'.join(details))
    return JsonResponse({'ok': True, 'message': 'Talebiniz alındı. En kısa sürede sizinle iletişime geçeceğiz.'})


@require_POST
def submit_corporate_inquiry(request):
    return _save_form_and_notify(request, CorporateInquiryForm, '🏢 Yeni GRC Ustası kurumsal görüşme talebi')


@require_POST
def submit_partner_application(request):
    return _save_form_and_notify(request, PartnerApplicationForm, '🤝 Yeni GRC Ustası partnerlik başvurusu')


@staff_member_required
def traffic_dashboard(request):
    today = timezone.localdate()
    yesterday = today - timedelta(days=1)
    daily = [traffic_stats(today - timedelta(days=offset)) for offset in range(13, -1, -1)]
    maximum = max((item['unique_visitors'] for item in daily), default=1) or 1
    for item in daily:
        item['bar_percent'] = max(3, round(item['unique_visitors'] / maximum * 100)) if item['unique_visitors'] else 0
    return render(request, 'landing/traffic_dashboard.html', {
        'today_stats': traffic_stats(today),
        'yesterday_stats': traffic_stats(yesterday),
        'seven_day_unique': period_unique_visitors(today - timedelta(days=6), today),
        'thirty_day_unique': period_unique_visitors(today - timedelta(days=29), today),
        'seven_day_views': period_page_views(today - timedelta(days=6), today),
        'daily': daily,
    })


def ot_bootcamp(request):
    language, _ = preference(request)
    request.program_prices_at = timezone.now()
    product = program_card(OT_BOOTCAMP, language, request.program_prices_at)
    url = django_settings.PUBLIC_BASE_URL.rstrip('/') + reverse('landing:ot_bootcamp')
    return render(request, 'landing/ot_bootcamp.html', {
        'product': product,
        'pricing_language': language,
        'course_schema': {
            '@context': 'https://schema.org', '@type': 'Course',
            'name': 'OT Güvenliği Eğitimi', 'description': product['description'],
            'url': url, 'inLanguage': 'tr',
            'provider': {'@type': 'Organization', 'name': 'GRC Ustası'},
        } if language == 'tr' else None,
    })


@require_POST
@enrollment_required
def create_checkout(request):
    product_key = request.POST.get('product', '').strip().lower()
    product = BOOTCAMPS_BY_KEY.get(product_key)
    if product_key and not product:
        return JsonResponse({'ok': False, 'message': 'Geçersiz program seçimi.'}, status=400)
    product = product or GRC_PROGRAM
    if not django_settings.STRIPE_SECRET_KEY:
        return JsonResponse({'ok': False, 'message': 'Stripe ödeme ayarı eksik.'}, status=503)
    language = request.POST.get('language', 'tr')
    if language not in PUBLIC_LANGUAGES:
        language = 'tr'
    quote = program_quote(product['key'], language)
    expected_amount = request.POST.get('displayed_amount')
    if expected_amount and expected_amount != str(quote['amount']):
        return redirect(f"{reverse('landing:home')}?fiyat_guncellendi=1#fiyat")
    product_title, product_description = product['title'], product['description']
    if language in ('en', 'fr', 'es', 'ja', 'zh-CN', 'vi', 'ar'):
        catalog = json.loads((Path(__file__).resolve().parent.parent / 'static/i18n' / f'{language}.json').read_text())
        product_title = catalog.get(product_title, product_title)
        product_description = catalog.get(product_description, product_description)
    from mobile_api.bootcamp_membership import prepare, BENEFIT
    entitlement=prepare(product['key'],quote['amount']*100,quote['currency'])
    benefit_copy=BENEFIT
    if language!='tr':
        benefit_copy=catalog.get('Ücretsiz ömür boyu GRC Ustası mobil uygulaması üyeliği',BENEFIT)
    product_description=benefit_copy+' '+product_description
    import stripe
    stripe.api_key = django_settings.STRIPE_SECRET_KEY
    options = {}
    options['locale'] = {'zh-CN': 'zh', 'ar': 'en'}.get(language, language if language in ('tr', 'en', 'fr', 'es', 'ja', 'vi') else 'auto')
    try:
        session = stripe.checkout.Session.create(
            **options,
            mode='payment',
            allow_promotion_codes=True,
            billing_address_collection='required',
            line_items=[{
                'price_data': {
                    'currency': quote['currency'],
                    'unit_amount': quote['amount'] * 100,
                    'product_data': {
                        'name': product_title,
                        'description': product_description[:400],
                    },
                },
                'quantity': 1,
            }],
            metadata={'product': product['key'], 'bootcamp_checkout_id': str(entitlement.pk), 'mobile_membership': 'lifetime', 'price_amount': str(quote['amount']),
                      'currency': quote['currency'], 'language': language,
                      **({'price_try': str(quote['amount'])} if quote['currency'] == 'try' else {})},
            success_url=request.build_absolute_uri(reverse('landing:home') + f'?payment=success&lang={language}&bootcamp_session={{CHECKOUT_SESSION_ID}}#bootcamp'),
            cancel_url=request.build_absolute_uri(reverse('landing:home') + f'?payment=cancel&lang={language}#bootcamp'),
        )
    except Exception as exc:
        # Return only non-sensitive Stripe diagnostics, never its message/key.
        response = JsonResponse({'ok': False, 'message': 'Ödeme şu anda başlatılamadı. Lütfen volkan@grcustasi.com adresine yazın.'}, status=502)
        response['X-Payment-Error'] = type(exc).__name__
        response['X-Payment-Code'] = str(getattr(exc, 'code', '') or '')[:80]
        response['X-Payment-Param'] = str(getattr(exc, 'param', '') or '')[:80]
        return response
    entitlement.checkout_session_id=session.id
    entitlement.save(update_fields=['checkout_session_id'])
    return redirect(session.url, permanent=False)


def _errors(form): return {k: [str(x) for x in v] for k, v in form.errors.items()}


@require_POST
def save_assessment(request):
    email = request.POST.get('email', '').strip().lower()
    profile = request.POST.get('profile_type', '').strip()
    if profile not in dict(AssessmentSession.PROFILE_CHOICES):
        return JsonResponse({'ok': False, 'message': 'Lütfen profilini yeniden seç.'}, status=400)
    from django.core.validators import validate_email
    from django.core.exceptions import ValidationError
    try: validate_email(email)
    except ValidationError: return JsonResponse({'ok': False, 'message': 'Geçerli bir e-posta adresi yaz.'}, status=400)
    allowed = ('residence_type','region','age_over_45','eligibility_awareness','career_clarity','opportunity_awareness','effort_awareness','english_awareness','weekly_time','ethics_commitment','assessment_completed')
    incoming = {key: request.POST.get(key) for key in allowed if key in request.POST}
    session = AssessmentSession.objects.filter(email=email).first()
    if request.POST.get('initial_capture') == 'true' and session:
        return JsonResponse({
            'ok': False,
            'message': 'Bu e-posta adresiyle daha önce kariyer pusulasına başlanmış. Aynı e-posta ile yeniden değerlendirme başlatamazsın.',
        }, status=409)
    answers = dict(session.answers) if session else {}
    answers.update(incoming)
    discount = AssessmentSession.discount_for(profile)
    expires = (session.discount_expires_at if session and session.profile_type == profile else timezone.now() + timezone.timedelta(days=3))
    session, created = AssessmentSession.objects.update_or_create(email=email, defaults={
        'profile_type': profile, 'answers': answers, 'discount_percent': discount,
        'discount_expires_at': expires, 'completed': request.POST.get('assessment_completed') == 'true' or bool(session and session.completed),
    })
    if created:
        _notify_telegram(
            '🧭 Yeni GRC Ustası kariyer pusulası\n'
            f'E-posta: {session.email}\n'
            f'Profil: {session.get_profile_type_display()}\n'
            f'İndirim: %{session.discount_percent}'
        )
    return JsonResponse({'ok': True, 'discount': discount, 'expires_at': session.discount_expires_at.isoformat()})


@require_POST
def submit_lead(request):
    form = LeadForm(request.POST)
    if not form.is_valid(): return JsonResponse({'ok': False, 'errors': _errors(form)}, status=400)
    d = form.cleaned_data
    awareness_score = sum(1 for key in ('eligibility_awareness','career_clarity','opportunity_awareness','effort_awareness','ethics_commitment') if d[key])
    score = awareness_score + (2 if d['english_awareness'] else 0) + (3 if d['weekly_time'] else 0)
    if d['profile_type'] == 'working' and d['residence_type'] == 'turkey' and d['age_over_45']: result = 'wait'
    elif score >= 9 and d['ethics_commitment']: result = 'strong'
    else: result = 'develop'
    lead = form.save(commit=False)
    lead.test_score, lead.result_type = score, result
    lead.student_discount_eligible = d['profile_type'] == 'student'
    assessment = AssessmentSession.objects.filter(email=d['email']).first()
    lead.discount_percent = AssessmentSession.discount_for(d['profile_type'])
    lead.discount_expires_at = assessment.discount_expires_at if assessment else timezone.now() + timezone.timedelta(days=3)
    try: lead.save()
    except IntegrityError:
        return JsonResponse({'ok': False, 'errors': {'email': ['Bu e-posta ile daha önce bir sonuç oluşturulmuş.']}}, status=409)
    reasons = {
        'strong': ['Hedefin, çalışma planın ve etik yaklaşımın programla uyumlu.', 'Risk, teknoloji ve iş süreçlerinin kesişimine açıksın.'],
        'develop': ['Başlamak için uygun bir profilsin.', 'Hedef, İngilizce, çalışma temposu veya etik sorumluluk başlıklarından bazılarını netleştirmen faydalı olur.'],
        'wait': ['Türkiye’deki mevcut başlangıç koşulların için bu yoğun program en verimli seçenek olmayabilir.', 'Önce daha kısa bir teknoloji ve iş süreçleri temeliyle ilerlemeni öneriyoruz.']}
    if lead.whatsapp:
        _notify_telegram(
            '📱 Kariyer pusulasında WhatsApp paylaşıldı\n'
            f'Ad: {lead.name}\n'
            f'E-posta: {lead.email}\n'
            f'WhatsApp: {lead.whatsapp}\n'
            f'Profil: {lead.get_profile_type_display()}\n'
            f'Sonuç: {lead.get_result_type_display()}'
        )
    if assessment:
        assessment.answers.update({key: request.POST.get(key, '') for key in request.POST if key not in ('csrfmiddlewaretoken','name','whatsapp','consent')})
        assessment.completed = True
        assessment.save(update_fields=['answers','completed','updated_at'])
    return JsonResponse({'ok': True, 'result': result, 'title': dict(lead.RESULT_CHOICES)[result], 'reasons': reasons[result], 'student': lead.student_discount_eligible, 'discount': lead.discount_percent, 'discount_expires_at': lead.discount_expires_at.isoformat()})


@require_POST
def join_waiting_list(request):
    form = WaitingListForm(request.POST)
    if not form.is_valid(): return JsonResponse({'ok': False, 'errors': _errors(form)}, status=400)
    try: form.save()
    except IntegrityError: return JsonResponse({'ok': False, 'message': 'Bu e-posta zaten listede.'}, status=409)
    return JsonResponse({'ok': True, 'message': 'Harika, yeni grup açıldığında sana haber vereceğiz.'})


@require_POST
def subscribe_newsletter(request):
    from django.core.exceptions import ValidationError
    from django.core.validators import validate_email
    email = request.POST.get('email', '').strip().lower()
    consent = request.POST.get('consent') == 'true'
    try:
        validate_email(email)
    except ValidationError:
        return JsonResponse({'ok': False, 'message': 'Geçerli bir e-posta adresi yaz.'}, status=400)
    if not consent:
        return JsonResponse({'ok': False, 'message': 'Bülten kaydı için iletişim iznini onaylamalısın.'}, status=400)
    subscriber, created = NewsletterSubscriber.objects.get_or_create(
        email=email,
        defaults={'consent': True, 'discount_percent': 5, 'is_active': True},
    )
    if not created and not subscriber.is_active:
        subscriber.is_active = True
        subscriber.consent = True
        subscriber.save(update_fields=['is_active', 'consent'])
    return JsonResponse({
        'ok': True,
        'created': created,
        'message': 'Bülten kaydın tamamlandı. Tüm programlarda geçerli %5 ayrıcalığını kullanmak için volkan@grcustasi.com adresine e-posta gönder.',
    })


def verify_certificate(request):
    cid = request.GET.get('certificate_id', '').strip()
    if not cid: return JsonResponse({'ok': False, 'status': 'not_found', 'message': 'Sertifika ID girin.'}, status=400)
    cert = Certificate.objects.filter(certificate_id__iexact=cid).first()
    if not cert: return JsonResponse({'ok': True, 'status': 'not_found', 'message': 'Sertifika bulunamadı.'})
    expired = cert.status == 'expired' or (cert.expiry_date and cert.expiry_date < timezone.localdate())
    status = 'expired' if expired else ('valid' if cert.status == 'valid' else 'not_found')
    name_parts = cert.participant_name.split()
    safe_name = f'{name_parts[0]} {name_parts[-1][0]}.' if len(name_parts) > 1 else name_parts[0]
    return JsonResponse({'ok': True, 'status': status, 'message': 'Geçerli sertifika.' if status == 'valid' else 'Sertifikanın süresi dolmuş.', 'participant': safe_name, 'issue_date': cert.issue_date.strftime('%d.%m.%Y')})
