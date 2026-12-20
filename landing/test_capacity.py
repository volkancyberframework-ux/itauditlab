from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from mobile_api.models import BootcampMobileGrant


@override_settings(
    BOOTCAMP_ENROLLMENT_OPEN=False,
    STRIPE_SECRET_KEY="sk_test_placeholder",
    TRAVEL_BOOTCAMP_PAYMENT_LINK="https://example.test/old-payment",
    STATICFILES_STORAGE="django.contrib.staticfiles.storage.StaticFilesStorage",
)
@override_settings(STUDENT_LOGIN_ONLY=False, SITE_UPDATE_UNTIL=None)
class CapacityTests(TestCase):
    def test_public_program_pages(self):
        for url in ("/", "/ot-guvenligi-bootcamp/", "/grc-egitimi/", "/cisa-egitimi/",
                    "/bt-denetimi-egitimi/", "/cism-egitimi/", "/travelbootcamp", "/travelbootcamp/", "/kamplar/"):
            with self.subTest(url=url):
                page = self.client.get(url)
                self.assertContains(page, 'id="bootcamp-capacity"', count=1)
                self.assertContains(page, "Kayıtlar Ekim 2027’de tekrar açılacaktır.")
                for text in ('data-program-checkout', 'action="/odeme/', 'class="tb-button tb-direct-checkout"',
                             'old-payment', 'Taksit için e-posta', 'career-program-modal', 'bootcampDiscountModal'):
                    self.assertNotContains(page, text)
        self.assertContains(self.client.get("/"), 'class="capacity-status"', count=4)
        self.assertContains(self.client.get("/?lang=en"), 'Registration will reopen in October 2027.')
        self.assertNotContains(self.client.get("/kariyer-pusulasi/"), 'id="bootcamp-capacity"')

    @patch("stripe.checkout.Session.create")
    def test_direct_checkout_fails_before_payment_or_side_effects(self, create):
        count = BootcampMobileGrant.objects.count()
        for product in ("", "grc_ustasi_80_saat", "cisa", "cism", "ot_security"):
            with self.subTest(product=product):
                response = self.client.post(reverse("landing:checkout"), {"product": product})
                self.assertEqual(response.status_code, 409)
                self.assertEqual(response.json()["code"], "bootcamp_full")
        self.assertEqual(self.client.post("/kamplar/test/checkout/").status_code, 409)
        for method in (self.client.get, self.client.post):
            response = method(reverse("landing:travel_checkout"))
            self.assertEqual(response.status_code, 409)
            self.assertNotIn("Location", response)
        create.assert_not_called()
        self.assertEqual(BootcampMobileGrant.objects.count(), count)

    @override_settings(BOOTCAMP_ENROLLMENT_OPEN=True)
    def test_reopening_restores_forms_and_removes_notice(self):
        page = self.client.get("/")
        self.assertNotContains(page, "bootcamp-capacity")
        self.assertContains(page, "data-program-checkout=", count=4)
