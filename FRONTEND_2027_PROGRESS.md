# GRC Ustası 2027

- [x] Geri dönüş referansı: `codex/grc-2027-rollback` (`dd61755`).
- [x] Ayrı Git worktree kullanıldı. Ana çalışma ağacındaki değişiklikler duruyor.
- [x] Landing, kurumsal, kamp, eğitmen, giriş, öğrenci, sınıf, OT, Travel, mobil ve yasal şablon aileleri belirlendi.
- [x] Ana sayfada denetim, risk ve kontrol mesajı ile YouTube ve Skool bağlantıları öne alındı.
- [x] Öğrenci paneli, ders dosyaları, ortak gezinme, klavye odağı, azaltılmış hareket ve hata ekranları düzenlendi.
- [x] Tarayıcı kontrolleri 390, 768 ve 1440 pikselde Chrome ve WebKit ile yapıldı. Önce ve sonra görüntüleri masaüstündeki `grc-2027-review` klasöründe.
- [x] Yerel öğrenci hesabıyla giriş, panel ve ders açılışı doğrulandı. Ödeme testinde Stripe çağrısı taklit edildi.
- [x] Üretim statik dosya derlemesi, JavaScript sözdizimi ve Git boşluk kontrolü yapıldı. Standart yerel ayarlarla 598 otomatik test geçti.
- [x] Yayın adayı üzerinde giriş, öğrenci kaydı, ders ilerlemesi, cevap anahtarı ve sahte Stripe oturumu kullanan 83 odaklı test geçti.
- [x] Chrome ve WebKit ile 60 açık ekran ölçümü ve 24 öğrenci ekranı karşılaştırması yapıldı. Kontrol edilen sayfalarda yatay taşma gözlenmedi.
- [x] Üretim ayarlarında 403, 404 ve 500 şablonları derlendi. Bilinmeyen URL, markalı 404 yanıtı döndürdü.
- [x] Üretim ayarlarındaki beş statik dosya yolu beklentisi temel commit üzerinde de tekrarlandı.
- [ ] Canlı yayın. Render yönetim oturumu kapalı. Sürüm hazırlığında çalışan lab tohumlama komutu katalog alanlarını ve disk üzerindeki PDF’leri güncelleyebildiği için etkin ayarlar ve canlı kaynaklar denetlenmeden main’e gönderilmedi.
- [ ] Yayın sonrası doğrulama. Mevcut canlı sürümün /healthz/ yanıtı 200.
