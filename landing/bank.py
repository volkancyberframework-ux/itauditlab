import json
import re
from collections import Counter
from django.db import transaction
from django.shortcuts import render
from django.core.exceptions import PermissionDenied
from core.models import Course, TestQuestion, TestOption

@transaction.atomic
def import_bank(file):
    rows = json.load(file)['questions']
    groups = {f'{i}{j}' for i in range(1,6) for j in 'AB'}
    if Counter(r['subdomain'] for r in rows) != Counter({g:100 for g in groups}) or len({r['question'] for r in rows}) != 1000:
        raise ValueError('Gruplar veya soru sayıları hatalı.')
    courses = {}
    for course in Course.objects.select_for_update().filter(turkish_name__icontains='CISA').order_by('pk'):
        match = re.search(r'\bDomain\s*([1-5][AB])\b', course.turkish_name, re.I)
        if match:
            key = match[1].upper()
            if key in courses:
                raise ValueError('Birden fazla eşleşme '+key)
            courses[key] = course
    if set(courses) != groups:
        raise ValueError('Eksik ders '+str(groups-set(courses)))
    existing = {}
    for q in TestQuestion.objects.filter(course__in=courses.values()).prefetch_related('options'):
        existing[q.course_id,q.text] = q
    new = []
    for row in rows:
        course = courses[row['subdomain']]
        question, options, correct = row['question'], row['options'], row['correct_answer']
        if set(options)!=set('ABCD') or correct not in options or not 0<len(question.strip())<=500 or any(not 0<len(t.strip())<=300 for t in options.values()):
            raise ValueError('Geçersiz soru veya seçenek')
        old = existing.get((course.pk,question))
        choices = [(options[k], k==correct) for k in 'ABCD']
        if old:
            if not old.is_active or sorted((o.text,o.is_correct) for o in old.options.all())!=sorted(choices):
                raise ValueError('Mevcut soru çakışması '+str(old.pk))
            continue
        new.append((TestQuestion(course=course,text=question,explanation=row['explanation']),choices))
    TestQuestion.objects.bulk_create([q for q,_ in new],batch_size=100)
    TestOption.objects.bulk_create([TestOption(question=q,text=t,is_correct=c) for q,opts in new for t,c in opts],batch_size=400)
    return f'{len(new)} yeni soru. 1A–5B için 10 × 100 soru doğrulandı.'

def upload(request):
    if not request.user.is_superuser:
        raise PermissionDenied
    result = ''
    if request.method == 'POST':
        try:
            result = import_bank(request.FILES['bank'])
        except (KeyError,ValueError,TypeError,AttributeError) as error:
            result = 'İşlem iptal edildi. '+str(error)[:100]
    return render(request,'landing/bank.html',{'result':result})


def group_grc_cases(data):
    lessons = {}
    for row in data:
        n = row['ders_no']
        if type(n) is not int or n not in range(1, 81):
            raise ValueError('Geçersiz ders numarası.')
        lesson = lessons.setdefault(n, dict(lesson_number=n, course_id=row['course_id'],
                                            title=row['ders_adi'], questions=[]))
        if lesson['title'] != row['ders_adi'] or set(row['secenekler']) != set('ABCD'):
            raise ValueError(f'Ders veya seçenek uyuşmuyor: {n}')
        text = row['soru'].strip()
        # Keep every character, introducing only a paragraph break before the question.
        split = max(text.rfind(mark) for mark in ('. ', '? ', '! '))
        if split < 0:
            split = text.rfind(' ') - 1
        if split < 0:
            raise ValueError(f'Geçersiz soru: {n}')
        lesson['questions'].append(dict(
            id=row['id'], course_id=row['course_id'], lesson_number=n,
            scenario=text[:split+1], question=text[split+1:].strip(),
            options=[dict(key=k, text=v) for k,v in row['secenekler'].items()],
            correct_answer=row['dogru_cevap'], explanation=row['aciklama']))
    return list(lessons.values())


def grc_rows(file):
    from core.grcustasi_80_hour_program import LESSONS
    data = json.load(file)
    if isinstance(data, list) and data and 'ders_no' in data[0]:
        data = group_grc_cases(data)
    if len(data) != 80:
        raise ValueError('80 ders bekleniyor.')
    rows = {}
    ids = set()
    for lesson in data:
        n = lesson['lesson_number']
        if n not in range(1,81) or lesson['course_id'] != 71+n or len(lesson['questions']) != 100:
            raise ValueError('Ders eşlemesi hatalı.')
        if lesson['title'] != f'GRC Ustası {n:02d} — {LESSONS[n-1][0]}':
            raise ValueError(f'Başlık uyuşmuyor {n}')
        for item in lesson['questions']:
            if item['lesson_number'] != n or item['course_id'] != 71+n or item['id'] in ids:
                raise ValueError(f'Soru kimliği hatalı {n}')
            ids.add(item['id'])
            text = item['scenario'].strip()+'\n\n'+item['question'].strip()
            options = {o['key']:o['text'].strip() for o in item['options']}
            correct = item['correct_answer']
            explanation = item['explanation'].strip()
            if (len(item['options'])!=4 or set(options)!=set('ABCD') or correct not in options
                    or len(set(options.values()))!=4 or not all(0<len(t)<=300 for t in options.values())
                    or len(text)>500 or not explanation or not item['scenario'].strip() or not item['question'].strip()
                    or any('<' in t or '>' in t for t in [text,explanation,*options.values()])):
                raise ValueError(f'İçerik hatası {n}')
            rows[71+n,text] = (explanation,tuple((options[k],k==correct) for k in 'ABCD'))
    if Counter(pk for pk,_ in rows) != Counter({pk:100 for pk in range(72,152)}):
        raise ValueError('Tekrarlanan veya eksik kayıt.')
    return rows


def verify_grc(rows):
    found = set()
    matching = {}
    for q in TestQuestion.objects.filter(course_id__in=range(72,152)).values_list(
            'id','course_id','text','is_active','question_type','explanation'):
        pk,course,text,active,kind,explanation = q
        key = course,text
        if key not in rows:
            continue
        if key in found or not active or kind!='single' or explanation!=rows[key][0]:
            raise ValueError(f'Mevcut kayıtla çakışma {pk}')
        matching[pk]=key
        found.add(key)
    choices = {pk:[] for pk in matching}
    for pk,text,correct in TestOption.objects.filter(question_id__in=matching.keys()).order_by('pk').values_list('question_id','text','is_correct'):
        choices[pk].append((text,correct))
    if any(tuple(choices[pk])!=rows[key][1] for pk,key in matching.items()):
        raise ValueError('Seçenek doğrulaması başarısız.')
    return found


@transaction.atomic
def write_grc(rows):
    from core.grcustasi_80_hour_program import LESSONS
    courses = list(Course.objects.select_for_update().filter(pk__range=(72,151)).order_by('pk'))
    if len(courses)!=80:
        raise ValueError('80 ders bulunamadı.')
    for course in courses:
        n=course.pk-71
        if not course.is_test or course.turkish_name.strip()!=f'GRC Ustası {n:02d} — {LESSONS[n-1][0]}':
            raise ValueError(f'Canlı ders uyuşmuyor {course.pk} · {course.turkish_name}')
    existing=verify_grc(rows)
    questions=TestQuestion.objects.bulk_create([
        TestQuestion(course_id=pk,text=text,explanation=info[0])
        for (pk,text),info in rows.items() if (pk,text) not in existing
    ],batch_size=500)
    for start in range(0,len(questions),500):
        TestOption.objects.bulk_create([
            TestOption(question=q,text=text,is_correct=correct)
            for q in questions[start:start+500] for text,correct in rows[q.course_id,q.text][1]
        ],batch_size=2000)
    if verify_grc(rows)!=set(rows):
        raise ValueError('Kayıt sayısı uyuşmuyor.')
    return f'{len(questions)} yeni soru. 80 ders × 100 soru ve 32.000 seçenek doğrulandı.'


def grc_upload(request):
    if not request.user.is_superuser:
        raise PermissionDenied
    result=''
    if request.method=='POST':
        try:
            result=write_grc(grc_rows(request.FILES['bank']))
        except (KeyError,ValueError,TypeError,AttributeError) as error:
            result='İşlem iptal edildi. '+str(error)[:180]
    return render(request,'landing/bank.html',{'result':result,'grc':True})
