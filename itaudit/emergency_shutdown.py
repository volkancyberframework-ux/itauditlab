"""Reversible GRC emergency access gate, before application or console routing."""
from django.conf import settings

MESSAGE = "GRC Ustası geçici olarak erişime kapatılmıştır.".encode("utf-8")


class EmergencyShutdown:
    def __init__(self, application):
        self.application = application

    def __call__(self, environ, start_response):
        host = environ.get("HTTP_HOST", "").partition(":")[0].rstrip(".").lower()
        grc_host = host == "grcustasi.com" or host.endswith(".grcustasi.com") or host == "itauditlab.onrender.com"
        if settings.GRC_EMERGENCY_SHUTDOWN and grc_host:
            # Render must retain its deployment health probe; this exposes no app data.
            if environ.get("PATH_INFO") == "/healthz/":
                start_response("200 OK", [("Content-Type", "text/plain"), ("Cache-Control", "no-store"), ("Content-Length", "2")])
                return [b"ok"]
            headers = [
                ("Content-Type", "text/plain; charset=utf-8"),
                ("Cache-Control", "no-store, private, max-age=0"),
                ("X-Robots-Tag", "noindex, nofollow"),
                ("Content-Length", str(len(MESSAGE))),
            ]
            start_response("503 Service Unavailable", headers)
            return [MESSAGE] if environ.get("REQUEST_METHOD") != "HEAD" else []
        return self.application(environ, start_response)
