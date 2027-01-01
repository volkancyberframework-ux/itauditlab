from django.db import models as m
from django.utils.timezone import now
from datetime import timedelta


class Member(m.Model):
    email = m.EmailField(unique=True)
    name = m.CharField(max_length=120, default="Üye")
    bio = m.TextField(blank=True)
    avatar = m.BinaryField(null=True)
    admin = m.BooleanField(default=False)
    favorite = m.BooleanField(default=False)
    suspended = m.BooleanField(default=False)
    password = m.CharField(max_length=160, blank=True)
    created = m.DateTimeField(default=now)
    login = m.DateTimeField(null=True, db_index=True)
    seen = m.DateTimeField(null=True, db_index=True)
    alert = m.DateTimeField(null=True)
    version = m.PositiveIntegerField(default=0)
    invited = m.DateTimeField(null=True)
    queued = m.BooleanField(default=False, db_index=True)
    failed = m.BooleanField(default=False)
    watch = m.CharField(default="all", max_length=10)
    sound = m.BooleanField(default=False)
    desktop = m.BooleanField(default=False)

    @property
    def online(self):
        return (
            self.seen
            and self.seen > now() - timedelta(seconds=90)
            and not self.suspended
        )

    @property
    def status(self):
        return (
            "Askıya alındı"
            if self.suspended
            else (
                "Aktif"
                if self.password
                else (
                    "Gönderilemedi"
                    if self.failed
                    else (
                        "Sırada"
                        if self.queued
                        else "Davet gönderildi" if self.invited else "Davet bekliyor"
                    )
                )
            )
        )

    class Meta:
        constraints = [
            m.UniqueConstraint(
                fields=["admin"],
                condition=m.Q(admin=True),
                name="community_single_admin",
            )
        ]


def member():
    return m.ForeignKey(Member, on_delete=m.CASCADE, related_name="+")


class Session(m.Model):
    key = m.CharField(primary_key=True, max_length=64)
    user = member()
    expires = m.DateTimeField(db_index=True)


class Limit(m.Model):
    key = m.CharField(primary_key=True, max_length=64)
    expires = m.DateTimeField(db_index=True)
    hits = m.IntegerField(default=0)


class Category(m.Model):
    name = m.CharField(max_length=60, unique=True)


class Post(m.Model):
    title = m.CharField(max_length=170)
    body = m.TextField()
    category = m.ForeignKey(Category, null=True, on_delete=m.SET_NULL)
    pinned = m.BooleanField(default=False)
    closed = m.BooleanField(default=False)
    created = m.DateTimeField(default=now)
    likes = m.ManyToManyField(Member, related_name="+")
    views = m.ManyToManyField(Member, related_name="views")

    class Meta:
        indexes = [m.Index(fields=["-pinned", "-id"])]


class Comment(m.Model):
    post = m.ForeignKey(Post, on_delete=m.CASCADE)
    user = member()
    body = m.TextField()
    parent = m.ForeignKey("self", on_delete=m.SET_NULL, null=True)
    likes = m.ManyToManyField(Member, related_name="+")
    created = m.DateTimeField(default=now)


class Message(m.Model):
    student = member()
    sender = member()
    body = m.TextField()
    reply = m.ForeignKey("self", on_delete=m.SET_NULL, null=True)
    created = m.DateTimeField(default=now)
    read = m.BooleanField(default=False)

    class Meta:
        indexes = [
            m.Index(fields=["student", "-id"]),
            m.Index(fields=["read", "student", "sender"]),
        ]


class Attachment(m.Model):
    post = m.ForeignKey(Post, on_delete=m.CASCADE, null=True)
    message = m.ForeignKey(Message, on_delete=m.CASCADE, null=True)
    data = m.BinaryField()
    pdf = m.BooleanField()


class Notice(m.Model):
    user = m.ForeignKey(Member, on_delete=m.CASCADE)
    body = m.CharField(max_length=320)
    url = m.CharField(max_length=255)
    read = m.BooleanField(default=False)
    created = m.DateTimeField(default=now)

    class Meta:
        indexes = [m.Index(fields=["user", "read", "-id"])]


class Typing(m.Model):
    student = m.OneToOneField(Member, on_delete=m.CASCADE)
    student_until = m.DateTimeField(null=True)
    admin_until = m.DateTimeField(null=True)
