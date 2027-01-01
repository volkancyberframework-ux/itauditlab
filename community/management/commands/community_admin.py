from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.hashers import make_password
from getpass import getpass
from community.models import Member


class Command(BaseCommand):
    def add_arguments(self, p):
        p.add_argument("email")

    def handle(self, email, **kw):
        email = email.strip().lower()
        validate_email(email)
        if (
            Member.objects.filter(admin=True).exists()
            or Member.objects.filter(email=email).exists()
        ):
            raise CommandError("Yönetici veya adres zaten var.")
        pw = getpass("Şifre: ")
        validate_password(pw)
        if len(pw) < 12 or pw != getpass("Tekrar: "):
            raise CommandError("En az 12 karakter ve iki giriş aynı olmalı.")
        Member.objects.create(
            email=email, name="Volkan Güler", admin=True, password=make_password(pw)
        )
