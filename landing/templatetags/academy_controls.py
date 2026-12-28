from django import template
from landing.academy import maintenance_active

register = template.Library()
register.simple_tag(maintenance_active, name='maintenance_active')
