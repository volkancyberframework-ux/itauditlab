from django.core.validators import MaxValueValidator, MinValueValidator, URLValidator
from django.db import models


class LandingVisit(models.Model):
    visitor_hash = models.CharField('Anonim ziyaretçi özeti', max_length=64, db_index=True)
    visit_date = models.DateField('Ziyaret günü', db_index=True)
    first_path = models.CharField('İlk sayfa', max_length=255, default='/')
    page_views = models.PositiveIntegerField('Sayfa görüntüleme', default=1)
    is_returning = models.BooleanField('Geri dönen ziyaretçi', default=False)
    first_seen = models.DateTimeField('İlk görülme', auto_now_add=True)
    last_seen = models.DateTimeField('Son görülme', auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=('visitor_hash', 'visit_date'),
                name='unique_landing_visitor_per_day',
            ),
        ]
        ordering = ('-visit_date', '-last_seen')
        verbose_name = 'Günlük tekil ziyaretçi'
        verbose_name_plural = 'Günlük tekil ziyaretçiler'

    def __str__(self):
        return f'{self.visit_date} — {self.visitor_hash[:10]}'


class DailyTrafficMetric(models.Model):
    date = models.DateField('Gün', unique=True)
    page_views = models.PositiveIntegerField('Sayfa görüntüleme', default=0)
    filtered_bot_requests = models.PositiveIntegerField('Filtrelenen bot isteği', default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('-date',)
        verbose_name = 'Günlük trafik özeti'
        verbose_name_plural = 'Günlük trafik özetleri'

    def __str__(self):
        return str(self.date)


class DailyTrafficReport(models.Model):
    report_date = models.DateField('Rapor günü', unique=True)
    sent_at = models.DateTimeField('Gönderilme zamanı', auto_now_add=True)

    class Meta:
        ordering = ('-report_date',)
        verbose_name = 'Telegram trafik raporu'
        verbose_name_plural = 'Telegram trafik raporları'

    def __str__(self):
        return str(self.report_date)


class CorporateInquiry(models.Model):
    SERVICE_CHOICES = [
        ('it_audit', 'BT Denetim'),
        ('iso_readiness', 'ISO 27001 Uyum Hazırlığı'),
        ('technical_assessment', 'Teknik Siber Güvenlik Değerlendirmesi'),
        ('continuous_control', 'Sürekli Kontrol'),
        ('grc_control', 'GRC / Risk / Kontrol'),
        ('other', 'Diğer'),
    ]
    EMPLOYEE_CHOICES = [
        ('1-10', '1–10'), ('11-50', '11–50'), ('51-250', '51–250'),
        ('251-1000', '251–1.000'), ('1000+', '1.000+'),
    ]
    name = models.CharField('Ad soyad', max_length=120)
    email = models.EmailField('Kurumsal e-posta')
    phone = models.CharField('Telefon', max_length=40)
    company = models.CharField('Şirket', max_length=160)
    employee_count = models.CharField('Çalışan sayısı', max_length=20, choices=EMPLOYEE_CHOICES)
    service = models.CharField('İlgilenilen hizmet', max_length=40, choices=SERVICE_CHOICES)
    message = models.TextField('İhtiyaç')
    consent = models.BooleanField('İletişim izni', default=False)
    created_at = models.DateTimeField('Oluşturulma', auto_now_add=True)

    class Meta:
        ordering = ('-created_at',)
        verbose_name = 'Kurumsal görüşme talebi'
        verbose_name_plural = 'Kurumsal görüşme talepleri'

    def __str__(self):
        return f'{self.company} — {self.get_service_display()}'


class PartnerApplication(models.Model):
    TYPE_CHOICES = [
        ('sales', 'Satış / Referral Partner'),
        ('professional', 'GRC / Audit Professional'),
        ('both', 'Her İkisi'),
    ]
    name = models.CharField('Ad soyad', max_length=120)
    email = models.EmailField('E-posta')
    phone = models.CharField('Telefon', max_length=40)
    linkedin = models.URLField('LinkedIn', blank=True)
    company_role = models.CharField('Şirket / Pozisyon', max_length=180)
    partnership_type = models.CharField('Partnerlik tipi', max_length=20, choices=TYPE_CHOICES)
    message = models.TextField('Birlikte çalışma fikri')
    consent = models.BooleanField('İletişim izni', default=False)
    created_at = models.DateTimeField('Oluşturulma', auto_now_add=True)

    class Meta:
        ordering = ('-created_at',)
        verbose_name = 'Partnerlik başvurusu'
        verbose_name_plural = 'Partnerlik başvuruları'

    def __str__(self):
        return f'{self.name} — {self.get_partnership_type_display()}'

class AssessmentSession(models.Model):
    PROFILE_CHOICES = [('student', 'Üniversite öğrencisi'), ('graduate', 'Yeni mezun'), ('working', 'Çalışıyor')]
    email = models.EmailField('E-posta', unique=True)
    profile_type = models.CharField('Profil', max_length=20, choices=PROFILE_CHOICES)
    answers = models.JSONField('Anket cevapları', default=dict, blank=True)
    discount_percent = models.PositiveSmallIntegerField('İndirim oranı', default=15)
    discount_expires_at = models.DateTimeField('İndirim son tarihi')
    completed = models.BooleanField('Tamamlandı', default=False)
    created_at = models.DateTimeField('Başlangıç', auto_now_add=True)
    updated_at = models.DateTimeField('Son hareket', auto_now=True)

    class Meta:
        ordering = ['-updated_at']
        verbose_name = 'Kariyer pusulası kaydı'
        verbose_name_plural = 'Kariyer pusulası kayıtları'

    @staticmethod
    def discount_for(profile_type):
        return {'student': 50, 'graduate': 25, 'working': 15}.get(profile_type, 15)

    def __str__(self): return f'{self.email} — %{self.discount_percent}'


class Lead(models.Model):
    PROFILE_CHOICES = [('student', 'Üniversite öğrencisi'), ('graduate', 'Yeni mezun'), ('working', 'Çalışıyor')]
    RESULT_CHOICES = [('strong', 'Güçlü Uyum'), ('develop', 'Uygun — Bazı Alanları Güçlendir'), ('wait', 'Şimdilik Bekle')]
    RESIDENCE_CHOICES = [('turkey', 'Türkiye'), ('abroad', 'Yurtdışı')]
    REGION_CHOICES = [('europe', 'Avrupa'), ('usa', 'ABD / Kuzey Amerika'), ('south_america', 'Güney Amerika'), ('asia', 'Asya'), ('australia', 'Avustralya / Okyanusya')]
    name = models.CharField('Ad', max_length=120)
    email = models.EmailField('E-posta', unique=True)
    whatsapp = models.CharField('WhatsApp', max_length=30, blank=True)
    profile_type = models.CharField('Profil', max_length=20, choices=PROFILE_CHOICES)
    english_awareness = models.BooleanField('İngilizce farkındalığı', default=False)
    weekly_time = models.BooleanField('Haftalık zaman ayırabilir', default=False)
    age_over_45 = models.BooleanField('45 yaş üzeri', default=False)
    existing_it_experience = models.BooleanField('İlgili tecrübe', default=False)
    eligibility_awareness = models.BooleanField('Rol uygunluğu farkındalığı', default=False)
    career_clarity = models.BooleanField('Kariyer hedefi net', default=False)
    opportunity_awareness = models.BooleanField('İş fırsatları farkındalığı', default=False)
    effort_awareness = models.BooleanField('Çalışma yoğunluğu farkındalığı', default=False)
    ethics_commitment = models.BooleanField('Etik kullanım taahhüdü', default=False)
    residence_type = models.CharField('Yaşanılan yer', max_length=12, choices=RESIDENCE_CHOICES, blank=True)
    region = models.CharField('Yurtdışı bölgesi', max_length=20, choices=REGION_CHOICES, blank=True)
    test_score = models.PositiveSmallIntegerField('Test puanı', default=0)
    result_type = models.CharField('Sonuç', max_length=20, choices=RESULT_CHOICES)
    student_discount_eligible = models.BooleanField('Öğrenci avantajı', default=False)
    discount_percent = models.PositiveSmallIntegerField('İndirim oranı', default=15)
    discount_expires_at = models.DateTimeField('İndirim son tarihi', null=True, blank=True)
    consent = models.BooleanField('İletişim izni', default=False)
    created_at = models.DateTimeField('Oluşturulma', auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Lead'
        verbose_name_plural = 'Leadler'

    def __str__(self): return f'{self.name} — {self.email}'


class WaitingList(models.Model):
    name = models.CharField('Ad', max_length=120)
    email = models.EmailField('E-posta', unique=True)
    whatsapp = models.CharField('WhatsApp', max_length=30, blank=True)
    consent = models.BooleanField('İletişim izni', default=False)
    created_at = models.DateTimeField('Oluşturulma', auto_now_add=True)
    class Meta:
        ordering = ['-created_at']; verbose_name = 'Bekleme listesi kaydı'; verbose_name_plural = 'Bekleme listesi'
    def __str__(self): return self.email


class NewsletterSubscriber(models.Model):
    email = models.EmailField('E-posta', unique=True)
    consent = models.BooleanField('Bülten izni', default=True)
    discount_percent = models.PositiveSmallIntegerField('İndirim oranı', default=5)
    is_active = models.BooleanField('Aktif', default=True)
    created_at = models.DateTimeField('Kayıt tarihi', auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Bülten abonesi'
        verbose_name_plural = 'Bülten aboneleri'

    def __str__(self): return self.email


class JobMarketCount(models.Model):
    country = models.CharField('Ülke', max_length=60, unique=True)
    flag = models.CharField('Bayrak', max_length=8, blank=True)
    grc = models.PositiveIntegerField(default=0)
    it_audit = models.PositiveIntegerField('IT Audit', default=0)
    it_risk = models.PositiveIntegerField('IT Risk', default=0)
    it_controls = models.PositiveIntegerField('IT Controls', default=0)
    compliance = models.PositiveIntegerField(default=0)
    cyber_risk = models.PositiveIntegerField('Cyber Risk', default=0)
    search_url = models.URLField('Arama bağlantısı', blank=True)
    source_label = models.CharField('Veri kaynağı', max_length=80, default='Manuel veri')
    last_checked_at = models.DateTimeField('Son kontrol', null=True, blank=True)
    last_error = models.CharField('Son hata', max_length=240, blank=True)
    is_demo = models.BooleanField('Demo veri', default=True)
    updated_at = models.DateTimeField('Güncelleme', auto_now=True)
    class Meta:
        verbose_name = 'İş piyasası verisi'
        verbose_name_plural = 'İş piyasası verileri'
        ordering = ['id']

    @property
    def display_count(self):
        if self.country == 'Türkiye' and self.grc >= 99:
            return '99+'
        return f'{self.grc:,}'.replace(',', '.')

    @property
    def is_fresh(self):
        if not self.last_checked_at or self.is_demo:
            return False
        from django.utils import timezone
        return self.last_checked_at >= timezone.now() - timezone.timedelta(hours=36)
    def __str__(self): return self.country


class Certificate(models.Model):
    STATUS = [('valid', 'Geçerli'), ('expired', 'Süresi dolmuş'), ('revoked', 'İptal')]
    certificate_id = models.CharField('Sertifika ID', max_length=60, unique=True)
    participant_name = models.CharField('Katılımcı', max_length=120)
    issue_date = models.DateField('Veriliş tarihi')
    expiry_date = models.DateField('Son geçerlilik', null=True, blank=True)
    status = models.CharField('Durum', max_length=12, choices=STATUS, default='valid')
    class Meta: verbose_name = 'Sertifika'; verbose_name_plural = 'Sertifikalar'
    def __str__(self): return self.certificate_id


class SiteSetting(models.Model):
    bootcamp_price = models.PositiveIntegerField('Bootcamp fiyatı', default=89999)
    payment_url = models.URLField('Ödeme URL', blank=True)
    program_start_date = models.CharField('Program başlangıcı', max_length=80, default='Yakında')
    seats_remaining = models.PositiveSmallIntegerField('Kalan kontenjan', default=12)
    student_discount = models.PositiveSmallIntegerField('Öğrenci indirimi (%)', default=50)
    potential_customer_count = models.PositiveIntegerField('Potansiyel kurum', default=490000)
    certificate_validity = models.CharField('Sertifika geçerliliği', max_length=100, default='Admin tarafından belirlenir')
    minimum_coe = models.CharField('Minimum eğitim kredisi', max_length=40, default='30 COE')
    youtube_url = models.URLField('Ücretsiz ders URL', blank=True)
    linkedin_url = models.URLField('LinkedIn URL', blank=True)
    whatsapp_url = models.URLField('WhatsApp URL', blank=True)
    contact_email = models.EmailField('İletişim e-postası', default='volkan@grcustasi.com')
    updated_at = models.DateTimeField(auto_now=True)
    class Meta: verbose_name = 'Site ayarı'; verbose_name_plural = 'Site ayarları'
    def __str__(self): return 'GRC Ustası site ayarları'

    @property
    def bootcamp_price_display(self):
        return f'{self.bootcamp_price:,}'.replace(',', '.')

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class TravelRegistration(models.Model):
    """One participant per normalized email; only a verified webhook creates it."""
    name = models.CharField(max_length=255, blank=True)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=80, blank=True)
    product = models.CharField(max_length=80, default='Travel Bootcamp', editable=False)
    registered_at = models.DateTimeField()
    starts_on = models.DateField()
    payment_status = models.CharField(max_length=10, default='paid', editable=False)
    telegram_sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-registered_at']
        constraints = [models.UniqueConstraint(
            models.functions.Lower('email'), name='travel_email_case_insensitive'
        )]

    def __str__(self):
        return self.email


class TravelPayment(models.Model):
    """Retain every distinct payment without enrolling the same email twice."""
    registration = models.ForeignKey(TravelRegistration, on_delete=models.PROTECT, related_name='payments')
    checkout_session_id = models.CharField(max_length=255, unique=True)
    payment_intent_id = models.CharField(max_length=255, unique=True)
    customer_id = models.CharField(max_length=255, blank=True)
    stripe_event_id = models.CharField(max_length=255, unique=True)
    amount_minor = models.PositiveIntegerField()
    currency = models.CharField(max_length=3)
    paid_at = models.DateTimeField()


class MobileWaitlist(models.Model):
    email = models.EmailField('E-posta', unique=True, max_length=254)
    created_at = models.DateTimeField('Kayıt tarihi', auto_now_add=True)

    class Meta:
        ordering = ('-created_at',)
        verbose_name = 'Mobil uygulama bekleme kaydı'
        verbose_name_plural = 'Mobil uygulama bekleme listesi'

    def save(self, *args, **kwargs):
        self.email = self.email.strip().casefold()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.email


class LegalRegulation(models.Model):
    """Only explicitly reviewed, complete records may be published."""
    STATUS = [('active','Yürürlükte'),('upcoming','Yürürlük tarihi bekleniyor'),
              ('draft','Taslak / kural yapım süreci'),('repealed','Yürürlükten kalktı')]
    id = models.SlugField(primary_key=True, max_length=80)
    country_code = models.CharField(max_length=2, db_index=True)
    jurisdiction = models.CharField(max_length=120)
    official_name = models.CharField(max_length=500)
    short_name = models.CharField(max_length=120)
    category = models.CharField(max_length=30, choices=[('law','Kanun / düzenleme'),('guidance','Rehber / standart')])
    regulatory_authority = models.CharField(max_length=240)
    publication_date = models.DateField(null=True, blank=True)
    effective_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=12, choices=STATUS)
    official_source_url = models.URLField(max_length=1000)
    last_verified_at = models.DateField(null=True, blank=True)
    # {language: {description,business_impact,applicability_notes,audit_requirements:[]}}
    translations = models.JSONField(default=dict)
    review_state = models.CharField(max_length=20, default='needs_review', choices=[('needs_review','İnceleme bekliyor'),('verified','Doğrulandı')])
    published = models.BooleanField(default=False)
    source_notes = models.TextField(blank=True)
    source_hash = models.CharField(max_length=64, blank=True, editable=False)
    checked_at = models.DateTimeField(null=True, blank=True, editable=False)
    link_status = models.CharField(max_length=240, blank=True, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('country_code','id')
        verbose_name = 'Mevzuat kaydı'
        verbose_name_plural = 'Ülke mevzuat kayıtları'

    def clean(self):
        from django.core.exceptions import ValidationError
        from urllib.parse import urlsplit
        from .jurisdictions import COUNTRY_NAMES, LANGUAGE_COUNTRIES
        if self.country_code not in COUNTRY_NAMES:
            raise ValidationError({'country_code':'Desteklenen bir ülke seçin.'})
        from .legal_sources import validate_source_url
        validate_source_url(self.official_source_url)
        if urlsplit(self.official_source_url).scheme != 'https':
            raise ValidationError({'official_source_url':'HTTPS resmî kaynak gereklidir.'})
        if self.published and (self.review_state != 'verified' or not self.last_verified_at or not self.translations):
            raise ValidationError('Yayın için doğrulama tarihi, çeviri ve onay gereklidir.')
        if self.published and self.status == 'active' and self.effective_date:
            from django.utils import timezone
            if self.effective_date > timezone.localdate():
                raise ValidationError('Gelecekte yürürlüğe girecek kayıt aktif yayımlanamaz.')
        if self.last_verified_at:
            from django.utils import timezone
            if self.last_verified_at > timezone.localdate():
                raise ValidationError({'last_verified_at':'Gelecekte bir doğrulama tarihi kullanılamaz.'})
        if not isinstance(self.translations,dict):
            raise ValidationError({'translations':'Dil anahtarları içeren bir JSON nesnesi kullanın.'})
        for language, copy in self.translations.items():
            if language not in LANGUAGE_COUNTRIES or self.country_code not in LANGUAGE_COUNTRIES[language] or not isinstance(copy,dict):
                raise ValidationError({'translations':'Ülke ile uyumlu dil ve metin nesnesi gereklidir.'})
            if not isinstance(copy.get('audit_requirements'),list) or not all(isinstance(item,str) and item.strip() for item in copy.get('audit_requirements',[])):
                raise ValidationError({'translations':'Denetim kontrolleri boş olmayan metinlerden oluşan bir liste olmalıdır.'})
            if not all(copy.get(key) for key in ('description','business_impact','applicability_notes','audit_requirements')):
                raise ValidationError(f'{language}: açıklama, etki, kapsam ve denetim kontrolleri zorunludur.')

    def __str__(self):
        return f'{self.country_code} — {self.short_name}'


class LegalRevision(models.Model):
    regulation = models.ForeignKey(LegalRegulation, on_delete=models.PROTECT, related_name='revisions')
    created_at = models.DateTimeField(auto_now_add=True)
    actor = models.CharField(max_length=150)
    snapshot = models.JSONField()
    class Meta:
        ordering = ('-created_at',)
        verbose_name = 'Mevzuat revizyonu'
        verbose_name_plural = 'Mevzuat revizyon geçmişi'

from .chip_models import ChipCampaign, ChipPurchase
from .chip_models import ChipRequestRound, ChipParticipationRequest


class AcademyOffer(models.Model):
    """Independent of historical bootcamp prices and student entitlements."""
    maintenance = models.BooleanField('Bakım ekranı (belirsiz ise takvim)', null=True, blank=True)
    enrollment_email_enabled = models.BooleanField('Ders kaydında öğrenciye e-posta gönder',default=True)
    enrollment_email_body = models.TextField(
        'Ders kayıt e-postası metni',
        help_text='Öğrencinin adı, ders adı, ders bağlantısı ve imza otomatik eklenir. Paragrafları boş satırla ayırın.',
        default="""Önce ders videosunu izleyin. Ardından ders eklerini inceleyin ve eklerde belirtilen çalışmaları tamamlayın.

Programdan en iyi şekilde yararlanmak için çalışırken aklınıza takılan soruları ve desteğe ihtiyaç duyduğunuz konuları not alın. Bu konuları birebir görüşmemizde birlikte ele alabiliriz.

Görüşme planlamak için ders sayfasındaki “Volkan’a Sor” düğmesini kullanın. Takvimde size uygun bir saat bulamazsanız tercih ettiğiniz tarih ve saati e-posta veya telefon yoluyla bana iletin. Birlikte uygun bir zaman belirleyelim.""")
    price_visible = models.BooleanField('Fiyatı göster',default=True)
    popup_enabled = models.BooleanField('Kontenjan duyurusunu göster',default=True)
    popup_text = models.CharField('Duyuru metni',max_length=400,default='Zaman zaman programdan ayrılan öğrencilerim oluyor. Bazen de ek zaman ayırabiliyorum.\n\nHer programımda öğrencilerimle birebir çalışmak için yılda 150 saat ayırıyorum.\n\nGüncel kontenjan bilgisi için lütfen volkan@grcustasi.com adresinden bana ulaşın.')
    ai_enabled = models.BooleanField('Kilit Kafa açık',default=True)
    first_year_usd = models.PositiveIntegerField(
        'Yıllık paket fiyatı (USD)', default=1799,
        validators=[MinValueValidator(2), MaxValueValidator(999999)],
    )
    discount_url = models.URLField(
        'Kilit Kafa %10 indirimli ödeme bağlantısı', max_length=1000, blank=True,
        validators=[URLValidator(schemes=['https'])],
        help_text='İlk yıl için %10 indirimli, fiyatla uyumlu özel bağlantı. Boşsa ödeme düğmesi gösterilmez.',
    )

    class Meta:
        verbose_name = 'Akademi teklifi'
        verbose_name_plural = 'Akademi teklifi'

    def __str__(self):
        return f'GRC Ustası · {self.first_year_usd} USD'


class KilitChallenge(models.Model):
    address_key = models.CharField(max_length=64, primary_key=True)
    email = models.EmailField()
    client_key = models.CharField(max_length=64, db_index=True)
    sent_at = models.DateTimeField(db_index=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    token = models.CharField(max_length=64)
    verified_at = models.DateTimeField(null=True, blank=True, db_index=True)


class LessonAsk(models.Model):
    user = models.ForeignKey('core.CustomUser',on_delete=models.CASCADE)
    course = models.ForeignKey('core.Course',on_delete=models.CASCADE)
    created = models.DateTimeField(auto_now_add=True,db_index=True)
    question = models.CharField(max_length=600)
    status = models.CharField(max_length=40)
    class Meta:
        verbose_name_plural = 'Kilit Kafa · Günlük sorular'

class LessonBan(models.Model):
    user = models.OneToOneField('core.CustomUser',on_delete=models.CASCADE)
    created = models.DateTimeField(auto_now_add=True)
    class Meta:
        verbose_name_plural = 'Kilit Kafa · AI engelleri (silerek kaldır)'
