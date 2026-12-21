import json
import tempfile
from datetime import date, datetime, time, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import (
    AvailabilityException, CareerTestAnswer, MeetingBooking, MeetingSlot, NotificationLog,
    SkoolInvitation, SkoolLab, SkoolLabProgress, SkoolSettings, SkoolUser, TravelAvailability,
)
from .questions import QUESTIONS, question_dicts
from .admin import AvailabilityExceptionForm, TravelAvailabilityForm
from .services import (
    earliest_repeat_booking_date, ensure_upcoming_slots, generate_slots, reserve_slot,
    reschedule_booking,
)
from .digest import send_daily_meeting_digest
from .views import bunny_embed_url, youtube_video_id


@override_settings(STATICFILES_STORAGE="django.contrib.staticfiles.storage.StaticFilesStorage")
@override_settings(MEDIA_ROOT="/tmp/itaudit-test-media")
class SkoolFlowTests(TestCase):
    def setUp(self):
        SkoolInvitation.objects.all().delete()
        self.invitation, self.raw_token = SkoolInvitation.create_invitation("Volkan Güler")

    def claim(self, name="Volkan Güler", client=None):
        client = client or self.client
        client.get(reverse("skool:onboarding") + f"?invite={self.raw_token}")
        response = client.post(reverse("skool:onboarding"), {"full_name": name})
        if response.status_code == 302 and response.url == reverse("skool:onboarding"):
            response = client.post(
                reverse("skool:onboarding"), {"action": "accept_withdrawal_notice"}
            )
        return response

    def test_withdrawal_notice_is_required_and_persisted_before_journey(self):
        self.client.get(reverse("skool:onboarding") + f"?invite={self.raw_token}")
        response = self.client.post(
            reverse("skool:onboarding"), {"full_name": "Volkan Güler"}
        )
        self.assertRedirects(response, reverse("skool:onboarding"))
        user = SkoolUser.objects.get()
        self.assertIsNone(user.withdrawal_notice_accepted_at)
        notice = self.client.get(reverse("skool:onboarding"))
        self.assertContains(notice, "Elektronik hizmetlerin anında ifası kapsamında")
        self.assertContains(notice, "cayma hakkınız bulunmamaktadır")
        self.assertContains(notice, "Ücret iadesi yapılamamaktadır")
        self.assertRedirects(self.client.get(reverse("skool:journey")), reverse("skool:onboarding"))

        response = self.client.post(
            reverse("skool:onboarding"), {"action": "accept_withdrawal_notice"}
        )
        self.assertRedirects(response, reverse("skool:journey"))
        user.refresh_from_db()
        self.assertIsNotNone(user.withdrawal_notice_accepted_at)
        self.assertEqual(user.withdrawal_notice_version, "2026-09-10-v1")
        self.assertTrue(user.events.filter(event_type="withdrawal_notice_accepted").exists())

    def test_unauthorized_person_cannot_enter(self):
        response = self.client.post(reverse("skool:onboarding"), {"full_name": "Başka Kişi"})
        self.assertContains(response, "aktif bir Skool", status_code=200)
        self.assertFalse(SkoolUser.objects.exists())

    def test_invitation_token_cannot_be_claimed_by_other_name(self):
        response = self.claim("Başka Kişi")
        self.assertEqual(response.status_code, 200)
        self.invitation.refresh_from_db()
        self.assertEqual(self.invitation.status, "invited")

    def test_turkish_name_matching_is_case_insensitive_and_trimmed(self):
        response = self.claim("  VOLKAN   GÜLER ")
        self.assertRedirects(response, reverse("skool:journey"))
        self.invitation.refresh_from_db()
        self.assertEqual(self.invitation.status, "claimed")

    def test_claimed_invitation_link_resumes_existing_user(self):
        self.claim()
        other = Client()
        response = self.claim(client=other)
        self.assertRedirects(response, reverse("skool:journey"))
        self.assertEqual(SkoolUser.objects.count(), 1)

    def test_session_resumes_progress(self):
        self.claim()
        user = SkoolUser.objects.get()
        user.current_question = 7
        user.save()
        response = self.client.get(reverse("skool:journey"))
        self.assertContains(response, "current:7")

    def test_every_question_exposes_both_answer_explanations(self):
        questions = question_dicts()
        self.assertEqual(len(questions), 24)
        self.assertTrue(all(len(question["explanations"]) == 2 for question in questions))
        self.assertTrue(all(all(text.strip() for text in question["explanations"]) for question in questions))
        self.assertIn("Nitelikli siber güvenlik", questions[0]["explanations"][0])

    @patch("skool.digest.send_telegram", return_value=True)
    def test_daily_digest_sends_zero_meeting_message(self, notify):
        self.assertTrue(send_daily_meeting_digest(timezone.localdate()))
        message = notify.call_args.args[0]
        self.assertIn("Bugün planlanmış birebir görüşmen yok", message)

    @patch("skool.views.safe_send_telegram")
    def test_community_login_notifies_and_expires_after_one_day(self, notify):
        with self.captureOnCommitCallbacks(execute=True):
            self.claim()
        notify.assert_called_once()
        session = self.client.session
        self.assertAlmostEqual(session["skool_login_deadline"] - timezone.now().timestamp(), 86400, delta=5)
        session["skool_login_deadline"] = timezone.now().timestamp() - 1
        session.save()
        self.assertRedirects(self.client.get(reverse("skool:journey")), reverse("skool:onboarding"))
        self.assertNotIn("skool_user_id", self.client.session)
        self.claim()
        self.assertEqual(notify.call_count, 2)

    def test_logout_allows_name_login_again(self):
        self.claim()
        self.client.get(reverse("skool:logout"))
        response = self.claim()
        self.assertRedirects(response, reverse("skool:journey"))

    def test_stale_invite_session_does_not_shadow_valid_name_login(self):
        other_invitation, other_raw = SkoolInvitation.create_invitation("Başka Davet")
        self.client.get(reverse("skool:onboarding") + f"?invite={other_raw}")
        response = self.client.post(reverse("skool:onboarding"), {"full_name": "Volkan Güler"})
        self.assertRedirects(response, reverse("skool:onboarding"))
        response = self.client.post(reverse("skool:onboarding"), {"action": "accept_withdrawal_notice"})
        self.assertRedirects(response, reverse("skool:journey"))
        other_invitation.refresh_from_db()
        self.assertEqual(other_invitation.status, "invited")

    def test_manually_claimed_invitation_without_user_is_repaired(self):
        self.invitation.status = "claimed"
        self.invitation.claimed_at = timezone.now()
        self.invitation.save(update_fields=("status", "claimed_at"))
        response = self.client.post(reverse("skool:onboarding"), {"full_name": "Volkan Güler"})
        self.assertRedirects(response, reverse("skool:onboarding"))
        response = self.client.post(reverse("skool:onboarding"), {"action": "accept_withdrawal_notice"})
        self.assertRedirects(response, reverse("skool:journey"))
        self.assertTrue(SkoolUser.objects.filter(invitation=self.invitation).exists())

    def test_revoked_person_loses_existing_session_access(self):
        self.claim()
        self.invitation.status = "revoked"
        self.invitation.revoked_at = timezone.now()
        self.invitation.save(update_fields=("status", "revoked_at"))
        self.assertRedirects(self.client.get(reverse("skool:journey")), reverse("skool:onboarding"))
        response = self.client.post(reverse("skool:labs"), {"full_name": "Volkan Güler"})
        self.assertContains(response, "etkin bir GRC Ustası erişimi bulunamadı")

    def test_labs_allow_repeated_name_access_and_protect_pdf(self):
        self.claim()
        lab = SkoolLab.objects.create(
            title="IAM Laboratuvarı",
            pdf=SimpleUploadedFile("iam.pdf", b"%PDF-1.4 test", content_type="application/pdf"),
        )
        self.assertContains(self.client.get(reverse("skool:labs")), "IAM Laboratuvarı")
        self.assertEqual(self.client.get(reverse("skool:lab_pdf", args=[lab.pk])).status_code, 200)
        other = Client()
        self.assertRedirects(other.get(reverse("skool:lab_pdf", args=[lab.pk])), reverse("skool:onboarding"))

    def test_labs_welcome_is_shown_only_on_first_visit(self):
        self.claim()
        first = self.client.get(reverse("skool:labs"))
        self.assertContains(first, 'id="labs-welcome"')

        second = self.client.get(reverse("skool:labs"))
        self.assertNotContains(second, 'id="labs-welcome"')
        self.assertTrue(SkoolUser.objects.get().labs_welcome_seen)

    def test_labs_view_self_heals_missing_built_in_records(self):
        self.claim()
        SkoolLab.objects.all().delete()

        response = self.client.get(reverse("skool:labs"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(SkoolLab.objects.count(), 10)
        lab = SkoolLab.objects.get(order=1)
        self.assertTrue(lab.pdf.storage.exists(lab.pdf.name))
        pdf_response = self.client.get(reverse("skool:lab_pdf", args=[lab.pk]))
        self.assertEqual(pdf_response.status_code, 200)
        self.assertEqual(pdf_response.headers["X-Frame-Options"], "SAMEORIGIN")
        self.assertEqual(pdf_response.headers["Content-Type"], "application/pdf")

    @patch("skool.views.safe_send_telegram")
    def test_labs_unlock_sequentially_and_notify(self, telegram):
        self.claim()
        self.client.get(reverse("skool:labs"))
        labs = list(SkoolLab.objects.order_by("order", "title")[:2])

        self.assertEqual(self.client.get(reverse("skool:lab_pdf", args=[labs[1].pk])).status_code, 404)
        response = self.client.post(reverse("skool:complete_lab", args=[labs[0].pk]))

        self.assertEqual(response.status_code, 200)
        self.assertTrue(SkoolLabProgress.objects.filter(user=SkoolUser.objects.get(), lab=labs[0]).exists())
        self.assertEqual(self.client.get(reverse("skool:lab_pdf", args=[labs[1].pk])).status_code, 200)
        telegram.assert_called_once()

    @patch("skool.views.safe_send_telegram")
    def test_labs_login_attempts_notify_for_success_and_failure(self, telegram):
        response = self.client.post(reverse("skool:labs"), {"full_name": "Bilinmeyen Kişi"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("Erişim bulunamadı", telegram.call_args.args[0])

        telegram.reset_mock()
        response = self.client.post(reverse("skool:labs"), {"full_name": "Volkan Güler"})
        self.assertRedirects(response, reverse("skool:onboarding"))
        self.client.post(reverse("skool:onboarding"), {"action": "accept_withdrawal_notice"})
        self.assertEqual(self.client.get(reverse("skool:labs")).status_code, 200)
        self.assertIn("Başarılı", telegram.call_args.args[0])

    def test_seed_skool_labs_is_repeatable_and_installs_all_pdfs(self):
        with tempfile.TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            call_command("seed_skool_labs", verbosity=0)
            self.assertEqual(SkoolLab.objects.filter(is_active=True).count(), 10)
            first_ids = list(SkoolLab.objects.order_by("order").values_list("pk", flat=True))

            call_command("seed_skool_labs", verbosity=0)

            self.assertEqual(
                list(SkoolLab.objects.order_by("order").values_list("pk", flat=True)),
                first_ids,
            )
            for lab in SkoolLab.objects.all():
                self.assertTrue(lab.pdf.storage.exists(lab.pdf.name))

    def test_cannot_skip_questions(self):
        self.claim()
        response = self.client.post(reverse("skool:save_answer"), json.dumps({"question_id": 2, "selected_option": "Evet"}), content_type="application/json")
        self.assertEqual(response.status_code, 409)

    @patch("skool.views.send_telegram")
    def test_all_answers_complete_test_and_notify_once(self, notify):
        self.claim()
        for number, text, help_text, options, section in QUESTIONS:
            response = self.client.post(reverse("skool:save_answer"), json.dumps({"question_id": number, "selected_option": options[0]}), content_type="application/json")
            self.assertEqual(response.status_code, 200)
        user = SkoolUser.objects.get()
        self.assertEqual(user.answers.count(), 24)
        self.assertEqual(user.state, "TEST_COMPLETED")
        self.assertEqual(user.foundation_result, "strong")
        notify.assert_called_once()

    def test_completed_test_answer_cannot_change(self):
        self.claim()
        user = SkoolUser.objects.get()
        user.test_completed_at = timezone.now()
        user.save()
        response = self.client.post(reverse("skool:save_answer"), json.dumps({"question_id": 1, "selected_option": "Evet"}), content_type="application/json")
        self.assertEqual(response.status_code, 409)

    def test_audio_requires_completed_test(self):
        self.claim()
        response = self.client.post(reverse("skool:audio_progress"), json.dumps({"position": 20, "duration": 100}), content_type="application/json")
        self.assertEqual(response.status_code, 403)

    def test_audio_completion_uses_explicit_user_confirmation(self):
        self.claim()
        user = SkoolUser.objects.get()
        user.test_completed_at = timezone.now()
        user.audio_duration_seconds = 100
        user.audio_listened_seconds = 79
        user.save()
        response = self.client.post(reverse("skool:complete_audio"))
        self.assertEqual(response.status_code, 200)
        user.refresh_from_db()
        self.assertEqual(user.state, "READY_TO_BOOK")

    def test_audio_completes_at_eighty_percent(self):
        self.claim()
        user = SkoolUser.objects.get()
        user.test_completed_at = timezone.now()
        user.audio_duration_seconds = 100
        user.audio_listened_seconds = 80
        user.save()
        response = self.client.post(reverse("skool:complete_audio"))
        self.assertEqual(response.status_code, 200)
        user.refresh_from_db()
        self.assertEqual(user.state, "READY_TO_BOOK")

    @patch("skool.views.send_telegram")
    def test_audio_can_be_skipped_with_warning_event(self, notify):
        self.claim()
        user = SkoolUser.objects.get()
        user.test_completed_at = timezone.now()
        user.save(update_fields=("test_completed_at",))
        response = self.client.post(reverse("skool:skip_audio"))
        self.assertEqual(response.status_code, 200)
        user.refresh_from_db()
        self.assertEqual(user.state, "READY_TO_BOOK")
        self.assertTrue(user.events.filter(event_type="audio_skipped").exists())
        notify.assert_called_once()

    def test_youtube_links_are_rendered_by_video_id(self):
        self.assertEqual(youtube_video_id("https://youtu.be/dQw4w9WgXcQ"), "dQw4w9WgXcQ")
        self.assertEqual(youtube_video_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ"), "dQw4w9WgXcQ")
        self.assertEqual(youtube_video_id("https://example.com/video.mp4"), "")

    def test_bunny_stream_iframe_link_is_accepted(self):
        url = "https://iframe.mediadelivery.net/play/478437/cb866163-57ae-4fad-9c95-4a727852b9b0"
        self.assertTrue(bunny_embed_url(url).startswith("https://iframe.mediadelivery.net/embed/478437/cb866163-57ae-4fad-9c95-4a727852b9b0?"))
        self.assertEqual(bunny_embed_url("https://example.com/play/478437/video"), "")

    def test_bunny_stream_link_renders_as_iframe_not_html_video(self):
        self.claim()
        user = SkoolUser.objects.get()
        user.test_completed_at = timezone.now()
        user.state = "TEST_COMPLETED"
        user.save(update_fields=("test_completed_at", "state"))
        config = SkoolSettings.load()
        config.audio_url = ""
        config.video_url = "https://iframe.mediadelivery.net/play/478437/cb866163-57ae-4fad-9c95-4a727852b9b0"
        config.save(update_fields=("audio_url", "video_url"))

        response = self.client.get(reverse("skool:journey"))
        self.assertContains(response, 'id="bunny-player"')
        self.assertContains(response, "/embed/478437/cb866163-57ae-4fad-9c95-4a727852b9b0")
        self.assertNotContains(response, 'id="career-media"')

    def test_bunny_stream_link_in_audio_field_renders_as_iframe(self):
        self.claim()
        user = SkoolUser.objects.get()
        user.test_completed_at = timezone.now()
        user.state = "TEST_COMPLETED"
        user.save(update_fields=("test_completed_at", "state"))
        config = SkoolSettings.load()
        config.audio_url = "https://iframe.mediadelivery.net/play/478437/cb866163-57ae-4fad-9c95-4a727852b9b0"
        config.video_url = ""
        config.save(update_fields=("audio_url", "video_url"))

        response = self.client.get(reverse("skool:journey"))
        self.assertContains(response, 'id="bunny-player"')
        self.assertContains(response, "/embed/478437/cb866163-57ae-4fad-9c95-4a727852b9b0")
        self.assertNotContains(response, 'id="career-media"')


@override_settings(STATICFILES_STORAGE="django.contrib.staticfiles.storage.StaticFilesStorage")
class BookingTests(TestCase):
    def setUp(self):
        invitation, _ = SkoolInvitation.create_invitation("Ada Test")
        invitation.status = "claimed"
        invitation.save()
        self.user = SkoolUser.objects.create(
            invitation=invitation,
            full_name="Ada Test",
            state="READY_TO_BOOK",
            withdrawal_notice_accepted_at=timezone.now(),
            withdrawal_notice_version="2026-09-10-v1",
            test_completed_at=timezone.now(),
            audio_completed_at=timezone.now(),
        )
        self.availability = TravelAvailability.objects.create(
            location_name="Vietnam", timezone="Asia/Ho_Chi_Minh",
            start_date=timezone.localdate() + timedelta(days=1), end_date=timezone.localdate() + timedelta(days=10),
            local_available_start=time(12), local_available_end=time(20),
        )

    def test_three_slots_are_persisted_and_stable(self):
        target = timezone.localdate() + timedelta(days=2)
        first = generate_slots(self.availability, target)
        second = generate_slots(self.availability, target)
        self.assertEqual(len(first), 3)
        self.assertEqual([x.pk for x in first], [x.pk for x in second])

    def test_deleting_travel_cascades_only_its_slots_and_exceptions(self):
        target = timezone.localdate() + timedelta(days=2)
        slots = generate_slots(self.availability, target)
        slots[0].status = 'disabled'
        slots[0].save()
        AvailabilityException.objects.create(availability=self.availability, start_date=target, end_date=target)
        other = TravelAvailability.objects.create(location_name='Other', timezone='UTC', start_date=target, end_date=target, local_available_start=time(1), local_available_end=time(8))
        other_slots = generate_slots(other, target)
        travel_id = self.availability.pk
        TravelAvailability.objects.filter(pk=travel_id).delete()
        self.assertFalse(MeetingSlot.objects.filter(availability_id=travel_id).exists())
        self.assertFalse(AvailabilityException.objects.filter(availability_id=travel_id).exists())
        self.assertEqual(MeetingSlot.objects.filter(availability=other).count(), len(other_slots))

    def test_travel_deletion_preserves_real_bookings(self):
        from django.db.models.deletion import ProtectedError
        slot = generate_slots(self.availability, timezone.localdate() + timedelta(days=2))[0]
        booking = MeetingBooking.objects.create(user=self.user, slot=slot, meeting_url='https://example.com/meeting')
        with self.assertRaises(ProtectedError):
            self.availability.delete()
        self.assertTrue(MeetingBooking.objects.filter(pk=booking.pk).exists())
        self.assertTrue(MeetingSlot.objects.filter(pk=slot.pk).exists())

    def test_expired_enabled_schedule_is_safely_renewed(self):
        self.availability.start_date = timezone.localdate() - timedelta(days=5)
        self.availability.end_date = timezone.localdate() - timedelta(days=1)
        self.availability.save(update_fields=("start_date", "end_date"))
        ensure_upcoming_slots(days=2)
        renewed = TravelAvailability.objects.exclude(pk=self.availability.pk).get()
        self.assertEqual(renewed.start_date, timezone.localdate() + timedelta(days=1))
        self.assertEqual(renewed.slots.count(), 6)

    def test_slots_do_not_overlap(self):
        slots = generate_slots(self.availability, timezone.localdate() + timedelta(days=2))
        self.assertTrue(all(a.end_at_utc <= b.start_at_utc for a, b in zip(slots, slots[1:])))

    def test_timezone_conversion_uses_iana_zone(self):
        slot = generate_slots(self.availability, timezone.localdate() + timedelta(days=2))[0]
        local = slot.start_at_utc.astimezone(ZoneInfo("Asia/Ho_Chi_Minh"))
        self.assertGreaterEqual(local.hour, 12)
        self.assertLess(local.hour, 20)

    def test_dst_timezone_generation(self):
        belgium = TravelAvailability.objects.create(location_name="Belçika", timezone="Europe/Brussels", start_date=date(2026, 10, 24), end_date=date(2026, 10, 26), local_available_start=time(9), local_available_end=time(17))
        before = generate_slots(belgium, date(2026, 10, 24))[0].start_at_utc.astimezone(ZoneInfo("Europe/Brussels"))
        after = generate_slots(belgium, date(2026, 10, 26))[0].start_at_utc.astimezone(ZoneInfo("Europe/Brussels"))
        self.assertEqual(before.date(), date(2026, 10, 24))
        self.assertEqual(after.date(), date(2026, 10, 26))

    def test_today_cannot_be_booked(self):
        slot = MeetingSlot.objects.create(availability=self.availability, local_date=timezone.localdate(), start_at_utc=timezone.now() + timedelta(hours=2), end_at_utc=timezone.now() + timedelta(hours=3, minutes=30))
        with self.assertRaises(ValueError):
            reserve_slot(self.user, slot.pk)

    def test_tomorrow_can_be_booked(self):
        slot = generate_slots(self.availability, timezone.localdate() + timedelta(days=1))[0]
        booking = reserve_slot(self.user, slot.pk)
        self.assertEqual(booking.status, "active")

    def test_booked_slot_cannot_be_booked_twice(self):
        slot = generate_slots(self.availability, timezone.localdate() + timedelta(days=1))[0]
        reserve_slot(self.user, slot.pk)
        invitation, _ = SkoolInvitation.create_invitation("İkinci Kişi")
        invitation.status = "claimed"; invitation.save()
        second = SkoolUser.objects.create(invitation=invitation, full_name="İkinci Kişi", audio_completed_at=timezone.now())
        with self.assertRaises(ValueError):
            reserve_slot(second, slot.pk)

    def test_user_cannot_have_two_active_bookings(self):
        slots = generate_slots(self.availability, timezone.localdate() + timedelta(days=1))
        reserve_slot(self.user, slots[0].pk)
        with self.assertRaises(ValueError):
            reserve_slot(self.user, slots[1].pk)

    def test_repeat_booking_requires_fourteen_days_after_previous_meeting(self):
        display_zone = ZoneInfo("Europe/Istanbul")
        first_date = timezone.localdate(timezone=display_zone) - timedelta(days=1)
        first_start = datetime.combine(first_date, time(10), tzinfo=display_zone).astimezone(ZoneInfo("UTC"))
        first_slot = MeetingSlot.objects.create(
            availability=self.availability,
            local_date=first_date,
            start_at_utc=first_start,
            end_at_utc=first_start + timedelta(minutes=90),
            status="booked",
        )
        MeetingBooking.objects.create(
            user=self.user,
            slot=first_slot,
            status="completed",
            meeting_url="https://meet.google.com/test",
        )
        earliest_date = first_date + timedelta(days=14)
        self.assertEqual(earliest_repeat_booking_date(self.user, display_zone), earliest_date)

        too_early_start = datetime.combine(
            earliest_date - timedelta(days=1), time(10), tzinfo=display_zone
        ).astimezone(ZoneInfo("UTC"))
        too_early_slot = MeetingSlot.objects.create(
            availability=self.availability,
            local_date=earliest_date - timedelta(days=1),
            start_at_utc=too_early_start,
            end_at_utc=too_early_start + timedelta(minutes=90),
        )
        with self.assertRaisesMessage(ValueError, "en erken 14 gün"):
            reserve_slot(self.user, too_early_slot.pk)

        # The selectable slot must also belong to the active travel date range.
        self.availability.end_date = max(self.availability.end_date, earliest_date)
        self.availability.save(update_fields=("end_date",))
        allowed_start = datetime.combine(earliest_date, time(10), tzinfo=display_zone).astimezone(ZoneInfo("UTC"))
        allowed_slot = MeetingSlot.objects.create(
            availability=self.availability,
            local_date=earliest_date,
            start_at_utc=allowed_start,
            end_at_utc=allowed_start + timedelta(minutes=90),
        )
        booking = reserve_slot(self.user, allowed_slot.pk)
        self.assertEqual(booking.slot_id, allowed_slot.pk)

    def test_slots_api_hides_dates_inside_fourteen_days(self):
        display_zone = ZoneInfo("Europe/Istanbul")
        first_date = timezone.localdate(timezone=display_zone) - timedelta(days=1)
        first_start = datetime.combine(first_date, time(10), tzinfo=display_zone).astimezone(ZoneInfo("UTC"))
        first_slot = MeetingSlot.objects.create(
            availability=self.availability,
            local_date=first_date,
            start_at_utc=first_start,
            end_at_utc=first_start + timedelta(minutes=90),
            status="booked",
        )
        MeetingBooking.objects.create(
            user=self.user, slot=first_slot, status="completed",
            meeting_url="https://meet.google.com/test",
        )
        earliest_date = first_date + timedelta(days=14)
        self.availability.end_date = earliest_date + timedelta(days=2)
        self.availability.save(update_fields=("end_date",))
        generate_slots(self.availability, earliest_date - timedelta(days=1))
        generate_slots(self.availability, earliest_date)
        session = self.client.session
        session["skool_user_id"] = self.user.pk
        session.save()

        response = self.client.get(reverse("skool:slots"))

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["first_selectable_date"], earliest_date.isoformat())
        self.assertTrue(payload["slots"])
        self.assertTrue(all(item["date"] >= earliest_date.isoformat() for item in payload["slots"]))

    def test_disabled_date_cannot_be_booked(self):
        target = timezone.localdate() + timedelta(days=1)
        slot = generate_slots(self.availability, target)[0]
        AvailabilityException.objects.create(start_date=target, end_date=target, reason="Seyahat")
        with self.assertRaises(ValueError):
            reserve_slot(self.user, slot.pk)

    def test_reschedule_over_24_hours_keeps_one_booking(self):
        target = timezone.localdate() + timedelta(days=3)
        slots = generate_slots(self.availability, target)
        booking = reserve_slot(self.user, slots[0].pk)
        updated, old = reschedule_booking(self.user, slots[1].pk)
        self.assertEqual(updated.slot_id, slots[1].pk)
        self.assertEqual(MeetingBooking.objects.filter(user=self.user, status="active").count(), 1)
        old.refresh_from_db(); self.assertEqual(old.status, "available")

    def test_reschedule_under_24_hours_is_blocked(self):
        slot = MeetingSlot.objects.create(availability=self.availability, local_date=timezone.localdate() + timedelta(days=1), start_at_utc=timezone.now() + timedelta(hours=23), end_at_utc=timezone.now() + timedelta(hours=24, minutes=30), status="booked")
        MeetingBooking.objects.create(user=self.user, slot=slot, meeting_url="https://meet.google.com/test")
        new_slot = generate_slots(self.availability, timezone.localdate() + timedelta(days=2))[0]
        with self.assertRaises(ValueError):
            reschedule_booking(self.user, new_slot.pk)

    def test_finished_booking_returns_prepared_user_to_calendar(self):
        past_slot = MeetingSlot.objects.create(
            availability=self.availability,
            local_date=timezone.localdate() - timedelta(days=1),
            start_at_utc=timezone.now() - timedelta(hours=3),
            end_at_utc=timezone.now() - timedelta(hours=1, minutes=30),
            status="booked",
        )
        booking = MeetingBooking.objects.create(
            user=self.user, slot=past_slot, meeting_url="https://meet.google.com/test"
        )
        self.user.state = "BOOKED"
        self.user.save(update_fields=("state",))

        session = self.client.session
        session["skool_user_id"] = self.user.pk
        session.save()
        response = self.client.get(reverse("skool:journey"))

        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.context["booking"])
        self.assertContains(response, "Volkan ile 90 Dakikalık Görüşmeni Planla")
        self.assertNotContains(response, "Görüşmeniz planlandı")
        booking.refresh_from_db()
        self.user.refresh_from_db()
        self.assertEqual(booking.status, "completed")
        self.assertEqual(self.user.state, "READY_TO_BOOK")


class AvailabilityAdminFormTests(TestCase):
    def test_travel_availability_can_be_single_day(self):
        form = TravelAvailabilityForm(data={
            "location_name": "İstanbul", "timezone": "Europe/Istanbul",
            "start_date": "2026-09-01", "end_date": "",
            "local_available_start": "09:00", "local_available_end": "17:00",
            "enabled": True,
        })
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["end_date"], date(2026, 9, 1))

    def test_exception_can_be_single_day_or_range(self):
        single = AvailabilityExceptionForm(data={
            "start_date": "2026-09-02", "end_date": "", "reason": "Tek gün"
        })
        ranged = AvailabilityExceptionForm(data={
            "start_date": "2026-09-03", "end_date": "2026-09-05", "reason": "Aralık"
        })
        self.assertTrue(single.is_valid(), single.errors)
        self.assertTrue(ranged.is_valid(), ranged.errors)
        self.assertEqual(single.cleaned_data["end_date"], date(2026, 9, 2))
        self.assertEqual(ranged.cleaned_data["end_date"], date(2026, 9, 5))


@override_settings(STATICFILES_STORAGE="django.contrib.staticfiles.storage.StaticFilesStorage")
class AdminAndTelegramTests(TestCase):
    def setUp(self):
        SkoolInvitation.objects.all().delete()

    def test_admin_dashboard_requires_authentication(self):
        response = self.client.get(reverse("skool:admin_dashboard"))
        self.assertEqual(response.status_code, 302)

    def test_staff_can_view_private_answers(self):
        staff = get_user_model().objects.create_user(username="admin", email="admin@example.com", password="pass", is_staff=True, is_first_login=False)
        invitation, _ = SkoolInvitation.create_invitation("Test Kişi")
        invitation.status = "claimed"; invitation.save()
        user = SkoolUser.objects.create(invitation=invitation, full_name="Test Kişi")
        CareerTestAnswer.objects.create(user=user, question_id=1, question_text=QUESTIONS[0][1], selected_option="Evet")
        self.client.force_login(staff)
        response = self.client.get(reverse("skool:admin_user", args=[user.pk]))
        self.assertContains(response, "Üniversite mezunu")
        self.assertContains(response, "Cevap: <strong>Evet</strong>", html=True)

    @override_settings(TELEGRAM_ADMIN_CHAT_ID="123", TELEGRAM_WEBHOOK_SECRET="secret")
    @patch("skool.views.send_telegram")
    def test_telegram_create_only_accepts_admin_and_creates_hashed_token(self, notify):
        payload = {"message": {"chat": {"id": 123}, "text": "/create Ayşe Kaya"}}
        response = self.client.post(reverse("skool:telegram_webhook"), json.dumps(payload), content_type="application/json", HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN="secret")
        self.assertEqual(response.status_code, 200)
        invitation = SkoolInvitation.objects.get(full_name="Ayşe Kaya")
        self.assertEqual(len(invitation.token_hash), 64)
        self.assertNotIn("Ayşe", invitation.token_hash)
        notify.assert_called_once()

    @override_settings(TELEGRAM_ADMIN_CHAT_ID="123", TELEGRAM_WEBHOOK_SECRET="secret")
    @patch("skool.views.send_telegram")
    def test_telegram_grcustasi_create_alias(self, notify):
        payload = {"message": {"chat": {"id": 123}, "text": "grcustasi create Volkan Güler"}}
        response = self.client.post(reverse("skool:telegram_webhook"), json.dumps(payload), content_type="application/json", HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN="secret")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(SkoolInvitation.objects.filter(full_name="Volkan Güler").exists())
        notify.assert_called_once()

    @override_settings(TELEGRAM_ADMIN_CHAT_ID="123", TELEGRAM_WEBHOOK_SECRET="secret")
    @patch("skool.views.send_telegram")
    def test_telegram_disable_and_filtered_list(self, notify):
        SkoolInvitation.create_invitation("Volkan Güler")
        disable = {"message": {"chat": {"id": 123}, "text": "grcustasi disable Volkan Güler"}}
        self.client.post(reverse("skool:telegram_webhook"), json.dumps(disable), content_type="application/json", HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN="secret")
        self.assertEqual(SkoolInvitation.objects.get().status, "revoked")
        listing = {"message": {"chat": {"id": 123}, "text": "grcustasi list volkan"}}
        self.client.post(reverse("skool:telegram_webhook"), json.dumps(listing), content_type="application/json", HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN="secret")
        self.assertEqual(notify.call_count, 2)
        self.assertIn("Volkan Güler", notify.call_args.args[0])

    @override_settings(GRCUSTASI_TELEGRAM_ADMIN_CHAT_ID="123", GRCUSTASI_TELEGRAM_WEBHOOK_SECRET="secret")
    @patch("skool.views.send_telegram")
    def test_telegram_account_access_requires_owner_and_unambiguous_email(self, notify):
        users = get_user_model().objects
        account = users.create_user(username="learner", email="learner@example.com")
        invitation, _ = SkoolInvitation.create_invitation("Learner")

        def send(command, actor=123, secret="secret", chat_type="private"):
            payload = {"message": {
                "chat": {"id": 123, "type": chat_type},
                "from": {"id": actor},
                "text": f"grcustasi {command} LEARNER@example.com",
            }}
            return self.client.post(
                reverse("skool:telegram_webhook"), json.dumps(payload),
                content_type="application/json", HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN=secret,
            )

        self.assertEqual(send("disable", secret="wrong").status_code, 403)
        send("disable", actor=456)
        send("disable", chat_type="group")
        notify.assert_not_called()
        account.refresh_from_db()
        self.assertTrue(account.is_active)

        duplicate = users.create_user(username="duplicate", email="LEARNER@example.com")
        send("disable")
        self.assertIn("Birden fazla", notify.call_args.args[0])
        account.refresh_from_db()
        self.assertTrue(account.is_active)
        duplicate.delete()

        self.assertEqual(send("disable").status_code, 200)
        account.refresh_from_db()
        self.assertFalse(account.is_active)
        send("disable")
        self.assertIn("zaten", notify.call_args.args[0])
        self.assertEqual(send("enable").status_code, 200)
        account.refresh_from_db()
        invitation.refresh_from_db()
        self.assertTrue(account.is_active)
        self.assertEqual(invitation.status, "invited")

    @override_settings(GRCUSTASI_TELEGRAM_ADMIN_CHAT_ID="123", GRCUSTASI_TELEGRAM_WEBHOOK_SECRET="secret")
    @patch("skool.views.send_telegram")
    def test_telegram_suggests_close_emails_without_changing_accounts(self, notify):
        users = get_user_model().objects
        account = users.create_user(username="learner", email="learner@example.com")
        users.create_user(username="aliriza", email="ali.riza@example.com")
        users.create_user(username="unrelated", email="unrelated@example.com")
        payload = {"message": {
            "chat": {"id": 123, "type": "private"}, "from": {"id": 123},
            "text": "grcustasi disable leanrer@example.com",
        }}
        for command, typo, expected in (
            ("disable", "leanrer@example.com", "learner@example.com"),
            ("enable", "learner@exmaple.com", "learner@example.com"),
            ("disable", "aliriza", "ali.riza@example.com"),
            ("enable", "aliriza", "ali.riza@example.com"),
        ):
            payload["message"]["text"] = f"grcustasi {command} {typo}"
            response = self.client.post(
                reverse("skool:telegram_webhook"), json.dumps(payload),
                content_type="application/json", HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN="secret",
            )
            self.assertEqual(response.status_code, 200)
            reply = notify.call_args.args[0]
            self.assertIn("Bunu mu demek istediniz?", reply)
            self.assertIn(f"grcustasi {command} {expected}", reply)
            self.assertNotIn("unrelated@example.com", reply)
        account.refresh_from_db()
        self.assertTrue(account.is_active)
        self.assertTrue(users.get(username="aliriza").is_active)

    def test_admin_can_create_multiple_invitations_without_token_collision(self):
        admin = get_user_model().objects.create_superuser(username="root", email="root@example.com", password="pass")
        self.client.force_login(admin)
        url = reverse("admin:skool_skoolinvitation_add")
        self.assertEqual(self.client.post(url, {"full_name": "Birinci Kişi", "status": "invited", "_save": "Kaydet"}).status_code, 302)
        self.assertEqual(self.client.post(url, {"full_name": "İkinci Kişi", "status": "invited", "_save": "Kaydet"}).status_code, 302)
        self.assertEqual(SkoolInvitation.objects.count(), 2)
        self.assertTrue(all(len(value) == 64 for value in SkoolInvitation.objects.values_list("token_hash", flat=True)))

    @override_settings(TELEGRAM_ADMIN_CHAT_ID="123", TELEGRAM_WEBHOOK_SECRET="secret")
    def test_telegram_rejects_bad_webhook_secret(self):
        response = self.client.post(reverse("skool:telegram_webhook"), "{}", content_type="application/json")
        self.assertEqual(response.status_code, 403)

    def test_notification_log_key_is_unique(self):
        NotificationLog.objects.create(key="same", notification_type="telegram")
        with self.assertRaises(IntegrityError):
            NotificationLog.objects.create(key="same", notification_type="telegram")
