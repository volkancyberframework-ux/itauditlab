from django.test import TestCase, override_settings
from django.template.loader import render_to_string
from .models import AcademyOffer

@override_settings(STATICFILES_STORAGE='django.contrib.staticfiles.storage.StaticFilesStorage')
class ControlsTest(TestCase):
    def test_controls(self):
        host = {'HTTP_HOST':'www.grcustasi.com'}
        AcademyOffer.objects.update(maintenance=True,popup_enabled=True,popup_text='<test>')
        page = self.client.get('/',**host)
        self.assertContains(page,'id="capacity"')
        self.assertContains(page,'&lt;test&gt;')
        self.assertContains(page,'/login/')
        AcademyOffer.objects.update(maintenance=False,popup_enabled=False,price_visible=False,ai_enabled=False)
        page = self.client.get('/',**host)
        self.assertNotContains(page,'id="capacity"')
        self.assertContains(page,'academy.js')
        data = self.client.get('/akademi-vitrin/katalog/',**host).json()
        self.assertIsNone(data['amount'])
        self.assertIsNone(data['renewal'])
        self.assertFalse(data['aiEnabled'])
        self.assertNotIn('Yakında',render_to_string('lesson-tools.html',{'buddy_enabled':False}))
        self.assertIn('Yakında',render_to_string('lesson-tools.html',{'buddy_enabled':True}))

    def test_admin_switch(self):
        from django.contrib.auth import get_user_model
        from django.urls import reverse
        host={'HTTP_HOST':'www.grcustasi.com'}
        user=get_user_model().objects.create_superuser(username='adminctrl',email='admin@example.com',password='local-fixture-only',is_first_login=False)
        self.client.force_login(user)
        url=reverse('admin:academy_maintenance')
        AcademyOffer.objects.update(maintenance=True)
        self.assertContains(self.client.get(reverse('admin:index'),**host),'Bakımı kaldır')
        self.assertEqual(self.client.get(url,**host).status_code,405)
        for mode in ['off','off','on']:
            self.assertEqual(self.client.post(url,{'mode':mode},**host).status_code,302)
            self.assertEqual(AcademyOffer.objects.first().maintenance,mode=='on')
            self.assertContains(self.client.get('/',**host),'maintenance-bootcamp' if mode=='on' else 'academy.js')
