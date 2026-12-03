"""Authorize course attachments at their existing media URLs."""
from posixpath import normpath

from django.conf import settings
from django.contrib.auth.views import redirect_to_login
from django.db.models import Q
from django.http import FileResponse, Http404, HttpResponseForbidden
from django.utils.cache import add_never_cache_headers
from django.views.decorators.http import require_safe
from django.views.static import serve

from .models import Course


@require_safe
def media(request, path):
    filename = normpath(path).lstrip("/")
    courses = Course.objects.filter(attachment=filename)
    if not filename.startswith("course_attachments/") and not courses.exists():
        return serve(request, filename, document_root=settings.MEDIA_ROOT)

    response = course_attachment(request, courses)
    add_never_cache_headers(response)
    return response


def course_attachment(request, courses):
    user = request.user
    if not user.is_authenticated:
        return redirect_to_login(request.get_full_path())
    if not user.is_active:
        return HttpResponseForbidden()

    if not (user.is_staff or user.is_superuser):
        courses = courses.filter(
            Q(course_type=Course.CourseType.TEST, users_with_test_access=user)
            | Q(course_type=Course.CourseType.VIDEO, enrollment__user=user, enrollment__is_archived=False)
        )
    course = courses.first()
    if course is None:
        return HttpResponseForbidden()

    from .progress_views import guard_response

    warning = guard_response(request, course)
    if warning is not None:
        return warning
    try:
        source = course.attachment.open("rb")
    except FileNotFoundError:
        raise Http404 from None
    return FileResponse(source, as_attachment=True)
