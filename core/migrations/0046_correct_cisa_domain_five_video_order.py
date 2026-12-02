from django.db import migrations


PLAY = "https://iframe.mediadelivery.net/play/478437/"
SHORT = PLAY + "ceddb600-fc4f-459f-9854-bf2466dc07c7"
LONG = PLAY + "2a77e1dc-7b59-4eb5-9357-1c914cb2894e"
CLONE = "https://iframe.mediadelivery.net/embed/478437/9a9d4d48-9443-437d-969a-e2987ef9c07a"


def update_links(apps, schema_editor, *, reverse=False):
    records = apps.get_model("core", "Course").objects.using(schema_editor.connection.alias)
    for lesson, before, after in ((47, SHORT, LONG), (48, LONG, SHORT)):
        if reverse:
            before, after = after, before
        records.filter(pk=lesson, intro_video_url=before).update(
            intro_video_url=after,
            cloned_intro_video_url=CLONE if after == SHORT else "",
        )


def correct_links(apps, schema_editor):
    update_links(apps, schema_editor)


def restore_links(apps, schema_editor):
    update_links(apps, schema_editor, reverse=True)


class Migration(migrations.Migration):
    dependencies = [("core", "0045_cisa_bootcamp_video_editions")]
    operations = [migrations.RunPython(correct_links, restore_links)]
