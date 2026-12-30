"""Share Bootcamp availability across public pages and payment entry points."""
from datetime import date
from functools import wraps

from django.conf import settings
from django.http import JsonResponse
from django.utils import timezone


def controls():
    from .models import AcademyOffer
    return AcademyOffer.objects.first() or AcademyOffer()


def site_update_active(offer=None):
    override = (offer or controls()).maintenance
    if override is not None:
        return override
    return settings.SITE_UPDATE_UNTIL is not None and timezone.localdate() < settings.SITE_UPDATE_UNTIL


def availability(request):
    offer = controls()
    return {
        "capacity_offer": offer,
        "student_login_only": settings.STUDENT_LOGIN_ONLY or site_update_active(offer),
        "bootcamp_closed": settings.STUDENT_LOGIN_ONLY or site_update_active(offer) or not settings.BOOTCAMP_ENROLLMENT_OPEN,
    }


def enrollment_required(view):
    @wraps(view)
    def guarded(request, *args, **kwargs):
        if settings.STUDENT_LOGIN_ONLY or site_update_active() or not settings.BOOTCAMP_ENROLLMENT_OPEN:
            response = JsonResponse({
                "ok": False,
                "code": "bootcamp_full",
                "message": controls().popup_text,
            }, status=409, json_dumps_params={"ensure_ascii": False})
            response["Cache-Control"] = "no-store"
            return response
        return view(request, *args, **kwargs)
    return guarded
