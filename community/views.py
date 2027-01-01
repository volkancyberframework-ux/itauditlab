import csv
import logging
import hashlib, secrets, io, re
from django.conf import settings
from django.contrib.auth.hashers import make_password, check_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Exists, OuterRef, Q, Subquery, F
from django.http import HttpResponse, JsonResponse, Http404
from django.middleware.csrf import get_token, rotate_token
from django.shortcuts import get_object_or_404 as obj, redirect
from django.template.loader import render_to_string
from django.urls import resolve, Resolver404
from django.utils import timezone, translation
from django.views.decorators.csrf import csrf_protect
from django.utils.html import escape, format_html
from django.utils.safestring import mark_safe
from PIL import Image, ImageOps
from .models import *
from .invites import parse, deliver, signing

ROOT = "/topluluk/"
COOKIE = "grc_community"
members = Member.objects.defer("avatar")
active = members.filter(suspended=False).exclude(password="")


def digest(key):
    return hashlib.sha256(key.encode()).hexdigest()


def require(ok):
    if not ok:
        raise PermissionDenied


def number(v):
    return int(v) if v and v.isdecimal() and len(v) < 15 else 0


def go(path=""):
    return redirect(ROOT + path)


def html(name, **ctx):
    return render_to_string("community/" + name + ".html", ctx)


def render(r, **ctx):
    return HttpResponse(html("page", csrf_token=get_token(r), **ctx))


# Dispatch before platform session, authentication and educational access gates.
class Isolate:
    def __init__(self, get_response):
        self.next = get_response

    def __call__(self, r):
        if not r.path_info.startswith(ROOT):
            return self.next(r)
        r.get_host()
        with translation.override("tr"):
            try:
                r.COOKIES = dict(r.COOKIES)
                r.COOKIES[settings.CSRF_COOKIE_NAME] = r.COOKIES.get(
                    "community_csrf", ""
                )
                match = resolve(r.path_info)
                response = match.func(r, **match.kwargs)
            except (Http404, Resolver404):
                response = HttpResponse("Bulunamadı", status=404)
            except PermissionDenied:
                response = HttpResponse("Erişim yok", status=403)
            except (ValueError, ValidationError, csv.Error):
                response = HttpResponse(
                    "Bilgileri ve dosya biçimini kontrol edin.", status=400
                )
        if settings.CSRF_COOKIE_NAME in response.cookies:
            value = response.cookies.pop(settings.CSRF_COOKIE_NAME).value
            response.set_cookie(
                "community_csrf",
                value,
                path=ROOT,
                secure=not settings.DEBUG,
                httponly=True,
                samesite="Lax",
            )
        response["Cache-Control"] = "private, no-store"
        response["X-Robots-Tag"] = "noindex, nofollow"
        response["X-Frame-Options"] = "SAMEORIGIN"
        response["Referrer-Policy"] = "same-origin"
        response["Content-Security-Policy"] = (
            "default-src 'self'; object-src 'none'; base-uri 'none'; frame-src 'self' https://www.youtube-nocookie.com; frame-ancestors 'self'; form-action 'self'"
        )
        return response


def limited(key, cap):
    with transaction.atomic():
        item, _ = Limit.objects.select_for_update().get_or_create(
            key=digest(key), defaults={"expires": now() + timedelta(minutes=15)}
        )
        if item.expires < now():
            item.hits = 0
            item.expires = now() + timedelta(minutes=15)
        item.hits += 1
        item.save()
        return item.hits > cap


def access(r, path):
    p = r.POST
    email = p.get("email", "").lower().strip()
    pw = p.get("password", "")

    def show(note=""):
        return render(r, mode=path, note=note)

    if r.method != "POST":
        return show(
            "Şifreniz kaydedildi. Giriş yapabilirsiniz." if r.GET.get("ok") else ""
        )
    if limited(r.META.get("REMOTE_ADDR", "") + path, 120) or limited(
        path + email if email else digest(p.get("token", "")), 8
    ):
        return show("Bir süre sonra yeniden deneyin.")
    if path == "aktivasyon":
        try:
            uid, version, reset = signing.loads(
                p.get("token", ""), salt="community.access", max_age=172800
            )
            if reset:
                signing.loads(p.get("token", ""), salt="community.access", max_age=1800)
        except signing.BadSignature:
            return show("Bağlantı geçersiz veya süresi dolmuş.")
        with transaction.atomic():
            user = (
                members.select_for_update()
                .filter(id=uid, version=version, suspended=False)
                .first()
            )
            if not user or bool(user.password) != reset:
                return show("Bağlantı geçersiz.")
            if pw != p.get("confirm") or len(pw) < 12:
                return show("En az 12 karakter kullanın ve şifreleri aynı girin.")
            try:
                validate_password(pw)
            except ValidationError as err:
                return show(" ".join(err.messages))
            user.password = make_password(pw)
            user.version += 1
            user.queued = False
            if not reset and not user.admin:
                user.name = p.get("name", "").strip()[:120] or user.name
                notify(owner(), user.name + " hesabını etkinleştirdi.", "yonetim/")
            user.save()
            Session.objects.filter(user=user).delete()
        return go("giris/?ok=1")
    user = members.filter(email=email, suspended=False).first()
    if path == "sifremi-unuttum":
        # Initial owner setup requires possession of the designated mailbox.
        if (
            email == "volkan@grcustasi.com"
            and not user
            and not members.filter(admin=True).exists()
        ):
            user, _ = Member.objects.get_or_create(
                email=email, defaults={"admin": True, "name": "Volkan Güler"}
            )
        if user and (user.password or user.admin):
            try:
                deliver(user)
            except Exception:
                logging.getLogger(__name__).error(
                    "Community password reset mail failed"
                )
        return show("Adres aktifse yenileme bağlantısı e-postanıza gönderilir.")
    if not user or not user.password:
        make_password(pw)
        return show("E-posta veya şifre hatalı.")
    if not check_password(pw, user.password):
        return show("E-posta veya şifre hatalı.")
    key = secrets.token_urlsafe(36)
    age = 1209600 if p.get("remember") else 86400
    with transaction.atomic():
        require(
            members.select_for_update()
            .filter(pk=user.pk, version=user.version, suspended=False)
            .exists()
        )
        Session.objects.create(
            user=user, key=digest(key), expires=now() + timedelta(seconds=age)
        )
        members.filter(pk=user.pk).update(login=now())
    Limit.objects.filter(key=digest(path + email)).delete()
    rotate_token(r)
    res = go()
    res.set_cookie(
        COOKIE,
        key,
        max_age=age if p.get("remember") else None,
        path=ROOT,
        secure=not settings.DEBUG,
        httponly=True,
        samesite="Lax",
    )
    return res


def owner():
    return members.get(admin=True)


def notify(user, text, path):
    Notice.objects.create(user=user, body=text[:320], url=ROOT + path)


def heartbeat(user):
    with transaction.atomic():
        u = members.select_for_update().get(pk=user.pk)
        if u.seen and now() - u.seen < timedelta(seconds=20):
            return
        if (
            not u.online
            and not u.admin
            and (not u.alert or now() - u.alert > timedelta(minutes=10))
        ):
            a = owner()
            if a.watch == "all" or a.watch == "fav" and u.favorite:
                notify(a, u.name + " şimdi çevrimiçi.", "mesajlar/?id=" + str(u.pk))
                u.alert = now()
        u.seen = now()
        u.save(update_fields=["alert", "seen"])


def upload(file, avatar=False):
    if not file or file.size > 6 * 1024**2:
        raise ValueError
    data = file.read()
    if (
        not avatar
        and file.name.lower().endswith(".pdf")
        and data.startswith(b"%PDF-")
        and b"%%EOF" in data[-1024:]
    ):
        from pypdf import PdfReader

        try:
            doc = PdfReader(io.BytesIO(data), strict=True)
            if doc.is_encrypted or "/Pages" not in doc.trailer["/Root"]:
                raise ValueError
        except Exception:
            raise ValueError
        return dict(data=data, pdf=True)
    try:
        im = Image.open(io.BytesIO(data))
        if im.format not in ("JPEG", "PNG", "WEBP") or im.width * im.height > 14000000:
            raise ValueError
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((160, 160) if avatar else (1600, 1600))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=86)
    except Exception:
        raise ValueError
    return dict(data=buf.getvalue(), pdf=False)


def rich(text):
    out = []
    for line in text.splitlines():
        st = str(escape(line))
        st = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", st)
        st = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", st)
        st = re.sub(
            r"https?://[^\s<]+",
            r'<a rel="noopener noreferrer" target="_blank" href="\g<0>">\g<0></a>',
            st,
        )
        out.append(("• " + st[2:]) if st.startswith("- ") else st)
    return mark_safe("<br>".join(out))


def paged(r, qs, n=15):
    return Paginator(qs, n).get_page(r.GET.get("page"))


def cards(u):
    from django.db.models.functions import Coalesce

    def count(table):
        return Coalesce(
            Subquery(
                table.objects.filter(post_id=OuterRef("pk"))
                .values("post_id")
                .annotate(n=Count("*"))
                .values("n")
            ),
            0,
        )

    return (
        Post.objects.select_related("category")
        .annotate(
            total=count(Post.likes.through),
            comments=count(Comment),
            unique=count(Post.views.through),
            liked=Exists(
                Post.likes.through.objects.filter(
                    post_id=OuterRef("pk"), member_id=u.pk
                )
            ),
        )
        .order_by("-pinned", "-id")
    )


def enrich(post):
    post.content = rich(post.body)
    video = re.search(
        r"https?://(?:www\.)?(?:youtube\.com/watch\?v=|youtu\.be/)([\w-]{11})",
        post.body,
    )
    if video:
        post.video = video[1]


def discussion(r, u, post):
    comments = (
        Comment.objects.filter(post=post)
        .select_related("user", "parent__user")
        .defer("user__avatar", "parent__user__avatar")
        .annotate(
            total=Count("likes"),
            liked=Exists(
                Comment.likes.through.objects.filter(
                    comment_id=OuterRef("pk"), member_id=u.pk
                )
            ),
        )
        .order_by("-id")
    )
    return html("comments", post=post, u=u, comments=paged(r, comments, 25))


def roster(r, chat=False):
    q = r.GET.get("q", "")[:120]
    sub = Message.objects.filter(student=OuterRef("pk")).order_by("-id")
    qs = (
        members.annotate(
            has_picture=m.Case(
                m.When(avatar__isnull=True, then=False),
                default=True,
                output_field=m.BooleanField(),
            )
        )
        .filter(admin=False)
        .filter(Q(email__icontains=q) | Q(name__icontains=q))
        .annotate(
            last=Subquery(sub.values("created")[:1]),
            preview=Subquery(sub.values("body")[:1]),
            unread=Subquery(
                sub.filter(read=False, sender=OuterRef("pk"))
                .order_by()
                .values("student")
                .annotate(n=Count("*"))
                .values("n")
            ),
            ncomments=Subquery(
                Comment.objects.filter(user=OuterRef("pk"))
                .values("user")
                .annotate(n=Count("*"))
                .values("n")
            ),
            views_total=Subquery(
                Post.views.through.objects.filter(member_id=OuterRef("pk"))
                .values("member_id")
                .annotate(n=Count("*"))
                .values("n")
            ),
        )
    )
    mode = r.GET.get("filter")
    if mode == "online":
        qs = qs.filter(seen__gt=now() - timedelta(seconds=90), suspended=False)
    if mode == "new":
        qs = qs.filter(unread__gt=0)
    if mode == "waiting":
        qs = qs.filter(password="", suspended=False)
    if mode == "failed":
        qs = qs.filter(failed=True)
    if chat:
        qs = qs.exclude(password="").filter(suspended=False)
    return paged(
        r,
        qs.order_by(F("last").desc(nulls_last=True) if chat else "-favorite", "-id"),
        30,
    )


def manage(r, u, path):
    require(u.admin)
    p = r.POST
    action = p.get("act")
    note = ""
    if path == "yonetim/toplu":
        raw = p.get("raw", "").replace("\r\n", "\n")
        if r.FILES.get("csv"):
            if r.FILES["csv"].size > 1000000:
                raise ValueError
            raw = r.FILES["csv"].read().decode("utf-8-sig").replace("\r\n", "\n")
        rows, bad, dups, old = parse(raw)
        if action == "create" and p.get("preview") == digest(raw):
            with transaction.atomic():
                members.select_for_update().get(pk=u.pk)
                rows, bad, dups, old = parse(raw)
                Member.objects.bulk_create(
                    [Member(email=e, name=n) for e, n in rows], batch_size=200
                )
            return render(
                r, u=u, mode=path, note=f"{len(rows)} üye eklendi. Davet gönderilmedi."
            )
        return render(
            r,
            u=u,
            mode=path,
            raw=raw,
            preview=digest(raw),
            rows=rows,
            bad=bad,
            dups=dups,
            old=old,
        )
    if action == "invite":
        ids = [number(x) for x in p.getlist("selected")]
        targets = members.filter(admin=False, suspended=False, password="")
        if action == "invite" and p.get("pending") == "1":
            targets = targets.filter(invited=None, queued=False)
        else:
            targets = targets.filter(id__in=ids)
        count = targets.update(queued=True, failed=False)
        note = f"{count} davet sıraya alındı."
    if action in ("favorite", "suspend"):
        with transaction.atomic():
            target = obj(
                members.select_for_update(), pk=number(p.get("id")), admin=False
            )
            if action == "favorite":
                target.favorite = not target.favorite
            else:
                target.suspended = not target.suspended
                target.version += 1
                target.queued = False
                target.seen = None
                Session.objects.filter(user=target).delete()
            target.save()
        return go("yonetim/")
    if action in ("category", "remove"):
        name = p.get("name", "").strip()[:60]
        pk = number(p.get("id"))
        if action == "remove":
            obj(Category, id=pk).delete()
        elif (
            name
            and not Category.objects.exclude(pk=pk).filter(name__iexact=name).exists()
        ):
            if pk:
                Category.objects.filter(pk=pk).update(name=name)
            else:
                Category.objects.create(name=name)
        return go("yonetim/")
    stats = {
        "Toplam": members.filter(admin=False).count(),
        "Aktif": active.filter(admin=False).count(),
        "Çevrimiçi": online().filter(admin=False).count(),
        "Bugün giriş": active.filter(
            admin=False, login__date=timezone.localdate()
        ).count(),
        "Son 7 gün": active.filter(
            admin=False, seen__gte=now() - timedelta(days=7)
        ).count(),
        "Aktivasyon bekleyen": members.filter(password="", suspended=False).count(),
        "Gönderi": Post.objects.count(),
        "Yorum": Comment.objects.count(),
        "Okunmamış mesaj": Message.objects.filter(
            read=False, sender=F("student")
        ).count(),
    }
    return render(
        r,
        u=u,
        mode=path,
        people=roster(r),
        stats=stats,
        cats=Category.objects.all(),
        params=r.GET,
        note=note,
    )


def online():
    return active.filter(seen__gt=now() - timedelta(seconds=90))


def inbox(u):
    return (
        Message.objects.filter(read=False)
        .exclude(sender=u)
        .filter(Q() if u.admin else Q(student=u))
    )


def chat(r, u):
    p = r.POST
    pk = number(r.GET.get("id"))
    require(u.admin or not pk or pk == u.pk)
    if u.admin and r.GET.get("list") == "1":
        return JsonResponse(
            dict(
                html=html(
                    "list", people=roster(r, True), params=r.GET, mini=r.GET.get("mini")
                )
            )
        )
    if u.admin and not pk:
        require(r.method == "GET")
        return render(
            r,
            mode="mesajlar",
            u=u,
            people=roster(r, True),
            params=r.GET,
            mini=r.GET.get("mini"),
        )
    student = obj(active, pk=pk, admin=False) if u.admin else u
    peer = student if u.admin else owner()
    qs = Message.objects.filter(student=student)
    if r.method == "POST":
        if p.get("act") == "typing":
            field = "admin_until" if u.admin else "student_until"
            Typing.objects.update_or_create(
                student=student, defaults={field: now() + timedelta(seconds=6)}
            )
            return JsonResponse({})
        if p.get("act") == "read":
            qs.filter(sender=peer, read=False, id__lte=number(p.get("last"))).update(
                read=True
            )
            return JsonResponse({})
        text = p.get("body", "").strip()[:4000]
        file = r.FILES.get("file")
        require(text or file)
        reply = obj(qs, id=number(p.get("reply"))) if p.get("reply") else None
        with transaction.atomic():
            msg = qs.create(student=student, sender=u, body=text, reply=reply)
            if file:
                Attachment.objects.create(message=msg, **upload(file))
            notify(
                peer,
                u.name + " size mesaj gönderdi.",
                "mesajlar/?id=" + str(student.pk),
            )
        return JsonResponse({})
    if "after" in r.GET or "before" in r.GET:
        after = number(r.GET.get("after"))
        before = number(r.GET.get("before"))
        items = qs.select_related("reply").prefetch_related(
            m.Prefetch("attachment_set", queryset=Attachment.objects.defer("data"))
        )
        if before:
            items = items.filter(pk__lt=before)
        items = list(items.filter(pk__gt=after).order_by("id" if after else "-id")[:30])
        if not after:
            items.reverse()
        return JsonResponse(
            dict(
                html=html("messages", items=items, u=u),
                online=bool(peer.online),
                typing=Typing.objects.filter(
                    student=student,
                    **{("student_until__gt" if u.admin else "admin_until__gt"): now()},
                ).exists(),
                read=qs.filter(sender=u, read=True)
                .order_by("-id")
                .values_list("pk", flat=True)
                .first()
                or 0,
            )
        )
    return render(
        r,
        mode="mesajlar",
        u=u,
        peer=peer,
        student=student,
        people=roster(r, True) if u.admin else None,
        params=r.GET,
        mini=r.GET.get("mini"),
    )


@csrf_protect
def page(r, route=""):
    require(r.method in ("GET", "POST", "HEAD"))
    if route in ("giris", "aktivasyon", "sifremi-unuttum"):
        return access(r, route)
    session = (
        Session.objects.select_related("user")
        .defer("user__avatar")
        .filter(
            key=digest(r.COOKIES.get(COOKIE, "")),
            expires__gt=now(),
            user__suspended=False,
        )
        .first()
    )
    if not session:
        return (
            HttpResponse("Oturum gerekli", status=401)
            if r.headers.get("X-Requested-With")
            else go("giris/")
        )
    u = session.user
    p = r.POST
    post = r.method == "POST"
    action = p.get("act")
    pk = number(p.get("id") or r.GET.get("id"))
    if route == "cikis" and post:
        session.delete()
        res = go("giris/")
        res.delete_cookie(COOKIE, path=ROOT)
        return res
    if route == "avatar":
        profile = obj(Member, id=pk)
        data = profile.avatar
        if not data and profile.admin:
            return redirect("/static/grc-akademi-v1/volkan-guler.jpg")
        if not data:
            return redirect("/static/grc-akademi-v1/ai-kilit.png")
        return HttpResponse(bytes(data), content_type="image/jpeg")
    if route == "dosya":
        f = obj(Attachment, id=pk)
        if f.message_id:
            require(u.admin or f.message.student_id == u.pk)
        res = HttpResponse(
            bytes(f.data), content_type="application/pdf" if f.pdf else "image/jpeg"
        )
        if f.pdf:
            res["Content-Disposition"] = 'attachment; filename="belge.pdf"'
        return res
    if route == "nabiz" and post:
        if p.get("beat"):
            heartbeat(u)
        alerts = Notice.objects.filter(user=u, read=False)
        return JsonResponse(
            dict(
                messages=inbox(u).count(),
                count=alerts.count(),
                latest=alerts.order_by("-id").values("id", "body", "url").first(),
                online=online().count(),
                people=(
                    list(
                        online()
                        .filter(admin=False)
                        .order_by("-seen")
                        .values("id", "name")[:15]
                    )
                    if u.admin
                    else []
                ),
            )
        )
    if route == "mesajlar":
        return chat(r, u)
    if route in ("yonetim", "yonetim/toplu"):
        return manage(r, u, route)
    if route == "bildirimler":
        notices = Notice.objects.filter(user=u)
        if post:
            if pk:
                item = obj(notices, id=pk)
                item.read = True
                item.save()
                return redirect(item.url)
            notices.update(read=True)
            return go("bildirimler/")
        unread = notices.filter(read=False).count()
        if r.GET.get("filter") == "new":
            notices = notices.filter(read=False)
        return render(
            r,
            u=u,
            mode=route,
            params=r.GET,
            unread=unread,
            notices=paged(r, notices.order_by("-id")),
        )
    if route == "profil":
        if post:
            if not u.admin:
                u.name = p.get("name", "").strip()[:120] or u.name
            u.bio = p.get("bio", "")[:400]
            u.sound = "sound" in p
            u.desktop = "desktop" in p
            if u.admin and p.get("watch") in ("all", "fav", "off"):
                u.watch = p["watch"]
            fields = ["name", "bio", "sound", "desktop", "watch"]
            if r.FILES.get("avatar"):
                u.avatar = upload(r.FILES["avatar"], True)["data"]
                fields.append("avatar")
            u.save(update_fields=fields)
            return go("profil/")
        return render(r, u=u, mode=route, person=obj(active, pk=pk) if pk else u)
    if route == "yayin":
        require(u.admin and post)
        with transaction.atomic():
            item = obj(Post, id=pk) if pk else Post()
            if action == "delete":
                item.delete()
                return go()
            item.title = p.get("title", "").strip()[:170]
            item.body = p.get("body", "").strip()[:30000]
            require(item.title and item.body)
            item.pinned = "pinned" in p
            item.closed = "closed" in p
            item.category = (
                obj(Category, id=number(p["category"])) if p.get("category") else None
            )
            item.save()
            files = r.FILES.getlist("files")
            require(len(files) <= 6)
            for file in files:
                Attachment.objects.create(post=item, **upload(file))
            if not pk:
                text = (
                    "Yeni duyuru"
                    if item.category and item.category.name == "Duyurular"
                    else "Volkan yeni gönderi paylaştı"
                )
                Notice.objects.bulk_create(
                    [
                        Notice(
                            user_id=x,
                            body=text + " • " + item.title,
                            url=ROOT + "?id=" + str(item.pk),
                        )
                        for x in active.filter(admin=False).values_list("pk", flat=True)
                    ],
                    batch_size=200,
                )
        return go("?id=" + str(item.pk))
    if route == "yorum":
        item = obj(Post, id=pk)
        if post:
            cid = number(p.get("comment"))
            c = obj(Comment, pk=cid, post=item) if cid else None
            if action == "like":
                target = c or item
                liked = target.likes.filter(pk=u.pk).exists()
                if liked:
                    target.likes.remove(u)
                else:
                    target.likes.add(u)
                    if not c and not u.admin:
                        notify(
                            owner(), u.name + " gönderiyi beğendi.", "?id=" + str(pk)
                        )
                if not c:
                    return JsonResponse(
                        dict(total=target.likes.count(), liked=not liked)
                    )
            elif action == "delete":
                require(c and (u.admin or c.user_id == u.pk))
                c.delete()
            else:
                body = p.get("body", "").strip()[:3000]
                require(not item.closed and body)
                if action == "edit":
                    require(c and c.user_id == u.pk)
                    c.body = body
                    c.save()
                else:
                    Comment.objects.create(post=item, user=u, parent=c, body=body)
                    if not u.admin:
                        notify(owner(), u.name + " yorum yaptı.", "?id=" + str(pk))
                    if c and c.user_id != u.pk and not c.user.admin:
                        notify(
                            c.user,
                            u.name + " yorumunuza cevap verdi.",
                            "?id=" + str(pk),
                        )
        return JsonResponse(
            dict(html=discussion(r, u, item), count=item.comment_set.count())
        )
    if route:
        raise Http404
    require(not post)
    q = r.GET.get("q", "")[:120]
    cat = number(r.GET.get("cat"))
    qs = (
        cards(u)
        .filter(Q(title__icontains=q) | Q(body__icontains=q))
        .prefetch_related(
            m.Prefetch("attachment_set", queryset=Attachment.objects.defer("data"))
        )
    )
    if cat:
        qs = qs.filter(category_id=cat)
    if pk:
        qs = qs.filter(pk=pk)
    posts = paged(r, qs, 10)
    for item in posts:
        enrich(item)

        if pk:
            item.thread = mark_safe(discussion(r, u, item))
    if not u.admin:
        Post.views.through.objects.bulk_create(
            [Post.views.through(member_id=u.pk, post_id=x.pk) for x in posts],
            ignore_conflicts=True,
        )
    return render(
        r,
        u=u,
        mode="feed",
        posts=posts,
        cats=Category.objects.all(),
        a=owner(),
        total=active.count(),
        online=online().count(),
        recent=(
            active.annotate(
                has_picture=m.Case(
                    m.When(avatar__isnull=True, then=False),
                    default=True,
                    output_field=m.BooleanField(),
                )
            )
            .filter(admin=False, seen__isnull=False)
            .order_by("-seen")[:6]
            if u.admin
            else []
        ),
        params=r.GET,
        cat=cat,
    )
