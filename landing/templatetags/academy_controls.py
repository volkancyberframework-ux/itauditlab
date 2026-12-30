from django import template
from landing.enrollment import controls
from landing.academy import maintenance_active

register = template.Library()
register.simple_tag(maintenance_active, name='maintenance_active')

register.simple_tag(controls, name='notice_settings')
