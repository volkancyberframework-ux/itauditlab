from datetime import timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from mobile_api.access import check_mobile_access

from .enrollment_lock import LOCK_MESSAGE
from .models import Course, Enrollment


@override_settings(STATICFILES_STORAGE='django.contrib.staticfiles.storage.StaticFilesStorage')
class EnrollmentLockTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            username='burst-student', email='burst@example.test', password='test-password',
            is_first_login=False, is_mobile=True, is_turkish=True,
        )
        cls.courses = [Course.objects.create(
            turkish_name=f'Ders {number}', description='', duration=timedelta(hours=1),
            dashboard_activated=True, is_turkish=True,
        ) for number in range(7)]

    def setUp(self):
        self.url = reverse('dashboard_student')
        self.login = reverse('login')
        self.now = timezone.now()
        self.client.force_login(self.user)

    def enroll(self, number, seconds=0):
        with patch('core.enrollment_lock.timezone.now', return_value=self.now + timedelta(seconds=seconds)):
            return self.client.post(self.url, {'course_id': self.courses[number].pk})

    @patch('skool.services.send_telegram')
    def test_third_course_is_saved_and_all_sessions_lose_access(self, send):
        self.user.first_name = 'Deneme'
        self.user.last_name = 'Öğrenci'
        self.user.save(update_fields=['first_name', 'last_name'])
        other_session = Client()
        other_session.force_login(self.user)
        for index in range(2):
            self.assertEqual(self.enroll(index, index).status_code, 302)
        send.assert_not_called()
        with self.captureOnCommitCallbacks(execute=True):
            self.assertRedirects(self.enroll(2, 2), self.login, fetch_redirect_response=False)
        self.user.refresh_from_db()
        self.assertEqual(self.user.enrollment_locked_until, self.now + timedelta(hours=1, seconds=2))
        self.assertEqual(Enrollment.objects.filter(user=self.user).count(), 3)
        self.assertNotIn('_auth_user_id', self.client.session)
        self.assertRedirects(other_session.get(self.url), self.login, fetch_redirect_response=False)
        self.assertContains(self.client.get(self.login), LOCK_MESSAGE, status_code=403)
        opens_at = timezone.localtime(self.user.enrollment_locked_until, ZoneInfo('Europe/Istanbul'))
        send.assert_any_call(
            f"🔒 Hızlı kayıt kilidi\nÖğrenci: Deneme Öğrenci\n"
            f"Kilit açılışı: {opens_at:%d.%m.%Y %H:%M:%S} (Türkiye saati)",
            idempotency_key=f"enrollment-lock:{self.user.pk}:{self.user.enrollment_locked_until.isoformat()}",
        )
        with self.assertRaisesMessage(PermissionDenied, LOCK_MESSAGE):
            check_mobile_access(self.user)

    def test_recent_distinct_attempts_are_counted_without_duplicates_or_old_attempts(self):
        for i in range(2):
            self.enroll(i, i)
        self.enroll(1, 35)
        self.enroll(4, 3600)
        self.user.refresh_from_db()
        self.assertIsNone(self.user.enrollment_locked_until)
        self.assertEqual(Enrollment.objects.filter(user=self.user).count(), 3)
        self.assertRedirects(self.enroll(5, 3600), self.login, fetch_redirect_response=False)

    def test_lock_expires_and_permanent_disable_is_not_reversed(self):
        end = self.now + timedelta(hours=1)
        get_user_model().objects.filter(pk=self.user.pk).update(enrollment_locked_until=end)
        self.client.logout()
        credentials = {'email': self.user.email, 'password': 'test-password'}
        with patch('core.enrollment_lock.timezone.now', return_value=end - timedelta(seconds=1)):
            self.assertContains(self.client.post(self.login, credentials), LOCK_MESSAGE, status_code=403)
        with patch('core.enrollment_lock.timezone.now', return_value=end):
            self.assertRedirects(self.client.post(self.login, credentials), self.url, fetch_redirect_response=False)
            self.client.logout()
            get_user_model().objects.filter(pk=self.user.pk).update(is_active=False)
            self.assertContains(self.client.post(self.login, credentials), 'Geçersiz email veya şifre.')

    def test_dashboard_has_warning_and_staff_registrations_are_exempt(self):
        response = self.client.get(self.url)
        self.assertContains(response, 'Aksi bir durumda hesabınız kilitlenebilir!')
        self.assertNotContains(response, '3 farklı derse elle kayıt olmayı denerseniz')
        get_user_model().objects.filter(pk=self.user.pk).update(is_staff=True)
        for i in range(6):
            self.enroll(i)
        self.assertEqual(Enrollment.objects.filter(user=self.user).count(), 6)
        self.user.refresh_from_db()
        self.assertIsNone(self.user.enrollment_locked_until)

    def test_mixed_routes_and_admin_exemption(self):
        for course in self.courses[:4]:
            course.course_type = Course.CourseType.TEST
            course.save()
            self.user.allowed_tests.add(course)
        def visit(i):
            return self.client.get(reverse("course_single", args=[self.courses[i].pk]))
        for course in self.courses[:2]:
            Enrollment.objects.create(user=self.user, course=course)
        self.assertEqual(visit(0).status_code, 200)
        self.assertEqual(visit(1).status_code, 200)
        self.assertEqual(visit(2).status_code, 200)
        self.assertEqual(visit(2).status_code, 200)
        self.enroll(4, 1800)
        with patch("core.enrollment_lock.timezone.now", return_value=self.now + timedelta(seconds=3599)):
            self.assertRedirects(visit(3), self.login, fetch_redirect_response=False)
        self.user.refresh_from_db()
        self.assertEqual(self.user.enrollment_locked_until, self.now + timedelta(seconds=7199))
        self.assertEqual(Enrollment.objects.filter(user=self.user).count(), 5)

    def test_denials_do_not_count(self):
        with patch.object(get_user_model(), "can_enroll", return_value=False):
            for i in range(4):
                self.enroll(i)
        self.user.refresh_from_db()
        self.assertFalse(self.user.enrollment_attempt_window)
        self.assertIsNone(self.user.enrollment_locked_until)

    def test_automatic_assignments_count_only_on_activation(self):
        for course in self.courses[:3]:
            Enrollment.objects.create(user=self.user, course=course, is_automatic=True)
        self.user.refresh_from_db()
        self.assertFalse(self.user.enrollment_attempt_window)
        self.enroll(0)
        self.enroll(1, 1200)
        self.assertRedirects(self.enroll(2, 2400), self.login, fetch_redirect_response=False)
        self.assertEqual(Enrollment.objects.filter(user=self.user, is_automatic=False).count(), 3)
        self.user.refresh_from_db()
        self.assertEqual(self.user.enrollment_locked_until, self.now + timedelta(seconds=6000))
