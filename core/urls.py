from django.urls import path
from django.conf.urls.static import static
from django.conf import settings
from django.views.generic import RedirectView
from .service_consent import service_consent
from . import views
from .views import (
    landing_page,
    course_single,
    dashboard_student,
    logout_view,
    force_password_change_popup,
    coming_soon_view
)
from . import views_store
from .grc_answer_key_views import answer_key, student_pdf


urlpatterns = [
    path('ilk-giris-onayi/', service_consent, name='first_login_service_consent'),
    #path("akademi/", views.akademi, name="akademi"),
    path(
        "membership/checkout/<str:plan>/",
        views.create_membership_checkout,
        name="create_membership_checkout",
    ),
    path("heartbeat/", views.heartbeat, name="heartbeat"),
    path('', RedirectView.as_view(pattern_name='for_businesses', permanent=False), name='landing'),
    path('bireysel/', landing_page, name='for_individuals'),
    path("newsletter-popup-lead/", views.newsletter_popup_lead, name="newsletter_popup_lead"),
    path("kamplar/", views.bootcamps_view, name="bootcamps"),
    path('course-single/<int:pk>/', views.course_single, name='course_single'),
    path('course-single/<int:pk>/calisma-dosyasi/', student_pdf, name='grc_student_pdf'),
    path('course-single/<int:pk>/cevap-anahtari/', answer_key, name='grc_answer_key'),
    path('course-single/<int:pk>/birebir-talep/', views.mentorship_request, name='mentorship_request'),
    path('gorusme/<int:request_id>/', views.student_meeting_calendar, name='student_meeting_calendar'),
    path('gorusme/<int:request_id>/saatler/', views.student_meeting_slots, name='student_meeting_slots'),
    path('gorusme/<int:request_id>/rezervasyon/', views.student_meeting_book, name='student_meeting_book'),
    path("course/<int:pk>/random-question/", views.course_random_question, name="course_random_question"),
    path('login/', views.custom_login_view, name='login'),
    path('force-password-change/', views.force_password_change_popup, name='force_password_change_popup'),
    path('dashboard-student/', dashboard_student, name='dashboard_student'),
    path('logout/', logout_view, name='logout'),
    path('unenroll/', views.unenroll_course, name='unenroll_course'),
    #path('pricing/', views.pricing_view, name='pricing'),
    path('coming-soon/', views.coming_soon_view, name='coming-soon'),
    path('terms-and-conditions/', views.terms_and_conditions, name='terms_and_conditions'),
    #path("for-individuals/", views.for_individuals, name="for_individuals"),
    path("kurumsal/", views.for_businesses, name="for_businesses"),
    path("kurumsal/odeme/", views.corporate_assurance_checkout, name="corporate_assurance_checkout"),
    path("kurumsal/odeme-basarili/", views.corporate_payment_success, name="corporate_payment_success"),
    path("about/", views.about_view, name="about"),
    #path("deneme/", views.deneme, name="deneme"),
    #path("store/", views_store.product_list_view, name="product_list"),
    #path("store/<slug:slug>/detail.json", views_store.product_detail_json, name="product_detail_json"),
    #path("store/<slug:slug>/intent/", views_store.create_purchase_intent, name="create_purchase_intent"),
    #path("store/success/<uuid:token>/", views_store.purchase_success, name="purchase_success"),
    path("newsletter-lead/", views.newsletter_lead_create, name="newsletter_lead_create"),
    path("kamplar/<slug:slug>/checkout/", views.bootcamp_checkout, name="bootcamp_checkout"),
    path("kamplar/odeme-basarili/", views.bootcamp_payment_success, name="bootcamp_payment_success"),

] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)


from . import progress_views
urlpatterns += [
    path('program-uyarisi/okudum/', progress_views.acknowledge, name='program_progress_ack'),
    path('program-uyarisi/<int:pk>/onay/', progress_views.confirm, name='program_progress_confirm'),
]

from .contact_notice import contact_notice
urlpatterns += [path('iletisim-duyurusu/', contact_notice, name='contact_change_notice')]
