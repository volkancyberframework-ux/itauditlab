from datetime import date, timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from core.models import ContactChangeNotice, Course, Enrollment


@override_settings(STUDENT_LOGIN_ONLY=True, SITE_UPDATE_UNTIL=None, TELEGRAM_BOT_TOKEN="", TELEGRAM_CHAT_ID="")
class StudentEntryTests(TestCase):
    def test_home_shows_transition_and_student_link_without_auto_redirect(self):
        for url in ("/", "/?utm_source=old", "/?lang=en", "/?next=/login/"):
            with self.subTest(url=url):
                page = self.client.get(url)
                self.assertEqual(page.status_code, 200)
                self.assertIn("no-store", page["Cache-Control"])
                for copy in ("Tüm program kontenjanlarım dolmuştur.", "Gösterdiğiniz ilgi için teşekkür ederim.",
                             "Platformu ve iş birliklerimizi geliştirmek için çalışıyoruz.",
                             "Yeni projelerimi YouTube kanalım üzerinden takip edebilirsiniz.",
                             "GRC <b>Ustası</b>", "Kilit <b>Kafa</b>", "kilit-kafa-channel", "grc-ustasi-logo-160",
                             "Kilit Kafa YouTube kanalı", "Öğrenci girişi", f'href="{reverse("login")}"',
                             "https://www.youtube.com/channel/UCki5h5npPunCWXENktDcNBA"):
                    self.assertContains(page, copy, count=1)
                for text in ("<form", "dashboard-student", "data-program-checkout",
                             "grc-cookie-banner", "site-language.js", "bootcamp-capacity", "Ekim 2027"):
                    self.assertNotContains(page, text)

    def test_marketing_links_return_to_announcement_and_student_login_stays_available(self):
        for url in ("/cisa-egitimi/", "/grc-egitimi/", "/cism-egitimi/",
                    "/bt-denetimi-egitimi/", "/ot-guvenligi-bootcamp/", "/kamplar/", "/bireysel/",
                    "/kariyer-pusulasi/", "/travelbootcamp", "/travelbootcamp/", "/about/",
                    "/bilgi-merkezi/", "/ucretsiz-araclar/", "/mevzuat/", "/kurumsal", "/kurumsal/"):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertRedirects(response, reverse("landing:home"), fetch_redirect_response=False)
                self.assertIn("no-store", response["Cache-Control"])
        page = self.client.get("/login/")
        for copy in ("Tüm programlar dolmuştur.", "İlginiz için teşekkür ederim.",
                     'name="email"', 'name="password"', 'name="csrfmiddlewaretoken"'):
            self.assertContains(page, copy, count=1)
        for copy in ("bootcamp-capacity", "Ekim 2027", "satın alma", "data-program-checkout", "ot_security"):
            self.assertNotContains(page, copy)
        self.assertNotContains(self.client.get("/sitemap.xml"), "bootcamp")
        self.assertContains(self.client.get("/login/?lang=en"), "All programs are full.")
        self.assertEqual(self.client.get("/yasal/gizlilik/").status_code, 200)
        self.assertEqual(self.client.get("/healthz/").status_code, 200)

    def test_existing_student_can_resume_without_losing_enrollment(self):
        user = get_user_model().objects.create_user(
            "returning", email="returning@example.test", password="local-test-only",
            is_first_login=False, is_turkish=True,
        )
        ContactChangeNotice.objects.create(user=user, whatsapp_acknowledged_at=timezone.now())
        course = Course.objects.create(
            turkish_name="Öğrencinin mevcut dersi", duration=timedelta(hours=1),
            difficulty="Beginner", dashboard_activated=True, is_turkish=True,
        )
        enrollment = Enrollment.objects.create(user=user, course=course, orientation_seen=True)
        client = Client(enforce_csrf_checks=True)
        client.get(reverse("login"))
        response = client.post(reverse("login"), {
            "email": user.email, "password": "local-test-only",
            "csrfmiddlewaretoken": client.cookies["csrftoken"].value,
        }, follow=True)
        self.assertEqual(response.request["PATH_INFO"], reverse("dashboard_student"))
        self.assertContains(response, course.turkish_name)
        self.assertContains(client.get("/"), "Tüm program kontenjanlarım dolmuştur.")
        self.assertRedirects(client.get("/login/"), reverse("dashboard_student"), fetch_redirect_response=False)
        self.assertContains(client.get(reverse("dashboard_student")), course.turkish_name)
        enrollment.refresh_from_db()
        self.assertTrue(enrollment.orientation_seen)
        self.assertFalse(enrollment.is_archived)
        self.assertRedirects(client.get("/logout/"), reverse("login"))
        self.assertContains(client.get("/"), "Tüm program kontenjanlarım dolmuştur.")

    @override_settings(BOOTCAMP_ENROLLMENT_OPEN=True)
    @patch("stripe.checkout.Session.create")
    def test_payments_stay_off(self, create):
        for path in ["/odeme/", "/kamplar/cisa/checkout/", "/travelbootcamp/checkout"]:
            self.assertEqual(self.client.post(path).status_code, 409)
        create.assert_not_called()


@override_settings(STUDENT_LOGIN_ONLY=False, BOOTCAMP_ENROLLMENT_OPEN=False,
                   SITE_UPDATE_UNTIL=date(2027, 1, 1))
class SiteUpdateTests(TestCase):
    @patch("landing.enrollment.timezone.localdate", return_value=date(2026, 12, 20))
    def test_maintenance_keeps_student_entry_accessible(self, localdate):
        page = self.client.get("/")
        self.assertContains(page, "Güncelleme yapılmaktadır.")
        self.assertContains(page, "1 Ocak 2027")
        self.assertContains(page, "Ekim 2027'ye kadar")
        self.assertContains(page, 'class="site-update-background" inert')
        self.assertContains(page, 'class="site-update-login"')
        self.assertNotContains(page, 'id="bootcamp-capacity"')
        self.assertRedirects(self.client.get("/grc-egitimi/"), "/", fetch_redirect_response=False)
        self.assertContains(self.client.get("/login/"), 'name="password"')

    @patch("landing.enrollment.timezone.localdate", return_value=date(2027, 1, 1))
    def test_maintenance_ends_on_january_first_without_opening_sales(self, localdate):
        page = self.client.get("/")
        self.assertNotContains(page, "Güncelleme yapılmaktadır.")
        self.assertContains(page, "Kayıtlar Ekim 2027’de tekrar açılacaktır.")
