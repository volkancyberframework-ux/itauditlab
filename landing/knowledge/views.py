import json
from pathlib import Path

from django.conf import settings
from django.http import Http404
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET

from ..bootcamp_catalog import BOOTCAMPS_BY_KEY, program_card
from .courses import COURSES

ROOT = Path(__file__).parent
CATEGORIES = {
    'grc': 'GRC', 'cisa': 'CISA', 'cism': 'CISM', 'it-audit': 'BT Denetimi',
    'risk-management': 'Risk Yönetimi', 'iso-27001': 'ISO 27001',
    'ot-security': 'OT Güvenliği', 'kariyer': 'Siber Güvenlik Kariyeri',
}
CATEGORY_DETAILS = {
    'grc': ('İş hedefi, risk, kontrol ve kanıt ilişkisini kurun.', 'grc-kariyer-testi', 'grc'),
    'cisa': ('CISA çalışma alanlarını vaka sorularıyla keşfedin.', 'cisa-testi', 'cisa'),
    'cism': ('Yönetişim, güvenlik riski, program ve olay kararlarını çalışın.', 'cism-testi', 'cism'),
    'it-audit': ('Kriter, örneklem, kanıt ve bulgu arasındaki bağlantıyı kurun.', 'denetci-degerlendirmesi', 'it-audit'),
    'risk-management': ('BT risklerini tanımlama, sahiplik ve işleme kararları üzerinde çalışın.', 'soru-bankasi', 'grc'),
    'iso-27001': ('BGYS kapsamı, kontrol gerekçesi ve iç denetimle başlayın.', 'soru-bankasi', 'grc'),
    'ot-security': ('Üretim süreçleri, varlık envanteri ve güvenli bakım kararlarını inceleyin.', 'soru-bankasi', 'ot'),
    'kariyer': ('GRC rollerini karşılaştırın ve kendi öğrenme planınızı oluşturun.', 'kariyer-yol-haritasi', 'grc'),
}
TOOLS = {
    'grc-kariyer-testi': ('GRC kariyer uygunluk testi', 'İş tercihlerinize göre keşfedebileceğiniz rolleri görün.'),
    'cisa-testi': ('CISA sınavına hazırlık testi', 'Beş çalışma alanında bilginizi örnek vakalarla değerlendirin.'),
    'cism-testi': ('CISM bilgi seviyesi testi', 'Dört alanda güvenlik yönetimi kararlarını değerlendirin.'),
    'denetci-degerlendirmesi': ('BT denetçisi yetkinlik değerlendirmesi', 'Kanıt, örnekleme ve bulgu yazma yetkinliklerinizi değerlendirin.'),
    'kariyer-yol-haritasi': ('GRC kariyer yol haritası', 'Hedefinize ve haftalık zamanınıza göre bir çalışma planı oluşturun.'),
    'soru-bankasi': ('GRC soru bankası', 'Özgün soruları konuya göre süzün ve gerekçeli yanıtları inceleyin.'),
}
PROGRAMS = {
    'cisa': ('CISA Eğitimini İncele', 'knowledge_cisa_course'),
    'it-audit': ('BT Denetimi Eğitimini İncele', COURSES['it-audit']['route']),
    'cism': ('CISM Eğitimini İncele', COURSES['cism']['route']),
    'ot': ('OT Güvenliği Eğitimini İncele', 'ot_bootcamp'),
    'grc': ('GRC Eğitimini İncele', COURSES['grc']['route']),
}


def program_link(key):
    if key in PROGRAMS:
        label, route = PROGRAMS[key]
        return label, reverse(f'landing:{route}')


def load(name):
    return json.loads((ROOT / f'{name}.json').read_text(encoding='utf-8'))


def articles():
    return [item for item in load('articles') if item['status'] == 'published']


def article_path(item):
    return reverse('landing:knowledge_article', args=[item['category'], item['slug']])


def canonical(path):
    return settings.PUBLIC_BASE_URL.rstrip('/') + path


def page(request, template, title, description, **context):
    url = canonical(request.path)
    return render(request, f'landing/knowledge/{template}.html', {
        'title': title, 'description': description, 'canonical': url,
        'schema': {'@context': 'https://schema.org', 'url': url, 'name': title,
                   'description': description, 'inLanguage': 'tr', **context.pop('schema', {})},
        **context,
    })


@require_GET
def index(request, category=None):
    if category is not None and category not in CATEGORIES:
        raise Http404
    groups = [(key, label, reverse('landing:knowledge_category', args=[key]))
              for key, label in CATEGORIES.items()]
    entries = [(item, article_path(item)) for item in articles()
               if category is None or item['category'] == category]
    description, tool, program = CATEGORY_DETAILS.get(category, (
        'GRC, CISA, CISM, BT denetimi, risk, ISO 27001, OT ve kariyer için Türkçe öğrenme kaynakları.',
        None, None,
    ))
    response = page(request, 'index', CATEGORIES.get(category, 'GRC Bilgi Merkezi'), description,
                    groups=groups, entries=entries, category=category,
                    tool=(tool, TOOLS[tool][0]) if tool else None, program=program_link(program),
                    schema={'@type': 'CollectionPage'})
    if category and not entries:
        response['X-Robots-Tag'] = 'noindex'
    return response


@require_GET
def article(request, category, slug):
    rows = articles()
    item = next((row for row in rows if (row['category'], row['slug']) == (category, slug)), None)
    if not item:
        raise Http404
    related = [(row['title'], article_path(row)) for row in rows if row['slug'] in item['related']]
    return page(request, 'article', item['title'], item['intro'], item=item, related=related,
                category_label=CATEGORIES[category], program=program_link('it-audit' if category == 'it-audit' else item['program']),
                schema={'@type': 'Article', 'headline': item['title'],
                        'author': {'@type': 'Person', 'name': item['author']},
                        'mainEntityOfPage': canonical(request.path)})


@require_GET
def tools(request, slug=None):
    if slug is None:
        return page(request, 'tools', 'Ücretsiz GRC araçları',
                    'Türkçe uygulama testleri, soru bankası ve kişiselleştirilmiş çalışma planı.',
                    tools=TOOLS, schema={'@type': 'CollectionPage'})
    if slug not in TOOLS:
        raise Http404
    title, description = TOOLS[slug]
    questions = [q for q in load('questions') if slug == 'soru-bankasi' or slug in q['tools']]
    program = {'cisa-testi': 'cisa', 'cism-testi': 'cism',
               'denetci-degerlendirmesi': 'it-audit'}.get(slug, 'grc')
    return page(request, 'tool', title, description, tool=slug, questions=questions,
                program=program_link(program), ot_program=program_link('ot'), schema={'@type': 'WebPage'})


@require_GET
def cisa_course(request):
    product = program_card(BOOTCAMPS_BY_KEY['cisa'], 'tr', timezone.now())
    return page(
        request, 'cisa_course', 'CISA Eğitimi ve Sınav Hazırlığı',
        'CISA sınavına Türkçe hazırlanın. BT denetimi vakaları, uygulamalı çalışmalar ve birebir görüşmelerle ilerleyin. Programı, güncel ücreti ve kayıt koşullarını inceleyin.',
        product=product,
        schema={'@type': 'Course', 'provider': {'@type': 'Organization', 'name': 'GRC Ustası',
                                               'url': canonical('/')}},
    )


@require_GET
def education_course(request, course_key):
    course = COURSES[course_key]
    product = program_card(BOOTCAMPS_BY_KEY[course['product']], 'tr', timezone.now())
    return page(
        request, 'education_course', course['title'], course['description'],
        course=course, product=product,
        schema={'@type': 'Course', 'provider': {'@type': 'Organization', 'name': 'GRC Ustası',
                                               'url': canonical('/')}},
    )


def sitemap_paths():
    yield reverse('landing:knowledge_cisa_course')
    for course in COURSES.values():
        yield reverse(f"landing:{course['route']}")
    yield reverse('landing:knowledge_index')
    yield reverse('landing:knowledge_tools')
    for slug in TOOLS:
        yield reverse('landing:knowledge_tool', args=[slug])
    published = articles()
    for category in CATEGORIES:
        if any(item['category'] == category for item in published):
            yield reverse('landing:knowledge_category', args=[category])
    for item in published:
        yield article_path(item)
