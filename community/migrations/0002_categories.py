from django.db import migrations


def seed(apps, schema_editor):
    C = apps.get_model("community", "Category")
    C.objects.using(schema_editor.connection.alias).bulk_create(
        [
            C(name=n)
            for n in "Duyurular|Genel|Siber Güvenlik|GRC|CISA|CISM|Kariyer|İş İlanları|Kaynaklar".split(
                "|"
            )
        ]
    )


class Migration(migrations.Migration):
    dependencies = [("community", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
