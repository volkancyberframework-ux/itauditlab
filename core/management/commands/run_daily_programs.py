from django.core.management.base import BaseCommand
from django.utils import timezone

from core.program_automation import (
    notify_telegram,
    format_daily_program_summary,
    run_daily_programs,
    send_daily_report_email,
)
from landing.traffic import send_daily_traffic_report
from skool.digest import send_daily_meeting_digest
from core.weekly_notifications import send_weekly_telegram_note


class Command(BaseCommand):
    help = "Vadesi gelen program içeriklerini açar, mail ve Telegram özeti gönderir."

    def handle(self, *args, **options):
        try:
            from mobile_api.program_mail import drain
            self.stdout.write(f'Mobil program e-postası gönderildi: {drain()}')
        except Exception as exc:
            self.stderr.write(f'Mobil program e-postaları bekliyor: {type(exc).__name__}')
        try:
            from django.core.management import call_command
            call_command('reconcile_siberkobi_chips', stdout=self.stdout, stderr=self.stderr)
        except Exception as exc:
            self.stderr.write(f'Siberkobi talep bildirimi kontrolü bekliyor: {type(exc).__name__}')
        run_date = timezone.localdate()
        stats = run_daily_programs(run_date)
        try:
            from mobile_api.daily_kpis import capture_report, format_report
            mobile_report, _ = capture_report(run_date)
            stats['mobile_kpi_report'] = format_report(mobile_report.payload)
        except Exception as exc:
            # KPI reporting must not interrupt lesson access or existing deliveries.
            stats['mobile_kpi_report'] = '⚠️ Mobil KPI raporu hazırlanamadı; rapor kontrol edilmeli.'
            self.stderr.write(self.style.WARNING(f'Mobil KPI raporu hazırlanamadı: {type(exc).__name__}'))
        summary = format_daily_program_summary(stats, run_date)
        telegram_summary = format_daily_program_summary(
            stats, run_date, include_student_details=False, include_mobile_kpis=False,
        )
        self.stdout.write(summary)
        # Each delivery is independent: a temporary SMTP or Telegram failure
        # must not prevent traffic and meeting reports from being attempted.
        try:
            notify_telegram(telegram_summary)
        except Exception as exc:
            self.stderr.write(self.style.WARNING(f'Program Telegram özeti gönderilemedi: {exc}'))
        try:
            send_daily_report_email(summary, run_date)
        except Exception as exc:
            self.stderr.write(self.style.WARNING(f'Program e-posta özeti gönderilemedi: {exc}'))
        try:
            sent = send_daily_traffic_report(run_date - timezone.timedelta(days=1))
            self.stdout.write('Günlük trafik raporu gönderildi.' if sent else 'Günlük trafik raporu zaten gönderilmiş.')
        except Exception as exc:
            # Eğitim erişim otomasyonunu trafik raporundaki geçici bir sorun yüzünden durdurma.
            self.stderr.write(self.style.WARNING(f'Trafik raporu gönderilemedi: {exc}'))
        try:
            sent = send_daily_meeting_digest(run_date)
            self.stdout.write('Günlük görüşme özeti gönderildi.' if sent else 'Günlük görüşme özeti zaten gönderilmiş.')
        except Exception as exc:
            # Eğitim erişim otomasyonunu Telegram'daki geçici bir sorun yüzünden durdurma.
            self.stderr.write(self.style.WARNING(f'Görüşme özeti gönderilemedi: {exc}'))
        try:
            sent = send_weekly_telegram_note(run_date)
            self.stdout.write('Haftalık Telegram notu gönderildi.' if sent else 'Haftalık Telegram notu boş veya zaten gönderilmiş.')
        except Exception as exc:
            self.stderr.write(self.style.WARNING(f'Haftalık Telegram notu gönderilemedi: {exc}'))
        try:
            from core.progress_guard import send_morning_violations
            count = send_morning_violations(run_date)
            self.stdout.write(f'Program ihlali sabah bildirimi: {count}')
        except Exception as exc:
            self.stderr.write(self.style.WARNING(f'Program ihlali bildirimi gönderilemedi: {type(exc).__name__}'))
        try:
            from core.grc_answer_keys import retry_notices
            count = retry_notices()
            self.stdout.write(f'Cevap anahtarı Telegram yeniden denemeleri: {count}')
        except Exception as exc:
            self.stderr.write(self.style.WARNING(f'Cevap anahtarı bildirimi bekliyor: {type(exc).__name__}'))
        # Persist monitoring independently of normal course-release email delivery.
        from core.student_monitoring import capture_snapshot
        snapshot, created = capture_snapshot()
        self.stdout.write(f"Öğrenci izleme özeti: {snapshot.reporting_date} ({'kaydedildi' if created else 'zaten kayıtlı'}).")
        if stats["failed"]:
            raise RuntimeError(f"{stats['failed']} öğrenci için mail gönderilemedi")
