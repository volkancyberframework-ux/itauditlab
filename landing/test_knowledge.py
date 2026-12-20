from io import StringIO
from unittest.mock import patch
from xml.etree import ElementTree

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from landing.knowledge.views import CATEGORIES, TOOLS, article_path, load
from mobile_api.models import BootcampMobileGrant


@override_settings(STUDENT_LOGIN_ONLY=False, SITE_UPDATE_UNTIL=None)
class KnowledgeTests(TestCase):
    def test_drafts_never_appear_in_public_pages_or_sitemap(self):
        drafts = load('articles')
        self.assertEqual(len(drafts), 20)
        self.assertEqual(len({item['slug'] for item in drafts}), 20)
        with patch('landing.knowledge.views.articles', return_value=[]):
            self.assert_draft_routes(drafts)

    def assert_draft_routes(self, drafts):
        tree = ElementTree.fromstring(self.client.get('/sitemap.xml').content)
        paths = {entry.text for entry in tree.iter('{http://www.sitemaps.org/schemas/sitemap/0.9}loc')}
        self.assertIn('https://www.grcustasi.com/', paths)
        for category in CATEGORIES:
            response = self.client.get(reverse('landing:knowledge_category', args=[category]))
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response['X-Robots-Tag'], 'noindex')
        for draft in drafts:
            url = article_path(draft)
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertNotIn('https://www.grcustasi.com' + url, paths)

    def test_release_articles_and_categories_are_in_sitemap(self):
        rows = load('articles')
        sitemap = self.client.get('/sitemap.xml')
        for article in rows:
            if article['status'] != 'published':
                continue
            url = article_path(article)
            response = self.client.get(url)
            self.assertContains(response, '<h1>', count=1)
            self.assertContains(sitemap, f'<loc>https://www.grcustasi.com{url}</loc>', count=1)
        for category in {row['category'] for row in rows if row['status'] == 'published'}:
            url = reverse('landing:knowledge_category', args=[category])
            self.assertNotIn('X-Robots-Tag', self.client.get(url))
            self.assertContains(sitemap, f'<loc>https://www.grcustasi.com{url}</loc>', count=1)

    def test_approved_article_has_rendered_content_canonical_and_schema(self):
        article = load('articles')[0]
        url = article_path(article)
        with patch('landing.knowledge.views.articles', return_value=[article]):
            response = self.client.get(url, {'utm_source': 'newsletter'})
            self.assertContains(response, article['sections'][0]['paragraphs'][0])
            self.assertContains(response, f'rel="canonical" href="https://www.grcustasi.com{url}"', count=1)
            self.assertContains(response, '"@type": "Article"')
            self.assertContains(self.client.get('/sitemap.xml'), url)

    @override_settings(GA4_MEASUREMENT_ID='G-TEST000', GOOGLE_SITE_VERIFICATION='test-token')
    def test_tools_and_measurement_require_real_consent(self):
        for slug, (title, _) in TOOLS.items():
            response = self.client.get(reverse('landing:knowledge_tool', args=[slug]))
            self.assertContains(response, title)
            self.assertContains(response, 'data-analytics-consent="false"')
            self.assertNotContains(response, 'googletagmanager.com')
        self.client.post(reverse('landing:cookie_consent'), {'analytics': 'true'})
        response = self.client.get('/')
        self.assertContains(response, 'data-analytics-consent="true"')
        self.assertContains(response, 'name="google-site-verification" content="test-token"')
        self.client.post(reverse('landing:cookie_consent'), {'analytics': 'false'})
        self.assertContains(self.client.get('/'), 'data-analytics-consent="false"')

    @override_settings(BOOTCAMP_ENROLLMENT_OPEN=True)
    def test_cisa_course_is_discoverable_and_uses_existing_checkout(self):
        url = reverse('landing:knowledge_cisa_course')
        canonical = 'https://www.grcustasi.com' + url
        response = self.client.get(url, {'utm_source': 'test'})
        self.assertContains(response, f'rel="canonical" href="{canonical}"', count=1)
        self.assertContains(response, '"@type": "Course"')
        self.assertNotContains(response, 'site-jurisdiction.js')
        self.assertNotIn('X-Robots-Tag', response)
        self.assertContains(response, f'action="{reverse("landing:checkout")}"')
        self.assertContains(response, 'name="product" value="cisa"')
        self.assertContains(response, 'type="checkbox" required', count=3)
        for source in (
            reverse('landing:knowledge_article', args=['cisa', 'cisa-calisma-plani']),
            reverse('landing:knowledge_tool', args=['cisa-testi']),
        ):
            self.assertContains(self.client.get(source), f'href="{url}"')
        self.assertContains(self.client.get('/sitemap.xml'), f'<loc>{canonical}</loc>', count=1)

    @override_settings(BOOTCAMP_ENROLLMENT_OPEN=True)
    def test_education_pages_are_indexable_and_linked_from_resources(self):
        courses = (
            ('knowledge_it_audit_course', 'cisa', 'it-audit', 'denetim-plani', 'denetci-degerlendirmesi'),
            ('knowledge_grc_course', 'grc_ustasi_80_saat', 'grc', 'grc-nedir', 'grc-kariyer-testi'),
            ('knowledge_cism_course', 'cism', 'cism', 'cism-calisma', 'cism-testi'),
            ('ot_bootcamp', 'ot_security', 'ot-security', 'ot-envanteri', 'soru-bankasi'),
        )
        sitemap = self.client.get('/sitemap.xml')
        for route, product, category, article, tool in courses:
            with self.subTest(route=route):
                path = reverse(f'landing:{route}')
                canonical = f'https://www.grcustasi.com{path}'
                response = self.client.get(path, {'utm_source': 'test'})
                self.assertContains(response, f'rel="canonical" href="{canonical}"', count=1)
                self.assertContains(response, '"@type": "Course"')
                self.assertNotIn('X-Robots-Tag', response)
                self.assertContains(response, f'action="{reverse("landing:checkout")}"')
                self.assertContains(response, f'name="product" value="{product}"')
                self.assertContains(response, 'type="checkbox" required', count=3)
                self.assertContains(sitemap, f'<loc>{canonical}</loc>', count=1)
                for source in (
                    reverse('landing:knowledge_article', args=[category, article]),
                    reverse('landing:knowledge_tool', args=[tool]),
                ):
                    self.assertContains(self.client.get(source), f'href="{path}"')

    def test_sales_report_includes_only_verified_live_records(self):
        stamp = timezone.now()
        day = timezone.localdate(stamp).isoformat()
        for suffix, fulfilled in [('live_paid', stamp), ('test_paid', stamp), ('live_pending', None)]:
            BootcampMobileGrant.objects.create(
                product='cisa', amount_minor=100, currency='try', fulfilled_at=fulfilled,
                payment_intent_id='pi_' + suffix if fulfilled else None,
                checkout_session_id='cs_' + suffix,
            )
        output = StringIO()
        call_command('grc_verified_sales', '--start', day, '--end', day, stdout=output)
        self.assertIn(f'{day},cisa,1', output.getvalue())
        self.assertNotIn('cs_', output.getvalue())
