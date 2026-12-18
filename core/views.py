from __future__ import annotations
import json
from datetime import timedelta

from landing.enrollment import enrollment_required
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.forms import SetPasswordForm
from django.db import models, transaction
from django.db.models import Prefetch, IntegerField
from django.db.models.functions import Coalesce
from django.http import JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt
from .models import Bootcamp, BootcampInterest
from .models import Course, Enrollment,CourseSection,CourseSubsection,CourseFAQ,CustomUser,TestQuestion,TestOption
from .utils.bunny import generate_bunny_token
from core.models import CourseSubsection
from django.db.models import Prefetch, IntegerField
from django.db.models.functions import Coalesce
from django.shortcuts import render, get_object_or_404
from django.db.models import Prefetch, IntegerField
from django.db.models.functions import Coalesce
from django.views.decorators.cache import never_cache
from django.conf import settings
from django.contrib.auth.decorators import login_required
import logging
import random
from django.http import JsonResponse, HttpResponseBadRequest, HttpResponseForbidden
from django.contrib.auth import get_user_model
from django.views.decorators.http import require_POST, require_http_methods
import requests

from .models import (
    Course, Enrollment, CourseSection, CourseSubsection, CourseFAQ,
    CustomUser, TestQuestion, TestOption, NewsletterLead, MentorshipRequest,
    StudentMeetingBooking,
)

from .models import PageVisit, BootcampInterest
from django.shortcuts import render

from .models import Bootcamp, PageVisit

def get_client_ip(request):
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")

def bootcamps_view(request):
    bootcamps = Bootcamp.objects.filter(is_active=True)

    return render(request, "bootcamps.html", {
        "bootcamps": bootcamps,
    })
def deneme(request):
    return render(request, "index_b2b_siberkobi.html")

def akademi(request):
    return render(request, "akademi.html")

@require_POST
def newsletter_lead_create(request):
    email = (request.POST.get("email") or "").strip().lower()

    if not email:
        return JsonResponse({"ok": False, "error": "Email zorunlu."}, status=400)

    lead, created = NewsletterLead.objects.get_or_create(email=email)

    bot_token = getattr(settings, "TELEGRAM_BOT_TOKEN", "")
    chat_id = getattr(settings, "TELEGRAM_CHAT_ID", "")

    if bot_token and chat_id and created:
        text = f"Yeni Siberkobi test talebi:\nEmail: {email}"
        try:
            requests.post(
                f"https://api.telegram.org/bot{bot_token}/sendMessage",
                data={"chat_id": chat_id, "text": text},
                timeout=5
            )
        except Exception as e:
            print("Telegram error:", e)

    return JsonResponse({
        "ok": True,
        "message": "support@siberkobi.co adresine ulaşın, testinizi ileteceğiz."
    })

User = get_user_model()





def about_view(request):
    return render(request, "about.html")


@never_cache
def custom_login_view(request):
    from .contact_notice import WHATSAPP_NOTICE_PENDING
    from .enrollment_lock import LOCK_MESSAGE, is_enrollment_locked

    if request.method == "GET":
        if request.user.is_authenticated:
            return redirect("dashboard_student")
        if request.session.get('enrollment_lock_notice', 0) > timezone.now().timestamp():
            return render(request, "login.html", {"error": LOCK_MESSAGE}, status=403)

    if request.method == "POST":
        email = (request.POST.get("email") or "").strip().lower()
        password = request.POST.get("password") or ""

        if not email or not password:
            return render(request, "login.html", {
                "error": "Email ve şifre zorunlu."
            })

        user_obj = User.objects.filter(email__iexact=email).first()

        if user_obj:
            user = authenticate(
                request,
                username=user_obj.username,
                password=password
            )
        else:
            user = None

        if user is not None:
            if is_enrollment_locked(user):
                return render(request, "login.html", {"error": LOCK_MESSAGE}, status=403)
            login(request, user)
            request.session[WHATSAPP_NOTICE_PENDING] = True

            if getattr(user, "is_first_login", False):
                if not request.session.get("first_login_telegram_sent"):
                    bot_token = getattr(settings, "TELEGRAM_BOT_TOKEN", "")
                    chat_id = getattr(settings, "TELEGRAM_CHAT_ID", "")
                    if bot_token and chat_id:
                        try:
                            requests.post(
                                f"https://api.telegram.org/bot{bot_token}/sendMessage",
                                data={"chat_id": chat_id, "text": (
                                    "🎓 Bir öğrenci ilk kez giriş yaptı\n"
                                    f"Ad: {user.get_full_name() or user.username}\n"
                                    f"E-posta: {user.email}"
                                )},
                                timeout=5,
                            ).raise_for_status()
                            request.session["first_login_telegram_sent"] = True
                        except requests.RequestException:
                            logger.exception("İlk giriş Telegram bildirimi gönderilemedi.")
                from .service_consent import needs_service_consent
                if needs_service_consent(user):
                    return redirect('first_login_service_consent')
                return render(request, "login.html", {
                    "show_password_change_popup": True
                })

            return redirect("dashboard_student")

        return render(request, "login.html", {
            "error": "Geçersiz email veya şifre."
        })

    return render(request, "login.html")

@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def force_password_change_popup(request):
    if not request.user.is_first_login:
        return redirect('dashboard_student')

    error = None
    if request.method == 'POST':
        form = SetPasswordForm(request.user, data={
            'new_password1': request.POST.get('new_password', ''),
            'new_password2': request.POST.get('confirm_password', ''),
        })
        if form.is_valid():
            password = form.cleaned_data['new_password1']
            if request.user.check_password(password):
                error = 'Yeni şifreniz mevcut şifrenizden farklı olmalıdır.'
            else:
                with transaction.atomic():
                    user = form.save(commit=False)
                    user.is_first_login = False
                    user.save(update_fields=['password', 'is_first_login'])
                update_session_auth_hash(request, user)
                return redirect('dashboard_student')
        else:
            error = ' '.join(str(message) for errors in form.errors.values() for message in errors)

    return render(request, 'login.html', {
        'show_password_change_popup': True,
        'error': error,
    })

@login_required
def unenroll_course(request):
    if request.method == 'POST':
        course_id = request.POST.get('course_id')
        Enrollment.objects.filter(user=request.user, course_id=course_id).update(is_archived=True)
        # keep the Enrolled tab active after POST
        return redirect('/dashboard-student/#currentlyLearning')
    return redirect('dashboard_student')

@login_required
def logout_view(request):
    logout(request)
    return redirect('login')  # or any landing page


def landing_page(request):
    courses = Course.objects.filter(main_page_activated=True)

    return render(request, "index.html", {
        "courses": courses,
        "success_story_count": 26,
    })

def terms_and_conditions(request):
    # Keep the legacy address pointed at the single, current policy.
    return redirect('landing:legal', slug='kullanim')


def pricing_view(request):
    return render(request, 'pricing.html')

def coming_soon_view(request):
    return render(request, 'coming-soon.html')

def for_individuals(request):
    return render(request, "for-individuals.html")

def for_businesses(request):
    return render(request, "index_b2b_siberkobi.html")

logger = logging.getLogger(__name__)

def _bunny_url_passthrough(val: str | None) -> str | None:
    if not val:
        return None
    s = val.strip()
    # Doğrudan URL (play veya embed) veriyorsun → aynen kullan
    if s.startswith(("http://", "https://")):
        return s
    # İstersen raw id gelirse embed'e çevir:
    lib = getattr(settings, "BUNNY_LIBRARY_ID", "").strip()
    base = getattr(settings, "BUNNY_IFRAME_BASE", "https://iframe.mediadelivery.net/embed").rstrip("/")
    return f"{base}/{lib}/{s}" if lib else None

@login_required
@never_cache
def course_single(request, pk):
    course = get_object_or_404(Course, pk=pk)
    enrollment = None
    show_orientation = False

    # ---- ACCESS CONTROL (deep-link protection) ----
    # Determine if test
    is_test = getattr(course, "is_test", None)
    if is_test is None:
        # supports both enum and plain string
        is_test = (
            getattr(course, "course_type", None) == getattr(Course, "CourseType", None).TEST
            if hasattr(Course, "CourseType") else
            getattr(course, "course_type", "") == "test"
        )

    if is_test:
        # tests: only for assigned users (unless staff)
        has_access = getattr(request.user, "has_course_access", None)
        allowed = bool(request.user.is_staff or request.user.is_superuser)
        if callable(has_access):
            allowed = allowed or has_access(course)
        if not allowed:
            messages.error(request, "You don’t have access to this test.")
            return redirect("dashboard_student")
    else:
        # videos: require enrollment (unless staff)
        enrollment = Enrollment.objects.filter(user=request.user, course=course, is_archived=False).first()
        if not (request.user.is_staff or request.user.is_superuser or enrollment):
            messages.error(request, "Please enroll to access this course.")
            # send them to the list; you can keep the tab anchor if you like
            return redirect("dashboard_student")

    from .progress_views import guard_response
    warning = guard_response(request, course)
    if warning is not None:
        return warning

    if enrollment and not enrollment.orientation_seen:
        show_orientation = True
        enrollment.orientation_seen = True
        enrollment.save(update_fields=["orientation_seen"])

    # An authorized student visit counts as access/completion under CORE monitoring.
    from .models import LessonEvidence
    from django.db.models.functions import Coalesce as EvidenceCoalesce
    from django.db.models import Value
    accessed_at = timezone.now()
    evidence, _ = LessonEvidence.objects.get_or_create(user=request.user, course=course)
    LessonEvidence.objects.filter(pk=evidence.pk).update(
        first_accessed_at=EvidenceCoalesce("first_accessed_at", Value(accessed_at)),
        last_accessed_at=accessed_at,
    )

    if not request.user.is_staff and not request.user.is_superuser:
        student_enrollment, _ = Enrollment.objects.get_or_create(user=request.user, course=course)
        if student_enrollment.is_automatic or student_enrollment.is_archived:
            student_enrollment.is_automatic = False
            student_enrollment.is_archived = False
            student_enrollment.restored_from_access = False
            student_enrollment.enrolled_at = accessed_at
            student_enrollment.save(update_fields=["is_automatic", "enrolled_at", "is_archived", "restored_from_access"])

    # ---- normal view rendering below (unchanged) ----
    sections_qs = course.sections.annotate(
        sort_key=Coalesce('order', 'id', output_field=IntegerField())
    ).order_by('sort_key', 'id')

    subsections_prefetch = Prefetch(
        'subsections',
        queryset=CourseSubsection.objects.annotate(
            sort_key=Coalesce('order', 'id', output_field=IntegerField())
        ).order_by('sort_key', 'id')
    )

    sections = sections_qs.prefetch_related(subsections_prefetch)
    faqs = course.faqs.all()

    first_video_url = None
    for sec in sections:
        for sub in sec.subsections.all():
            raw = getattr(sub, "bunny_video_id", None)
            sub.bunny_iframe_url = _bunny_url_passthrough(raw)
            if not first_video_url and sub.bunny_iframe_url:
                first_video_url = sub.bunny_iframe_url

    from .grc_answer_keys import DOWNLOAD_CONFIRMATION, SUBMISSION_EMAIL, key_path, matching_step, student_path
    from .models import GRCAnswerKeyAccess

    grc_step = matching_step(course.pk) if is_test else None
    grc_answer_asset = key_path(grc_step.order) if grc_step else None
    grc_staff = request.user.is_staff or request.user.is_superuser
    grc_access = None
    if grc_step and not grc_staff:
        grc_access = GRCAnswerKeyAccess.objects.filter(user=request.user, course=course).first()

    # Flags for template
    can_access_test = True if not is_test else True  # passed above
    return render(request, "course-single.html", {
        "course": course,
        "sections": sections,
        "faqs": faqs,
        "first_video_url": first_video_url or "",
        "is_test": is_test,
        "can_access_test": can_access_test,
        "show_orientation": show_orientation,
        "has_grc_answer_key": grc_step is not None,
        "grc_answer_asset": grc_answer_asset if grc_answer_asset and grc_answer_asset.is_file() else None,
        "grc_answer_staff": grc_staff,
        "grc_answer_access": grc_access,
        "grc_answer_confirmation": DOWNLOAD_CONFIRMATION,
        "grc_submission_email": SUBMISSION_EMAIL,
        "has_grc_student_pdf": grc_step is not None and student_path(grc_step.order).is_file(),
    })


@login_required
@require_POST
def mentorship_request(request, pk):
    course = get_object_or_404(Course, pk=pk)
    allowed = request.user.is_staff or request.user.is_superuser or Enrollment.objects.filter(user=request.user, course=course, is_archived=False).exists()
    if not allowed:
        return HttpResponseForbidden("Bu eğitim için erişiminiz bulunmuyor.")
    request_type = request.POST.get("request_type", "").strip()
    reason = request.POST.get("reason", "").strip()
    if not (request.user.email or "").strip():
        messages.error(request, "Bu talep için öğrenci hesabınızda kayıtlı bir e-posta adresi bulunmalıdır.")
        return redirect("course_single", pk=course.pk)
    if request_type not in {"question", "meeting"} or len(reason) < 5:
        messages.error(request, "Lütfen talebinizi en az 5 karakterle açıklayın.")
        return redirect("course_single", pk=course.pk)
    item = MentorshipRequest.objects.create(user=request.user, course=course, request_type=request_type, reason=reason)
    from skool.services import send_telegram
    send_telegram(
        f"{'📅 Yeni birebir görüşme talebi' if request_type == 'meeting' else '❓ Yeni öğrenci sorusu'}\n\n"
        f"👤 {request.user.get_full_name() or request.user.username}\n📧 {request.user.email}\n"
        f"📚 {course.turkish_name or course.english_name}\n📝 {reason}\n\nTalep #{item.pk}"
    )
    if request_type == "question":
        messages.success(request, "Sorunuz Volkan’a iletildi. Volkan sana kayıtlı e-posta adresinden dönecek.")
        return redirect("course_single", pk=course.pk)
    messages.success(request, "Talebiniz Volkan’a iletildi. Şimdi uygun görüşme saatini seçebilirsiniz.")
    return redirect("student_meeting_calendar", request_id=item.pk)


@login_required
def student_meeting_calendar(request, request_id):
    item = get_object_or_404(
        MentorshipRequest.objects.select_related("course"),
        pk=request_id, user=request.user, request_type="meeting",
    )
    StudentMeetingBooking.objects.filter(
        user=request.user, status="active", slot__end_at_utc__lte=timezone.now()
    ).update(status="completed")
    booking = StudentMeetingBooking.objects.filter(
        request=item, status="active"
    ).select_related("slot__availability").first()
    from skool.services import earliest_repeat_booking_date
    return render(request, "student-meeting-calendar.html", {
        "mentorship_request": item,
        "booking": booking,
        "repeat_booking_available_date": earliest_repeat_booking_date(
            request.user, booking_model=StudentMeetingBooking
        ),
    })


@login_required
def student_meeting_slots(request, request_id):
    get_object_or_404(
        MentorshipRequest, pk=request_id, user=request.user, request_type="meeting"
    )
    from skool.services import ensure_upcoming_slots, published_slots, earliest_repeat_booking_date
    from zoneinfo import ZoneInfo
    ensure_upcoming_slots()
    earliest_date = earliest_repeat_booking_date(request.user, booking_model=StudentMeetingBooking)
    slots = [slot for slot in published_slots(first_date=earliest_date) if slot.status == "available"]
    return JsonResponse({"slots": [
        {
            "id": slot.pk,
            "date": timezone.localtime(slot.start_at_utc, ZoneInfo("Europe/Istanbul")).date().isoformat(),
            "start": timezone.localtime(slot.start_at_utc, ZoneInfo("Europe/Istanbul")).strftime("%H:%M"),
            "end": timezone.localtime(slot.end_at_utc, ZoneInfo("Europe/Istanbul")).strftime("%H:%M"),
        }
        for slot in slots
    ]})


@login_required
@require_POST
def student_meeting_book(request, request_id):
    item = get_object_or_404(
        MentorshipRequest.objects.select_related("course"),
        pk=request_id, user=request.user, request_type="meeting",
    )
    try:
        data = json.loads(request.body or "{}")
        slot_id = int(data.get("slot_id"))
    except (TypeError, ValueError, json.JSONDecodeError):
        return JsonResponse({"error": "Geçerli bir görüşme saati seçin."}, status=400)

    from skool.models import MeetingSlot, SkoolSettings
    from skool.services import local_booking_lines, send_telegram
    try:
        with transaction.atomic():
            StudentMeetingBooking.objects.filter(
                user=request.user, status="active", slot__end_at_utc__lte=timezone.now()
            ).update(status="completed")
            if StudentMeetingBooking.objects.select_for_update().filter(
                user=request.user, status="active"
            ).exists():
                raise ValueError("Zaten aktif bir görüşmeniz var.")
            slot = MeetingSlot.objects.select_for_update().select_related("availability").get(pk=slot_id)
            from skool.services import validate_bookable_slot, earliest_repeat_booking_date
            from zoneinfo import ZoneInfo
            earliest_date = earliest_repeat_booking_date(request.user, booking_model=StudentMeetingBooking)
            if earliest_date and slot.start_at_utc.astimezone(ZoneInfo("Europe/Istanbul")).date() < earliest_date:
                raise ValueError("İkinci ve sonraki görüşmeler, önceki görüşmeden en erken 14 gün sonrasına planlanabilir.")
            validate_bookable_slot(slot)
            booking = StudentMeetingBooking.objects.create(
                user=request.user, request=item, slot=slot,
                meeting_url=SkoolSettings.load().meet_url,
            )
            slot.status = "booked"
            slot.save(update_fields=("status",))
            item.status = "scheduled"
            item.save(update_fields=("status", "updated_at"))
    except MeetingSlot.DoesNotExist:
        return JsonResponse({"error": "Görüşme saati bulunamadı."}, status=404)
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=409)

    tr_start, tr_end, _, _ = local_booking_lines(booking)
    full_name = request.user.get_full_name() or request.user.username
    transaction.on_commit(lambda: send_telegram(
        "📅 Normal öğrenci görüşmesi planlandı\n\n"
        f"👤 {full_name}\n📧 {request.user.email}\n"
        f"📚 {item.course.turkish_name or item.course.english_name}\n"
        f"📝 Görüşme nedeni: {item.reason}\n\n"
        f"🗓 {tr_start:%d.%m.%Y} • {tr_start:%H:%M}–{tr_end:%H:%M}\n"
        f"🔗 {booking.meeting_url}",
        idempotency_key=f"student-booking:{booking.pk}",
    ))
    return JsonResponse({"ok": True, "redirect": reverse("student_meeting_calendar", args=[item.pk])})

@login_required
def course_random_question(request, pk):
    course = get_object_or_404(Course, pk=pk)

    # Is this a test course?
    is_test_course = False
    if hasattr(Course, "CourseType"):
      is_test_course = (course.course_type == Course.CourseType.TEST)
    else:
      is_test_course = (getattr(course, "course_type", None) == "test")
    if not is_test_course:
        return HttpResponseBadRequest("Not a test course.")

    # Permission: only allowed users (if method exists)
    has_access = getattr(request.user, "has_course_access", None)
    if callable(has_access) and not has_access(course):
        return HttpResponseForbidden("No access to this test.")

    from .progress_guard import blockers
    if blockers(request.user, course):
        return JsonResponse({'ok': False, 'error': 'Önceki ders uyarısını incelemelisiniz.',
                             'warning_url': reverse('course_single', args=[course.pk])}, status=409)

    qs = TestQuestion.objects.filter(course=course, is_active=True).prefetch_related("options")
    if not qs.exists():
        return JsonResponse({"ok": True, "question": None})

    # random pick
    ids = list(qs.values_list("id", flat=True))
    q = qs.get(id=random.choice(ids))

    data = {
        "ok": True,
        "question": {
            "id": q.id,
            "text": q.text,
            "type": q.question_type,  # "single" | "multiple"
            "explanation": q.explanation or "",
            "options": [{"id": o.id, "text": o.text} for o in q.options.all()],
            "correct_option_ids": list(q.options.filter(is_correct=True).values_list("id", flat=True)),
        },
    }
    return JsonResponse(data)

@login_required
def dashboard_student(request):
    user = request.user

    if request.method == 'POST':
        course_id = request.POST.get('course_id')
        course = get_object_or_404(Course, pk=course_id, dashboard_activated=True)

        from django.db import transaction
        from .enrollment_lock import enrollment_lock_response, register_attempt
        from .progress_views import guard_response

        with transaction.atomic():
            # Serialize manual registrations by student across tabs and workers.
            user = User.objects.select_for_update().get(pk=user.pk)
            if not user.is_active:
                logout(request)
                return redirect("login")
            if register_attempt(user, course):
                return enrollment_lock_response(request, user.enrollment_locked_until)

            if not user.can_enroll(course):
                messages.error(request, "Enroll olamadınız. Uygun Katıl seviyesine yükseltin.")
                return redirect('/dashboard-student/#allCourses')

            warning = guard_response(request, course)
            if warning is not None:
                return warning
            item, _ = Enrollment.objects.get_or_create(user=user, course=course)
            if item.is_automatic or item.is_archived:
                item.is_automatic = False
                item.is_archived = False
                item.restored_from_access = False
                item.enrolled_at = timezone.now()
                item.save(update_fields=["is_automatic", "enrolled_at", "is_archived", "restored_from_access"])
        return redirect('/dashboard-student/#currentlyLearning')

    # Görünecek kurslar (dil + dashboard_activated)
    base_qs = Course.objects.filter(dashboard_activated=True)
    if user.is_turkish and not user.is_english:
        courses = base_qs.filter(is_turkish=True).distinct()
    elif user.is_english and not user.is_turkish:
        courses = base_qs.filter(is_english=True).distinct()
    elif user.is_english and user.is_turkish:
        courses = base_qs.filter(models.Q(is_english=True) | models.Q(is_turkish=True)).distinct()
    else:
        courses = Course.objects.none()

    # Test permissions do not have timestamps. Their join row IDs record
    # insertion order, including grants made before this dashboard change.
    grants = User.allowed_tests.through.objects.filter(
        customuser_id=user.pk, course_id=models.OuterRef("pk")
    )
    courses = courses.order_by(
        models.Subquery(grants.values("pk")[:1]).desc(nulls_last=True),
        "pk",
    )

    enrollments = Enrollment.objects.filter(user=user, is_automatic=False, is_archived=False)
    enrolled_course_ids = list(enrollments.values_list("course_id", flat=True))
    enrollment = enrollments.filter(course_id=models.OuterRef("pk"))
    enrolled_courses = courses.filter(pk__in=enrolled_course_ids).order_by(
        models.Subquery(enrollment.values("enrolled_at")[:1]).desc(),
        models.Subquery(enrollment.values("pk")[:1]).desc(),
    )

    # İzinli enroll kontrolü için (template'te modal kararı)
    can_enroll_ids = [c.id for c in courses if user.can_enroll(c)]

    from .program_dashboard import student_program_calendar

    return render(request, 'dashboard-student.html', {
        'courses': courses,
        'enrolled_courses': enrolled_courses,
        'enrolled_course_ids': enrolled_course_ids,
        'can_enroll_ids': can_enroll_ids,
        'program_calendars': student_program_calendar(user),
    })

import stripe

from django.conf import settings
from django.http import HttpResponseBadRequest
from django.shortcuts import render, get_object_or_404, redirect
from django.urls import reverse
from django.views.decorators.http import require_POST

from .models import Bootcamp

def get_client_ip(request):
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


@require_POST
@enrollment_required
def bootcamp_checkout(request, slug):
    bootcamp = get_object_or_404(Bootcamp, slug=slug, is_active=True)

    email = ""
    username = "Misafir"

    if request.user.is_authenticated:
        email = request.user.email or ""
        username = request.user.get_full_name() or request.user.username or request.user.email
    else:
        email = request.POST.get("email", "").strip().lower()

    # Bootcamp interest kaydı
    try:
        BootcampInterest.objects.create(
            bootcamp=bootcamp,
            user=request.user if request.user.is_authenticated else None,
            email=email,
            ip_address=get_client_ip(request),
        )
        print(f"BOOTCAMP INTEREST LOG: {bootcamp.title} | {email} | {get_client_ip(request)}")
    except Exception as e:
        print("BootcampInterest create error:", e)

    bot_token = getattr(settings, "TELEGRAM_BOT_TOKEN", "")
    chat_id = getattr(settings, "TELEGRAM_CHAT_ID", "")

    if bot_token and chat_id:
        text = (
            "🚀 Bootcamp Katıl Butonuna Basıldı\n\n"
            f"Bootcamp: {bootcamp.title}\n"
            f"Kullanıcı: {username}\n"
            f"Email: {email or 'Yok'}\n"
            f"IP: {get_client_ip(request)}\n"
            f"Fiyat: {bootcamp.price} {bootcamp.currency}"
        )

        try:
            requests.post(
                f"https://api.telegram.org/bot{bot_token}/sendMessage",
                data={"chat_id": chat_id, "text": text},
                timeout=5
            )
        except Exception as e:
            print("Telegram error:", e)

    if not settings.STRIPE_SECRET_KEY:
        return HttpResponseBadRequest("Stripe ayarı eksik.")

    stripe.api_key = settings.STRIPE_SECRET_KEY

    from mobile_api.bootcamp_membership import prepare, BENEFIT
    entitlement=prepare('bootcamp:'+str(bootcamp.pk),int(bootcamp.price*100),bootcamp.currency.lower())
    session = stripe.checkout.Session.create(
        mode="payment",
        metadata={"product":entitlement.product,"bootcamp_checkout_id":str(entitlement.pk),"mobile_membership":"lifetime"},
        customer_email=email or None,
        line_items=[
            {
                "price_data": {
                    "currency": bootcamp.currency.lower(),
                    "product_data": {
                        "name": bootcamp.title,
                        "description": (BENEFIT+" "+bootcamp.description)[:400],
                    },
                    "unit_amount": int(bootcamp.price * 100),
                },
                "quantity": 1,
            }
        ],
        success_url=request.build_absolute_uri(reverse("bootcamp_payment_success")),
        cancel_url=request.build_absolute_uri(reverse("bootcamps")),
    )

    entitlement.checkout_session_id=session.id
    entitlement.save(update_fields=["checkout_session_id"])
    return redirect(session.url)

def bootcamp_payment_success(request):
    return render(request, "bootcamp-success.html")


@require_POST
def corporate_assurance_checkout(request):
    """Start the annual corporate assurance subscription in Stripe Checkout."""
    if not settings.STRIPE_SECRET_KEY:
        return HttpResponseBadRequest("Stripe ayarı eksik.")

    stripe.api_key = settings.STRIPE_SECRET_KEY

    try:
        checkout_session = stripe.checkout.Session.create(
            mode="subscription",
            customer_email=(
                request.user.email
                if request.user.is_authenticated and request.user.email
                else None
            ),
            billing_address_collection="required",
            tax_id_collection={"enabled": True},
            allow_promotion_codes=True,
            line_items=[
                {
                    "price_data": {
                        "currency": "try",
                        "unit_amount": 9_999_900,
                        "product_data": {
                            "name": "Siberkobi Yıllık Bağımsız Güvence Paketi",
                            "description": (
                                "Kapsam belirleme, bağımsız siber güvenlik denetimi, "
                                "kanıta dayalı bulgu ve yönetim raporu, iyileştirme "
                                "takibi ve 12 ay boyunca aylık kritik kontrol takibi."
                            ),
                        },
                        "recurring": {"interval": "year"},
                    },
                    "quantity": 1,
                }
            ],
            metadata={"service": "annual_corporate_assurance"},
            subscription_data={
                "metadata": {"service": "annual_corporate_assurance"}
            },
            success_url=request.build_absolute_uri(
                reverse("corporate_payment_success") + "?session_id={CHECKOUT_SESSION_ID}"
            ),
            cancel_url=request.build_absolute_uri(reverse("for_businesses") + "#paket"),
        )
        return redirect(checkout_session.url)
    except Exception as exc:
        messages.error(request, f"Ödeme başlatılamadı: {exc}")
        return redirect(reverse("for_businesses") + "#paket")


def corporate_payment_success(request):
    return render(request, "corporate-success.html")

from django.conf import settings
from django.contrib import messages
from django.shortcuts import redirect
import stripe


def create_membership_checkout(request, plan):
    stripe.api_key = settings.STRIPE_SECRET_KEY

    plans = {
        "monthly": {
            "name": "Siberkobi Aylık Üyelik",
            "amount": 29999,
            "interval": "month",
        },
        "yearly": {
            "name": "Siberkobi Yıllık Üyelik",
            "amount": 199999,
            "interval": "year",
        },
    }

    selected_plan = plans.get(plan)

    if not selected_plan:
        messages.error(request, "Geçersiz üyelik paketi.")
        return redirect("landing")

    try:
        checkout_session = stripe.checkout.Session.create(
            mode="subscription",
            customer_email=(
                request.user.email
                if request.user.is_authenticated and request.user.email
                else None
            ),
            line_items=[
                {
                    "price_data": {
                        "currency": "try",
                        "unit_amount": selected_plan["amount"] * 100,
                        "product_data": {
                            "name": selected_plan["name"],
                        },
                        "recurring": {
                            "interval": selected_plan["interval"],
                        },
                    },
                    "quantity": 1,
                }
            ],
            success_url=request.build_absolute_uri("/login/?payment=success"),
            cancel_url=request.build_absolute_uri("/?payment=cancel"),
        )

        return redirect(checkout_session.url)

    except Exception as e:
        messages.error(request, f"Ödeme başlatılamadı: {e}")
        return redirect("landing")

from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_exempt
from .models import NewsletterLead

@require_POST
def newsletter_popup_lead(request):
    email = request.POST.get("email", "").strip().lower()

    if not email:
        return JsonResponse({"ok": False, "message": "E-posta gerekli."}, status=400)

    lead, created = NewsletterLead.objects.get_or_create(
        email=email,
        defaults={"source": "bootcamp_discount_popup"}
    )

    if created:
        bot_token = getattr(settings, "TELEGRAM_BOT_TOKEN", "")
        chat_id = getattr(settings, "TELEGRAM_CHAT_ID", "")

        if bot_token and chat_id:
            text = f"""
🎁 Yeni Bootcamp İndirim Lead'i

📧 Email:
{email}

📍 Kaynak:
Bootcamp Discount Popup
"""

            try:
                requests.post(
                    f"https://api.telegram.org/bot{bot_token}/sendMessage",
                    data={
                        "chat_id": chat_id,
                        "text": text,
                    },
                    timeout=5,
                )
            except Exception as e:
                print("Telegram error:", e)

    return JsonResponse({
        "ok": True,
        "message": "Kaydınız alındı. İndirim teklifiniz 5 gün geçerlidir."
    })

from django.http import JsonResponse
from django.utils import timezone
from .models import PageVisit


def heartbeat(request):
    if request.method != "POST":
        return JsonResponse({"ok": False, "error": "POST required"}, status=405)

    visit_id = request.session.get("visit_id")

    if not visit_id:
        return JsonResponse({"ok": False, "error": "No visit_id in session"})

    visit = PageVisit.objects.filter(id=visit_id).first()

    if not visit:
        return JsonResponse({"ok": False, "error": "Visit not found"})

    now = timezone.now()
    duration = int((now - visit.created_at).total_seconds())

    visit.last_seen = now
    visit.duration_seconds = duration
    visit.save(update_fields=["last_seen", "duration_seconds"])

    return JsonResponse({
        "ok": True,
        "visit_id": visit.id,
        "duration_seconds": duration,
    })
