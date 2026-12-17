from pathlib import Path

from django.core.files import File
from django.core.files.storage import default_storage
from django.db import transaction

from .models import SkoolLab, SkoolLabProgress


LABS = (
    (1, "Volkanbank - Kullanıcı Yetkileri ve Access Review Denetimi", "GRC_Ustasi_Lab_01_volkanbank_access_review.pdf", "Kullanıcı yaşam döngüsü, ayrıcalıklı erişimler ve dönemsel erişim gözden geçirmesi."),
    (2, "VolkanPay - Third Party Risk Management", "GRC_Ustasi_Lab_02_volkanpay_third_party_risk.pdf", "Kritik bir hizmet sağlayıcının seçimi, izlenmesi ve üçüncü taraf risklerinin değerlendirilmesi."),
    (3, "VolkanTeknoloji - ISO 27001 İç Denetimi", "GRC_Ustasi_Lab_03_volkanteknoloji_iso27001_internal_audit.pdf", "ISO 27001 iç denetiminde kapsam, kanıt, kontrol sahipliği ve bulgu geliştirme."),
    (4, "Volkanbank - Change Management Denetimi", "GRC_Ustasi_Lab_04_volkanbank_change_management.pdf", "Üretim değişikliklerinde onay, test, görevler ayrılığı ve acil değişiklik kontrolleri."),
    (5, "VolkanSağlık - IT Risk Assessment", "GRC_Ustasi_Lab_05_volkansaglik_it_risk_assessment.pdf", "Sağlık verisi işleyen bulut ortamında varlık, tehdit, kontrol ve artık risk değerlendirmesi."),
    (6, "VolkanMarket - Siber Olay Sonrası GRC İncelemesi", "GRC_Ustasi_Lab_06_volkanmarket_post_incident_grc_review.pdf", "Bir siber olay sonrasında yönetişim, müdahale, kök neden ve iyileştirme planı incelemesi."),
    (7, "VolkanFintek - Segregation of Duties", "GRC_Ustasi_Lab_07_volkanfintek_segregation_of_duties.pdf", "Kritik finansal süreçlerde görevler ayrılığı çatışmaları ve telafi edici kontroller."),
    (8, "VolkanVeri - Backup, Disaster Recovery ve Business Continuity", "GRC_Ustasi_Lab_08_volkanveri_backup_dr_bcp.pdf", "Yedekleme, felaket kurtarma ve iş sürekliliği kontrollerinin birlikte değerlendirilmesi."),
    (9, "Volkanbank - Uçtan Uca BT Denetimi", "GRC_Ustasi_Lab_09_volkanbank_end_to_end_it_audit.pdf", "Planlamadan raporlamaya, bir banka ortamında uçtan uca BT denetimi."),
    (10, "VolkanFinans - Yönetim Kuruluna Siber Risk Raporlama", "GRC_Ustasi_Lab_10_volkanfinans_board_cyber_reporting.pdf", "Teknik bulguları karar alınabilir yönetim kurulu siber risk raporuna dönüştürme."),
)


def bundled_pdf_path(filename):
    return Path(__file__).resolve().parent / "lab_assets" / Path(filename).name


@transaction.atomic
def ensure_lab_records():
    """Ensure the built-in library exists even when a deploy hook was skipped."""
    for order, title, filename, description in LABS:
        packaged_path = bundled_pdf_path(filename)
        storage_name = f"skool_labs/{filename}"
        if packaged_path.is_file() and not default_storage.exists(storage_name):
            with packaged_path.open("rb") as source:
                default_storage.save(storage_name, File(source))
        lab, _ = SkoolLab.objects.get_or_create(
            title=title,
            defaults={
                "description": description,
                "pdf": storage_name,
                "order": order,
                "is_active": True,
            },
        )
        changed = []
        for field, value in (("description", description), ("order", order), ("is_active", True)):
            if getattr(lab, field) != value:
                setattr(lab, field, value)
                changed.append(field)
        if not lab.pdf:
            lab.pdf = storage_name
            changed.append("pdf")
        if changed:
            lab.save(update_fields=changed)


def lab_is_unlocked(user, lab, ordered_labs=None):
    ordered_labs = list(ordered_labs or SkoolLab.objects.filter(is_active=True).order_by("order", "title"))
    try:
        index = next(index for index, item in enumerate(ordered_labs) if item.pk == lab.pk)
    except StopIteration:
        return False
    if index == 0:
        return True
    return SkoolLabProgress.objects.filter(user=user, lab=ordered_labs[index - 1]).exists()
