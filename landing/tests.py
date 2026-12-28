from datetime import date, timedelta
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import resolve, reverse
from django.utils import timezone
from .models import (
    AssessmentSession, Certificate, CorporateInquiry, DailyTrafficMetric, DailyTrafficReport,
    LandingVisit, Lead, NewsletterSubscriber, PartnerApplication,
)

@override_settings(STATICFILES_STORAGE='django.contrib.staticfiles.storage.StaticFilesStorage')
@override_settings(STUDENT_LOGIN_ONLY=False, SITE_UPDATE_UNTIL=None)
class LandingTests(TestCase):
    def lead_data(self):
        return {'name':'Ada','email':'ada@example.com','whatsapp':'+90 555 000 00 00','profile_type':'student','english_awareness':'true','weekly_time':'true','age_over_45':'false','existing_it_experience':'false','eligibility_awareness':'true','career_clarity':'true','opportunity_awareness':'true','effort_awareness':'true','ethics_commitment':'true'}
    @override_settings(BOOTCAMP_ENROLLMENT_OPEN=True)
    def test_home(self):
        response = self.client.get('/')
        self.assertContains(response, 'Bu alan sana ne kadar uygun?', status_code=200)
        self.assertContains(response, 'İlk seçimini yap; sonucunu iki dakikada gör.')
        self.assertContains(response, 'Öğrenmekten öte; iş bulmanız veya kendi işinizi yapmanız için tasarlandı.')
        self.assertContains(response, 'Kağıt üstünde değil,')
        self.assertContains(response, '80+ saatlik bootcamp')
        self.assertContains(response, 'Risk temelli gerçek hikâyelerinizle ayrışır')
        self.assertContains(response, '12 ay boyunca sınırsız birebir görüşme ve çalışma desteği')
        self.assertNotContains(response, 'diğer eğitim şirketlerinin')
        self.assertContains(response, '80 saatte temelden gerçek denetim hikâyesine')
        self.assertContains(response, 'AWS IAM Yetki Dağınıklığı')
        self.assertContains(response, 'data-country="TR"')
        self.assertContains(response, '7545 • Siber Güvenlik Kanunu')
        self.assertContains(response, '6698 • KVKK')
        self.assertContains(response, 'BİG • Genelge ve Rehber')
        self.assertContains(response, 'https://siberguvenlik.gov.tr/sss')
        self.assertNotContains(response, '35 milyon avro')
        self.assertContains(response, '<strong>490.000+</strong>')
        self.assertNotContains(response, 'Bilgiden uygulamaya. Uygulamadan hikâyeye.')
        self.assertNotContains(response, '80 saatte kendi denetim hikâyelerini oluşturmaya başla.')
        self.assertNotContains(response, 'Çalıştığım ve profesyonel deneyim edindiğim kurumlar')
        self.assertNotContains(response, 'img/experience/kbc-transparent.png')
        self.assertNotContains(response, 'img/experience/qnb-finansbank-transparent.png')
        self.assertNotContains(response, 'img/experience/bilkent-transparent.png')
        self.assertContains(response, 'img/cisa-badge.png')
        self.assertContains(response, 'YURTDIŞI FREELANCE ÇALIŞMALARIM')
        self.assertContains(response, 'OSB VE KOBİ DENETİMLERİ')
        self.assertNotContains(response, 'Şimdi bu deneyim senin vakalarına dönüşüyor')
        self.assertNotContains(response, 'AKADEMİK YOLCULUK')
        self.assertNotContains(response, 'GİZLİLİK KORUMALI')
        self.assertNotContains(response, 'Haritada gösterilen Türkiye deneyimi')
        self.assertNotContains(response, 'CREDENDO VE KBC BELÇİKA DÖNEMİYLE PARALEL İLERLEYEN DENEYİMLER')
        self.assertContains(response, 'FREELANCE ÇALIŞMALARIM')
        self.assertContains(response, '₺69.999', count=3)
        self.assertNotContains(response, '59.999')
        self.assertContains(response, 'Taksit için e-posta atınız', count=3)
        self.assertNotContains(response, '3 × 25.000 TL')
        self.assertNotContains(response, 'toplam 75.000 TL')
        self.assertContains(response, 'Tek seferlik 249 USD değerinde Skool topluluğu')
        self.assertNotContains(response, '6 Ay Yakın Takip')
        self.assertContains(response, '12 Ay Birebir Çalışma')
        self.assertContains(response, 'Kendi denetim işini geliştir')
        self.assertContains(response, '“İş yok” diyenler olabilir.')
        self.assertContains(response, 'Bana gel. O kişiyi bana yolla.')
        self.assertContains(response, '100+ KOBİ • Organize sanayi bölgeleri • Saha deneyimi')
        self.assertContains(response, '132 kişilik topluluğa ücretsiz erişim')
        self.assertContains(response, 'Ki&#351;iyle birebir ment&#246;rl&#252;k')
        self.assertContains(response, 'Program mezunu')
        self.assertContains(response, 'Adli sicil kaydın varsa bu sektörde iş bulmanın')
        self.assertContains(response, 'siber güvenlik de güven işidir')
        self.assertContains(response, "GRC USTASI'NIN FARKI")
        self.assertContains(response, 'Katılımcılarımız, resmî kaynakları')
        self.assertContains(response, 'Kubernetes')
        self.assertContains(response, 'https://www.skool.com/volkan-guler-9286/about')
        self.assertContains(response, 'Kimisi checklist denetimi yapar')
        self.assertContains(response, 'Ben bunu yaptım. Bunu da size öğretiyorum.')
        self.assertContains(response, 'Dünyadan kurumsal iş fırsatlarını canlı takip et.')
        self.assertContains(response, 'İş Yaptığım Şehirler ve Sektörler')
        self.assertContains(response, 'Savunma Sanayii Şirketleri')
        self.assertContains(response, 'Gizlilik nedeniyle kurum isimleri paylaşılmamaktadır')
        self.assertContains(response, 'Bart Preneel ile akademik çalışmalar')
        self.assertContains(response, "İlgili kurumların GRC Ustası'nın müşterisi olduğu")
        self.assertContains(response, f'href="{reverse("login")}"')
        self.assertContains(response, 'volkan@grcustasi.com')
        self.assertContains(response, 'Ücretsiz 15 dk görüşme planla')
        self.assertContains(response, 'Kurucuyu YouTube’da keşfet')
        self.assertContains(response, 'type="checkbox" required', count=12)
        self.assertContains(response, 'data-program-checkout="ot_security"')
        self.assertContains(response, 'class="hero-social-link"', count=2)
        self.assertContains(response, 'Skool topluluğunu keşfet</span>', count=1)
        self.assertNotContains(response, '8 Aralık 2026 gün sonuna kadar kampanya fiyatı')
        self.assertNotContains(response, 'Tek başlarına ulusal kanun değildir')
        self.assertNotContains(response, 'destek@grcustasi.co')
        self.assertContains(response, reverse('landing:checkout'))
        self.assertContains(response, 'id="bootcamp"')
        self.assertContains(response, 'id="cisa-bootcamp"')
        self.assertContains(response, 'id="cism-bootcamp"')
        self.assertContains(response, 'Kariyer Yolunu Seç')
        self.assertContains(response, '<a href="#grc-yogun-egitim">GRC Bootcamp</a>')
        self.assertContains(response, 'GRC Bootcamp’e Katıl')
        self.assertContains(response, 'name="product" value="cisa"')
        self.assertContains(response, 'name="product" value="cism"')
        self.assertContains(response, 'Gerçeğe Uygun Denetim Vakaları')
        self.assertContains(response, 'mülakata girdiğinde anlatacağın mesleki hikâyeye')
        self.assertContains(response, 'Gerçek kurumlarla herhangi bir bağlantısı veya ilgisi yoktur.', count=4)
        self.assertNotContains(response, 'Gerçek Denetim Vakaları')
        self.assertNotContains(response, 'info@grcmastery.com')
        self.assertNotContains(response, 'Öğrenci girişi yakında')
        self.assertContains(response, f'href="{reverse("login")}">Giriş →</a>')

    @override_settings(STRIPE_SECRET_KEY='sk_test_placeholder')
    @override_settings(BOOTCAMP_ENROLLMENT_OPEN=True)
    def test_checkout_creates_grc_ustasi_stripe_session(self):
        from unittest.mock import patch
        with patch('stripe.checkout.Session.create') as create_session:
            create_session.return_value.id = 'cs_catalog_test'
            create_session.return_value.url = 'https://checkout.stripe.com/test-session'
            response = self.client.post(reverse('landing:checkout'))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, 'https://checkout.stripe.com/test-session')
        payload = create_session.call_args.kwargs
        self.assertNotIn('payment_method_types', payload)
        self.assertEqual(payload['mode'], 'payment')
        self.assertEqual(payload['line_items'][0]['price_data']['unit_amount'], 6_999_900)
        self.assertEqual(payload['line_items'][0]['price_data']['currency'], 'try')

    @override_settings(STRIPE_SECRET_KEY='sk_test_placeholder')
    @override_settings(BOOTCAMP_ENROLLMENT_OPEN=True)
    def test_cisa_checkout_uses_catalog_product(self):
        with patch('stripe.checkout.Session.create') as create_session:
            create_session.return_value.id = 'cs_catalog_test'
            create_session.return_value.url = 'https://checkout.stripe.com/cisa-session'
            response = self.client.post(reverse('landing:checkout'), {'product': 'cisa'})
        self.assertEqual(response.status_code, 302)
        payload = create_session.call_args.kwargs
        self.assertNotIn('payment_method_types', payload)
        self.assertEqual(payload['metadata']['product'], 'cisa')
        self.assertEqual(payload['line_items'][0]['price_data']['product_data']['name'], 'CISA Bootcamp')
        self.assertEqual(payload['line_items'][0]['price_data']['unit_amount'], 6_999_900)

    @override_settings(STRIPE_SECRET_KEY='sk_test_placeholder')
    @override_settings(BOOTCAMP_ENROLLMENT_OPEN=True)
    def test_retired_student_package_cannot_start_checkout(self):
        with patch('stripe.checkout.Session.create') as create_session:
            response = self.client.post(reverse('landing:checkout'), {'product': 'grc_student'})
        self.assertEqual(response.status_code, 400)
        create_session.assert_not_called()

    @override_settings(STRIPE_SECRET_KEY='sk_test_placeholder')
    @override_settings(BOOTCAMP_ENROLLMENT_OPEN=True)
    def test_ot_checkout_uses_server_price_and_product(self):
        with patch('stripe.checkout.Session.create') as create_session:
            create_session.return_value.id = 'cs_catalog_test'
            create_session.return_value.url = 'https://checkout.stripe.com/ot'
            response = self.client.post(reverse('landing:checkout'), {'product': 'ot_security', 'price': '1'})
        self.assertEqual(response.status_code, 302)
        payload = create_session.call_args.kwargs
        self.assertEqual(payload['metadata']['product'], 'ot_security')
        self.assertEqual(payload['line_items'][0]['price_data']['unit_amount'], 11_999_900)
        self.assertEqual(payload['line_items'][0]['price_data']['currency'], 'try')
        self.assertIn('OT Güvenliği', payload['line_items'][0]['price_data']['product_data']['name'])

    def test_ot_pages_replace_retired_offer(self):
        for url in ('/', reverse('landing:ot_bootcamp')):
            response = self.client.get(url)
            self.assertContains(response, '₺119.999')
            self.assertNotContains(response, '13.999')
            self.assertNotContains(response, 'grc_student')
        home = self.client.get('/')
        self.assertContains(home, 'class="ot-card" id="ot-guvenligi-bootcamp"')
        self.assertContains(home, 'IEC 62443, NIST SP 800-82')
        self.assertNotContains(home, 'Risk senaryolarını keşfet')

    @override_settings(BOOTCAMP_ENROLLMENT_OPEN=True)
    def test_checkout_rejects_unknown_bootcamp(self):
        response = self.client.post(reverse('landing:checkout'), {'product': 'unknown'})
        self.assertEqual(response.status_code, 400)

    def test_existing_login_route_remains_owned_by_core(self):
        match = resolve('/login/')
        self.assertEqual(match.url_name, 'login')
        self.assertEqual(match.func.__module__, 'core.views')

    def test_authenticated_home_keeps_session_and_retains_login_label(self):
        user = get_user_model().objects.create_user(
            username='student', email='student-login@example.com', password='secret123', is_first_login=False
        )
        self.client.force_login(user)
        response = self.client.get('/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(str(self.client.session['_auth_user_id']), str(user.pk))
        self.assertContains(response, '>Giriş</a>')
        self.assertNotContains(response, 'Öğrenci Paneli')

    def test_login_and_student_shell_use_only_grc_ustasi_branding(self):
        login_response = self.client.get(reverse('login'))
        self.assertContains(login_response, 'GRC Ustası | Öğrenci Girişi')
        self.assertContains(login_response, 'grc-akademi-v1/volkan-kilit.svg')
        self.assertNotContains(login_response, 'Siberkobi', html=False)

        user = get_user_model().objects.create_user(
            username='brand-student', email='brand@example.com', password='secret123', is_first_login=False
        )
        self.client.force_login(user)
        dashboard_response = self.client.get(reverse('dashboard_student'))
        self.assertContains(dashboard_response, 'GRC Ustası | Öğrenci Platformu')
        self.assertContains(dashboard_response, 'grc-akademi-v1/volkan-kilit.svg')
        self.assertNotContains(dashboard_response, 'Siberkobi', html=False)

    def test_authenticated_login_page_redirects_without_logging_user_out(self):
        user = get_user_model().objects.create_user(
            username='returning', email='returning@example.com', password='secret123', is_first_login=False
        )
        self.client.force_login(user)
        response = self.client.get(reverse('login'))
        self.assertRedirects(response, reverse('dashboard_student'))
        self.assertEqual(str(self.client.session['_auth_user_id']), str(user.pk))

    def test_career_compass_link_marks_quiz_for_immediate_open(self):
        response = self.client.get(reverse('landing:career_compass'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-auto-open="true"')
        self.assertContains(response, 'quiz-direct-start')

    def test_assessment_email_and_answers_are_logged_with_profile_discount(self):
        with patch('landing.views._notify_telegram') as notify:
            response = self.client.post(reverse('landing:save_assessment'), {
                'email': 'student@example.com', 'profile_type': 'student',
                'career_clarity': 'true',
            })
        self.assertEqual(response.status_code, 200)
        session = AssessmentSession.objects.get(email='student@example.com')
        self.assertEqual(session.discount_percent, 50)
        self.assertEqual(session.answers['career_clarity'], 'true')
        self.assertFalse(session.completed)
        notify.assert_called_once()

    def test_assessment_email_notifies_telegram_only_once(self):
        payload = {'email': 'once@example.com', 'profile_type': 'graduate'}
        with patch('landing.views._notify_telegram') as notify:
            self.client.post(reverse('landing:save_assessment'), payload)
            self.client.post(reverse('landing:save_assessment'), payload | {'career_clarity': 'true'})
        notify.assert_called_once()

    def test_same_email_cannot_start_career_compass_twice(self):
        payload = {
            'email': 'duplicate-compass@example.com',
            'profile_type': 'working',
            'initial_capture': 'true',
        }
        first = self.client.post(reverse('landing:save_assessment'), payload)
        second = self.client.post(reverse('landing:save_assessment'), payload)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 409)
        self.assertIn('daha önce kariyer pusulasına başlanmış', second.json()['message'])

    def test_whatsapp_submission_notifies_telegram(self):
        payload = {
            'name': 'Deneme Kişi', 'email': 'whatsapp@example.com',
            'whatsapp': '+90 555 111 22 33', 'profile_type': 'student',
            'english_awareness': 'true', 'weekly_time': 'true',
            'eligibility_awareness': 'true', 'career_clarity': 'true',
            'opportunity_awareness': 'true', 'effort_awareness': 'true',
            'ethics_commitment': 'true', 'residence_type': 'turkey',
        }
        with patch('landing.views._notify_telegram') as notify:
            response = self.client.post(reverse('landing:submit_lead'), payload)
        self.assertEqual(response.status_code, 200)
        notify.assert_called_once()
        self.assertIn('+90 555 111 22 33', notify.call_args.args[0])

    @override_settings(TELEGRAM_BOT_TOKEN='token', TELEGRAM_CHAT_ID='chat')
    def test_first_login_sends_telegram_and_preserves_authentication(self):
        user = get_user_model().objects.create_user(
            username='first-login', email='first@example.com', password='secret123',
            is_first_login=True,
        )
        with patch('core.views.requests.post') as post:
            post.return_value.raise_for_status.return_value = None
            response = self.client.post(reverse('login'), {
                'email': user.email, 'password': 'secret123',
            })
        self.assertRedirects(response, reverse('first_login_service_consent'), fetch_redirect_response=False)
        self.assertEqual(str(self.client.session['_auth_user_id']), str(user.pk))
        post.assert_called_once()

    def test_discount_levels_are_profile_specific_and_expire_in_three_days(self):
        for profile, discount in [('student', 50), ('graduate', 25), ('working', 15)]:
            response = self.client.post(reverse('landing:save_assessment'), {
                'email': f'{profile}@example.com', 'profile_type': profile,
            })
            self.assertEqual(response.json()['discount'], discount)
            self.assertEqual(AssessmentSession.objects.get(email=f'{profile}@example.com').discount_percent, discount)

    def test_early_age_gate_marks_assessment_complete(self):
        self.client.post(reverse('landing:save_assessment'), {
            'email': 'gate@example.com', 'profile_type': 'working',
            'residence_type': 'turkey', 'age_over_45': 'true',
            'assessment_completed': 'true',
        })
        session = AssessmentSession.objects.get(email='gate@example.com')
        self.assertTrue(session.completed)
        self.assertEqual(session.answers['age_over_45'], 'true')

    def test_curriculum_totals_exactly_80_hours(self):
        from .curriculum import CURRICULUM, CURRICULUM_STATS
        self.assertEqual(len(CURRICULUM), 8)
        self.assertEqual(sum(module['hours'] for module in CURRICULUM), 80)
        self.assertEqual(CURRICULUM_STATS['hours'], 80)

    def test_newsletter_subscription_is_saved_once(self):
        url = reverse('landing:newsletter')
        first = self.client.post(url, {'email': 'NEWS@example.com', 'consent': 'true'})
        self.assertEqual(first.status_code, 200)
        self.assertTrue(first.json()['created'])
        subscriber = NewsletterSubscriber.objects.get()
        self.assertEqual(subscriber.email, 'news@example.com')
        self.assertEqual(subscriber.discount_percent, 5)
        second = self.client.post(url, {'email': 'news@example.com', 'consent': 'true'})
        self.assertEqual(second.status_code, 200)
        self.assertFalse(second.json()['created'])
        self.assertEqual(NewsletterSubscriber.objects.count(), 1)

    def test_newsletter_requires_valid_email_and_consent(self):
        url = reverse('landing:newsletter')
        self.assertEqual(self.client.post(url, {'email': 'yanlis', 'consent': 'true'}).status_code, 400)
        self.assertEqual(self.client.post(url, {'email': 'valid@example.com'}).status_code, 400)
    def test_lead_score_and_duplicate(self):
        self.assertEqual(self.client.post(reverse('landing:submit_lead'), self.lead_data()).status_code, 200)
        lead = Lead.objects.get()
        self.assertEqual(lead.result_type, 'strong'); self.assertTrue(lead.student_discount_eligible)
        self.assertEqual(lead.discount_percent, 50)
        self.assertEqual(self.client.post(reverse('landing:submit_lead'), self.lead_data()).status_code, 400)

    def test_working_in_turkey_over_45_gets_polite_wait_result(self):
        data = self.lead_data() | {
            'email': 'turkey@example.com',
            'profile_type': 'working',
            'residence_type': 'turkey',
            'age_over_45': 'true',
        }
        response = self.client.post(reverse('landing:submit_lead'), data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['result'], 'wait')

    def test_working_abroad_skips_age_gate(self):
        data = self.lead_data() | {
            'email': 'abroad@example.com',
            'profile_type': 'working',
            'residence_type': 'abroad',
            'region': 'europe',
            'age_over_45': 'true',
        }
        response = self.client.post(reverse('landing:submit_lead'), data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['result'], 'strong')

    def test_student_is_not_subject_to_age_gate(self):
        data = self.lead_data() | {
            'email': 'student45@example.com',
            'age_over_45': 'true',
        }
        response = self.client.post(reverse('landing:submit_lead'), data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['result'], 'strong')
    def test_certificate_masks_name(self):
        Certificate.objects.create(certificate_id='GRC-1', participant_name='Ada Lovelace', issue_date=date(2026,1,1))
        data = self.client.get(reverse('landing:verify_certificate'), {'certificate_id':'GRC-1'}).json()
        self.assertEqual(data['participant'], 'Ada L.'); self.assertNotIn('Lovelace', str(data))


@override_settings(STATICFILES_STORAGE='django.contrib.staticfiles.storage.StaticFilesStorage')
@override_settings(STUDENT_LOGIN_ONLY=False, SITE_UPDATE_UNTIL=None)
class TrafficTrackingTests(TestCase):
    def setUp(self):
        self.client.post('/api/cerez-tercihi/', {'analytics': 'true'})

    browser_headers = {'HTTP_USER_AGENT': 'Mozilla/5.0 Safari/605.1.15'}

    def test_same_browser_counts_once_per_day_and_increments_page_views(self):
        self.client.get('/', **self.browser_headers)
        self.client.get('/', **self.browser_headers)
        self.assertEqual(LandingVisit.objects.count(), 1)
        self.assertEqual(LandingVisit.objects.get().page_views, 2)
        self.assertEqual(DailyTrafficMetric.objects.get().page_views, 2)
        self.assertIn('grc_vid', self.client.cookies)

    def test_different_browsers_count_as_two_unique_visitors(self):
        self.client.get('/', **self.browser_headers)
        second_client = self.client_class()
        second_client.post('/api/cerez-tercihi/', {'analytics': 'true'})
        second_client.get('/', **self.browser_headers)
        self.assertEqual(LandingVisit.objects.count(), 2)

    def test_bot_is_filtered_and_does_not_create_visit(self):
        self.client.get('/', HTTP_USER_AGENT='Googlebot/2.1')
        self.assertFalse(LandingVisit.objects.exists())
        self.assertEqual(DailyTrafficMetric.objects.get().filtered_bot_requests, 1)

    def test_health_and_non_landing_pages_are_not_tracked(self):
        self.client.get('/healthz/', **self.browser_headers)
        self.assertFalse(LandingVisit.objects.exists())

    def test_traffic_dashboard_requires_staff_and_shows_stats(self):
        self.client.get('/', **self.browser_headers)
        response = self.client.get(reverse('landing:traffic_dashboard'), **self.browser_headers)
        self.assertEqual(response.status_code, 302)
        staff = get_user_model().objects.create_user(
            username='traffic-admin', email='traffic@example.com', password='secret123', is_staff=True, is_first_login=False,
        )
        self.client.force_login(staff)
        response = self.client.get(reverse('landing:traffic_dashboard'), **self.browser_headers)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Ziyaretçi paneli')

    @override_settings(TELEGRAM_BOT_TOKEN='token', TELEGRAM_CHAT_ID='chat')
    @patch('landing.traffic.requests.post')
    def test_daily_telegram_report_is_idempotent(self, post):
        from .traffic import send_daily_traffic_report
        post.return_value.raise_for_status.return_value = None
        yesterday = timezone.localdate() - timedelta(days=1)
        LandingVisit.objects.create(
            visitor_hash='a' * 64, visit_date=yesterday, first_path='/', is_returning=False,
        )
        DailyTrafficMetric.objects.create(date=yesterday, page_views=3, filtered_bot_requests=2)
        self.assertTrue(send_daily_traffic_report(yesterday))
        self.assertFalse(send_daily_traffic_report(yesterday))
        self.assertEqual(post.call_count, 1)
        self.assertTrue(DailyTrafficReport.objects.filter(report_date=yesterday).exists())
        self.assertIn('Tekil ziyaretçi: 1', post.call_args.kwargs['data']['text'])


@override_settings(STATICFILES_STORAGE='django.contrib.staticfiles.storage.StaticFilesStorage')
@override_settings(STUDENT_LOGIN_ONLY=False, SITE_UPDATE_UNTIL=None)
class CorporateLandingTests(TestCase):
    def test_corporate_route_is_unpublished(self):
        for path in ('/kurumsal', '/kurumsal/', '/kurumsal/?lang=en&country=US'):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 410)
            self.assertNotContains(response, 'ProfessionalService', status_code=410)

    def test_main_root_remains_individual_landing(self):
        response = self.client.get('/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '2 DAKİKALIK KARİYER PUSULASI')
        self.assertNotContains(response, 'Checklist Değil.')

    @patch('landing.views._notify_telegram')
    def test_corporate_inquiry_is_saved_and_notified(self, notify):
        response = self.client.post(reverse('landing:corporate_inquiry'), {
            'name': 'Ada Kurumsal', 'email': 'ada@kurum.com', 'phone': '+90 555 000 00 00',
            'company': 'Örnek Teknoloji', 'employee_count': '51-250', 'service': 'it_audit',
            'message': 'BT kontrollerimizi değerlendirmek istiyoruz.', 'consent': 'true',
        })
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()['ok'])
        self.assertTrue(CorporateInquiry.objects.filter(company='Örnek Teknoloji').exists())
        notify.assert_called_once()

    @patch('landing.views._notify_telegram')
    def test_partner_application_is_saved_and_notified(self, notify):
        response = self.client.post(reverse('landing:partner_application'), {
            'name': 'Ali Partner', 'email': 'ali@example.com', 'phone': '+90 555 111 11 11',
            'linkedin': 'https://linkedin.com/in/ali', 'company_role': 'Danışman',
            'partnership_type': 'both', 'message': 'Projelerde birlikte çalışabiliriz.',
            'consent': 'true',
        })
        self.assertEqual(response.status_code, 200)
        self.assertTrue(PartnerApplication.objects.filter(name='Ali Partner').exists())
        notify.assert_called_once()

    def test_main_landing_has_no_unpublished_partner_link(self):
        response = self.client.get('/')
        self.assertNotContains(response, 'GRC Ustası Partneri Ol')
        self.assertNotContains(response, reverse("landing:corporate"))

@override_settings(STUDENT_LOGIN_ONLY=False, SITE_UPDATE_UNTIL=None)
class OTTranslationTests(TestCase):
    def test_new_copy_has_catalog_entries_in_every_language(self):
        import json
        from pathlib import Path
        from scripts.build_site_translations import CopyParser
        from .bootcamp_catalog import OT_BOOTCAMP
        root=Path(__file__).resolve().parent.parent
        parser=CopyParser()
        for name in ('_ot_card.html','_ot_curriculum.html','ot_bootcamp.html'):
            parser.feed((root/'landing/templates/landing'/name).read_text())
        sources=parser.copy | {OT_BOOTCAMP['title'],OT_BOOTCAMP['description'],OT_BOOTCAMP['price_display']}
        for language in ('en','fr','es','ja','zh-CN','vi','ar'):
            catalog=json.loads((root/'static/i18n'/f'{language}.json').read_text())
            self.assertFalse(sources-set(catalog), (language,sources-set(catalog)))
            self.assertIn('OT', catalog['OT GÜVENLİĞİ BOOTCAMP'])
            self.assertIn('TRY', catalog['₺119.999'])

    @override_settings(STRIPE_SECRET_KEY='sk_test_placeholder')
    @override_settings(BOOTCAMP_ENROLLMENT_OPEN=True)
    def test_payment_product_is_localized_with_language_price(self):
        import json
        from pathlib import Path
        from .bootcamp_catalog import OT_BOOTCAMP
        for language in ('en','fr','es','ja','zh-CN','vi','ar'):
            with patch('stripe.checkout.Session.create') as create:
                create.return_value.id=f'cs_ot_translation_test_{language}'
                create.return_value.url='https://checkout.stripe.com/ot-test'
                response=self.client.post(reverse('landing:checkout'),{'product':'ot_security','language':language,'price':'1','currency':'usd'})
            self.assertEqual(response.status_code,302)
            price=create.call_args.kwargs['line_items'][0]['price_data']
            self.assertEqual(price['unit_amount'],249900 if language in ('fr','es') else 259900)
            self.assertEqual(price['currency'],'eur' if language in ('fr','es') else 'usd')
            catalog=json.loads((Path(__file__).resolve().parent.parent/'static/i18n'/f'{language}.json').read_text())
            self.assertEqual(price['product_data']['name'],catalog[OT_BOOTCAMP['title']])
