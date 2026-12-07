"""Public education pages for existing programs in the checkout catalog."""

COURSES = {
    'it-audit': {
        'route': 'knowledge_it_audit_course',
        'product': 'cisa',
        'title': 'BT Denetimi Eğitimi',
        'description': 'Risk bazlı denetim planı, BT genel kontrolleri, örnekleme, kanıt ve bulgu yazımını uygulamalı vakalarla öğrenin.',
        'focus': 'BT denetimi çalışmaları, GRC Ustası’nın mevcut CISA Bootcamp programı kapsamında yürütülür. Kayıt ve ödeme ekranında program adı CISA Bootcamp olarak görünür.',
        'topics': ('Risk bazlı denetim kapsamı ve çalışma planı', 'Erişim yönetimi ve üretim değişiklikleri', 'Örnekleme, kanıt değerlendirmesi ve bulgu yazımı', 'Canlı sınıflar, denetim vakaları ve birebir görüşmeler'),
        'example': 'Bir değişiklik yönetimi denetiminde, örneklenen üretim geçişleri için talep, onay ve test kayıtlarını karşılaştırın. Kanıtı eksik geçişleri ayırın ve kriter, tespit, risk ve öneri içeren bir bulgu yazın.',
        'article': ('it-audit', 'denetim-plani', 'Risk bazlı BT denetim planı'),
        'tool': ('denetci-degerlendirmesi', 'Ücretsiz BT denetçisi yetkinlik testi'),
    },
    'grc': {
        'route': 'knowledge_grc_course',
        'product': 'grc_ustasi_80_saat',
        'title': 'GRC Eğitimi',
        'description': 'Yönetişim, risk ve uyum becerilerini kontrol tasarımı, risk kayıtları ve uygulamalı vakalarla geliştirin. 80 saatlik GRC Ustası programını inceleyin.',
        'focus': '80 saat birebir çalışma, 6 ay eğitim ve uygulama, ardından 6 ay iş arama ve kariyer desteği.',
        'topics': ('Yönetişim, risk ve uyumun iş süreçlerine uygulanması', 'Risk kaydı, kontrol tasarımı ve kanıt değerlendirme', 'ISO 27001 ve CISA yaklaşımı', 'AWS uygulamaları, örnek vakalar ve ömür boyu içerik erişimi'),
        'example': 'Yeni bir hizmet sağlayıcının müşteri verisine eriştiğini varsayın. İş hedefini ve veri akışını belgeleyin, risk sahibini belirleyin, onay ve erişim gözden geçirme kontrolleri tasarlayın. Yönetimin karar verebilmesi için kalan riski ve kontrol kanıtını özetleyin.',
        'article': ('grc', 'grc-nedir', 'GRC nedir?'),
        'tool': ('grc-kariyer-testi', 'Ücretsiz GRC kariyer uygunluk testi'),
    },
    'cism': {
        'route': 'knowledge_cism_course',
        'product': 'cism',
        'title': 'CISM Eğitimi ve Sınav Hazırlığı',
        'description': 'CISM sınavına Türkçe hazırlanın. Bilgi güvenliği yönetişimi, risk, güvenlik programı ve olay yönetimini örnek kararlar üzerinden çalışın.',
        'focus': 'Bilgi güvenliği yönetimi ve liderlik rollerine hazırlanmak isteyen profesyoneller için CISM Bootcamp. Altı ay eğitim ve altı ay kariyer desteği.',
        'topics': ('Bilgi güvenliği yönetişimi ve iş hedefleri', 'Güvenlik riskinin değerlendirilmesi ve işlenmesi', 'Güvenlik programı ve yatırım öncelikleri', 'Olay yönetimi ve üst yönetime raporlama', 'Canlı sınıflar, denemeler ve birebir görüşmeler'),
        'example': 'Kurgusal bir olayda iki iş birimi farklı öncelikler belirlediğinde, müdahale sorumlularını atayın, iş etkisine göre eskalasyon kararı verin ve üst yönetime kısa bir durum özeti hazırlayın.',
        'article': ('cism', 'cism-calisma', 'CISM çalışma rehberi'),
        'tool': ('cism-testi', 'Ücretsiz CISM bilgi seviyesi testi'),
        'certification_url': 'https://www.isaca.org/credentialing/cism/get-cism-certified',
    },
}
