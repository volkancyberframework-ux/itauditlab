from urllib.parse import urlsplit

from django.db import migrations


BUNNY_EMBED = "https://iframe.mediadelivery.net/embed/478437/"
# Course ID -> accepted existing video IDs, then the matching cloned edition.
LESSONS = {
    36: (('c20e2fd7-70e4-4c21-88ef-23e2ec35a489', 'a67620d3-868a-4b54-8915-f3d28395cd27'), '36806230-bc60-462d-86af-06528316e2e9'),
    37: (('e08a18e9-278a-42ed-98bf-6fdf029bab52', '411cffec-a919-4fce-bbb1-838010c06c65'), '0cc7b0f9-f401-4d4c-ae54-9f4040f42aa0'),
    38: (('408a2e8f-0e37-4895-af23-dda464a7cc1f', 'f46543b8-2340-4c5c-8df1-0d49942106cc'), '2d16ac45-3607-402c-b951-827b1daa44c7'),
    39: (('98bd8b73-b239-4605-babd-08e9f25c729b', '8ca7cb8a-9c45-4a02-b15c-22df90bd95a0'), '8ead6dda-c36f-44b7-9cac-250a5d35dce9'),
    40: (('c3a2f760-975a-4bce-aeed-445480747d6f', 'e7475355-e12b-424c-a227-48be1945ba9e'), 'f4caab81-0d76-49b4-a0bb-fd63ed30f2fb'),
    41: (('8201d286-c769-4356-96e6-d8012a4ac2b6', 'a70c6c91-35f0-43cd-a544-3c18bea9cceb'), '34149b3f-0c3a-4b31-a10c-d7b2c6f8ed8e'),
    42: (('playlist.m3u8', '203bd3d4-23a7-4522-9924-0c88937b2891'), 'e71d157e-1e5d-45a2-86e6-1a14a96285ea'),
    43: (('56243808-2f4a-43c0-b043-651e2a9b589b', 'cc9ca016-d764-41a5-a521-db12ded4dbc4'), '0aed50dc-0854-4c8a-aa49-15ba622404e1'),
    44: (('915c76bc-4c4d-4ff7-9115-71ad44309e0f', '1e1a2f92-d95d-465f-bec3-faaa7c3eb718'), 'dc48a3f8-c2ec-4a91-bd68-0f97e0cfd0d4'),
    45: (('c49cc9e1-8407-433d-a9ae-9cdab839a5b8', 'fe4bb656-4fde-45c8-8175-0304fbceda82'), '0f7e2ebe-fe6d-49c9-9195-ca6853ce075e'),
    46: (('7f0742e1-8a58-4cfa-88f2-330745e4fee8', '709c1180-10d0-45d5-a110-70fb39de194d'), 'd0197b43-25b6-4076-9fc1-00809eb3a207'),
    47: (('238cab67-9da2-475e-972a-83ec16c18d70', 'ceddb600-fc4f-459f-9854-bf2466dc07c7'), '9a9d4d48-9443-437d-969a-e2987ef9c07a'),
    201: (('5cce570a-f74a-40d1-81eb-0c5a684aebfa', '88ce58e0-6a68-46c4-9976-88af5dfeac74'), '8c54d198-3fbd-4825-904d-f4a83572cf92'),
    202: (('d0c152d4-2ff9-400b-affc-dceeef298aa0', 'a3913c72-ca5c-4d26-87ba-407ef4f33761'), '1ef8006c-c3af-40e1-8c0f-d753a8442351'),
    203: (('36819433-b75a-420a-a8e1-569e247b9919', '8cf2acf5-e477-43bc-b01d-eeb9da6a0b6d'), '84717777-4bde-49be-89ae-e2ffda70ac3d'),
    204: (('43a19c38-366e-4a74-a6ab-c68fef1c6a50', '3a287946-bf3c-4633-baf8-5de070be8a7e'), '557c783e-82ff-403d-9f04-2f9e83e4fd8d'),
    205: (('238cab67-9da2-475e-972a-83ec16c18d70', 'ceddb600-fc4f-459f-9854-bf2466dc07c7'), '9a9d4d48-9443-437d-969a-e2987ef9c07a'),
}


def link_editions(apps, schema_editor):
    course = apps.get_model("core", "Course")
    records = course.objects.using(schema_editor.connection.alias)
    for course_id, (original_ids, clone_id) in LESSONS.items():
        item = records.filter(pk=course_id, course_type="test").only("intro_video_url").first()
        if item is None or not item.intro_video_url:
            continue
        original_id = urlsplit(item.intro_video_url.strip()).path.rstrip("/").rsplit("/", 1)[-1]
        if original_id.lower() in original_ids:
            records.filter(pk=course_id, cloned_intro_video_url="").update(
                cloned_intro_video_url=BUNNY_EMBED + clone_id,
            )


def unlink_editions(apps, schema_editor):
    course = apps.get_model("core", "Course")
    records = course.objects.using(schema_editor.connection.alias)
    for course_id, (_, clone_id) in LESSONS.items():
        records.filter(pk=course_id, cloned_intro_video_url=BUNNY_EMBED + clone_id).update(
            cloned_intro_video_url="",
        )


class Migration(migrations.Migration):
    dependencies = [("core", "0044_course_cloned_intro_video_url")]

    operations = [migrations.RunPython(link_editions, unlink_editions)]
