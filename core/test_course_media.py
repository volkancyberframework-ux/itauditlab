from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.test import TestCase

from .models import Course, Enrollment


class CourseMediaTests(TestCase):
    def setUp(self):
        scratch = self.enterContext(TemporaryDirectory())
        self.enterContext(self.settings(MEDIA_ROOT=scratch))
        self.root = Path(scratch)
        self.user = get_user_model().objects.create_user(username="media-student", is_first_login=False)

    def file(self, name):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"test file")
        return "/media/" + name

    def course(self, name, course_type):
        return Course.objects.create(
            turkish_name="Attachment test", duration=timedelta(hours=1),
            attachment=name, course_type=course_type,
        )

    def test_test_attachment_requires_grant_and_is_never_cached(self):
        name = "course_attachments/worksheet.pdf"
        url = self.file(name)
        course = self.course(name, Course.CourseType.TEST)

        self.assertEqual(self.client.get(url).status_code, 302)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.get("/media/other/../" + name).status_code, 403)
        self.user.allowed_tests.add(course)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b"".join(response.streaming_content), b"test file")
        self.assertIn("no-store", response.headers["Cache-Control"])
        self.assertIn("private", response.headers["Cache-Control"])
        self.assertIn("attachment;", response.headers["Content-Disposition"])
        self.user.allowed_tests.remove(course)
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_video_document_outside_upload_directory_requires_active_enrollment(self):
        name = "legacy/course-worksheet.zip"
        url = self.file(name)
        course = self.course(name, Course.CourseType.VIDEO)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(url).status_code, 403)
        enrollment = Enrollment.objects.create(user=self.user, course=course)
        self.assertEqual(self.client.head(url).status_code, 200)
        enrollment.is_archived = True
        enrollment.save(update_fields=["is_archived"])
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_public_media_stays_public_and_unassigned_leftovers_are_private(self):
        image_url = self.file("course_images/cover.jpg")
        orphan_url = self.file("course_attachments/replaced.pdf")
        self.assertEqual(self.client.get(image_url).status_code, 200)
        self.assertEqual(self.client.get(orphan_url).status_code, 302)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(orphan_url).status_code, 403)
