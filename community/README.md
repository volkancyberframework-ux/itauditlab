# GRC Ustası Topluluk

Django 4.2 projesinin bağımsız uygulaması. Eğitim hesapları aktarılmaz. Aynı veritabanında community tablolarını, mevcut SECRET_KEY, DATABASE_URL ve Django e-posta ayarlarını kullanır. Yeni ortam değişkeni yok. Üretimde DEBUG=False, HTTPS ve geçerli SMTP göndericisi gerekir. Davetler grcustasi.com alan adına gider.

## Kurulum

1. Veritabanı yedeğini alın. Dalı önce test ortamına taşıyın. Üretim verisini yerel testlerde kullanmayın.
2. Mevcut build adımlarına devam edin. Statik varlıkları toplayın ve yayın öncesi migration çalıştırın.

```sh
python manage.py check
python manage.py collectstatic --noinput
python manage.py migrate community --noinput
```

3. Gunicorn hizmetini mevcut yapılandırmayla başlatın. İlk yönetici için /topluluk/sifremi-unuttum/ ekranına volkan@grcustasi.com yazın. Yalnızca bu posta kutusuna giden tek kullanımlık bağlantıyla yönetici şifresi oluşturulur.

4. Gunicorn çalışanları davetleri sıradan kontrollü olarak gönderir. Ek zamanlayıcı gerekmez. Gerektiğinde 25 davetlik elle gönderim komutu aşağıdadır.

```sh
python manage.py community_invites
```

5. /topluluk/giris/ üzerinden yönetici girişi yapın. /topluluk/yonetim/toplu/ ekranında sütunları email,first_name,last_name olan UTF-8 CSV yükleyin veya her satıra bir e-posta yapıştırın. Önizleme sonrasında sadece üyeler oluşturulur. /topluluk/yonetim/ üzerinden alıcıları seçerek Davetleri gönder düğmesini kullanın. Gönderilemedi filtresiyle başarısızları tekrar seçin. Davet 48 saat, parola yenileme 30 dakika geçerli. Yeniden davet önceki aktivasyon bağlantısını geçersiz kılar.

## Kontrol ve geri dönüş

İzole test ortamında çalıştırın.

```sh
python manage.py test community core.test_enrollment_lock core.test_enrollment_notifications
```

Etkin sekmede nabız yaklaşık 30 saniyede bir gönderilir. Mesajlar 4 saniyede bir, bildirimler 10 saniyede bir kontrol edilir. Arka plan sekmelerinde sorgular durur. Web Push yok. Redis gerekmez. Görseller ve PDF ekleri veritabanındadır. Yedek boyutunu ve veritabanı kapasitesini izleyin. Görseller dönüştürülür, PDF biçimi denetlenir, zararlı içerik tarayıcısı yoktur. Yayından önce gerçek SMTP, PostgreSQL eşzamanlılığı ve cihaz testlerini kontrollü ortamda doğrulayın. Geri dönüş için zamanlayıcıyı durdurup önceki kodu yayınlayın, tabloları silmeyin.

Telegram botunun yetkili özel sohbetinde disable topluluk ogrenci@example.com üyeliği askıya alır ve oturumları siler. enable topluluk ogrenci@example.com ile tekrar girişe izin verilir. Eğitim hesabı etkilenmez.
