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
