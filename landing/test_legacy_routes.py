from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse


class LegacyPublicRoutesTests(TestCase):
    host = {"HTTP_HOST": "www.grcustasi.com"}

    def test_retired_services_and_payment_starts_are_gone(self):
        for path in ("/siberkobi-cip/", "/siberkobi-cip/test/", "/siberkobi-cip/talep/live/",
                     "/buzdolabi", "/buzdolabi/giris", "/buzdolabi/onay",
                     "/membership/checkout/monthly/", "/kurumsal/odeme/",
                     "/api/partnerlik/", "/api/kurumsal-talep/", "/api/business-network/cities/",
                     "/newsletter-lead/", "/api/assessment/", "/odeme/",
                     "/travelbootcamp/checkout", "/kamplar/cisa/checkout/"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path, **self.host).status_code, 410)
                self.assertEqual(self.client.post(path, **self.host).status_code, 410)

    def test_old_public_education_pages_use_new_showcase(self):
        for path in ("/cisa-egitimi/", "/bilgi-merkezi/cisa/", "/ucretsiz-araclar/",
                     "/travelbootcamp", "/mobil-bekleme-listesi/", "/kurumsal/"):
            response = self.client.get(path, **self.host)
            self.assertEqual(response.status_code, 301)
            self.assertTrue(response.url.startswith("/#"))

    def test_student_showcase_and_legal_pages_are_available(self):
        for path in ("/", "/login/", "/yasal/kvkk/", "/akademi-vitrin/katalog/"):
            self.assertEqual(self.client.get(path, **self.host).status_code, 200)
        self.assertEqual(self.client.get(reverse("dashboard_student"), **self.host).status_code, 302)
        self.assertNotContains(self.client.get("/sitemap.xml", **self.host), "travelbootcamp")

    @patch("stripe.checkout.Session.create")
    def test_public_mobile_payment_requires_a_verified_app_link(self, create):
        self.assertEqual(self.client.get("/mobiluygulama", **self.host).status_code, 302)
        self.assertEqual(self.client.post("/mobiluygulama/checkout", {"email": "example@example.test"}, **self.host).status_code, 410)
        self.assertEqual(self.client.get("/mobiluygulama/gizlilik", **self.host).status_code, 200)
        create.assert_not_called()
