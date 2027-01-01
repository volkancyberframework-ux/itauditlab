from django.test import TestCase, Client, override_settings
from django.core import mail
from django.contrib.auth.hashers import make_password
from django.core.files.uploadedfile import SimpleUploadedFile
from .models import *
from .invites import send_next, token
from .views import ROOT, digest
from pypdf import PdfWriter
from io import BytesIO


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
)
class Community(TestCase):
    def setUp(self):
        self.a, self.b, self.c = [
            Member.objects.create(
                email=f"{n.lower()}@example.com",
                name=n,
                password=make_password("demo-password"),
                admin=n == "Volkan",
            )
            for n in ("Volkan", "A", "B")
        ]
        self.admin, self.one, self.two = [Client() for _ in range(3)]
        for c, x in zip((self.admin, self.one, self.two), (self.a, self.b, self.c)):
            res = c.post(ROOT + "giris/", dict(email=x.email, password="demo-password"))
            self.assertEqual(res.status_code, 302)
            self.assertNotIn("sessionid", res.cookies)

    def test_auth(self):
        self.assertEqual(Client().get(ROOT).status_code, 302)
        self.assertEqual(
            Client(enforce_csrf_checks=True).post(ROOT + "giris/").status_code, 403
        )
        self.assertEqual(self.one.get(ROOT + "yonetim/").status_code, 403)
        self.admin.post(ROOT + "yonetim/", dict(act="suspend", id=self.b.pk))
        self.assertEqual(self.one.get(ROOT).status_code, 302)
        self.admin.post(ROOT + "yonetim/", dict(act="suspend", id=self.b.pk))
        self.assertEqual(self.one.get(ROOT).status_code, 302)

    def test_feed(self):
        self.assertNotContains(self.one.get(ROOT), "Yeni gönderi paylaş")
        self.assertEqual(
            self.one.post(ROOT + "yayin/", {"title": "a", "body": "b"}).status_code, 403
        )
        self.admin.post(
            ROOT + "yayin/",
            {"title": "a", "body": "**test** <script>alert(1)</script>"},
        )
        item = Post.objects.get()
        self.assertContains(self.one.get(ROOT), "&lt;script&gt;")
        self.assertTrue(
            self.one.post(ROOT + "yorum/", dict(id=item.pk, act="like")).json()["liked"]
        )
        self.one.post(ROOT + "yorum/", dict(id=item.pk, body="merhaba"))
        cid = Comment.objects.get().pk
        self.assertEqual(
            self.two.post(
                ROOT + "yorum/", dict(id=item.pk, act="delete", comment=cid)
            ).status_code,
            403,
        )
        self.two.post(ROOT + "yorum/", dict(id=item.pk, comment=cid, body="yanıt"))
        self.assertEqual(Comment.objects.count(), 2)
        self.assertNotContains(self.two.get(ROOT + "?id=" + str(item.pk)), self.b.email)

    def test_chat(self):
        url = ROOT + "mesajlar/?id=" + str(self.b.pk)
        stream = BytesIO()
        doc = PdfWriter()
        doc.add_blank_page(width=100, height=100)
        doc.write(stream)
        self.one.post(url, dict(act="typing"))
        self.assertTrue(self.admin.get(url + "&after=0").json()["typing"])
        self.one.post(
            url, dict(body="selam", file=SimpleUploadedFile("x.pdf", stream.getvalue()))
        )
        self.assertEqual(self.two.get(url + "&after=0").status_code, 403)
        self.assertEqual(self.two.post(url, dict(body="test")).status_code, 403)
        self.assertEqual(
            self.two.get(
                ROOT + "dosya/?id=" + str(Attachment.objects.get().pk)
            ).status_code,
            403,
        )
        self.assertIn("selam", self.admin.get(url + "&after=0").json()["html"])
        self.admin.post(url, dict(body="yanıt"))
        self.assertIn("yanıt", self.one.get(url + "&after=1").json()["html"])

    def test_pulse(self):
        for _ in range(3):
            self.one.post(ROOT + "nabiz/", dict(beat=1))
        self.assertEqual(Notice.objects.count(), 1)
        self.assertEqual(self.admin.post(ROOT + "nabiz/").json()["online"], 1)
        self.assertFalse(self.two.post(ROOT + "nabiz/").json()["people"])

    def test_batch(self):
        url = ROOT + "yonetim/toplu/"
        raw = (
            "email,first_name,last_name\n"
            + "\n".join(f"u{i}@example.org,A,B" for i in range(1000))
            + "\nU1@example.org\nbad\na@example.com"
        )
        self.assertContains(self.admin.post(url, dict(raw=raw)), "1000 yeni")
        for _ in range(2):
            self.admin.post(url, dict(raw=raw, act="create", preview=digest(raw)))
        self.assertEqual(Member.objects.count(), 1003)
        self.assertEqual(len(mail.outbox), 0)
        x = Member.objects.get(email="u1@example.org")
        self.admin.post(ROOT + "yonetim/", dict(act="invite", selected=[x.pk]))
        self.assertTrue(send_next())
        self.assertEqual(len(mail.outbox), 1)
        x.refresh_from_db()
        data = dict(
            token=token(x), password="Test-smoke-48155", confirm="Test-smoke-48155"
        )
        self.assertEqual(Client().post(ROOT + "aktivasyon/", data).status_code, 302)
        self.assertContains(Client().post(ROOT + "aktivasyon/", data), "geçersiz")

    def test_pages(self):
        for path in [
            "",
            "yonetim/",
            "profil/",
            "bildirimler/",
            "mesajlar/",
            "yonetim/toplu/",
            "mesajlar/?id=" + str(self.b.pk),
        ]:
            self.assertEqual(self.admin.get(ROOT + path).status_code, 200, path)
        for path in ["/", "/login/"]:
            self.assertLess(Client().get(path).status_code, 400)

    def test_reset(self):
        self.one.post(ROOT + "sifremi-unuttum/", {"email": self.b.email})
        link = mail.outbox[0].body.split("#")[1].split()[0]
        payload = dict(
            token=link, password="changed-pass-8235", confirm="changed-pass-8235"
        )
        self.assertEqual(Client().post(ROOT + "aktivasyon/", payload).status_code, 302)
        self.assertEqual(self.one.get(ROOT).status_code, 302)
        self.assertContains(Client().post(ROOT + "aktivasyon/", payload), "geçersiz")

    def test_csv(self):
        url = ROOT + "yonetim/toplu/"
        data = b"email,first_name,last_name\r\na1@example.org,Test,Person\r\n"
        r = self.admin.post(url, {"csv": SimpleUploadedFile("users.csv", data)})
        self.assertContains(r, "1 yeni")
        self.admin.post(
            url,
            dict(
                act="create",
                raw=data.decode(),
                preview=digest(data.decode().replace("\r\n", "\n")),
            ),
        )
        self.assertTrue(Member.objects.filter(name="Test Person").exists())
        self.assertFalse(mail.outbox)

    def test_closed(self):
        item = Post.objects.create(title="test", body="test", closed=True)
        self.assertEqual(
            self.one.post(ROOT + "yorum/", dict(body="test", id=item.pk)).status_code,
            403,
        )
        self.assertEqual(
            self.one.post(
                ROOT + "profil/",
                dict(name="A", avatar=SimpleUploadedFile("x.jpg", b"bad")),
            ).status_code,
            400,
        )

    @override_settings(
        GRCUSTASI_TELEGRAM_ADMIN_CHAT_ID="123",
        GRCUSTASI_TELEGRAM_WEBHOOK_SECRET="synthetic",
    )
    def test_bot(self):
        from unittest.mock import patch
        from django.urls import reverse

        def call(text, actor=123, kind="private", key="synthetic"):
            return Client().post(
                reverse("skool:telegram_webhook"),
                {
                    "message": {
                        "from": {"id": actor},
                        "chat": {"id": 123, "type": kind},
                        "text": text,
                    }
                },
                content_type="application/json",
                HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN=key,
            )

        with patch("skool.views.send_telegram") as send, patch(
            "skool.views.set_telegram_account_access"
        ) as other:
            text = "disable topluluk A@example.com"
            self.assertEqual(call(text, key="bad").status_code, 403)
            call(text, actor=12)
            call(text, kind="group")
            self.b.refresh_from_db()
            self.assertFalse(self.b.suspended)
            call(text)
            self.b.refresh_from_db()
            self.assertTrue(self.b.suspended)
            self.assertEqual(self.one.get(ROOT).status_code, 302)
            call("enable topluluk a@example.com")
            self.b.refresh_from_db()
            self.assertFalse(self.b.suspended)
            self.assertEqual(self.one.get(ROOT).status_code, 302)
            call("disable topluluk volkan@example.com")
            self.a.refresh_from_db()
            self.assertFalse(self.a.suspended)
            self.assertEqual(send.call_count, 3)
            other.assert_not_called()

    def test_owner(self):
        self.a.delete()
        client = Client()
        client.post(ROOT + "sifremi-unuttum/", {"email": "fake@example.net"})
        self.assertEqual(len(mail.outbox), 0)
        client.post(ROOT + "sifremi-unuttum/", {"email": "volkan@grcustasi.com"})
        link = mail.outbox[0].body.split("#")[1].split()[0]
        self.assertEqual(
            client.post(
                ROOT + "aktivasyon/",
                dict(
                    token=link,
                    password="changed-pass-8235",
                    confirm="changed-pass-8235",
                ),
            ).status_code,
            302,
        )
        client.post(
            ROOT + "giris/",
            dict(email="volkan@grcustasi.com", password="changed-pass-8235"),
        )
        self.assertContains(client.get(ROOT), "CSV ile üye ekle")
