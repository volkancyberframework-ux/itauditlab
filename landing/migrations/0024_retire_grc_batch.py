"""Retire only the exact verified GRC import. Keep unrelated questions and all courses."""
import hashlib
import json
from django.db import migrations

PROMPTS = ['Denetçi hangi gerekçeye dayanmalıdır?', 'Denetçi hangi riski öncelikle değerlendirmelidir?', 'Denetçinin bir sonraki adımı ne olmalıdır?', 'En uygun doğrulama kanıtı hangisidir?', 'En uygun düzeltici faaliyet hangisidir?', 'Hangi kabul ölçütü en uygundur?', 'Hangi kontrol beklentisi doğrudan ilgilidir?', 'Kapanış öncesi en uygun işlem nedir?', 'Risk yanıtı planında hangi yaklaşım en uygundur?', 'Yönetici özetinde hangi iş etkisi vurgulanmalıdır?']
EXPECTED = '6483925792c07737aa88bcd2bd811613977122ba557b70b9ddfce960a07a73dc'


def fingerprint(rows):
    return hashlib.sha256(json.dumps(sorted(rows),ensure_ascii=False,separators=(',',':')).encode()).hexdigest()


def retire(apps,schema_editor):
    db = schema_editor.connection.alias
    questions = apps.get_model('core','TestQuestion').objects.using(db)
    options = apps.get_model('core','TestOption').objects.using(db)
    selected = {}
    for pk,course,text,explanation in questions.select_for_update().filter(
            course_id__in=range(72,152),question_type='single',text__contains='\n\n'
    ).values_list('pk','course_id','text','explanation'):
        if text.rsplit('\n\n',1)[-1] in PROMPTS:
            selected[pk] = (course,text,explanation,[])
    if not selected:
        return
    for qid,text,correct in options.select_for_update().filter(question_id__in=list(selected)).order_by(
            'pk').values_list('question_id','text','is_correct'):
        selected[qid][3].append((text,correct))
    if len(selected)!=8000 or fingerprint(selected.values())!=EXPECTED:
        print('GRC removal skipped: dataset differs from verified backup')
        return
    removed, counts = questions.filter(pk__in=list(selected)).delete()
    if removed!=40000 or counts.get('core.TestQuestion')!=8000 or counts.get('core.TestOption')!=32000:
        raise ValueError('Unexpected dependency count, rolling back GRC removal')


class Migration(migrations.Migration):
    dependencies=[('landing','0023_academyoffer_enrollment_email_body_and_more')]
    operations=[migrations.RunPython(retire,migrations.RunPython.noop)]
