from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.contrib.auth.models import AnonymousUser
from django.test import SimpleTestCase, RequestFactory, override_settings

from core import views


@override_settings(STRIPE_SECRET_KEY='sk_test_placeholder', TELEGRAM_BOT_TOKEN='', TELEGRAM_CHAT_ID='')
class CheckoutCompatibilityTests(SimpleTestCase):
    def request(self):
        request = RequestFactory().post('/')
        request.user = AnonymousUser()
        return request

    def test_memberships_use_dashboard_payment_methods(self):
        for plan in ('monthly', 'yearly'):
            with self.subTest(plan=plan), patch('stripe.checkout.Session.create') as create:
                create.return_value.url = 'https://checkout.stripe.com/session'
                response = views.create_membership_checkout(self.request(), plan)
                self.assertEqual(response.status_code, 302)
                self.assertNotIn('payment_method_types', create.call_args.kwargs)
                self.assertEqual(create.call_args.kwargs['mode'], 'subscription')

    def test_corporate_checkout_uses_dashboard_payment_methods(self):
        with patch('stripe.checkout.Session.create') as create:
            create.return_value.url = 'https://checkout.stripe.com/session'
            response = views.corporate_assurance_checkout(self.request())
        self.assertEqual(response.status_code, 302)
        self.assertNotIn('payment_method_types', create.call_args.kwargs)

    @override_settings(BOOTCAMP_ENROLLMENT_OPEN=True, STUDENT_LOGIN_ONLY=False, SITE_UPDATE_UNTIL=None)
    def test_legacy_bootcamp_uses_dashboard_payment_methods(self):
        product = SimpleNamespace(pk=7, title='Bootcamp', description='Training',
                                  currency='try', price=Decimal('100'))
        grant = Mock(pk='test-grant', product='bootcamp:7')
        with (
            patch('core.views.get_object_or_404', return_value=product),
            patch('core.views.BootcampInterest.objects.create'),
            patch('mobile_api.bootcamp_membership.prepare', return_value=grant) as prepare,
            patch('stripe.checkout.Session.create') as create,
        ):
            create.return_value.url = 'https://checkout.stripe.com/session'
            create.return_value.id = 'cs_test_bootcamp'
            response = views.bootcamp_checkout(self.request(), 'bootcamp')
        self.assertEqual(response.status_code, 302)
        self.assertNotIn('payment_method_types', create.call_args.kwargs)
        self.assertEqual(create.call_args.kwargs['line_items'][0]['price_data']['unit_amount'], 10000)
        self.assertEqual(create.call_args.kwargs['metadata']['bootcamp_checkout_id'], 'test-grant')
        prepare.assert_called_once_with('bootcamp:7', 10000, 'try')
        self.assertEqual(grant.checkout_session_id, 'cs_test_bootcamp')
        grant.save.assert_called_once_with(update_fields=['checkout_session_id'])
