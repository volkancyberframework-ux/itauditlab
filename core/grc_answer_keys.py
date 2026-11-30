"""Shared policy, private file storage and audit notifications for GRC Ustası lessons."""
import fcntl
import json
import logging
import shutil
import tempfile
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

from django.conf import settings
from django.db import transaction
from django.db.models import Exists, OuterRef
from django.utils import timezone

from .grcustasi_80_hour_program import PROGRAM_SLUG

logger = logging.getLogger(__name__)
LESSONS_WITH_KEYS = range(27, 81)
SUBMISSION_EMAIL = 'volkan@grcustasi.com'
DOWNLOAD_CONFIRMATION = (
    'KURALI OKUDUM. E-POSTA YOLLAMADIYSAM HESABIMIN DONDURULACAĞINI VEYA '
    'DEVAM EDEMEYECEĞİMİ KABUL EDİYORUM'
)
DESCRIPTION = (
    '⚠️ ÖNEMLİ – ÇALIŞMA VE TESLİM KURALLARI\n'
    '⏰ Çalışmanızın ilk versiyonunu en geç 2 gün içerisinde teslim edin. '
    'Süresinde teslim edilmeyen çalışmalara geri bildirim verilmeyecektir.\n'
    '📩 Çalışmanızı volkan@grcustasi.com adresine gönderdikten sonra cevap anahtarını indirerek '
    'kendi değerlendirmenizi yapın.\n'
    '🚨 KURAL DEĞİŞİKLİĞİ: Çalışmanızı göndermeden cevap anahtarını açarsanız hesabınız devre dışı '
    'bırakılacaktır. Volkan ile 90 dakikalık birebir görüşme planlamadan eğitime devam edemezsiniz.\n'
    'Volkan çalışmanızı inceleyecek, müdahale gerekirse sizinle iletişime geçecek.'
)
MANIFEST_PATH = Path(__file__).with_name('grc_answer_key_manifest.json')
STUDENT_MANIFEST_PATH = Path(__file__).with_name('grc_student_pdf_manifest.json')
STUDENT_ASSETS = json.loads(STUDENT_MANIFEST_PATH.read_text(encoding='utf-8'))
STUDENT_BUNDLE_VERSION = sha256(STUDENT_MANIFEST_PATH.read_bytes()).hexdigest()[:20]
ASSETS = json.loads(MANIFEST_PATH.read_text(encoding='utf-8'))
BUNDLE_VERSION = sha256(MANIFEST_PATH.read_bytes()).hexdigest()[:20]


def matching_step(course_id):
    from .models import LearningProgramStep

    return LearningProgramStep.objects.filter(
        program__slug=PROGRAM_SLUG, order__range=(27, 80), course_id=course_id,
    ).first()


def bundle_directory(*, student=False):
    root = Path(getattr(settings, 'GRC_ANSWER_KEY_ROOT', Path(settings.MEDIA_ROOT).parent / 'private_grc_keys'))
    public = Path(settings.MEDIA_ROOT).resolve()
    if root.resolve().is_relative_to(public):
        raise RuntimeError('Cevap anahtarı dizini genel medya dizini dışında olmalıdır.')
    return root / (STUDENT_BUNDLE_VERSION if student else BUNDLE_VERSION)


def key_path(number):
    return bundle_directory() / ASSETS[str(number)]['name']


def student_path(number):
    return bundle_directory(student=True) / STUDENT_ASSETS[str(number)]['name']


def import_bundle(upload, *, student=False):
    """Verify uploaded assets and publish only when all approved PDFs are present."""
    target = bundle_directory(student=student)
    expected = {v['name']: v for v in (STUDENT_ASSETS if student else ASSETS).values()}
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    pending = target.parent / f'.{target.name}-pending'
    with ZipFile(upload) as archive:
        members = archive.infolist()
        names = {m.filename for m in members}
        if not members or len(members) != len(names) or not names <= expected.keys():
            raise ValueError('ZIP, tekrar içermeden yalnız manifestteki onaylı PDF’leri içermelidir.')
        with tempfile.TemporaryDirectory(prefix='grc-import-', dir=target.parent) as scratch:
            stage = Path(scratch) / 'bundle'
            stage.mkdir(mode=0o700)
            for member in members:
                item = expected[member.filename]
                if member.file_size != item['bytes']:
                    raise ValueError(f'Dosya boyutu eşleşmiyor: {member.filename}')
                with archive.open(member) as source, (stage / member.filename).open('wb') as dest:
                    shutil.copyfileobj(source, dest)
                if sha256((stage / member.filename).read_bytes()).hexdigest() != item['sha256']:
                    raise ValueError(f'Dosya doğrulaması başarısız: {member.filename}')
            with (target.parent / '.import.lock').open('a') as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                if target.exists():
                    if any(not p.is_file() or sha256(p.read_bytes()).hexdigest() != expected[p.name]['sha256']
                           for p in (target / name for name in expected)):
                        raise ValueError('Mevcut özel paket hasarlı. Sunucuda paket dizinini inceleyin.')
                    return len(expected), True
                pending.mkdir(mode=0o700, exist_ok=True)
                for name in names:
                    (stage / name).replace(pending / name)
                count = sum((pending / name).is_file() for name in expected)
                complete = count == len(expected)
                if complete:
                    pending.rename(target)
                return count, complete


def deliver_notice(record_id):
    from skool.services import send_telegram

    from .models import GRCAnswerKeyAccess

    with transaction.atomic():
        record = GRCAnswerKeyAccess.objects.select_for_update().select_related('user', 'course').get(pk=record_id)
        if record.telegram_sent_at or not record.downloaded_at:
            return False
        try:
            sent = send_telegram(
                f'📘 GRC Ustası cevap anahtarı indirildi\n'
                f'{record.course}\nÖğrenci: {record.user.email or record.user.get_username()}\n'
                f'İlk erişim: {timezone.localtime(record.downloaded_at):%d.%m.%Y %H:%M %Z}'
            )
        except Exception:
            logger.warning('Cevap anahtarı Telegram bildirimi beklemede (kayıt %s).', record_id)
            return False
        if sent:
            record.telegram_sent_at = timezone.now()
            record.save(update_fields=['telegram_sent_at'])
        return sent


def deliver_download_notice(download_id):
    from skool.services import send_telegram

    from .models import GRCAnswerKeyAccess, GRCAnswerKeyDownload

    with transaction.atomic():
        event = GRCAnswerKeyDownload.objects.select_for_update().select_related('user', 'course').get(pk=download_id)
        if event.telegram_sent_at:
            return False
        try:
            identity = event.user.email or event.user.get_username()
            role = 'Yönetici' if event.user.is_staff or event.user.is_superuser else 'Öğrenci'
            sent = send_telegram(
                f'📘 GRC Ustası cevap anahtarı indirildi\n'
                f'{event.course}\n{role}: {identity}\n'
                f'İndirme: {timezone.localtime(event.created_at):%d.%m.%Y %H:%M %Z}'
            )
        except Exception:
            logger.warning('Cevap anahtarı Telegram bildirimi beklemede (indirme %s).', download_id)
            return False
        if sent:
            event.telegram_sent_at = timezone.now()
            event.save(update_fields=['telegram_sent_at'])
            GRCAnswerKeyAccess.objects.filter(
                user=event.user, course=event.course, telegram_sent_at__isnull=True,
            ).update(telegram_sent_at=event.telegram_sent_at)
        return sent


def retry_notices():
    from .models import GRCAnswerKeyAccess, GRCAnswerKeyDownload

    event_ids = list(GRCAnswerKeyDownload.objects.filter(telegram_sent_at__isnull=True)
                     .order_by('created_at').values_list('pk', flat=True)[:100])
    sent = sum(deliver_download_notice(pk) for pk in event_ids)
    has_download_event = GRCAnswerKeyDownload.objects.filter(
        user_id=OuterRef('user_id'), course_id=OuterRef('course_id'),
    )
    ids = list(GRCAnswerKeyAccess.objects.filter(
        ~Exists(has_download_event), downloaded_at__isnull=False, telegram_sent_at__isnull=True,
    ).order_by('downloaded_at').values_list('pk', flat=True)[:100])
    return sent + sum(deliver_notice(pk) for pk in ids)
