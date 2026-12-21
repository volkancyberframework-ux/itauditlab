"""Keep the GRC public website focused on the current academy showcase."""
from django.http import HttpResponseGone, HttpResponsePermanentRedirect
from django.utils.cache import add_never_cache_headers


def is_grc_public_host(request):
    return request.get_host().split(":")[0].lower() in {"grcustasi.com", "www.grcustasi.com"}


# Close retired entry points, including direct submissions and payment creation.
# Historical payment callbacks and records remain available to reconcile paid orders.
RETIRED_PREFIXES = (
    "/siberkobi-cip", "/buzdolabi", "/membership/checkout",
    "/kurumsal/odeme", "/api/partnerlik", "/api/kurumsal-talep",
    "/api/business-network", "/api/mevzuat", "/api/lead", "/api/assessment",
    "/api/waiting-list", "/api/newsletter", "/newsletter-lead",
    "/newsletter-popup-lead", "/odeme", "/travelbootcamp/checkout",
)
LEGACY_PAGES = {
    "/kamplar": "/#programlar",
    "/bireysel": "/#programlar",
    "/kariyer-pusulasi": "/#yollar",
    "/cisa-egitimi": "/#programlar",
    "/cism-egitimi": "/#programlar",
    "/grc-egitimi": "/#programlar",
    "/bt-denetimi-egitimi": "/#programlar",
    "/ot-guvenligi-bootcamp": "/#programlar",
    "/kurumsal": "/#kurumsal",
    "/about": "/#ben-kimim",
    "/coming-soon": "/#programlar",
    "/travelbootcamp": "/#programlar",
    "/mobil-bekleme-listesi": "/#programlar",
    "/mevzuat": "/#programlar",
    "/bilgi-merkezi": "/#programlar",
    "/ucretsiz-araclar": "/#programlar",
}


def matches(path, prefix):
    return path == prefix or path.startswith(prefix + "/")


class LegacyPublicRoutesMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not is_grc_public_host(request):
            return self.get_response(request)
        path = request.path_info.rstrip("/") or "/"
        if any(matches(path, prefix) for prefix in RETIRED_PREFIXES) or (
            path.startswith("/kamplar/") and path.endswith("/checkout")
        ):
            response = HttpResponseGone("Bu eski hizmet artık kullanılmamaktadır.", content_type="text/plain; charset=utf-8")
        elif path in LEGACY_PAGES or matches(path, "/bilgi-merkezi") or matches(path, "/ucretsiz-araclar"):
            if request.method in {"GET", "HEAD"}:
                response = HttpResponsePermanentRedirect(LEGACY_PAGES.get(path, "/#programlar"))
            else:
                response = HttpResponseGone("Bu eski hizmet artık kullanılmamaktadır.", content_type="text/plain; charset=utf-8")
        else:
            return self.get_response(request)
        add_never_cache_headers(response)
        response["X-Robots-Tag"] = "noindex, nofollow"
        return response
