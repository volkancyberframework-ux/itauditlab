import json

from django import template
from django.utils.safestring import mark_safe

register = template.Library()


@register.simple_tag
def schema_json(data):
    return mark_safe(json.dumps(data, ensure_ascii=False).replace('<', r'\u003c'))
