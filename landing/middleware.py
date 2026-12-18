import logging
import secrets
from urllib.parse import urlencode

from django.conf import settings
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.cache import add_never_cache_headers
from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone
from django.utils.crypto import salted_hmac

from .legal import analytics_allowed, analytics_consent_version, google_analytics_id
from .models import DailyTrafficMetric, LandingVisit


COOKIE_NAME = 'grc_vid'
TRACKED_URL_NAMES = {'landing:home', 'landing:career_compass', 'landing:corporate'}
BOT_MARKERS = (
    'bot', 'crawler', 'spider', 'slurp', 'headless', 'lighthouse', 'pagespeed',
    'pingdom', 'uptime', 'statuscake', 'curl/', 'wget/', 'python-requests',
    'postmanruntime', 'facebookexternalhit', 'whatsapp', 'telegrambot', 'discordbot',
)
logger = logging.getLogger(__name__)


def _is_bot(request):
    user_agent = request.META.get('HTTP_USER_AGENT', '').strip().lower()
    return not user_agent or any(marker in user_agent for marker in BOT_MARKERS)


def _visitor_hash(identifier):
    return salted_hmac('landing-visitor', identifier, secret=settings.SECRET_KEY).hexdigest()


class StudentEntryMiddleware:
    """Pause promotion without intercepting lessons, account checks or payment callbacks."""

    marketing_pages = {
        "landing:home", "landing:career_compass", "landing:ot_bootcamp",
        "landing:travel_bootcamp", "landing:regulations", "landing:corporate",
        "landing:mobile_waitlist", "bootcamps", "for_individuals", "about", "coming-soon",
    }

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        if not settings.STUDENT_LOGIN_ONLY:
            return None
        match = request.resolver_match
        if not (match.view_name in self.marketing_pages
                or match.view_name.startswith("landing:knowledge_")
                or (match.namespace == "landing" and match.route in {"travelbootcamp/", "kurumsal"})):
            return None
        if match.view_name == "landing:home" and request.GET.get("bootcamp_session"):
            from .views import reconcile_bootcamp_return
            reconcile_bootcamp_return(request)

        if request.user.is_authenticated:
            response = redirect("dashboard_student")
        else:
            target = reverse("login")
            if "lang" in request.GET:
                from .jurisdictions import preference
                language, country = preference(request)
                target += "?" + urlencode({"lang": language, "country": country})
            response = redirect(target)
        add_never_cache_headers(response)
        return response


class LandingTrafficMiddleware:
    """Counts anonymous daily browser visits without retaining raw IP addresses."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        match = getattr(request, 'resolver_match', None)
        if (
            request.method != 'GET'
            or response.status_code >= 400
            or not match
            or match.view_name not in TRACKED_URL_NAMES
            or not response.get('Content-Type', '').startswith('text/html')
        ):
            return response

        if not analytics_allowed(request):
            if request.COOKIES.get(COOKIE_NAME):
                response.delete_cookie(COOKIE_NAME, samesite='Lax')
            return response

        try:
            self._record(request, response)
        except Exception:
            # Ölçüm altyapısı hiçbir koşulda ana sayfayı erişilemez hale getirmemeli.
            logger.exception('GRC Ustası trafik ölçümü atlandı.')
        return response

    def _record(self, request, response):
        today = timezone.localdate()
        if _is_bot(request):
            metric, _ = DailyTrafficMetric.objects.get_or_create(date=today)
            DailyTrafficMetric.objects.filter(pk=metric.pk).update(
                filtered_bot_requests=F('filtered_bot_requests') + 1,
            )
            return

        identifier = request.COOKIES.get(COOKIE_NAME)
        is_new_cookie = not identifier
        if is_new_cookie:
            identifier = secrets.token_urlsafe(32)
        digest = _visitor_hash(identifier)

        metric, _ = DailyTrafficMetric.objects.get_or_create(date=today)
        DailyTrafficMetric.objects.filter(pk=metric.pk).update(page_views=F('page_views') + 1)
        try:
            with transaction.atomic():
                visit, created = LandingVisit.objects.get_or_create(
                    visitor_hash=digest,
                    visit_date=today,
                    defaults={
                        'first_path': request.path[:255],
                        'is_returning': LandingVisit.objects.filter(
                            visitor_hash=digest,
                            visit_date__lt=today,
                        ).exists(),
                    },
                )
                if not created:
                    LandingVisit.objects.filter(pk=visit.pk).update(
                        page_views=F('page_views') + 1,
                        last_seen=timezone.now(),
                    )
        except IntegrityError:
            LandingVisit.objects.filter(visitor_hash=digest, visit_date=today).update(
                page_views=F('page_views') + 1,
                last_seen=timezone.now(),
            )

        if is_new_cookie:
            response.set_cookie(
                COOKIE_NAME,
                identifier,
                max_age=60 * 60 * 24 * 365 * 2,
                httponly=True,
                secure=not settings.DEBUG,
                samesite='Lax',
            )


class LandingLegalMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        match = getattr(request, 'resolver_match', None)
        if (match and match.namespace == 'landing' and match.url_name != 'traffic_dashboard'
                and not response.streaming and response.status_code < 400
                and response.get('Content-Type', '').startswith('text/html')):
            from django.template.loader import render_to_string
            from django.templatetags.static import static
            from django.utils.cache import patch_cache_control, patch_vary_headers
            content = response.content.decode(response.charset)
            if '</body>' in content:
                measurement_id = google_analytics_id()
                panel = render_to_string('landing/_cookie_consent.html', {
                    'consent_version': analytics_consent_version(),
                    'google_analytics_enabled': bool(measurement_id),
                }, request=request)
                route = match.url_name or ''
                tracked = route in {'home', 'career_compass', 'ot_bootcamp', 'regulations'} or route.startswith('knowledge_')
                if tracked and measurement_id:
                    panel += render_to_string('landing/knowledge/analytics.html', {
                        'measurement_id': measurement_id,
                        'analytics_allowed': analytics_allowed(request),
                    })
                if route == 'home' and settings.GOOGLE_SITE_VERIFICATION:
                    from django.utils.html import format_html
                    content = content.replace('</head>', format_html(
                        '<meta name="google-site-verification" content="{}"></head>',
                        settings.GOOGLE_SITE_VERIFICATION,
                    ), 1)
                if 'data-legal-links' not in content:
                    panel = render_to_string('landing/_legal_links.html', request=request) + panel
                content = content.replace('</head>', '<script src="' + static('js/legal-theme.js') + '"></script></head>')
                response.content = content.replace('</body>', panel + '</body>')
                if response.has_header('Content-Length'):
                    response['Content-Length'] = len(response.content)
                patch_cache_control(response, private=True, no_store=True)
                patch_vary_headers(response, ['Cookie'])
        return response
