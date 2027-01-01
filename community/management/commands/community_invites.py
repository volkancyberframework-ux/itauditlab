from django.core.management.base import BaseCommand
from community.invites import send_next
from community.models import Session, Limit, now
from time import sleep


class Command(BaseCommand):
    def handle(self, **options):
        Session.objects.filter(expires__lt=now()).delete()
        Limit.objects.filter(expires__lt=now()).delete()
        for _ in range(25):
            if not send_next():
                break
            sleep(0.5)
