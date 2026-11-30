import uuid
from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from .storage import PrivateVoiceStorage
from .contacts import validate_whatsapp_number


class LearningPath(models.Model):
    title = models.CharField(max_length=180)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=32, default="shield")
    color = models.CharField(max_length=7, default="#166B5B")
    difficulty = models.CharField(max_length=16, default="beginner")
    minutes = models.PositiveIntegerField(default=10)
    premium = models.BooleanField(default=False)
    published = models.BooleanField(default=False)
    order = models.PositiveIntegerField(default=0)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE
    )
    preferences = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return self.title


class Module(models.Model):
    path = models.ForeignKey(
        LearningPath, on_delete=models.CASCADE, related_name="modules"
    )
    title = models.CharField(max_length=180)
    order = models.PositiveIntegerField(default=0)

    def __str__(self):
        return self.title


class AudioAsset(models.Model):
    title = models.CharField(max_length=180)
    file = models.FileField(upload_to="audio/", storage=PrivateVoiceStorage())
    name_key = models.CharField(max_length=120, blank=True, db_index=True)

    def __str__(self):
        return self.title


class Question(models.Model):
    TYPES = [
        (v, v)
        for v in [
            "info",
            "choice",
            "multi_select",
            "fill_blank",
            "text",
            "image",
            "audio",
            "scenario",
            "voice",
            "sentence_order",
            "drag_select",
        ]
    ]
    in_workshop = models.BooleanField("Giriş öncesi vaka atölyesinde göster", default=False,
        help_text="Yayınlanmış soru giriş yapmadan herkese açılır; yanıt anahtarı cihazda değerlendirme için indirilir. Özel/ücretli içerik seçmeyin.")
    module = models.ForeignKey(Module, null=True, blank=True, on_delete=models.SET_NULL)
    paths = models.ManyToManyField(LearningPath, related_name="questions", blank=True)
    kind = models.CharField(max_length=20, choices=TYPES)
    prompt = models.TextField()
    context = models.TextField(blank=True)
    options = models.JSONField(
        default=list, blank=True, help_text='[{"id":"a","text":"..."}]'
    )
    answer = models.JSONField(
        default=list,
        blank=True,
        help_text="Doğru seçenek ID listesi veya kabul edilen metinler. sentence_order için ID'leri doğru cümle sırasıyla yazın; şıklardaki correct işaretleri bu türde kullanılmaz.",
    )
    explanation = models.TextField(blank=True)
    hint = models.TextField(blank=True)
    image = models.ImageField(
        upload_to="images/", storage=PrivateVoiceStorage(), blank=True
    )
    audio = models.ForeignKey(
        AudioAsset, null=True, blank=True, on_delete=models.SET_NULL
    )
    intro = models.ForeignKey(
        AudioAsset, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    difficulty = models.CharField(max_length=16, default="beginner")
    goals = models.JSONField(
        default=list,
        blank=True,
        help_text="Hedef adları: Sertifika, Denetim, Teknik bilgi vb.",
    )
    card_pages = models.JSONField(
        "Bilgi kartı sayfaları", default=list, blank=True,
        help_text='info türünde: [{"title":"Başlık","body":"**Kalın**, *italik* metin","reveal":"Dokununca açılan açıklama"}]. Her sayfa kaydırılarak geçilir.',
    )
    base_xp = models.PositiveIntegerField(default=10)
    premium = models.BooleanField(default=False)
    published = models.BooleanField(default=False)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return self.prompt[:80]


class LearningSession(models.Model):
    is_archived = models.BooleanField(default=False)
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    path = models.ForeignKey(LearningPath, on_delete=models.CASCADE)
    questions = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)


class UserPathProgress(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    path = models.ForeignKey(LearningPath, on_delete=models.CASCADE)
    completed = models.ManyToManyField(Question, blank=True)
    last_activity = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "path"], name="mobile_user_path_unique"
            )
        ]


class QuestionAttempt(models.Model):
    session = models.ForeignKey(
        LearningSession, on_delete=models.CASCADE, related_name="attempts"
    )
    question = models.ForeignKey(Question, on_delete=models.PROTECT)
    answer = models.JSONField()
    is_correct = models.BooleanField()
    xp_change = models.IntegerField(default=0)
    duration_seconds = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["session", "question"], name="mobile_session_question_unique"
            )
        ]


class XPTransaction(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    attempt = models.OneToOneField(QuestionAttempt, on_delete=models.PROTECT)
    amount = models.IntegerField()
    reason = models.CharField(max_length=40)
    created_at = models.DateTimeField(auto_now_add=True)


class Subscription(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    provider = models.CharField(max_length=20)
    transaction_id = models.CharField(max_length=255, unique=True)
    product_id = models.CharField(max_length=100, default="grcustasi_premium_monthly")
    status = models.CharField(
        max_length=20,
        choices=[
            (s, s) for s in ["trial", "active", "expired", "cancelled", "grace_period"]
        ],
    )
    expires_at = models.DateTimeField()
    verified_at = models.DateTimeField()


class VoiceSubmission(models.Model):
    attempt = models.OneToOneField(QuestionAttempt, on_delete=models.CASCADE)
    file = models.FileField(upload_to="recordings/", storage=PrivateVoiceStorage())
    duration = models.PositiveIntegerField()
    review_status = models.CharField(
        max_length=12,
        default="pending",
        choices=[("pending", "pending"), ("reviewed", "reviewed")],
    )
    feedback = models.TextField(blank=True)
    feedback_sent_at = models.DateTimeField("E-posta gönderildi", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def review_due_at(self):
        from datetime import timedelta
        return self.created_at + timedelta(hours=24)


class AnalyticsEvent(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL
    )
    name = models.CharField(max_length=40)
    created_at = models.DateTimeField(auto_now_add=True)


class QuestionOption(models.Model):
    question = models.ForeignKey(
        Question, on_delete=models.CASCADE, related_name="answer_options"
    )
    key = models.CharField(max_length=40)
    text = models.CharField(max_length=500)
    correct = models.BooleanField(default=False)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["question", "key"], name="mobile_question_option_key"
            )
        ]


class BillingIdentity(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)


class LevelSettings(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    xp_per_level = models.PositiveIntegerField(
        'Seviye başına XP', default=100,
        validators=[MinValueValidator(1)],
        help_text='Seviye 0’dan başlar. Örneğin 100 ise 100 XP = seviye 1.',
    )

    class Meta:
        verbose_name = 'Mobil seviye ayarı'
        verbose_name_plural = 'Mobil seviye ayarları'

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def __str__(self):
        return f'Her {self.xp_per_level} XP bir seviye'


class LevelReward(models.Model):
    level = models.PositiveIntegerField('Seviye', unique=True)
    title = models.CharField('Hediye / rozet adı', max_length=180)
    description = models.TextField('Açıklama', blank=True)
    kind = models.CharField('Tür', max_length=12, choices=[('badge', 'Dijital rozet'), ('gift', 'Yönetici tarafından teslim edilen hediye')], default='badge')
    published = models.BooleanField('Profilde göster', default=False)

    class Meta:
        ordering = ['level']
        verbose_name = 'Mobil seviye hediyesi'
        verbose_name_plural = 'Mobil seviye hediyeleri'

    def __str__(self):
        return f'Seviye {self.level} • {self.title}'


class UserLevelReward(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    reward = models.ForeignKey(LevelReward, on_delete=models.PROTECT)
    earned_at = models.DateTimeField('Kazanılma tarihi', auto_now_add=True)
    delivered_at = models.DateTimeField('Hediye teslim tarihi', null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'reward'], name='mobile_user_level_reward_unique')]
        verbose_name = 'Mobil kazanılan hediye'
        verbose_name_plural = 'Mobil kazanılan hediyeler'

    def __str__(self):
        return f'{self.user} • {self.reward}'


class MobileSettings(models.Model):
    notifications_enabled = models.BooleanField("Günlük motivasyon bildirimleri", default=True)
    notification_hour = models.PositiveSmallIntegerField("Bildirim saati (telefonun yerel saati)", default=19, validators=[MaxValueValidator(23)])
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    free_path = models.ForeignKey(
        LearningPath, null=True, blank=True, on_delete=models.SET_NULL,
        verbose_name="Ücretsiz öğrenme yolu",
        help_text="Ücretsiz hesaplara yalnızca bu yayınlanmış, ortak yol gösterilir. Soruların eski premium işaretleri erişimi etkilemez.",
    )

    whatsapp_phone = models.CharField(
        "Volkan WhatsApp numarası", max_length=32, blank=True, default="+90 534 960 41 09",
        validators=[validate_whatsapp_number],
        help_text="Ülke koduyla yazın (+90 veya 0090). Boş bırakılırsa iletişim düğmesi gizlenir.",
    )

    class Meta:
        verbose_name = "Mobil uygulama ayarları"
        verbose_name_plural = "Mobil uygulama ayarları"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def __str__(self):
        return "Ücretsiz yol ve erişim ayarları"


class MobilePayment(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    checkout_session_id = models.CharField(max_length=255, unique=True)
    payment_intent_id = models.CharField(max_length=255, unique=True)
    stripe_event_id = models.CharField(max_length=255, unique=True)
    paid_at = models.DateTimeField()
    access_until = models.DateTimeField()
    amount_minor = models.PositiveIntegerField(default=209900)
    receipt_sent_at = models.DateTimeField("Ödeme e-postası gönderildi", null=True, blank=True)
    receipt_error = models.CharField(max_length=160, blank=True)

    class Meta:
        verbose_name = "Mobil uygulama ödemesi"
        verbose_name_plural = "Mobil uygulama ödemeleri"


class MotivationMessage(models.Model):
    title = models.CharField("Başlık", max_length=80, default="GRC Ustası • Bugünün adımı")
    body = models.CharField("Motivasyon mesajı", max_length=240)
    published = models.BooleanField("Yayınlandı", default=True)
    day = models.DateField("Özel gün", null=True, blank=True, unique=True, help_text="Boşsa günlük mesajlar arasında dönüşümlü kullanılır. Doluysa yalnızca bu gün gönderilir.")
    order = models.PositiveIntegerField("Sıra", default=0)

    class Meta:
        ordering = ["order", "pk"]
        verbose_name = "Mobil motivasyon mesajı"
        verbose_name_plural = "Mobil motivasyon mesajları"

    def __str__(self):
        return self.body[:80]


class MobileAdminAlert(models.Model):
    key = models.CharField(max_length=100, unique=True)
    text = models.TextField()
    sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_error = models.CharField(max_length=160, blank=True)

    class Meta:
        verbose_name = "Mobil Telegram bildirimi"
        verbose_name_plural = "Mobil Telegram bildirimleri"


class MobileCheckoutRequest(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField()
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT)
    checkout_session_id = models.CharField(max_length=255, unique=True, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class AccountDeletionRequest(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    requested_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    erased_at = models.DateTimeField(null=True, blank=True)
    pending_files = models.JSONField(default=list, blank=True)
    email_to_notify = models.EmailField(blank=True)
    confirmation_sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = 'Mobil hesap silme talebi'
        verbose_name_plural = 'Mobil hesap silme talepleri'


class AppleEntitlement(models.Model):
    subscription = models.OneToOneField(Subscription, on_delete=models.CASCADE)
    latest_transaction_id = models.CharField(max_length=100)
    signed_at = models.DateTimeField()


class PracticeCase(models.Model):
    title = models.CharField("Başlık", max_length=180)
    situation = models.TextField("Vaka / senaryo")
    sentence = models.JSONField("Doğru risk cümlesinin parçaları", help_text='Doğru sırayla yazın: ["Neden nedeniyle", "olay gerçekleşebilir", "ve sonuç oluşabilir."]')
    controls = models.JSONField("Kontrol seçenekleri", help_text='["Birinci seçenek", "İkinci seçenek", "Üçüncü seçenek"]')
    control = models.PositiveSmallIntegerField("Doğru kontrolün sıra numarası", help_text="İlk seçenek 1, ikinci 2, üçüncü 3.")
    control_reason = models.TextField("Kontrol açıklaması")
    evidence = models.JSONField("Kanıt seçenekleri", help_text='["Birinci kanıt", "İkinci kanıt", "Üçüncü kanıt"]')
    proof = models.PositiveSmallIntegerField("Doğru kanıtın sıra numarası", help_text="İlk seçenek 1, ikinci 2, üçüncü 3.")
    evidence_reason = models.TextField("Kanıt açıklaması")
    likelihood = models.PositiveSmallIntegerField("Örnek olasılık", validators=[MinValueValidator(1), MaxValueValidator(5)])
    impact = models.PositiveSmallIntegerField("Örnek etki", validators=[MinValueValidator(1), MaxValueValidator(5)])
    published = models.BooleanField("Atölyede göster", default=False, help_text="Giriş yapmadan herkese gösterilir. Yanıtlar cihazda değerlendirilir; özel/ücretli içerik eklemeyin.")
    order = models.PositiveIntegerField("Gösterim sırası", default=0)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "Vaka atölyesi sorusu"
        verbose_name_plural = "Vaka atölyesi soruları"

    def __str__(self):
        return self.title

    def clean(self):
        from django.core.exceptions import ValidationError
        errors = {}
        for field in ["sentence", "controls", "evidence"]:
            value = getattr(self, field)
            if not isinstance(value, list) or not 2 <= len(value) <= 12 or any(not isinstance(item, str) or not item.strip() for item in value):
                errors[field] = "2–12 boş olmayan metinden oluşan bir liste yazın."
        for field, choices in [("control", "controls"), ("proof", "evidence")]:
            value = getattr(self, field)
            options = getattr(self, choices)
            if not isinstance(value, int) or not isinstance(options, list) or not 1 <= value <= len(options):
                errors[field] = "Seçeneklerden birinin sıra numarasını yazın (1'den başlar)."
        if errors:
            raise ValidationError(errors)


class WorkshopVoice(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    question = models.ForeignKey(Question, on_delete=models.PROTECT)
    email = models.EmailField("Geri bildirim e-postası")
    file = models.FileField(upload_to="workshop_voice/", storage=PrivateVoiceStorage())
    duration = models.PositiveSmallIntegerField()
    feedback = models.TextField("Geri bildirim", blank=True)
    feedback_sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Atölye sesli yanıtı"
        verbose_name_plural = "Atölye sesli yanıtları"


class PersonalAppAddress(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    slug = models.SlugField(max_length=30, unique=True)
    updated_at = models.DateTimeField(auto_now=True)


class BootcampMobileGrant(models.Model):
    """Server-owned checkout snapshot and idempotent lifetime entitlement receipt."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    product = models.CharField(max_length=80)
    amount_minor = models.PositiveIntegerField()
    currency = models.CharField(max_length=3)
    checkout_session_id = models.CharField(max_length=255, unique=True, null=True, blank=True)
    payment_intent_id = models.CharField(max_length=255, unique=True, null=True, blank=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT)
    receipt_sent_at = models.DateTimeField(null=True, blank=True)
    receipt_error = models.CharField(max_length=255, blank=True)
    fulfilled_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class MobileDailyKPI(models.Model):
    """One immutable measurement per morning; comparison facts survive reruns."""
    report_date = models.DateField(unique=True)
    payload = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-report_date']
        verbose_name = 'Mobil günlük KPI raporu'
        verbose_name_plural = 'Mobil günlük KPI raporları'


class ProgramEmailCampaign(models.Model):
    key = models.CharField(max_length=120, unique=True)
    path = models.ForeignKey(LearningPath, null=True, blank=True, on_delete=models.SET_NULL)
    titles = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)


class ProgramEmailDelivery(models.Model):
    campaign = models.ForeignKey(ProgramEmailCampaign, on_delete=models.CASCADE)
    email = models.EmailField()
    name = models.CharField(max_length=150, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=200, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['campaign', 'email'], name='mobile_program_email_unique')]
