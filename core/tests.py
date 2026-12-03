from datetime import date, datetime, time, timedelta
from importlib import import_module
import json
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.apps import apps as django_apps
from django.db import connection
from django.test import TestCase
from django.urls import reverse

from .models import (
    Course,
    Enrollment,
    LearningProgram,
    LearningProgramStep,
    ProgramEnrollment,
    ProgramRelease,
    MentorshipRequest,
    StudentMeetingBooking,
)
from .program_automation import run_daily_programs
from .admin import QuickStudentCreateForm, format_program_calendar


class DailyProgramAutomationTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="student@example.com", email="student@example.com", password="test"
        )
        self.course = Course.objects.create(
            turkish_name="Test kursu",
            duration=timedelta(hours=1),
            difficulty="Beginner",
            description="Test",
            course_type=Course.CourseType.TEST,
        )
        self.program = LearningProgram.objects.create(slug="test", name="Test Programı")
        self.step = LearningProgramStep.objects.create(
            program=self.program, course=self.course, day_offset=3
        )
        self.enrollment = ProgramEnrollment.objects.create(
            user=self.user, program=self.program, start_date=date(2026, 8, 1)
        )

    @patch("core.program_automation.send_release_email")
    @patch("core.program_automation.send_welcome")
    def test_due_step_is_granted_and_mailed_once(self, welcome, release_mail):
        first = run_daily_programs(date(2026, 8, 4))
        second = run_daily_programs(date(2026, 8, 4))

        self.assertEqual(first["courses"], 1)
        self.assertEqual(second["courses"], 0)
        self.assertTrue(self.user.allowed_tests.filter(pk=self.course.pk).exists())
        self.assertEqual(ProgramRelease.objects.count(), 1)
        self.assertEqual(ProgramRelease.objects.get().status, ProgramRelease.Status.SENT)
        welcome.assert_called_once()
        release_mail.assert_called_once()

    @patch("core.program_automation.send_release_email", side_effect=RuntimeError("SMTP down"))
    @patch("core.program_automation.send_welcome")
    def test_failed_mail_is_retried_without_regranting(self, welcome, release_mail):
        first = run_daily_programs(date(2026, 8, 4))
        second = run_daily_programs(date(2026, 8, 5))

        self.assertEqual(first["courses"], 1)
        self.assertEqual(second["courses"], 0)
        self.assertEqual(release_mail.call_count, 2)
        self.assertEqual(ProgramRelease.objects.get().status, ProgramRelease.Status.FAILED)

    @patch("core.program_automation.send_release_email")
    @patch("core.program_automation.send_welcome")
    def test_due_video_step_creates_course_enrollment(self, welcome, release_mail):
        video = Course.objects.create(
            turkish_name="CISM video dersi",
            duration=timedelta(hours=1),
            difficulty="Advanced",
            description="Test",
            course_type=Course.CourseType.VIDEO,
        )
        LearningProgramStep.objects.create(
            program=self.program, course=video, day_offset=0, order=2
        )

        run_daily_programs(date(2026, 8, 4))

        self.assertTrue(Enrollment.objects.filter(user=self.user, course=video).exists())


class CismProgramCatalogTests(TestCase):
    def test_admin_static_course_cover_url_redirects_to_asset(self):
        response = self.client.get(
            "/media/__static__/img/course-covers/cism-bootcamp.png"
        )
        self.assertRedirects(
            response,
            "/static/img/course-covers/cism-bootcamp.png",
            status_code=301,
            fetch_redirect_response=False,
        )

    def test_cism_programs_and_courses_are_seeded_without_students(self):
        three_month = LearningProgram.objects.get(slug="cism-bootcamp-3-ay")
        six_month = LearningProgram.objects.get(slug="cism-bootcamp-6-ay")

        self.assertEqual(three_month.steps.count(), 30)
        self.assertEqual(six_month.steps.count(), 31)
        self.assertEqual(three_month.steps.order_by("day_offset").last().day_offset, 87)
        self.assertEqual(six_month.steps.order_by("day_offset").last().day_offset, 180)
        courses = Course.objects.filter(
            learningprogramstep__program__in=(three_month, six_month)
        ).distinct()
        self.assertEqual(courses.count(), 61)
        self.assertTrue(
            all(
                course.image.name == "__static__/img/course-covers/cism-bootcamp.png"
                for course in courses
            )
        )
        self.assertTrue(all(course.course_type == Course.CourseType.TEST for course in courses))
        self.assertTrue(all(course.dashboard_activated for course in courses))
        descriptions = set(courses.values_list("description", flat=True))
        self.assertEqual(len(descriptions), 1)
        self.assertIn("CISM Bootcamp kapsamında", descriptions.pop())
        self.assertTrue(
            all("volkan@grcustasi.com" in course.description for course in courses)
        )
        self.assertTrue(all("cism-bootcamp.png" in course.cover_url for course in courses))
        self.assertFalse(
            ProgramEnrollment.objects.filter(program__in=(three_month, six_month)).exists()
        )
        self.assertFalse(Enrollment.objects.filter(course__in=courses).exists())

    def test_cisa_short_and_long_program_courses_receive_shared_cover(self):
        short = LearningProgram.objects.create(slug="normal", name="CISA Kısa")
        long = LearningProgram.objects.create(slug="normallong", name="CISA Uzun")
        short_course = Course.objects.create(
            turkish_name="CISA kısa ders",
            duration=timedelta(hours=1),
            difficulty="Advanced",
            description="Kısa",
        )
        long_course = Course.objects.create(
            turkish_name="CISA uzun ders",
            duration=timedelta(hours=1),
            difficulty="Advanced",
            description="Uzun",
        )
        LearningProgramStep.objects.create(program=short, course=short_course, day_offset=0)
        LearningProgramStep.objects.create(program=long, course=long_course, day_offset=0)

        migration = import_module("core.migrations.0019_seed_cism_learning_programs")
        migration.seed_cism_programs(
            django_apps, SimpleNamespace(connection=connection)
        )

        short_course.refresh_from_db()
        long_course.refresh_from_db()
        expected = "__static__/img/course-covers/cisa-bootcamp.png"
        self.assertEqual(short_course.image.name, expected)
        self.assertEqual(long_course.image.name, expected)
        self.assertIn("cisa-bootcamp.png", short_course.cover_url)


class QuickStudentProgramEnrollmentTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(
            username="admin@example.com", email="admin@example.com", password="test"
        )
        self.program = LearningProgram.objects.create(slug="calendar-test", name="Takvim Programı")
        self.client.force_login(self.admin)

    def test_program_requires_start_date(self):
        form = QuickStudentCreateForm({
            "email": "student@example.com",
            "program": self.program.pk,
        })
        self.assertFalse(form.is_valid())
        self.assertIn("program_start_date", form.errors)

    def test_calendar_formatter_uses_program_start_date(self):
        course = SimpleNamespace(turkish_name="Yedek Ders", english_name="")
        step = SimpleNamespace(day_offset=6, email_title="Altıncı Gün Dersi", course=course)
        calendar = format_program_calendar([step], date(2026, 9, 1))
        self.assertIn("07.09.2026", calendar)
        self.assertIn("Altıncı Gün Dersi", calendar)

    def test_quick_create_enrolls_and_builds_mail_draft(self):
        response = self.client.post(reverse("admin:quick_create_student"), {
            "email": "student@example.com",
            "program": self.program.pk,
            "program_start_date": "2026-09-01",
            "courses": [],
            "meeting_link": "https://meet.google.com/vza-zmpe-fjf",
        })

        self.assertEqual(response.status_code, 200)
        enrollment = ProgramEnrollment.objects.get(user__email="student@example.com", program=self.program)
        self.assertEqual(enrollment.start_date, date(2026, 9, 1))
        self.assertContains(response, "01.09.2026")
        self.assertContains(response, "Program adımları yönetim panelinden eklenecektir")
        self.assertContains(response, "Takvimli e-postayı varsayılan uygulamada aç")


class CisaVideoEditionTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(
            username="cisa-admin", email="cisa-admin@example.com", password="test",
            is_first_login=False,
        )
        self.client.force_login(self.admin)

    def create_course(self, **fields):
        defaults = {
            "turkish_name": "CISA Bootcamp",
            "duration": timedelta(hours=1),
            "difficulty": "Intermediate",
            "course_type": Course.CourseType.TEST,
            **fields,
        }
        pk = defaults.pop("pk", None)
        if pk:
            return Course.objects.update_or_create(pk=pk, defaults=defaults)[0]
        return Course.objects.create(**defaults)

    def test_link_editions_matches_original_and_preserves_it(self):
        migration = import_module("core.migrations.0045_cisa_bootcamp_video_editions")
        first, clone = migration.LESSONS[36]
        original = "https://iframe.mediadelivery.net/play/478437/" + first[-1]
        matched = self.create_course(pk=36, intro_video_url=original)
        wrong = self.create_course(pk=37, intro_video_url="https://example.com/different")
        excluded = self.create_course(pk=48, intro_video_url="https://example.com/d5b")
        migration.link_editions(django_apps, SimpleNamespace(connection=connection))
        migration.link_editions(django_apps, SimpleNamespace(connection=connection))
        matched.refresh_from_db()
        wrong.refresh_from_db()
        excluded.refresh_from_db()
        self.assertEqual(matched.intro_video_url, original)
        self.assertEqual(matched.cloned_intro_video_url, migration.BUNNY_EMBED + clone)
        self.assertEqual(wrong.cloned_intro_video_url, "")
        self.assertEqual(excluded.cloned_intro_video_url, "")

    def test_domain_five_moves_short_video_and_clone_together(self):
        swap = import_module("core.migrations.0046_correct_cisa_domain_five_video_order")
        a = self.create_course(pk=47, intro_video_url=swap.SHORT, cloned_intro_video_url=swap.CLONE)
        b = self.create_course(pk=48, intro_video_url=swap.LONG)
        overview = self.create_course(pk=205, intro_video_url=swap.SHORT, cloned_intro_video_url=swap.CLONE)
        schema_editor = SimpleNamespace(connection=connection)
        swap.correct_links(django_apps, schema_editor)
        swap.correct_links(django_apps, schema_editor)
        for course in (a, b, overview):
            course.refresh_from_db()
        self.assertEqual((a.intro_video_url, a.cloned_intro_video_url), (swap.LONG, ""))
        self.assertEqual((b.intro_video_url, b.cloned_intro_video_url), (swap.SHORT, swap.CLONE))
        self.assertEqual((overview.intro_video_url, overview.cloned_intro_video_url), (swap.SHORT, swap.CLONE))

    def test_courses_display_both_links_and_single_edition_falls_back(self):
        original = "https://iframe.mediadelivery.net/play/478437/example-original"
        cloned = "https://iframe.mediadelivery.net/embed/478437/example-clone"
        course = self.create_course(intro_video_url=original)
        url = reverse("course_single", args=[course.pk])
        single_response = self.client.get(url)
        self.assertNotContains(single_response, "Volkan Güler sesi (klon)")
        self.assertNotContains(single_response, 'id="videoEditionModal"')
        self.assertContains(single_response, 'data-bs-target="#previewModal"')
        course.cloned_intro_video_url = cloned
        course.save(update_fields=["cloned_intro_video_url"])

        response = self.client.get(url)
        self.assertContains(response, f'href="{original}"')
        self.assertContains(response, f'href="{cloned}"')
        self.assertContains(response, f'data-src="{cloned}"')
        self.assertContains(response, 'data-bs-target="#previewModal"')
        self.assertContains(response, 'data-bs-target="#clonedVideoModal"')
        self.assertContains(response, 'data-bs-target="#videoEditionModal"')
        self.assertContains(response, 'data-video-edition-target="#previewModal"')
        self.assertContains(response, 'data-video-edition-target="#clonedVideoModal"')

        response = self.client.get(reverse("admin:core_course_change", args=[course.pk]))
        self.assertContains(response, f'href="{original}"')
        self.assertContains(response, f'href="{cloned}"')


class StudentCourseInterfaceTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="ogrenci@example.com", email="ogrenci@example.com", password="test",
            is_first_login=False,
        )
        self.course = Course.objects.create(
            turkish_name="Unix Denetimi",
            duration=timedelta(hours=1),
            difficulty="Intermediate",
            description="Ders açıklaması",
            course_type=Course.CourseType.VIDEO,
            dashboard_activated=True,
        )
        self.enrollment = Enrollment.objects.create(user=self.user, course=self.course)
        self.client.force_login(self.user)

    def test_orientation_is_shown_only_on_first_course_visit(self):
        url = reverse("course_single", args=[self.course.pk])

        first = self.client.get(url)
        self.assertContains(first, "Derse hoş geldin")
        self.assertContains(first, "Öğrenci Paneline Dön")
        self.assertContains(first, "Açıklama ve Dosyalar")

        self.enrollment.refresh_from_db()
        self.assertTrue(self.enrollment.orientation_seen)

        second = self.client.get(url)
        self.assertNotContains(second, "Derse hoş geldin")

    def test_dashboard_uses_turkish_labels(self):
        response = self.client.get(reverse("dashboard_student"))
        self.assertContains(response, "Erişebildiğin Eğitimler")
        self.assertContains(response, "Kayıtlı Olduğun Eğitimler")
        self.assertNotContains(response, "Your Available Content")

    def test_dashboard_orders_by_grant_and_enrollment_instead_of_course_id(self):
        self.user.is_turkish = True
        self.user.save(update_fields=["is_turkish"])
        older_course, newer_course = [
            Course.objects.create(
                turkish_name=title, duration=timedelta(hours=1),
                course_type=Course.CourseType.TEST, dashboard_activated=True, is_turkish=True,
            )
            for title in ("Lower ID", "Higher ID")
        ]
        self.user.allowed_tests.add(newer_course)
        self.user.allowed_tests.add(older_course)
        Enrollment.objects.create(user=self.user, course=newer_course)
        Enrollment.objects.create(user=self.user, course=older_course)

        response = self.client.get(reverse("dashboard_student"))

        self.assertEqual(list(response.context["courses"])[:2], [older_course, newer_course])
        self.assertEqual(list(response.context["enrolled_courses"])[:2], [older_course, newer_course])

    def test_direct_lesson_request_requires_student_access(self):
        Enrollment.objects.filter(pk=self.enrollment.pk).update(is_archived=True)
        test_course = Course.objects.create(
            turkish_name="Restricted test", duration=timedelta(hours=1),
            course_type=Course.CourseType.TEST, dashboard_activated=True,
        )

        for course in (self.course, test_course):
            with self.subTest(course=course.pk):
                self.assertRedirects(
                    self.client.get(reverse("course_single", args=[course.pk])),
                    reverse("dashboard_student"), fetch_redirect_response=False,
                )
        self.assertEqual(
            self.client.get(reverse("course_random_question", args=[test_course.pk])).status_code,
            403,
        )

    @patch("skool.services.send_telegram")
    def test_single_question_is_saved_and_notified(self, notify):
        response = self.client.post(reverse("mentorship_request", args=[self.course.pk]), {
            "request_type": "question", "reason": "Bu kontrolü nasıl test etmeliyim?",
        })
        self.assertRedirects(response, reverse("course_single", args=[self.course.pk]))
        self.assertTrue(MentorshipRequest.objects.filter(user=self.user, request_type="question").exists())
        notify.assert_called_once()
        notification = notify.call_args.args[0]
        self.assertIn(self.user.email, notification)
        self.assertIn("Bu kontrolü nasıl test etmeliyim?", notification)

    @patch("skool.services.send_telegram")
    def test_meeting_request_opens_independent_student_calendar(self, notify):
        response = self.client.post(reverse("mentorship_request", args=[self.course.pk]), {
            "request_type": "meeting", "reason": "Kariyer planımı uzun biçimde konuşmak istiyorum.",
        })
        item = MentorshipRequest.objects.get(user=self.user, request_type="meeting")
        self.assertRedirects(response, reverse("student_meeting_calendar", args=[item.pk]))
        self.assertNotIn("skool_user_id", self.client.session)
        from skool.models import SkoolUser
        self.assertFalse(SkoolUser.objects.exists())
        notify.assert_called_once()

    def test_student_calendar_request_is_private_to_account(self):
        item = MentorshipRequest.objects.create(
            user=self.user, course=self.course, request_type="meeting", reason="Özel görüşme gerekçesi",
        )
        other = get_user_model().objects.create_user(
            username="other@example.com", email="other@example.com", password="test",
            is_first_login=False,
        )
        self.client.force_login(other)
        response = self.client.get(reverse("student_meeting_calendar", args=[item.pk]))
        self.assertEqual(response.status_code, 404)

    @patch("skool.services.send_telegram")
    def test_normal_student_books_shared_slot_with_email_and_reason(self, notify):
        from django.utils import timezone
        from skool.models import MeetingSlot, TravelAvailability

        item = MentorshipRequest.objects.create(
            user=self.user, course=self.course, request_type="meeting",
            reason="Kontrol kariyerimi ayrıntılı konuşmak istiyorum.",
        )
        availability = TravelAvailability.objects.create(
            location_name="İstanbul", timezone="Europe/Istanbul",
            start_date=timezone.localdate() + timedelta(days=1),
            end_date=timezone.localdate() + timedelta(days=3),
            local_available_start=time(9), local_available_end=time(18),
        )
        # Keep the fixture inside host availability regardless of the test run time.
        start_at = timezone.make_aware(datetime.combine(timezone.localdate() + timedelta(days=2), time(12)))
        slot = MeetingSlot.objects.create(
            availability=availability, local_date=timezone.localdate() + timedelta(days=2),
            start_at_utc=start_at, end_at_utc=start_at + timedelta(minutes=90),
        )
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                reverse("student_meeting_book", args=[item.pk]),
                data=json.dumps({"slot_id": slot.pk}), content_type="application/json",
            )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(StudentMeetingBooking.objects.filter(user=self.user, request=item).exists())
        slot.refresh_from_db()
        self.assertEqual(slot.status, "booked")
        notify.assert_called_once()
        message = notify.call_args.args[0]
        self.assertIn(self.user.email, message)
        self.assertIn(item.reason, message)
