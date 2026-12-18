"""Share Bootcamp availability across public pages and payment entry points."""
from functools import wraps

from django.conf import settings
from django.http import JsonResponse


def availability(request):
    return {
        "student_login_only": settings.STUDENT_LOGIN_ONLY,
        "bootcamp_closed": settings.STUDENT_LOGIN_ONLY or not settings.BOOTCAMP_ENROLLMENT_OPEN,
    }


def enrollment_required(view):
    @wraps(view)
    def guarded(request, *args, **kwargs):
        if settings.STUDENT_LOGIN_ONLY or not settings.BOOTCAMP_ENROLLMENT_OPEN:
            response = JsonResponse({
                "ok": False,
                "code": "bootcamp_full",
                "message": "Tüm programlar dolmuştur. İlginiz için teşekkür ederim." if settings.STUDENT_LOGIN_ONLY
                           else "Tüm Bootcamp programlarının kontenjanı dolmuştur. Kayıtlar Nisan 2027’de tekrar açılacaktır. Teşekkür ederim.",
            }, status=409, json_dumps_params={"ensure_ascii": False})
            response["Cache-Control"] = "no-store"
            return response
        return view(request, *args, **kwargs)
    return guarded
