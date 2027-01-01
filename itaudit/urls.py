from django.contrib import admin
from django.urls import path, include, re_path
from django.conf import settings
from django.conf.urls.static import static
from core.course_media import media
from django.views.generic import RedirectView
from itaudit.health import readiness

urlpatterns = [
    path('topluluk/', include('community.urls')),
    path('api/mobile/v1/', include('mobile_api.urls')),
    path(
        'media/__static__/img/course-covers/<str:filename>',
        RedirectView.as_view(
            url=f'{settings.STATIC_URL}img/course-covers/%(filename)s',
            permanent=True,
        ),
        name='static_course_cover',
    ),
    re_path(r"^media/(?P<path>.*)$", media),
    path('healthz/', readiness, name='healthz'),
    path('bulamazsinki/', admin.site.urls),
    path('', include('landing.urls')),
    path('', include('skool.urls')),
    path('', include('core.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
