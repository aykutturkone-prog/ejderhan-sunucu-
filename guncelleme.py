"""Güncelleme duyuruları.

Sunucu her açıldığında bu listeye bakar. Listede olup daha önce gönderilmemiş
("upd_mail:<id>" kaydı yok) her duyuru, O AN KAYITLI olan tüm hesapların postasına
bir kez gider. Sunucu yeniden başlasa da aynı duyuru ikinci kez gitmez.

Yeni bir güncelleme yayınlarken sadece listeye YENİ bir kayıt ekle (id benzersiz olsun,
eskileri silme gerekmez). Duyurudan sonra kayıt olan yeni oyuncular o duyuruyu almaz.
"""

DUYURULAR = [
    {
        "id": "2026-12-ruhban-kervan",
        "title": "Büyük Güncelleme: Ruhban, Kervan ve Daha Fazlası",
        "body": (
            "Ejderhan'ın yeni güncellemesi yayında! Güncelleme hediyesi olarak ekteki ödüller hesabına gönderildi. "
            "Posta listesindeki \"Tüm Ödülleri Al\" düğmesiyle ya da bu postanın en altındaki \"Ödülü Al\" düğmesiyle alabilirsin.\n"
            "\n"
            "YENİ SINIF · RUHBAN\n"
            "Yaratık çağıran yeni sınıf: Zırhlı Savaş Ayısı, Beyaz Kaplan, Siyah Kurt, Tepegöz ve Erlik'i savaşa çağır. "
            "Tüm Ruhban yetenekleri için yeni ikonlar eklendi; yetenekler 5 seviyede bir açılır.\n"
            "\n"
            "KERVAN SİSTEMİ\n"
            "Tüccar görevleri, canlı kervan haritası (kervanların üstünde nadirlik ve oyuncu adı), kervan yağması ve "
            "Dükkân'da Sikke Marketi. Her sınıf için Altın Kervan kostümü açılabilir.\n"
            "\n"
            "KASABA YENİLENDİ\n"
            "Gece-gündüz döngüsü, hava efektleri ve kasabada binekleriyle gezen oyuncular.\n"
            "\n"
            "YENİ BİNEKLER VE PETLER\n"
            "Alfa Kurt, Beyaz Kutup Ayısı, Griffon · Kum Akrebi, Mini Golem, Şahmaran Yavrusu. "
            "Anka ve Güvercin artık kanat çırpıyor.\n"
            "\n"
            "MACERA SOHBETİ\n"
            "Macera ve savaş ekranından alttaki sohbet penceresini açabilir, x10 macera yaparken diğer oyuncularla yazışabilirsin.\n"
            "\n"
            "DİĞER YENİLİKLER\n"
            "• Yeni stat puanı sistemi: eski puanların iade edildi. Ekteki Stat Sıfırlama Parşömeni ile puanlarını yeniden dağıtabilirsin.\n"
            "• Arena hakları: 30 dakikada 1 bilet, en fazla 5.\n"
            "• EXP çubuğu ve taş birleştirme.\n"
            "• Hile koruması ve sunucu tarafı kayıt doğrulaması güçlendirildi.\n"
            "\n"
            "İyi oyunlar!"
        ),
        "rew": {"gems": 1000, "sus": 1000, "mats": {"sifirla": 1}},
    },
]
