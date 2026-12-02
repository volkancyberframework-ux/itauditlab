from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0043_course_attachment_storage")]

    operations = [
        migrations.AddField(
            model_name="course",
            name="cloned_intro_video_url",
            field=models.URLField(
                blank=True,
                verbose_name="Volkan Güler sesi (klon) bağlantısı",
                help_text="Dersin ikinci sürümü için Bunny oynatıcı bağlantısı.",
            ),
        ),
    ]
