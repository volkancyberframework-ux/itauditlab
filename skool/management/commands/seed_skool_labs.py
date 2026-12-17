import hashlib
from pathlib import Path

from django.core.files import File
from django.core.management.base import BaseCommand, CommandError

from skool.lab_catalog import LABS
from skool.models import SkoolLab


def file_digest(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class Command(BaseCommand):
    help = "GRC Ustası laboratuvar PDF'lerini medya diskine ve çalışma kütüphanesine yükler."

    def handle(self, *args, **options):
        assets = Path(__file__).resolve().parents[2] / "lab_assets"
        missing = [filename for _, _, filename, _ in LABS if not (assets / filename).is_file()]
        if missing:
            raise CommandError("Paketlenmiş laboratuvar dosyaları bulunamadı: " + ", ".join(missing))

        created = updated = unchanged = 0
        for order, title, filename, description in LABS:
            source_path = assets / filename
            lab, was_created = SkoolLab.objects.get_or_create(
                title=title,
                defaults={"description": description, "order": order, "is_active": True},
            )

            target_name = f"skool_labs/{filename}"
            stored_matches = False
            if lab.pdf and lab.pdf.name == target_name:
                try:
                    stored_matches = file_digest(source_path) == file_digest(Path(lab.pdf.path))
                except (FileNotFoundError, NotImplementedError, OSError):
                    stored_matches = False

            changed_fields = []
            if lab.description != description:
                lab.description = description
                changed_fields.append("description")
            if lab.order != order:
                lab.order = order
                changed_fields.append("order")
            if not lab.is_active:
                lab.is_active = True
                changed_fields.append("is_active")

            if not stored_matches:
                if lab.pdf:
                    lab.pdf.storage.delete(target_name)
                with source_path.open("rb") as source:
                    lab.pdf.save(filename, File(source), save=False)
                changed_fields.append("pdf")

            if changed_fields:
                lab.save(update_fields=tuple(dict.fromkeys(changed_fields)))

            if was_created:
                created += 1
            elif changed_fields:
                updated += 1
            else:
                unchanged += 1

        self.stdout.write(self.style.SUCCESS(
            f"GRC Ustası laboratuvarları hazır: {created} oluşturuldu, "
            f"{updated} güncellendi, {unchanged} değişmedi."
        ))
