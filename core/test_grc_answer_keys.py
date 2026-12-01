from datetime import timedelta
from hashlib import sha256
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .grc_answer_keys import DOWNLOAD_CONFIRMATION, deliver_download_notice, import_bundle, key_path, retry_notices
from .grcustasi_80_hour_program import PROGRAM_SLUG
from .models import Course, GRCAnswerKeyAccess, GRCAnswerKeyDownload, LearningProgram, LearningProgramStep


@override_settings(STATICFILES_STORAGE='django.contrib.staticfiles.storage.StaticFilesStorage')
class GRCAnswerKeyTests(TestCase):
    def setUp(self):
        scratch = self.enterContext(TemporaryDirectory())
        self.enterContext(self.settings(MEDIA_ROOT=str(Path(scratch) / 'public'), GRC_ANSWER_KEY_ROOT=Path(scratch) / 'private'))
        self.fake_pdf = b'%PDF-1.4\nfixture\n'
        manifest = {'27': {'name': '27.pdf', 'bytes': len(self.fake_pdf), 'sha256': sha256(self.fake_pdf).hexdigest()},
                    '80': {'name': '80.pdf', 'bytes': len(self.fake_pdf), 'sha256': sha256(self.fake_pdf).hexdigest()}}
        self.enterContext(patch('core.grc_answer_keys.ASSETS', manifest))
        self.student = get_user_model().objects.create_user(username='student', is_first_login=False)
        self.staff = get_user_model().objects.create_user(username='staff', is_staff=True, is_first_login=False)
        self.program = LearningProgram.objects.create(slug=PROGRAM_SLUG, name='GRC test')
        self.course = self.make_course(27)
        self.url = reverse('grc_answer_key', args=[self.course.pk])
        self.student.allowed_tests.add(self.course)
        self.client.force_login(self.student)

    def make_course(self, number):
        course = Course.objects.create(turkish_name=f'GRC Ustası {number}', description='test',
                                       course_type='test', duration=timedelta(hours=1))
        LearningProgramStep.objects.create(program=self.program, course=course, day_offset=0, order=number)
        return course

    def make_key(self):
        key_path(27).parent.mkdir(parents=True)
        key_path(27).write_bytes(self.fake_pdf)

    def test_student_bundle_links_course_field_and_retains_protected_download(self):
        from .course_pdf_checks import inspect_course_pdf
        from .grc_answer_keys import student_path

        existing = self.make_course(80)
        existing.attachment = 'course_attachments/existing.pdf'
        existing.save(update_fields=['attachment'])
        manifest = {
            str(number): {'name': f'{number}.pdf', 'bytes': len(self.fake_pdf),
                          'sha256': sha256(self.fake_pdf).hexdigest()}
            for number in (27, 80)
        }
        with patch('core.grc_answer_keys.STUDENT_ASSETS', manifest), patch(
            'core.management.commands.link_grc_student_pdfs.STUDENT_ASSETS', manifest,
        ):
            student_path(27).parent.mkdir(parents=True)
            for number in (27, 80):
                student_path(number).write_bytes(self.fake_pdf)
            call_command('link_grc_student_pdfs', stdout=StringIO())
            call_command('link_grc_student_pdfs', stdout=StringIO())

            self.course.refresh_from_db()
            existing.refresh_from_db()
            self.assertEqual(existing.attachment.name, 'course_attachments/existing.pdf')
            self.assertEqual(inspect_course_pdf(self.course)['status'], 'present')
            url = reverse('grc_student_pdf', args=[self.course.pk])
            self.assertEqual(self.course.attachment.url, url)
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(b''.join(response.streaming_content), self.fake_pdf)
            self.client.logout()
            self.assertEqual(self.client.get(url).status_code, 302)
            self.course.attachment.delete(save=False)
            self.assertTrue(student_path(27).is_file())

    def test_declaration_does_not_allow_download_and_does_not_suspend(self):
        self.make_key()
        course_url = reverse('course_single', args=[self.course.pk])
        self.assertRedirects(self.client.get(self.url), course_url + '#grc-answer-key', fetch_redirect_response=False)
        self.assertContains(self.client.get(course_url), 'Gönderimimi Bildir')
        self.assertEqual(self.client.post(self.url, {'action': 'declare', 'submitted': 'yes'}).status_code, 204)
        self.assertEqual(self.client.post(self.url, {'action': 'download', 'confirmation': DOWNLOAD_CONFIRMATION}).status_code, 403)
        self.student.refresh_from_db()
        self.assertTrue(self.student.is_active)
        self.assertIsNone(GRCAnswerKeyAccess.objects.get().downloaded_at)

    def test_verified_pdf_is_private_and_notifies_for_each_download(self):
        self.make_key()
        record = GRCAnswerKeyAccess.objects.create(user=self.student, course=self.course,
                                                   submitted_at=timezone.now(), verified_by=self.staff)
        self.assertContains(self.client.get(reverse('course_single', args=[self.course.pk])), DOWNLOAD_CONFIRMATION)
        with patch('core.grc_answer_key_views.deliver_download_notice') as notice:
            with self.captureOnCommitCallbacks(execute=True):
                first = self.client.post(self.url, {'action': 'download', 'confirmation': DOWNLOAD_CONFIRMATION})
                self.assertEqual(first.status_code, 200)
                self.assertEqual(b''.join(first.streaming_content), self.fake_pdf)
                self.assertIn('no-store', first.headers['Cache-Control'])
                second = self.client.post(self.url, {'action': 'download', 'confirmation': DOWNLOAD_CONFIRMATION})
                second.close()
            ids = list(GRCAnswerKeyDownload.objects.order_by('pk').values_list('pk', flat=True))
            self.assertEqual(len(ids), 2)
            self.assertEqual([call.args[0] for call in notice.call_args_list], ids)
        record.refresh_from_db()
        self.assertIsNotNone(record.downloaded_at)

    def test_admin_download_creates_telegram_outbox_event(self):
        self.make_key()
        self.client.force_login(self.staff)
        with patch('core.grc_answer_key_views.deliver_download_notice') as notice:
            with self.captureOnCommitCallbacks(execute=True):
                response = self.client.post(self.url, {
                    'action': 'download', 'confirmation': DOWNLOAD_CONFIRMATION,
                })
                self.assertEqual(response.status_code, 200)
                response.close()
            event = GRCAnswerKeyDownload.objects.get(user=self.staff, course=self.course)
            notice.assert_called_once_with(event.pk)

    def test_missing_or_wrong_confirmation_is_rejected_even_for_staff(self):
        self.make_key()
        GRCAnswerKeyAccess.objects.create(user=self.student, course=self.course,
                                          submitted_at=timezone.now(), verified_by=self.staff)
        for user in (self.student, self.staff):
            self.client.force_login(user)
            for entered in ('', DOWNLOAD_CONFIRMATION.lower(), DOWNLOAD_CONFIRMATION[:-1]):
                self.assertEqual(self.client.post(self.url, {
                    'action': 'download', 'confirmation': entered,
                }).status_code, 400)
        self.assertIsNone(GRCAnswerKeyAccess.objects.get().downloaded_at)

    def test_failed_telegram_notification_is_retried_without_duplicate_access_alert(self):
        access = GRCAnswerKeyAccess.objects.create(user=self.student, course=self.course,
                                                  downloaded_at=timezone.now())
        event = GRCAnswerKeyDownload.objects.create(user=self.student, course=self.course)
        with patch('skool.services.send_telegram', side_effect=[False, True]) as send:
            self.assertFalse(deliver_download_notice(event.pk))
            self.assertEqual(retry_notices(), 1)
            self.assertEqual(retry_notices(), 0)
            self.assertEqual(send.call_count, 2)
        event.refresh_from_db()
        access.refresh_from_db()
        self.assertEqual(access.telegram_sent_at, event.telegram_sent_at)

    def test_outside_range_and_unassigned_accounts_are_denied(self):
        course = self.make_course(26)
        self.assertEqual(self.client.get(reverse('grc_answer_key', args=[course.pk])).status_code, 404)
        self.student.allowed_tests.remove(self.course)
        self.assertEqual(self.client.post(self.url, {'action': 'download', 'confirmation': DOWNLOAD_CONFIRMATION}).status_code, 403)

    def test_parts_publish_only_after_all_checks(self):
        def archive(name, content):
            result = BytesIO()
            with ZipFile(result, 'w') as z:
                z.writestr(name, content)
            result.seek(0)
            return result

        self.assertEqual(import_bundle(archive('27.pdf', self.fake_pdf)), (1, False))
        self.assertFalse(key_path(27).exists())
        with self.assertRaises(ValueError):
            import_bundle(archive('80.pdf', b'X' * len(self.fake_pdf)))
        self.assertFalse(key_path(27).exists())
        self.assertEqual(import_bundle(archive('80.pdf', self.fake_pdf)), (2, True))
        self.assertEqual(key_path(27).read_bytes(), self.fake_pdf)
