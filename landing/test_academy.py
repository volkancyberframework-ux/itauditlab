import re
from datetime import timedelta

from django.core import mail
from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from .models import AcademyOffer, KilitChallenge


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
                   STATICFILES_STORAGE='django.contrib.staticfiles.storage.StaticFilesStorage')
class AcademyTests(TestCase):
    def setUp(self):
        self.host = {'HTTP_HOST': 'www.grcustasi.com', 'secure': True}
        self.client = Client(enforce_csrf_checks=True)
        self.index = self.client.get('/', **self.host)
        self.headers = dict(self.host, HTTP_X_CSRFTOKEN=self.client.cookies['csrftoken'].value,
                            HTTP_REFERER='https://www.grcustasi.com/')
        self.email = 'guest@example.org'
        self.endpoint = '/akademi-vitrin/dogrula/'

    def post(self, action='send', code='', client=None):
        return (client or self.client).post(self.endpoint, {'action': action, 'email': self.email, 'code': code},
                                            content_type='application/json', **self.headers)

    def catalog(self):
        return self.client.get('/akademi-vitrin/katalog/', **self.host).json()

    def send(self):
        self.assertEqual(self.post().json(), {'sent': True})
        return re.search(r'\d{6}', mail.outbox[-1].body)[0]

    def test_landing(self):
        self.assertContains(self.index, 'https://www.grcustasi.com/login/', count=2)
        self.assertContains(self.index, 'skool.com/volkan-guler-9286/about')
        self.assertContains(self.index, 'youtube.com/channel/UCki5h5npPunCWXENktDcNBA')
        self.assertNotContains(self.index, 'site-update-overlay')
        self.assertEqual(self.client.get('/login/', **self.host).status_code, 200)
        data = self.catalog()
        self.assertEqual((data['amount'], data['renewal']), (179900, 53970))
        self.assertEqual(len(data['programs']), 24)
        self.assertEqual(sum(p['bootcamp'] for p in data['programs']), 8)
        self.assertTrue(all(l['locked'] for p in data['programs'] for l in p['lessons']))

    def test_home_with_existing_student_session(self):
        from core.models import ContactChangeNotice
        from django.urls import reverse
        user = get_user_model().objects.create_user(
            'existing', email='existing@example.test', is_first_login=False, is_turkish=True)
        ContactChangeNotice.objects.create(user=user, whatsapp_acknowledged_at=timezone.now())
        self.client.force_login(user)
        self.assertContains(self.client.get('/', **self.host), 'grc-akademi-v1')
        self.assertRedirects(self.client.get('/login/', **self.host),
                             reverse('dashboard_student'), fetch_redirect_response=False)

    def test_guest_verification(self):
        count = get_user_model().objects.count()
        self.assertIsNone(self.catalog()['kilit'])
        self.assertEqual(self.client.post(self.endpoint, {}, **self.host).status_code, 403)
        code = self.send()
        self.assertEqual(self.post().status_code, 429)
        self.assertEqual(self.post('check', str((int(code)+1)%1000000).zfill(6)).status_code, 400)
        self.assertIsNone(self.catalog()['kilit'])
        self.assertTrue(self.post('check', code).json()['verified'])
        self.assertEqual(self.catalog()['kilit'], {'discount': 161910, 'url': ''})
        self.assertFalse(self.catalog()['access'])
        self.assertEqual(get_user_model().objects.count(), count)
        self.assertEqual(self.post('check', code).status_code, 400)
        AcademyOffer.objects.update(first_year_usd=2000, discount_url='https://example.org/reduced')
        self.assertEqual(self.catalog()['kilit'], {'discount': 180000, 'url': 'https://example.org/reduced'})
        self.assertIsNone(Client().get('/akademi-vitrin/katalog/', **self.host).json()['kilit'])

    def test_expiry(self):
        code = self.send()
        KilitChallenge.objects.update(sent_at=timezone.now()-timedelta(minutes=11))
        self.assertEqual(self.post('check', code).status_code, 400)
        self.assertIsNone(self.catalog()['kilit'])

    def test_attempts(self):
        code = self.send()
        for i in range(5):
            self.assertEqual(self.post('check', str((int(code)+1)%1000000).zfill(6)).status_code, 400)
        self.assertEqual(self.post('check', code).status_code, 400)
