from django.db import migrations


RENAMES = (('FinCore Bank - Kullanıcı Yetkileri ve Access Review Denetimi',
  'Volkanbank - Kullanıcı Yetkileri ve Access Review Denetimi',
  'GRC_Ustasi_Lab_01_volkanbank_access_review.pdf'),
 ('NovaPay - Third Party Risk Management',
  'VolkanPay - Third Party Risk Management',
  'GRC_Ustasi_Lab_02_volkanpay_third_party_risk.pdf'),
 ('NextCorp - ISO 27001 İç Denetimi',
  'VolkanTeknoloji - ISO 27001 İç Denetimi',
  'GRC_Ustasi_Lab_03_volkanteknoloji_iso27001_internal_audit.pdf'),
 ('GlobalBank - Change Management Denetimi',
  'Volkanbank - Change Management Denetimi',
  'GRC_Ustasi_Lab_04_volkanbank_change_management.pdf'),
 ('MediCloud - IT Risk Assessment',
  'VolkanSağlık - IT Risk Assessment',
  'GRC_Ustasi_Lab_05_volkansaglik_it_risk_assessment.pdf'),
 ('ShopNow - Siber Olay Sonrası GRC İncelemesi',
  'VolkanMarket - Siber Olay Sonrası GRC İncelemesi',
  'GRC_Ustasi_Lab_06_volkanmarket_post_incident_grc_review.pdf'),
 ('FinTechX - Segregation of Duties',
  'VolkanFintek - Segregation of Duties',
  'GRC_Ustasi_Lab_07_volkanfintek_segregation_of_duties.pdf'),
 ('DataCore - Backup, Disaster Recovery ve Business Continuity',
  'VolkanVeri - Backup, Disaster Recovery ve Business Continuity',
  'GRC_Ustasi_Lab_08_volkanveri_backup_dr_bcp.pdf'),
 ('SecureBank - Uçtan Uca BT Denetimi',
  'Volkanbank - Uçtan Uca BT Denetimi',
  'GRC_Ustasi_Lab_09_volkanbank_end_to_end_it_audit.pdf'),
 ('GlobalFinance - Yönetim Kuruluna Siber Risk Raporlama',
  'VolkanFinans - Yönetim Kuruluna Siber Risk Raporlama',
  'GRC_Ustasi_Lab_10_volkanfinans_board_cyber_reporting.pdf'))


def rename_labs(apps, schema_editor):
    Lab = apps.get_model("skool", "SkoolLab")
    for old_title, new_title, filename in RENAMES:
        Lab.objects.using(schema_editor.connection.alias).filter(title=old_title).update(
            title=new_title, pdf=f"skool_labs/{filename}",
        )


class Migration(migrations.Migration):
    dependencies = [("skool", "0013_remove_meeting_alarm_device")]
    operations = [migrations.RunPython(rename_labs)]
