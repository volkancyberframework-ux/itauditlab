from datetime import date
from unittest.mock import patch

from django.test import TestCase, override_settings

from .academy import PROGRAMS


@override_settings(ACADEMY_MAINTENANCE=True, SITE_UPDATE_UNTIL=date(2027, 1, 1),
                   STATICFILES_STORAGE="django.contrib.staticfiles.storage.StaticFilesStorage")
@patch("landing.enrollment.timezone.localdate", return_value=date(2026, 12, 21))
class AcademyMaintenanceTests(TestCase):
    host = {"HTTP_HOST": "www.grcustasi.com"}

    def test_only_bootcamps_visible_and_login_available(self, localdate):
        page = self.client.get("/", **self.host)
        self.assertContains(page, 'class="maintenance-bootcamp"', count=8)
        self.assertContains(page, 'class="maintenance-other" aria-hidden="true" inert')
        self.assertContains(page, "Güncelleme yapılmaktadır.")
        self.assertContains(page, 'href="/login/"')
        self.assertNotContains(page, 'grc-akademi-v1/academy.js')
        self.assertEqual(self.client.get("/login/", **self.host).status_code, 200)
        catalog = self.client.get("/akademi-vitrin/katalog/", **self.host).json()
        self.assertEqual(catalog["mode"], "maintenance")
        self.assertEqual(len(catalog["programs"]), 8)
        self.assertNotIn("kilit", catalog)
        for program in PROGRAMS:
            if program["bootcamp"]:
                self.assertContains(page, program["name"])
        for path in ("/akademi-vitrin/bekleme/", "/akademi-vitrin/dogrula/"):
            self.assertEqual(self.client.post(path, {}, **self.host).status_code, 503)

    @override_settings(ACADEMY_MAINTENANCE=False)
    def test_restore_switch(self, localdate):
        page = self.client.get("/", **self.host)
        self.assertNotContains(page, "academy-maintenance")
        self.assertContains(page, "grc-akademi-v1/academy.js")
        self.assertEqual(self.client.get("/akademi-vitrin/katalog/", **self.host).json()["mode"], "showcase")
