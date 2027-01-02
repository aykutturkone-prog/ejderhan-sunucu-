"""Güncelleme duyuruları.

Sunucu her açıldığında bu listeye bakar. Listede olup daha önce gönderilmemiş
("upd_mail:<id>" kaydı yok) her duyuru, O AN KAYITLI olan tüm hesapların postasına
bir kez gider. Sunucu yeniden başlasa da aynı duyuru ikinci kez gitmez.

Yeni bir güncelleme yayınlarken sadece listeye YENİ bir kayıt ekle (id benzersiz olsun,
eskileri silme gerekmez). Duyurudan sonra kayıt olan yeni oyuncular o duyuruyu almaz.
"""

HEDIYE_10K = {"gems": 10000, "mats": {"gt1": 50, "gt2": 25, "gt3": 15, "gt4": 7, "gt5": 3}}
HEDIYE_METNI = (
    "Güncelleme hediyen ekte: 10.000 elmas ve Güçlendirme Taşları (50 adet Taş I, 25 adet Taş II, 15 adet Taş III, 7 adet Taş IV, 3 adet Taş V). "
    "Posta listesindeki \"Tüm Ödülleri Al\" düğmesiyle ya da bu postanın en altındaki \"Ödülü Al\" düğmesiyle alabilirsin. "
    "Karakterini henüz oluşturmadıysan önce karakterini oluştur, hediyen postanda seni bekler.\n"
    "\n"
    "YENİLİKLER\n"
    "• Yeni yetenek sistemi: her sınıfta 20 yetenek (15 aktif + 5 pasif). Yetenekler her 4 seviyede bir açılır; 6 aktif ve 2 pasif yetenek kuşanabilirsin.\n"
    "• Arenada \"Rakip Bul\" ile tüm oyuncular arasından rastgele bir rakiple savaşırsın.\n"
    "• Mağazada Hydra ve Zeus kostüm setleri ile 18 yeni HD kanat seni bekliyor.\n"
    "\n"
    "İyi oyunlar!"
)

# Yeni dönem (2026_12_ko sıfırlaması): sıfırlama anında KAYITLI olan her hesaba bir kez gönderilir (botlara gitmez).
SIFIRLAMA_HEDIYESI = {
    "title": "Yeni Dönem Hediyesi",
    "body": (
        "Ejderhan yeni bir döneme başladı! Ekipman, stat ve yetenek sistemi baştan yenilendi; herkes 1. seviyeden yeniden başlıyor. "
        "Bizimle olduğun için teşekkür hediyen ekte: 10.000 elmas, 10.000 Noel Süsü ve Güçlendirme Taşları "
        "(20 adet Taş I, 10 adet Taş II, 5 adet Taş III, 3 adet Taş IV, 2 adet Taş V).\n\n"
        "Önce yeni karakterini oluştur, sonra Posta'daki \"Ödülü Al\" düğmesiyle hediyeni al.\n\n"
        "YENİLİKLER\n"
        "• Ekipman: 12 yuva (pantolon ve kemer eklendi). Zırhlar Ağır, Deri ve Hafif; her sınıf kendi zırh tipini giyer. "
        "Nadirlikler: Sıradan, Yaygın, Nadir, Epik, Efsanevi, Mitik, İlahi. Ejder Binici artık çift el kılıcı kullanıyor.\n"
        "• Setler: Her kademede Ağır, Deri ve Hafif zırh seti; aynı kademeden 2, 3 ve 5 parça giyince set bonusları açılır.\n"
        "• Statlar: Güç, Dayanıklılık, Çeviklik, Zeka ve Bilgelik; her seviyede 3 stat puanı. Saldırı hızının yerine Çabukluk geldi: "
        "önce vurursun ve ek vuruş şansı kazanırsın. Ateş, Şimşek, Zehir, Büyü ve Lanet dirençleri eklendi; eski statlar kaldırıldı.\n"
        "• Yetenekler: Tüm yetenekler yeni statlara göre baştan dengelendi ve her birine element eklendi.\n"
        "• Efsun: Silah, zırh ve takılarda farklı yeni statlar çıkar; nadirlik arttıkça efsun satırı (1'den 6'ya) ve değerler artar.\n"
        "• Artı basma: Başarısız denemede eşya bir alt kademeye düşer ama asla yok olmaz. Koruma Parşömeni kaldırıldı; "
        "Şans Parşömeni yalnızca Dükkân'dan Onur Puanı ile alınır.\n"
        "• Yuva açma: Taş takmak için önce Matkap ile eşyada yuva açmalısın. Matkap Dünya Bossu, Grup Zindanları ve Lonca Raidlerinden düşer; "
        "açılan yuva eşyada kalır, pazarda satılınca da açık kalır.\n"
        "• Ekonomi: Oyunda kazanılan altın yarıya indi.\n\n"
        "İyi oyunlar!"
    ),
    "rew": {"gems": 10000, "sus": 10000, "mats": {"gt1": 20, "gt2": 10, "gt3": 5, "gt4": 3, "gt5": 2}},
}

# Yeni kayıt olan her hesaba kayıt anında gönderilen hoş geldin postası (botlara gitmez). Kapatmak için None yap.
KAYIT_HEDIYESI = {
    "title": "Ejderhan'a Hoş Geldin!",
    "body": (
        "Ejderhan Online'a hoş geldin, kahraman! Maceraya güçlü başlaman için hoş geldin hediyen ekte: 5.000 elmas ve Güçlendirme Taşları "
        "(10 adet Taş I, 5 adet Taş II, 3 adet Taş III, 2 adet Taş IV, 1 adet Taş V).\n\n"
        "Karakterini oluşturduktan sonra Posta'daki \"Ödülü Al\" düğmesiyle hediyeni alabilirsin. İyi oyunlar!"
    ),
    "rew": {"gems": 5000, "mats": {"gt1": 10, "gt2": 5, "gt3": 3, "gt4": 2, "gt5": 1}},
}

DUYURULAR = [
    {
        "id": "2027-01-kamp-guncellemesi",
        "bots": True,
        "title": "⛺ Yeni Güncelleme: Kamp Sistemi",
        "body": (
            "Yeni yılın ilk güncellemesi geldi! Artık oyunda değilken bile kahramanın çalışıyor.\n"
            "\n"
            "Güncelleme hediyen ekte: 5 Binek Yumurtası, 5 Pet Yumurtası ve 1.000 elmas. "
            "Bu postadaki \"Ödülü Al\" ya da posta listesindeki \"Tüm Ödülleri Al\" düğmesiyle alabilirsin.\n"
            "\n"
            "YENİLİK · KAMP (AFK FARM)\n"
            "• Kahramanın kampta o haritanın yaratıklarıyla durmadan savaşır; sen oyunda olmasan da EXP, altın ve malzeme biriktirir.\n"
            "• Kampa Macera ekranının en üstündeki Kamp kartından ya da sağ üstteki çadır düğmesinden girebilirsin.\n"
            "• Her haritanın kendi saatlik EXP ve altın oranı var; harita ne kadar yüksekse kazanç o kadar büyük.\n"
            "• Kamp kendiliğinden, macerada tamamen temizlediğin en yüksek haritaya kurulur. Yeni bir haritayı tamamen temizlediğinde kamp oraya geçer.\n"
            "• İstersen \"Harita seç\" ile temizlediğin haritalardan birini kendin seçebilirsin; o zaman macerada nereye gidersen git kamp seçtiğin haritada kalır. "
            "\"Otomatik\" seçeneği ile eski haline dönersin.\n"
            "• Kamp ekranının altında kampta geçen süreyi ve biriken ganimeti görürsün. Ganimet en fazla 12 saat birikir; dolmadan \"Topla\" düğmesiyle almayı unutma.\n"
            "\n"
            "YENİLİK · KAMP MALZEMELERİ VE ESERLER\n"
            "• 40. seviyeden sonraki haritaların kamplarında yeni ruh malzemeleri toplanır: Yakıcı Çöl'de Kum Ruhu, Kara Bataklık'ta Bataklık Ruhu, "
            "Erlik Diyarı'nda Lav Ruhu, Gök Adaları'nda Gök Ruhu. Bu malzemeler yalnızca kamptan gelir.\n"
            "• Eser dövmek için artık seviyene göre bu malzemeler de gerekir:\n"
            "   40–49. seviye: Kum Ruhu · en yüksek kalite Nadir\n"
            "   50–59. seviye: Kum Ruhu + Bataklık Ruhu · en yüksek kalite Epik\n"
            "   60–69. seviye: + Lav Ruhu · en yüksek kalite Efsanevi\n"
            "   70. seviye ve üstü: + Gök Ruhu · en yüksek kalite Mitik\n"
            "• Her dövüşte her malzemeden 15 adet harcanır. Gereken malzemeleri Eserler ekranındaki Kadim Örs'te görebilirsin.\n"
            "\n"
            "DİĞER YENİLİKLER\n"
            "• Karakter yuvaları: Bir hesapta artık 4 karakter olabilir. Ayarlar › Karakterlerim ekranından karakter değiştirebilir ya da yeni karakter açabilirsin. "
            "Aynı hesaptaki karakterler birbiriyle ticaret yapamaz ve birbirinin pazar ilanını alamaz.\n"
            "• Bilgisayarda oyun artık tam ekran açılıyor; kasaba ekranın tamamına yayılıyor.\n"
            "• Kasabaya sallanan çimler, çiçekler, bayraklar ve yeni süsler geldi; çatılar yenilendi, kış sona erdi.\n"
            "• Hesap güvenliği güçlendirildi: Ayarlar'dan şifreni değiştirebilirsin. Yöneticiler asla şifreni istemez, şifreni kimseyle paylaşma.\n"
            "\n"
            "İyi oyunlar!"
        ),
        "rew": {"gems": 1000, "eggs": {"mount": 5, "pet": 5}},
    },
    {
        "id": "2026-12-noel-hediye-paketi",
        "bots": False,
        "title": "🎁 Noel Hediyen Geldi!",
        "body": (
            "Ejderhan'ın ilk Noel'i kutlu olsun! Bu kış kasabamız karla örtüldü, meydanda çam ağacı ışıl ışıl yanıyor. "
            "Bu yılın ilk Noel hediyelerini biz veriyoruz.\n"
            "\n"
            "Ekte bir Noel Hediye Paketi var. Bu postadaki pakete dokununca paket açılır ve içindeki tüm ödüller hemen hesabına eklenir. \"Ödülü Al\" ya da \"Tüm Ödülleri Al\" düğmesi de paketi açıp ödülleri verir.\n"
            "\n"
            "PAKETİN İÇİNDEN HEPSİ ÇIKAR (miktarlar rastgele):\n"
            "• Elmas: 3.000, 5.000, 7.000 ya da 10.000\n"
            "• Güçlendirme Taşı V: 3, 5, 7 ya da 10 adet\n"
            "• Kanat Parçası: 100, 200, 300, 400 ya da 500 adet\n"
            "• Kanat Ruhu (kanat evrimi için): 1, 2, 3, 4 ya da 5 adet\n"
            "• Peri Tozu: 100, 200, 300, 400 ya da 500 adet\n"
            "\n"
            "Mutlu yıllar, iyi oyunlar!"
        ),
        "rew": {"mats": {"noelpk": 1}},
    },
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
    {
        "id": "2026-12-guclendirme-aura-yagma",
        "title": "Güncelleme: Güçlendirme Taşları, Aura ve Kervan Savaşları",
        "body": (
            "Yeni güncelleme yayında! Hediyen ekte: 200 elmas ve 500 Noel süsü. "
            "Posta listesindeki \"Tüm Ödülleri Al\" düğmesiyle ya da bu postanın en altındaki \"Ödülü Al\" düğmesiyle alabilirsin.\n"
            "\n"
            "GÜÇLENDİRME TAŞLARI\n"
            "Demirci'de yeni güçlendirme sistemi: eşyana 3 Güçlendirme Taşı koy, başarı oranını ekranda gör ve bas. "
            "Taşlar I'den V'e 5 seviyedir; 4 aynı taş birleşerek bir üst seviye taş olur. "
            "Şans Parşömeni oranı artırır, Koruma Parşömeni +5 ve üstünde başarısızlıkta seviyenin düşmesini engeller.\n"
            "• En yüksek artı seviyesi artık +10. +10 basmak çok zordur.\n"
            "• Taşlar macera, dünya bossu, grup zindanı ve lonca raidinden düşer; Taş I–III Sikke Marketi'nden de alınabilir.\n"
            "• Eski Çelik, Ruh Kabuğu ve yaratık parçaların otomatik olarak Güçlendirme Taşı I'e çevrildi.\n"
            "\n"
            "EŞSİZ AURA\n"
            "Silahını yeni sistemde +5 ve üstüne bastığında karakterinin arkasında eşsiz bir aura belirir: "
            "+5 beyaz-sarı, +6 yeşil, +7 mavi, +8 mor, +9 turuncu, +10 kırmızı.\n"
            "\n"
            "KERVAN SAVAŞLARI\n"
            "Kervan yağmasında artık kervan sahibiyle karşılıklı savaşıyorsun. Kazanırsan taşınan sikkenin %30'unu alırsın; "
            "kaybedersen yağma hakkın gider. Her kervan bir yolculukta yalnızca 1 kez yağmalanabilir. "
            "Savaş kaydı iki tarafa da postayla gelir ve izlenebilir. Nadir ve üstü kervanlar ile başarılı yağmalar dünya sohbetinde duyurulur.\n"
            "\n"
            "ARENA\n"
            "Arenada elmasla bilet alımı kaldırıldı. Arena hakkı her 30 dakikada 1 dolar (en fazla 5).\n"
            "\n"
            "İyi oyunlar!"
        ),
        "rew": {"gems": 200, "sus": 500},
    },
    {
        "id": "2026-12-yuva-guclendirme",
        "title": "Güncelleme: Güçlendirme Aktarımı ve Yeni Aura Kuralı",
        "body": (
            "Güçlendirme sistemi yenilendi! Yeni sisteme geçiş için tüm ekipmanların artı seviyesi sıfırlandı ve sana "
            "Güçlendirme Taşı hediye ettik: 10 adet Taş I, 5 adet Taş II, 3 adet Taş III, 2 adet Taş IV ve 1 adet Taş V. "
            "Posta listesindeki \"Tüm Ödülleri Al\" düğmesiyle ya da bu postanın en altındaki \"Ödülü Al\" düğmesiyle alabilirsin.\n"
            "\n"
            "GÜÇLENDİRME AKTARIMI\n"
            "Demirci'de kuşandığın ekipmanı seç, 3 taş koy ve bas. Artık yeni bir ekipman kuşandığında mevcut güçlendirme seviyesi "
            "yeni ekipmana aktarılır; daha iyi bir eşya bulduğunda emeğin boşa gitmez. En yüksek seviye +10.\n"
            "• Herkes eşit başlasın diye tüm eşyaların ve Pazar'daki eşyaların artısı +0'a indirildi.\n"
            "\n"
            "YENİ AURA KURALI\n"
            "Karakterinin arkasındaki aura artık tüm ekipmanların en az +5 olunca çıkar. Rengini en düşük ekipmanın belirler: "
            "hepsi +5 beyaz-sarı, +6 yeşil, +7 mavi, +8 mor, +9 turuncu, +10 kırmızı.\n"
            "\n"
            "PARLAYAN SİLAHLAR\n"
            "Silahın +5 ve üstündeyse seviye renginde parlar ve üzerinden kıvılcımlar çıkar. "
            "Seviye yükseldikçe parlama ve kıvılcımlar artar.\n"
            "\n"
            "İyi oyunlar!"
        ),
        "rew": {"mats": {"gt1": 10, "gt2": 5, "gt3": 3, "gt4": 2, "gt5": 1}},
    },
    {
        "id": "2026-12-ekipman-setleri",
        "title": "Güncelleme: Ekipman Setleri ve Yeni Kademeler",
        "body": (
            "Ekipman sistemi baştan yenilendi! Güncelleme hediyesi olarak 200 elmas, 500 Noel süsü ve 3 adet Güçlendirme Taşı IV gönderdik. "
            "Posta listesindeki \"Tüm Ödülleri Al\" düğmesiyle ya da bu postanın en altındaki \"Ödülü Al\" düğmesiyle alabilirsin.\n"
            "\n"
            "9 EKİPMAN KADEMESİ\n"
            "Ekipmanlar artık Lv 1, 10, 20 … 80 olmak üzere 9 kademede ve her kademenin kendine özgü görünüşü var: "
            "Bozkır, Börü, Ayaz, Kül, Serap, Şahmeran, Erlik, Ejder ve Lv 80'de Tengri.\n"
            "\n"
            "EKİPMAN SETLERİ\n"
            "Lv 10'dan itibaren her kademede 2 farklı set var, Lv 80'de ise 4 set. Aynı setten 2, 4 ve 6 parça kuşanınca stat bonusları kazanırsın; "
            "8 parçayı tamamlayınca setin eşsiz savaş pasifi açılır. Örneğin Bozkurt setinin Kurt Ruhu her 2 turda bir hasarını artırır, "
            "Umay seti tüm takımı iyileştirir, Alp Er Tunga seti düşmanı sersemletir. Silah ve kalkan da parça sayılır. "
            "Elindeki eşyalar da otomatik olarak bir sete dahil edildi; eşyaya dokununca set bonuslarını görebilirsin.\n"
            "\n"
            "NADİRLİK GÜCÜ\n"
            "Nadirlikler arasındaki fark büyüdü: Sağlam 100 ise Nadir 150, Destansı 200, Efsanevi 250, Mitik 300 güç verir.\n"
            "\n"
            "DAHA SADE STATLAR\n"
            "Şans, Kararlılık ve Bağ statları kaldırıldı, bu statlardaki puanların iade edildi. Güç fiziksel sınıfların (Muhafız, Akıncı, Fedai), "
            "Zeka büyü sınıflarının (Büyücü, Mistik, Ruhban) saldırısını artırır; Ruh yalnızca Ruhban'ın yaratıklarını güçlendirir.\n"
            "\n"
            "İyi oyunlar!"
        ),
        "rew": {"gems": 200, "sus": 500, "mats": {"gt4": 3}},
    },
    {
        "id": "2026-12-kasaba-wb-diller",
        "title": "Güncelleme: 15 Kişilik Kasabalar, World Boss Ekipleri ve 5 Yeni Dil",
        "body": (
            "Yeni güncelleme geldi! Güncelleme hediyesi olarak 500 elmas ve 1.000 Noel süsü gönderdik. "
            "Posta listesindeki \"Tüm Ödülleri Al\" düğmesiyle ya da bu postanın en altındaki \"Ödülü Al\" düğmesiyle alabilirsin.\n"
            "\n"
            "15 KİŞİLİK KASABALAR\n"
            "Her kasabada artık en fazla 15 oyuncu görünüyor. 1. kasaba dolunca yeni gelen oyuncular otomatik olarak 2. kasabaya, o da dolunca 3. kasabaya yerleşir. "
            "Kasaba görünümünün altında açık kasabaların listesi var; bulunduğun kasaba yeşil bir noktayla işaretli. "
            "Diğer kasabalara dokunarak göz atabilir, oradaki oyuncuları görebilirsin; ancak başka bir kasabaya geçemezsin, kendi kasabanda kalırsın.\n"
            "\n"
            "WORLD BOSS EKİPLERİ\n"
            "Dünya bossuna yine tüm oyuncular aynı anda saldırıyor. Savaş kayıtları artık 15 kişilik ekiplere bölünüyor: "
            "postana gelen savaş raporunda kendi ekibinin savaşını izlersin. Sıralama ve ödüller tüm katılımcılar arasında, "
            "hasar, savunma ve iyileştirmedeki toplam katkına göre belirlenir.\n"
            "\n"
            "5 YENİ DİL\n"
            "Oyun artık Tiếng Việt (Vietnamca), Bahasa Indonesia (Endonezce), Filipino, 中文 (Çince) ve ไทย (Tayca) dillerinde de oynanabiliyor. "
            "Dili sağ üstteki ayarlar (dişli) düğmesinden değiştirebilirsin.\n"
            "\n"
            "İyi oyunlar!"
        ),
        "rew": {"gems": 500, "sus": 1000},
    },
    {
        "id": "2026-12-ceviri-ozur",
        "title": "Güncelleme: Tüm Diller Yeniden Çevrildi · Özür Hediyesi",
        "body": (
            "Değerli oyuncularımız, oyunun bazı dillerdeki çevirileri tam ve doğru değildi; bazı bölümler hiç çevrilmiyor ya da yarı Türkçe görünüyordu. Bunun için tüm oyunculardan özür dileriz.\n"
            "Özür hediyesi olarak 500 elmas ve Güçlendirme Taşı gönderdik: 10 adet Taş I, 5 adet Taş II, 3 adet Taş III, 2 adet Taş IV ve 1 adet Taş V. "
            "Posta listesindeki \"Tüm Ödülleri Al\" düğmesiyle ya da bu postanın en altındaki \"Ödülü Al\" düğmesiyle alabilirsin.\n"
            "\n"
            "ÇEVİRİLER YENİLENDİ\n"
            "Oyun kuralları, günlük haklar, eşya ve taş açıklamaları, yetenekler, pazar ve sipariş ekranları, kervan, sistem mesajları ve gelen postalar artık seçtiğin dilde görünür.\n"
            "\n"
            "İyi oyunlar!"
        ),
        "rew": {"gems": 500, "mats": {"gt1": 10, "gt2": 5, "gt3": 3, "gt4": 2, "gt5": 1}},
    },
    {
        "id": "2026-12-setler-sekmesi",
        "title": "Küçük Güncelleme: Setler Sekmesi",
        "body": (
            "Küçük bir güncelleme geldi! Güncelleme hediyesi olarak 500 elmas, Güçlendirme Taşı ve 1 adet Koruma Parşömeni gönderdik: 10 adet Taş I, 5 adet Taş II, 3 adet Taş III, 2 adet Taş IV ve 1 adet Taş V. "
            "Posta listesindeki \"Tüm Ödülleri Al\" düğmesiyle ya da bu postanın en altındaki \"Ödülü Al\" düğmesiyle alabilirsin.\n"
            "\n"
            "SETLER SEKMESİ\n"
            "Kahraman ekranında, Koleksiyon'un yanında artık Setler adında yeni bir sekme var. Burada oyundaki tüm ekipman setlerini görebilirsin: her setin parçaları, 2, 4 ve 6 parça bonusları ve 8 parçada açılan eşsiz pasifi. "
            "Ekipman buildlerini bunlara göre planlayabilirsin.\n"
            "\n"
            "BOZKURT SETİ DÜZELTİLDİ\n"
            "Bozkurt setinin Kurt Ruhu pasifi süresi bitmeden yeniden tetikleniyordu. Artık her 4 turda bir uyanır ve 2 tur boyunca verdiğin hasarı %10 artırır.\n"
            "\n"
            "İyi oyunlar!"
        ),
        "rew": {"gems": 500, "mats": {"gt1": 10, "gt2": 5, "gt3": 3, "gt4": 2, "gt5": 1, "kagit": 1}},
    },
    {
        "id": "2026-12-yumurta-mekanlar",
        "title": "Büyük Güncelleme: Yeni Mekânlar, Pet ve Binek Yumurtaları, Lonca Savaşı",
        "body": (
            "Büyük güncelleme yayında! Güncelleme hediyesi olarak 2.000 elmas, 1.000 Noel süsü ve Güçlendirme Taşı gönderdik: 10 adet Taş I, 5 adet Taş II, 3 adet Taş III, 2 adet Taş IV ve 1 adet Taş V. Posta listesindeki \"Tüm Ödülleri Al\" düğmesiyle ya da bu postanın en altındaki \"Ödülü Al\" düğmesiyle alabilirsin.\n"
            "\n"
            "KASABA VE MEKÂNLAR YENİLENDİ\n"
            "Kasabanın görünümü yenilendi; Kule, Arena, Pazar, Dükkân, Demirci, Grup Zindanları, Krallık, Dünya Bossu ve Lonca Salonu için iç mekân tasarımları eklendi. Her mekânın kendi NPC'si var: başının üstünde ünlem işareti olan NPC'ye dokunup konuşarak ilgili ekrana geçebilirsin.\n"
            "• Binekler yalnızca açık alanlarda (kasaba ve pazar) görünür; petler, kostümler, ünvanlar ve auralar her yerde görünür.\n"
            "• Oyuncu isimleri karakterin altında yazar: kendi adın mavi, diğer oyuncuların adı yeşil.\n"
            "\n"
            "PET VE BİNEK YUMURTALARI\n"
            "20'den fazla yeni pet ve binek eklendi. Artık tüm pet ve bineklerin bir nadirlik seviyesi var: Sıradan, Yaygın, Nadir, Epik, Efsanevi ve Mitik. Pet ve binekler artık yalnızca yumurtadan, rastgele bir nadirlikte çıkar: Pet Yumurtası 500, Binek Yumurtası 1.000 elmas.\n"
            "• Çıkma şansları: Sıradan %47, Yaygın %29, Nadir %15, Epik %6, Efsanevi %2.5, Mitik %0.5.\n"
            "• Yumurta, çıkan nadirlikte henüz sahip olmadığın birini verir; o nadirlikteki her şeye sahipsen elmasın bir kısmı iade edilir.\n"
            "• Her nadirlikte her sınıfa uygun pet ve binek var; nadirlik arttıkça bonuslar güçlenir.\n"
            "• Eski pet ve binekler oyundan kaldırıldı. Bozkurt'un Kır Kurdu'na dönüştü ve seviyesi korundu; kaldırılan diğer her pet ve binek için sana 1 ücretsiz yumurta verildi. Yoldaş sekmesindeki \"Ücretsiz Aç\" düğmesiyle açabilirsin.\n"
            "\n"
            "LONCA SAVAŞI\n"
            "Lonca savaşına artık lonca başkanının veya yetkilinin kaydolması yeterli. Diğer üyeler kaydolmasa bile savaşa katılmış sayılır, ancak saldırı yapmadıkları sürece puan kazanamazlar.\n"
            "Lonca savaşları için savaş ekranı eklendi: saldırdığında rakip loncadan bir oyuncuyla karşılaşır ve savaşı canlı izlersin.\n"
            "\n"
            "YENİ LV 80 SETLERİ\n"
            "Lv 80'e 10 yeni ekipman seti eklendi; her birinin eşsiz bir savaş pasifi var. Setler sekmesinde her setin hangi sınıflara önerildiğini görebilirsin.\n"
            "\n"
            "SINIF DENGESİ\n"
            "• PvP'de sınıflar arasındaki güç farkı dengelendi.\n"
            "• Ruhban artık her tur büyü gücüyle orantılı bir temel saldırı yapar. Büyü gücü Ruhban'ın temel saldırısını, Ruh gücü ise çağırdığı yaratıkların saldırı ve savunmasını artırır.\n"
            "• Ruhban'a yeni temel yetenek: Ruh Topu, düşmana bir ruh topu fırlatır.\n"
            "\n"
            "İyi oyunlar!"
        ),
        "rew": {"gems": 2000, "sus": 1000, "mats": {"gt1": 10, "gt2": 5, "gt3": 3, "gt4": 2, "gt5": 1}},
    },
    {
        "id": "2026-12-ejder-binici",
        "title": "Büyük Güncelleme: Yeni Sınıf Ejder Binici",
        "body": (
            "Büyük güncelleme yayında! Güncelleme hediyesi olarak 1000 elmas ve Güçlendirme Taşı gönderdik: 10 adet Taş I, 5 adet Taş II, 3 adet Taş III, 2 adet Taş IV ve 1 adet Taş V. Posta listesindeki \"Tüm Ödülleri Al\" düğmesiyle ya da bu postanın en altındaki \"Ödülü Al\" düğmesiyle alabilirsin.\n"
            "\n"
            "YENİ SINIF · EJDER BİNİCİ\n"
            "Savaş çılgınlığına kapılmış yepyeni bir sınıf Ejder Binici artık oyunda! İki elli dev kılıcıyla savaşan, ejder soyundan gelen bir berserker. Savaşın başında kızıl ejder ruhu içine girer; hasar aldıkça öfke barı dolar, dolunca Savaş Çılgınlığına kapılır ve çok daha sert vurur.\n"
            "• Yetenekler: Ejder Ruhu, Gök Darbesi, İntikam, Kanlı Yarma, Kızıl Kasırga, Ejder Nefesi, Ejder Mızrağı ve İmha.\n"
            "• Mağazada ve sezon savaş biletinde Ejder Binici kostümleri seni bekliyor.\n"
            "\n"
            "YENİ KARAKTER YARATMA VE KRALLIK SEÇİMİ\n"
            "Karakter yaratma ekranı değiştirildi: 7 sınıfı yan yana görebilir, seçtiğin sınıfı tam boy inceleyebilirsin. Krallık seçim ekranı yenilendi; her krallığın hikâyesini, amacını ve savaş nedenini okuyabilirsin.\n"
            "• Krallıklar artık herhangi bir pasif bonus vermiyor. Krallık savaşlarında ele geçirilen kalelerin bonusları devam ediyor.\n"
            "\n"
            "TAVERNA OYUNLARI\n"
            "Tavernacıyla konuşarak üç yeni oyun oynayabilirsin: günde bir kez Talih Çarkı, günde bir kez Hafıza Oyunu ve altın bahisli Bardak Oyunu.\n"
            "\n"
            "DİĞER YENİLİKLER\n"
            "• Kasabada Taverna, Lonca Salonu, Demirci ve Pazar binalarına dokunarak doğrudan girebilirsin.\n"
            "• Tüm sınıflar her seviye kademesinde ve Lv 80 setleriyle yeniden dengelendi.\n"
            "• Set pasiflerinin süresi tetiklenme aralığından kısa olacak şekilde düzeltildi; hiçbir etki artık sürekli açık kalmıyor.\n"
            "• Gölge Savaş Atı Efsanevi, Doru At Yaygın oldu; Altın Zırhlı Deve artık Çöl Devesi. Gölge Savaş Atı'na sahip olanlara onun yerine bir Yaygın binek verildi.\n"
            "• Zindan ve Dünya Bossu alanlarına meşale alevleri ve hareketli sis eklendi; bineklerin üstündeki binici görünümü düzeltildi.\n"
            "\n"
            "İyi oyunlar!"
        ),
        "rew": {"gems": 1000, "mats": {"gt1": 10, "gt2": 5, "gt3": 3, "gt4": 2, "gt5": 1}},
    },
    {
        "id": "2026-12-yeni-baslangic",
        "sifirlama": "2026_12",   # yalnızca 2026_12 sıfırlaması gerçekten yapıldıysa gönderilir
        "title": "Yeni Başlangıç: Herkes 1. Seviyeden!",
        "body": (
            "Ejderhan yepyeni bir başlangıç yaptı! Tüm hesaplar sıfırlandı; kullanıcı adın ve şifren aynı kaldı. "
            "Giriş yapıp yeni karakterini oluşturarak herkesle aynı çizgiden maceraya başlayabilirsin.\n"
            "\n"
            "YENİ KASABA\n"
            "Kasaba artık tüm oyun modlarının merkezi: Macera, Arena, Dünya Bossu, Grup Zindanları, Kule, Lonca, Taverna, Demirci, Pazar, "
            "Market, Kervansaray, Krallık ve Sıralama Salonu'na binalarına dokunarak girersin. Etkinlikler, rehber ve günlük görevler "
            "İlan Panosu'nda. Gece ve gündüz İstanbul saatine göre değişir.\n"
            "• Alttaki menü: Kasaba, Karakter, Mağaza, Kamp ve Battlepass.\n"
            "\n"
            "SINIFLAR YENİLENDİ\n"
            "Yedi sınıfın da görünümü, yetenek ikonları, yetenek efektleri ve portreleri yenilendi. Tüm yetenekler kullanılırken karakter saldırı pozuna geçer.\n"
            "• Şifacı: kutsal ışık temalı yeni yetenekler; Işık Savaşçısı saldırmaz, gelen hasarı üstlenir ve canı büyü gücünle artar.\n"
            "• Ölü Çağırıcı: Kemik Golem en önde hasarı karşılar, Ölüm Şövalyesi en çok hasarı verir.\n"
            "• Akıncı: Anka Ruhu ana hedefi vurur, patlaması tüm düşmanlara hasar verip hepsini yakar.\n"
            "• Suikastçı: Gölge ile gizlenince düşman onu göremez; gizlilik ancak saldırınca biter ve ilk vuruşu kesin kritiktir.\n"
            "\n"
            "EJDER KOSTÜMLERİ\n"
            "Her sınıfa özel yeni ejder kostümleri mağazada: Ejder Okçusu, Ejder Şifacısı, Ejder Muhafızı, Ejder Suikastçısı, "
            "Buz Kraliçesi, Kemik Ejder Lordu ve Buzul Ejder.\n"
            "\n"
            "SİLAH PARLAMALARI\n"
            "Silahın +5 ve üstüne güçlendirilince parlar: +5 altın, +6 ateş, +7 gölge, +8 şimşek, +9 kan ve +10 kutsal ışık.\n"
            "\n"
            "İyi oyunlar!"
        ),
    },
    {
        "id": "2026-12-hediye-10000",
        "bots": False,   # botlara gönderilmez
        "title": "Güncelleme Hediyesi",
        "body": HEDIYE_METNI,
        "rew": HEDIYE_10K,
    },
    {
        "id": "2026-12-buyuk-guncelleme-harita-kostum-kanat",
        "bots": False,   # botlara gönderilmez; kayıtlı tüm kullanıcı hesaplarına bir kez gönderilir
        "title": "Büyük Güncelleme: Macera Haritaları, Grup Zindanları, Yeni Kostümler & Kanatlar",
        "body": (
            "Ejderhan'ın en büyük içerik ve görsel güncellemesi yayında! Tüm kayıtlı oyuncularımıza büyük güncelleme hediyesi olarak ekteki ödülleri gönderdik:\n"
            "• 10.000 Elmas ve 10.000 Noel Süsü\n"
            "• Güçlendirme Taşları: 10 adet Taş I, 5 adet Taş II, 3 adet Taş III, 2 adet Taş IV ve 1 adet Taş V\n"
            "• 1 adet Yeşil Dayanıklılık İksiri (+100 Dayanıklılık)\n"
            "Posta listesindeki \"Tüm Ödülleri Al\" düğmesiyle ya da bu postanın en altındaki \"Ödülü Al\" düğmesiyle tüm hediyelerini anında alabilirsin.\n"
            "\n"
            "YENİ MACERA MODU HARİTALARI\n"
            "• Macera modu baştan yenilendi: her seviye aralığı için geniş keşif haritaları, her haritaya özel yeni savaş sahnesi arka planları, yaratık sürüleri ve harita sonu bossları eklendi.\n"
            "• Kahramanın haritada otomatik olarak yaratık sürülerine ilerler, tüm sürüleri temizledikten sonra son bossla karşılaşır.\n"
            "• Tüm aşama ödülleri (EXP, altın, taş ve ekipman) harita sonundaki boss kesildiğinde toplu olarak verilir. Her haritada en fazla 2 iyileştirme iksiri kullanılabilir.\n"
            "\n"
            "YENİ GRUP ZİNDANLARI\n"
            "• Grup zindanları artık geniş mağara haritalarına sahip! 3 kişilik ekip dizilim kuralıyla (önde Muhafız, ardından Ejder Binici, Şifacı ve hasar sınıfları) arka arkaya haritada ilerler.\n"
            "• 4 aşamalı yaratık sürüleri, mini bosslar ve final zindan bossuyla zorluk ve mücadele heyecanı artırıldı.\n"
            "\n"
            "5 KOSTÜM SETİ VE 12 YENİ HD KANAT\n"
            "• Mağazaya her sınıf için 4 yeni HD kostüm seti eklendi: Samuray, Altın Aslan, Kutsal Işık (5.000 Elmas) ve Noel Etkinliği seti (20.000 Noel Süsü).\n"
            "• Kabus seti tamamen yenilenerek yüksek çözünürlüklü, tertemiz şeffaf görünümüyle mağazada yerini aldı.\n"
            "• Eski 6 kanat oyundan ve hesaplardan tamamen kaldırıldı; yerlerine 12 yepyeni HD kanat eklendi: Erimiş Obsidyen, Ruhani Tavuskuşu, Buz Eğreltiotu, Biyolüminesans Mantar, Kintsugi Porselen, Fırtına Şimşek, Derin Deniz Şeytan, Kızıl Ruh Şeytan, Kozmik Saat Çarkı, Vitray Kristal, Efsunlu Böcek ve Tılsımlı Kağıt Kanadı.\n"
            "\n"
            "İYİLEŞTİRMELER VE DEĞİŞİKLİKLER\n"
            "• Saldırı statı kaldırıldı: Büyücü, Ölü Çağırıcı ve Şifacı artık Büyü Hasarı; Muhafız, Okçu, Suikastçı ve Ejder Binici Fiziksel Hasar üzerinden güçlenir. Tüm 7 sınıf kalkan dahil yeniden dengelendi.\n"
            "• Ölü Çağırıcı'nın kuşandığı tüm yaratıklar savaşın ilk turunda aynı anda sahaya çıkar ve gelen hasarı yeteneklerinde belirtilen oranlarda paylaşır.\n"
            "• Ekipman efsunlamada artık tüm alt statlar (hasar azaltma, zırh delme, blok, kritik direnci vb.) çıkabilir.\n"
            "• Kanatlar ve ekipman parlamaları artık macera, grup zindanı, dünya bossu ve kasaba dahil her alanda görünür.\n"
            "• Kasabadaki binalara dokunduğunda ara iç mekân veya NPC olmadan doğrudan ilgili pencere açılır.\n"
            "• Günlük Görevler için alt menüye özel yeni bir sekme eklendi (her gün 36 görevlik havuzdan rastgele 7 görev ve tümünü bitirene ekstra büyük ödül).\n"
            "• Sıralamaya Lonca Toplam Güç sıralaması eklendi; sıralamadaki oyuncuların adına dokunarak çevrimdışı olsalar bile profilini görebilir, dostluk maçı yapabilir veya özel mesaj gönderebilirsin.\n"
            "\n"
            "İyi oyunlar!"
        ),
        "rew": {
            "gems": 10000,
            "sus": 10000,
            "mats": {"gt1": 10, "gt2": 5, "gt3": 3, "gt4": 2, "gt5": 1, "yesil": 1},
        },
    },
    {
        "id": "2026-12-telafi-xfreex",
        "users": ["XFREEX"],   # yalnızca XFREEX oyuncusuna bir kez gönderilir
        "title": "Güncelleme Hediyesi Telafisi",
        "body": (
            "Merhaba XFREEX,\n"
            "\n"
            "Sunucudaki geri sarma nedeniyle kaybolan büyük güncelleme hediyelerin hesabına yeniden gönderildi:\n"
            "• 10.000 Elmas\n"
            "• 10.000 Noel Süsü\n"
            "• 10 adet Güçlendirme Taşı I, 5 adet Taş II, 3 adet Taş III, 2 adet Taş IV, 1 adet Taş V\n"
            "• 1 adet Yeşil Dayanıklılık İksiri (+100 Dayanıklılık)\n"
            "\n"
            "Ekteki ödülleri \"Ödülü Al\" düğmesiyle alabilirsin. Yaşanan aksaklık için özür diler, iyi oyunlar dileriz!"
        ),
        "rew": {
            "gems": 10000,
            "sus": 10000,
            "mats": {"gt1": 10, "gt2": 5, "gt3": 3, "gt4": 2, "gt5": 1, "yesil": 1},
        },
    },
    {
        "id": "2026-12-yetenek-sistemi-hydra-zeus",
        "bots": False,   # botlara gönderilmez; kayıtlı tüm kullanıcı hesaplarına bir kez gönderilir
        "title": "Büyük Güncelleme: Yeni Yetenek Sistemi, Hydra & Zeus Kostümleri, 18 Yeni Kanat",
        "body": (
            "Ejderhan'ın büyük güncellemesi yayında! Tüm kayıtlı oyuncularımıza güncelleme hediyesi olarak ekteki ödülleri gönderdik:\n"
            "• 3.000 Elmas ve 3.000 Noel Süsü\n"
            "• Güçlendirme Taşları: 10 adet Taş I, 5 adet Taş II, 3 adet Taş III, 2 adet Taş IV ve 1 adet Taş V\n"
            "Posta listesindeki \"Tüm Ödülleri Al\" düğmesiyle ya da bu postanın en altındaki \"Ödülü Al\" düğmesiyle alabilirsin.\n"
            "\n"
            "YENİ YETENEK SİSTEMİ\n"
            "• Her sınıfın artık 20 eşsiz yeteneği var: 15 aktif ve 5 pasif. 84 yepyeni yetenek eklendi; mevcut yeteneklerin de korunuyor.\n"
            "• Yetenekler her 4 seviyede bir açılır ve her 3 aktif yetenekten sonra bir pasif yetenek gelir. Sonradan açılan yetenekler daha güçlüdür.\n"
            "• Artık 6 aktif yetenek ve 2 ayrı pasif yetenek yuvan var. Pasif yuvalarına yalnızca pasif yetenekler konabilir.\n"
            "• Pasif yetenekler (güçlendirme, hasar azaltma, kalkan, diken yansıtma ve şifa) tur harcamadan, gerektiğinde kendiliğinden devreye girer.\n"
            "• Lanet, alan hasarı, zehir, yanma, kanama, can çalma, sersemletme ve infaz gibi her sınıfa uygun yeni etkiler eklendi.\n"
            "• Tüm yeni yeteneklere HD animasyonlar ve yeni ikonlar eklendi. Sınıf dengesi yeni sisteme göre baştan ayarlandı.\n"
            "• Karakter > Yetenekler bölümünde Aktif ve Pasif sekmeleri var; boş kalan yuvalarına yeni yetenekleri kuşanmayı unutma!\n"
            "\n"
            "HYDRA VE ZEUS KOSTÜMLERİ\n"
            "• Mağazaya 7 sınıfın tamamı için Hydra seti ve Akıncı, Ejder Binici, Suikastçı ile Büyücü için Zeus seti eklendi (5.000 Elmas).\n"
            "\n"
            "18 YENİ HD KANAT\n"
            "• Karanlık ve ışık serisinden 18 yeni gösterişli kanat mağazada: Kara Tutulma, Alev Anka, Altın Zırhlı Melek, Aurora Kurdele, Kılıç Melek ve daha fazlası.\n"
            "\n"
            "ARENA YENİLENDİ\n"
            "• Artık rakip seçilmiyor: \"Rakip Bul\" düğmesine bastığında tüm kayıtlı oyuncular arasından tamamen rastgele bir rakip gelir ve savaş hemen başlar.\n"
            "• Senden güçlü bir rakibi yenmek daha çok Onur ve arena puanı kazandırır; çok güçlü bir rakibe kaybedersen daha az puan kaybedersin.\n"
            "\n"
            "İYİLEŞTİRMELER\n"
            "• Macera modunda sandık kaldırıldı; kahramanın en yakın yaratıktan başlayarak sırayla tüm sürüleri temizler, ardından bossa geçer.\n"
            "• Eşyalara artı bastıkça karakterin arkasında çıkan auralar kaldırıldı; silah parlamaları korunuyor.\n"
            "• Çantada, pazarda ve tezgâhtarda eşya karşılaştırması artık yuvanın güçlendirme seviyesiyle yapılır. Örneğin zırh yuvan +5 ise yeni zırh +5 olarak karşılaştırılır.\n"
            "• Üzerinde taş takılı ekipmanlar artık pazara konamaz; önce Demirci'den taşları sökmen gerekir.\n"
            "• Kara Tutulma ve Alev Anka kanatlarının konumu düzeltildi.\n"
            "\n"
            "İyi oyunlar!"
        ),
        "rew": {"gems": 3000, "sus": 3000, "mats": {"gt1": 10, "gt2": 5, "gt3": 3, "gt4": 2, "gt5": 1}},
    },
    {
        "id": "2026-12-sinif-dengesi-olu-iblis",
        "bots": False,   # botlara gönderilmez; kayıtlı tüm kullanıcı hesaplarına bir kez gönderilir · ödülsüz duyuru
        "title": "Güncelleme: Kusursuz Sınıf Dengesi, Ölü & İblis Kostümleri, Yeni Yetenek İkonları",
        "body": (
            "Ejderhan'da yeni bir güncelleme yayında! Bu güncelleme bir bilgilendirme duyurusudur, ekinde ödül bulunmuyor.\n"
            "\n"
            "SINIF DENGESİ BAŞTAN AYARLANDI\n"
            "• Yeni yetenek sisteminden sonra 7 sınıfın tamamını 5. seviyeden 80. seviyeye kadar her seviyede, tüm yetenek dizilimleriyle "
            "ve kalkanlar dahil tam ekipmanla yüz binlerce kez karşılıklı dövüştürerek test ettik.\n"
            "• Testlerde bazı sınıfların belli seviyelerde çok güçlü, bazılarının ise çok zayıf kaldığını gördük. "
            "Sınıf dengesini her seviye için tek tek yeniden ayarladık.\n"
            "• Artık eşit ekipmanlı iki kahraman karşılaştığında hiçbir sınıf diğerinden üstün değil: her sınıfın her seviyedeki kazanma şansı yaklaşık %50.\n"
            "• Savaşı belirleyen artık sınıfın değil, senin gücün: ekipmanlarının gücü ve güçlendirme seviyesi, ekipman efsunların ve taşların, "
            "ve yetenek dizilimini ne kadar iyi kurduğun.\n"
            "• Yeni karakterlerin ve dizilimini değiştirmemiş oyuncuların varsayılan yetenek dizilimi, testlerde en verimli çıkan dizilimle güncellendi. "
            "Kendi dizilimini kurduysan hiçbir şey değişmez.\n"
            "\n"
            "YENİ KOSTÜMLER\n"
            "• Ölü Seti: 7 sınıfın tamamı için buz mavisi ruh ateşli karanlık zırhlar (5.000 Elmas).\n"
            "• İblis Seti: 7 sınıfın tamamı için alev kırmızısı boynuzlu iblis zırhları (5.000 Elmas).\n"
            "• Kostümler kanatlarla birlikte kullanılabilir; savaşta, kasabada ve grup savaşlarında herkes görür.\n"
            "\n"
            "YENİ YETENEK İKONLARI\n"
            "• Yeni eklenen 84 yeteneğin tamamına yepyeni HD ikonlar eklendi.\n"
            "\n"
            "KÜÇÜK DÜZELTMELER\n"
            "• Mistik'te aynı adı taşıyan iki yetenek yeniden adlandırıldı: Kutsal Lütuf (pasif) ve Arındırıcı Alev.\n"
            "• Oyunun yüklenmesi hafifletildi; kostüm görselleri daha az dosyayla, daha hızlı yükleniyor.\n"
            "\n"
            "İyi oyunlar!"
        ),
    },
{
        "id": "2026-12-yetenek-kitaplari",
        "bots": False,   # botlara gönderilmez; kayıtlı tüm kullanıcı hesaplarına bir kez gönderilir
        "kitap_telafi": True,   # her oyuncuya (seviye - 1) / 3 adet kendi sınıfının Yetenek Kitabı; yetenek seviyeleri sıfırlanır
        "title": "Güncelleme: Yetenek Kitapları Geldi!",
        "body": (
            "Yetenek sistemi yenilendi! Yetenekler artık seviye atladıkça kazanılan puanlarla değil, Yetenek Kitapları ile yükseltiliyor.\n"
            "\n"
            "YETENEK KİTAPLARI\n"
            "• Her sınıfın kendi kitabı var: Muhafız, Akıncı, Büyücü, Şifacı, Ölü Çağırıcı, Suikastçı ve Ejder Binici Yetenek Kitabı.\n"
            "• Açılmış istediğin yeteneği 1 seviye yükseltmek için sınıfının kitabından 1 adet ve altın gerekir. Yetenek seviyesi yükseldikçe istenen altın artar.\n"
            "• Kitaplar macerada düşük şansla düşer. Dünya bossu, başarılı lonca raidleri ve başarılı grup zindanlarından çok daha yüksek şansla düşer.\n"
            "• Herkes için tüm sınıfların kitaplarının düşme şansı aynıdır. Sana lazım olmayan kitapları Pazar'da satabilir, ihtiyacın olanı Pazar'dan alabilirsin.\n"
            "\n"
            "YETENEKLER SIFIRLANDI\n"
            "• Yeni sisteme geçerken tüm oyuncuların yetenek seviyeleri 1'e sıfırlandı. Kuşandığın yetenekler ve dizilimin aynı kaldı.\n"
            "• Telafi olarak, harcanmış ya da harcanmamış her 3 yetenek puanına karşılık sınıfına uygun 1 Yetenek Kitabı ekte gönderildi "
            "(örneğin 30 yetenek puanı için 10 kitap). Kitaplarını alıp Karakter > Yetenek bölümünden istediğin yetenekleri yükseltebilirsin.\n"
            "\n"
            "DİĞER\n"
            "• Kostüm görselleri daha az dosyayla, daha hızlı yükleniyor.\n"
            "\n"
            "İyi oyunlar!"
        ),
    },
    {
        "id": "2026-12-maden-ruh-gucu",
        "bots": False,   # ödülsüz bilgilendirme
        "title": "Güncelleme: Kristal Madeni, Ruh Gücü ve Yeni Yetenekler",
        "body": (
            "Yeni bir güncelleme geldi! İşte yenilikler:\n"
            "\n"
            "KRİSTAL MADENİ\n"
            "• Alt menüde Kasaba ile Karakter arasına yeni Maden sekmesi eklendi.\n"
            "• Maden sekmesinde parlayan turuncu kristallere dokun; karakterin kristalin başına gider ve 1 dakikada kazar. Her kazma 1 Kristal Özü verir.\n"
            "• Kristaller sunucudaki herkes için ortaktır. Tükenen kristal bir süre sonra kaybolur ve haritada başka bir yerde yenisi çıkar.\n"
            "• Kazmak için kazma hakkı gerekir: en çok 10 hak, her saatte 1 hak dolar. İptal edersen ya da haritadan çıkarsan öz alınamaz.\n"
            "\n"
            "RUH GÜCÜ\n"
            "• Karakter ekranında Yetenek sekmesinin yanına Ruh Gücü sekmesi eklendi.\n"
            "• 1 Kristal Özü ile 1 ruh topu çağırabilirsin; tek tek ya da 10'lu çağırma yapabilirsin. Çıkma oranları pet ve binek yumurtalarıyla aynıdır: Sıradan'dan Mitik'e kadar.\n"
            "• 8 farklı şekilli yuva var: Üçgen, Kare, Daire, Yıldız, Elmas, Altıgen, Hilal ve Kalp. Her ruh topu yalnızca kendi şeklindeki yuvaya takılır ve o şeklin statlarını verir.\n"
            "• Ruh topları 80. seviyeye kadar yükseltilebilir. Yükseltmek için aynı ya da daha düşük nadirlikteki toplar yem olarak kullanılır; nadirlik arttıkça yemin verdiği EXP artar.\n"
            "• Efsanevi ya da Mitik bir top bulduğunda tüm oyunculara sohbette ve ekranın üstünde duyurulur.\n"
            "\n"
            "YENİ YETENEKLER\n"
            "• Büyücü: Tipi. Savaş alanını kar fırtınası sarar, tüm düşmanlar alan hasarı alır ve 1 tur donar.\n"
            "• Suikastçı: Gölge Klonu. Yerine bir kopyasını bırakır ve gizlenir; kopya yok olana kadar gelen hasarı üstlenir.\n"
            "• Ölü Çağırıcı: İblis Paktı. Birkaç tur boyunca iblise dönüşür; kendisi ve yaratıkları güçlenir.\n"
            "• Muhafız: Dikenli Sur. Yerden dikenli bir sur yükselir, gelen hasarın büyük kısmını emer ve saldıranlara diken hasarı verir.\n"
            "• Kitaplarla yükselttiğin yetenek seviyeleri korunur; yeni yetenekler eski yeteneklerin yerine aynı seviyede gelir.\n"
            "\n"
            "STAT DEĞİŞİKLİKLERİ\n"
            "• Sersemletme Direnci ve Ruh statı oyundan kaldırıldı. Eşyalarındaki bu efsunlar otomatik olarak benzer statlara dönüştürüldü.\n"
            "• Bilgelik artık Büyü Kritiği ve Zırh Delme verir.\n"
            "• Tüm sınıflar tüm seviyelerde yeniden dengelendi. Farkı ekipman gücü, efsunlar ve yetenek dizilimi belirler.\n"
            "• Botlar da artık Yetenek Kitabı kullanıyor, Pazar'dan kitap alıp satıyor.\n"
            "\n"
            "İyi oyunlar!"
        ),
    },
    {
        "id": "2026-12-ruh-gucu-duzenleme",
        "bots": False,   # ödülsüz bilgilendirme
        "title": "Ruh Gücü Düzenlemesi ve Güçlü Stat Puanları",
        "body": (
            "Ruh Gücü'nde çağırma bedeli düşürüldü!\n"
            "\n"
            "• Artık 1 Kristal Özü ile 1 ruh topu çağırılır. Madende topladığın her kristal 1 çağırma demek; 10 kristal kazdığında 10'lu çağırma yapabilirsin.\n"
            "• Tekli ya da 10'lu çağırma seçebilirsin.\n"
            "• Efsanevi ya da Mitik ruh taşı bulan oyuncular tüm oyunculara duyurulur: sohbette ve oyunun tüm ekranlarında sarı bir yazı belirir.\n"
            "• Ruh topu dağıtıldığında yalnızca Efsanevi (1) ve Mitik (3) toplar Kristal Özü geri verir.\n"
            "• Kasabadaki Kristal Madeni düğmesi kaldırıldı; madene alt menüdeki Maden sekmesinden girebilirsin.\n"
            "\n"
            "STAT PUANLARI GÜÇLENDİRİLDİ\n"
            "• Stat puanları artık çok daha etkili. Güç ve Zeka her puanda sabit hasarın yanında %0,12 hasar da verir: 300 puan yaklaşık %40 daha fazla hasar demek.\n"
            "• Dayanıklılık her puanda can ve savunmayı yüzde olarak da artırır. Çeviklik, İsabet, Direnç, Canlılık ve Bilgelik de yaklaşık %50 güçlendirildi.\n"
            "• Sınıflar yeni statlarla tüm seviyelerde yeniden dengelendi.\n"
            "\n"
            "İyi oyunlar!"
        ),
    },
    {
        "id": "2026-12-karanlik-orman",
        "bots": False,   # ödülsüz bilgilendirme
        "title": "Yeni Bölge: Karanlık Orman (PK Açık Savaş Alanı)",
        "body": (
            "Alt menüde yepyeni bir bölüm var: KARANLIK ORMAN! Ateş böcekleri, parlayan mantarlar ve tehlikeli yaratıklarla dolu dev bir savaş alanı. Burada PK açıktır: oyuncular birbirine saldırabilir.\n"
            "\n"
            "NASIL GİRİLİR VE DOLAŞILIR?\n"
            "• Alt menünün en altındaki mor Karanlık Orman düğmesine bas; ormana girersin. Çıkmak için Kasabaya Dön düğmesini kullan.\n"
            "• Harita kasabanın yaklaşık 4 katı büyüklüğündedir. Gitmek istediğin yere dokun; karakterin ağaçların ve çitlerin etrafından dolanarak oraya yürür. Ağaçların içinden ve güvenli alan çitlerinden geçilemez.\n"
            "• Sağ alttaki küçük haritada sen mavi, diğer oyuncular kırmızı, yaratıklar turuncu, güvenli alanlar yeşil, boss mor görünür. Küçük haritaya dokunarak uzağa da gidebilirsin.\n"
            "\n"
            "GÜVENLİ ALANLAR\n"
            "• Haritada 3 güvenli kamp var. Kamplara yalnızca kapısından girilir; içeride saldırı yapılamaz, yaratıklar seni kovalamaz.\n"
            "• Ormanda yenilirsen 3 güvenli alandan rastgele birinde yeniden doğarsın.\n"
            "\n"
            "DARK ENERGY (KARANLIK ENERJİ)\n"
            "• Ormana özel yeni bir enerji türüdür. En fazla 10 birikir ve her saatte 1 dolar.\n"
            "• Kazandığın her yaratık savaşı ve her oyuncu savaşı 1 Dark Energy harcar.\n"
            "• Enerjin biterse PASİF olursun: ormanda dolaşabilirsin ama saldıramazsın, sana da saldırılamaz, yaratıklar seni fark etmez ve sandık alamazsın.\n"
            "\n"
            "YARATIKLAR\n"
            "• Ormanda kurtlar, dev örümcekler, kristal golemler, trolller, gulyabaniler ve daha fazlası dolaşır.\n"
            "• Yaratıklar her oyuncu için o oyuncunun kendi seviyesinde ve gücündedir: 10. seviyedeki biri 10. seviye, 70. seviyedeki biri 70. seviye bir yaratıkla savaşır. Farkı ekipmanın, efsunların ve yetenek dizilimin belirler.\n"
            "• Bir yaratığa fazla yaklaşırsan üstünde kırmızı bir ünlem (!) çıkar: seni fark etmiştir. Sana koşar ve savaş, sen istemesen bile kendiliğinden başlar. Güvenli alana kaçarak kurtulabilirsin.\n"
            "• Kesilen yaratığın yerine bir süre sonra rastgele yeni bir yaratık doğar.\n"
            "• Boss İblis Lord, lanetli ağacın yanında bekler. Her zaman senden çok daha güçlüdür; onu yenmek için en iyi ekipmanını giy!\n"
            "\n"
            "GANİMET SANDIKLARI\n"
            "• Yendiğin yaratık yere bir sandık düşürür. Sandığın yanına yürüyünce içindekileri toplarsın.\n"
            "• Yaratık sandıklarından altın, biraz elmas, güçlendirme taşları (düşük şansla V. seviye taş), koruma parşömeni, şans parşömeni, ekipman taşları, efsun tozu ve ekipman çıkar. Ekipman düşme şansı maceradan çok daha yüksektir.\n"
            "• Boss sandığı çok daha zengindir ve her zaman ekipman içerir.\n"
            "\n"
            "PK: OYUNCULARA SALDIRMAK\n"
            "• Bir oyuncuya saldırmak için ona yaklaşmalısın; uzaktan dokunarak saldıramazsın. Yaklaşınca üstüne dokun, savaş başlar.\n"
            "• Güvenli alandaki ve enerjisi bitmiş (pasif) oyunculara saldırılamaz.\n"
            "• PK'de ölen oyuncu ekipman ya da altın kaybetmez; yalnızca 20 onur puanı kaybeder. Kazanan 30 onur puanı kazanır.\n"
            "• Sana saldıran birini yenersen onur puanı posta ile sana gelir.\n"
            "\n"
            "İPUÇLARI\n"
            "• Enerjin azaldığında güvenli alanda bekle; enerji her saat 1 dolar.\n"
            "\n"
            "Karanlık Orman'da bol ganimetler, dikkatli ol!"
        ),
    },
    {
        "id": "2026-12-yetenek-yuvasi-pk-onur",
        "bots": False,   # ödülsüz bilgilendirme
        "title": "Güncelleme: Yeni Savaş Ekranı, 4+1 Yetenek ve PK Onuru",
        "body": (
            "YENİ SAVAŞ EKRANI\n"
            "• Savaş ekranı yenilendi: sahne çok daha büyük, yetenekler sahnenin altında kare simgeler olarak görünür. Hazır olan yetenek parlar, beklemede olanın üstünde kalan tur yazar. Savaş günlüğü en altta küçük bir kutudadır.\n"
            "\n"
            "YETENEK YUVALARI: 4 AKTİF + 1 PASİF\n"
            "• Artık en fazla 4 aktif ve 1 pasif yetenek kuşanabilirsin (toplam 5).\n"
            "• Daha önce daha fazla yetenek kuşandıysan ilk 4 aktif ve ilk pasif yeteneğin kalır; dizilimini Karakter › Yetenek sekmesinden dilediğin gibi değiştirebilirsin. Yetenek seviyelerin ve kitapların korunur.\n"
            "• Hangi yetenekleri seçtiğin artık çok daha önemli! Her sınıf için en verimli dizilimler yeniden belirlendi ve tüm sınıflar tüm seviyelerde yeniden dengelendi.\n"
            "\n"
            "KARANLIK ORMAN PK DEĞİŞİKLİĞİ\n"
            "• PK'de ölen oyuncular artık ekipman ya da altın kaybetmez.\n"
            "• Kaybeden 20 onur puanı kaybeder, kazanan 30 onur puanı kazanır. Sana saldıran birini yenersen onur puanın posta ile gelir.\n"
            "• Yaratık sandıkları aynen devam ediyor: altın, taşlar, parşömenler, efsun tozu ve ekipman.\n"
            "\n"
            "İyi oyunlar!"
        ),
    },
    {
        "id": "2026-12-meslek-eserler",
        "title": "Büyük Güncelleme: Meslekler, Toplama Vadisi ve Eserler",
        "body": (
            "Oyuna yepyeni bir sistem geldi: Meslekler ve Eserler! Alt menünün ikinci satırına yeni sekmeler eklendi: \"Meslek\" (meslek seçimi, malzemeler ve Toplama Vadisi), \"Eser\" (Eser üretimi ve yükseltme) ve \"Ruh Gücü\" (Karakter sekmesinden alt menüye taşındı).\n"
            "\n"
            "MESLEK SEÇİMİ\n"
            "• Her oyuncu 3 meslekten birini seçer. Her meslek 2 malzeme toplar:\n"
            "  - Bitki Toplayıcı: Ruh Çiçeği ve değerli Ay Otu.\n"
            "  - Avcı: Deri ve değerli Yün (koyun, tilki, geyik ve tavşan avlayarak).\n"
            "  - Madenci: Demir Cevheri ve değerli Kara Çelik.\n"
            "• Yalnızca kendi mesleğinin malzemelerini toplayabilirsin. Mesleğini istediğin zaman değiştirebilirsin, ama meslek seviyen 1'e döner (topladığın malzemeler ve Eserlerin kaybolmaz).\n"
            "\n"
            "TOPLAMA VADİSİ\n"
            "• Meslek › \"Toplama Vadisi'ne Git\" ile büyük toplama haritasına girersin: bitki çayırı, taş ocağı, orman ve çiçek çayırı tek bir haritada.\n"
            "• Haritada yürümek için yere dokun. Toplamak için kendi mesleğine ait bir bitkiye, cevher kayasına ya da hayvana dokun; karakterin oraya yürür ve toplamaya başlar.\n"
            "• Vadi herkes için ortaktır: diğer oyuncuları, kostümlerini, kanatlarını ve silah parlamalarını görürsün. Toplama noktaları da herkes için aynıdır; bir noktayı aynı anda yalnızca bir oyuncu toplayabilir ve kimin topladığı noktanın üstünde yazar.\n"
            "• Bitki toplama ve cevher kazma 1 dakika, av 40 saniye sürer. Her nokta 2 kez toplanabilir, sonra tükenir ve haritada başka bir yerde yenisi çıkar. Avlanan hayvanın yerine de yeni bir hayvan gelir.\n"
            "• Her toplama 1 toplama hakkı harcar. En fazla 10 hakkın olur, her saat 1 hak dolar.\n"
            "• Her toplama 15 meslek EXP'si verir. Meslek seviyesi 30'a kadar yükselir; seviye arttıkça toplanan miktar ve değerli malzemeyi bulma şansın artar (%15'ten %60'a kadar). Koyunlar her zaman yün de verir.\n"
            "\n"
            "PAZAR\n"
            "• Tüm meslek malzemeleri Pazar'da alınıp satılabilir. Eser üretmek için 3 mesleğin de malzemesi gerekir: kendi topladıklarını sat, eksik olanları diğer oyunculardan al.\n"
            "\n"
            "ESERLER: RUHSAL EKİPMAN\n"
            "• Eserler alt menüdeki \"Eser\" sekmesinde. 8 Eser yuvası var: Ruh Kılıcı, Ruh Miğferi, Ruh Zırhı, Ruh Eldiveni, Ruh Botları, Ruh Kolyesi, Ruh Yüzüğü ve Ruh Küpesi.\n"
            "• Eserler yalnızca üretilir. Satılamaz, satın alınamaz ve takas edilemez.\n"
            "• Her Eser 10 seviyelidir (I'den X'e). Herkes I. seviyeden başlar; seviye atlanamaz. Bir üst seviyeyi ürettiğinde yuvadaki Eser harcanır ve yerine yenisi geçer.\n"
            "• Her seviyenin bir kahraman seviyesi şartı var: I için 10, II için 18, III için 26 ... X için 80.\n"
            "• Her seviye farklı miktarda malzeme ve altın ister; üst seviyeler değerli malzemeleri (Ay Otu, Yün, Kara Çelik) de ister. Her Eser farklı malzemeye ağırlık verir: örneğin Ruh Kılıcı daha çok demir ve çelik, Ruh Zırhı deri, Ruh Kolyesi çiçek ister.\n"
            "• Her üretimde nadirlik yeniden çekilir: Sıradan %47, Yaygın %29, Nadir %15, Epik %6, Efsanevi %2,5, Mitik %0,5. Nadirlik statları 2,8 katına kadar artırır.\n"
            "\n"
            "ESERLERİN STATLARI\n"
            "• Ruh Kılıcı: Hasar ve Zırh Delme\n"
            "• Ruh Miğferi: Can ve Kritik Direnci\n"
            "• Ruh Zırhı: Savunma ve Hasar Azaltma\n"
            "• Ruh Eldiveni: Kritik ve Kritik Hasarı\n"
            "• Ruh Botları: Sıyrılma ve Can Yenilenmesi\n"
            "• Ruh Kolyesi: Büyü Kritiği ve İyileştirme\n"
            "• Ruh Yüzüğü: Can Çalma ve Blok\n"
            "• Ruh Küpesi: EXP ve Altın Bonusu\n"
            "• Eser seviyesi yükseldikçe statlar artar; X. seviyede I. seviyenin 6 katına çıkar.\n"
            "\n"
            "HEDİYE\n"
            "• Yeni sisteme hızlı başlaman için bu postaya 1.000 elmas, 1.000 Noel Süsü ve güçlendirme taşları ekledik. Postanın altındaki \"Ödülü Al\" düğmesiyle alabilirsin.\n"
            "\n"
            "İyi toplamalar ve iyi üretimler!"
        ),
        "rew": {"gems": 1000, "sus": 1000, "mats": {"gt1": 10, "gt2": 5, "gt3": 3, "gt4": 2, "gt5": 1}},
    },
    {
        "id": "2026-12-sekmeler-savas-ekrani",
        "bots": False,   # ödülsüz bilgilendirme
        "title": "Yeni Sekmeler ve Savaş Ekranı Düzenlemesi",
        "body": (
            "ALT MENÜDE YENİ SEKMELER\n"
            "• Meslek: meslek seçimi, meslek malzemelerin ve Toplama Vadisi.\n"
            "• Eser: 8 Eser yuvası, Eser üretme ve yükseltme.\n"
            "• Ruh Gücü: Karakter sekmesinden alt menüye taşındı. Ruh topların ve yuvaların aynen duruyor.\n"
            "• Karanlık Orman da aynı satırda.\n"
            "\n"
            "SAVAŞ EKRANI\n"
            "• Karakterler büyük sahnede artık daha ölçülü bir boyutta görünüyor.\n"
            "• Ölü Çağırıcı'nın yaratıkları (Lich, Kemik Golem, Ölüm Şövalyesi) artık Ölü Çağırıcı ile aynı boyda ve onun önünde savaşıyor.\n"
            "\n"
            "KARANLIK ORMAN VE TOPLAMA VADİSİ\n"
            "• İki haritada da diğer oyuncuları kostümleri, kanatları ve silah parlamalarıyla görürsün.\n"
            "• Toplama Vadisi'ndeki toplama noktaları herkes için ortaktır; bir noktayı aynı anda yalnızca bir oyuncu toplar ve kimin topladığı noktanın üstünde yazar.\n"
            "\n"
            "İyi oyunlar!"
        ),
    },
    {
        "id": "2026-12-yoldas-sekmesi",
        "bots": False,   # ödülsüz bilgilendirme
        "title": "Yoldaş Sekmesi Alt Menüde",
        "body": (
            "• Petler ve binekler artık alt menüdeki yeni \"Yoldaş\" sekmesinde (Karakter sekmesinden taşındı). İçinde iki ayrı sekme var: Petler ve Binekler; dokunduğun sekme tam ekran açılır. Yumurtalar her iki sekmenin üstünde.\n"
            "• Alt menü daha derli toplu: sekmeler küçüldü, menü üstteki bilgi çubuğuyla aynı boyda.\n"
            "• Savaş ekranında yetenek simgeleri artık tamamen görünür; kalan tur sayısı simgenin köşesinde küçük bir rozette yazar. Karakterler sahnede biraz daha küçük ve ölçülü.\n"
            "\n"
            "İyi oyunlar!"
        ),
    },
    {
        "id": "2026-12-telafi-freex-kitap",
        "users": ["FreeX"],
        "kitap_telafi": True,   # seviyesine göre kendi sınıfının (Ejder Binici) Yetenek Kitapları: (seviye - 1) / 3
        "title": "Yetenek Kitabı Telafisi",
        "body": (
            "Merhaba! Yetenek Kitabı sistemine geçişte sana gönderilmesi gereken kitaplar eksik kalmıştı. Bunun için özür dileriz.\n"
            "\n"
            "İyi oyunlar!"
        ),
    },
    {
        "id": "2026-12-astroloji",
        "bots": False,   # ödülsüz bilgilendirme
        "title": "Yeni Sistem: Astroloji",
        "body": (
            "Gökyüzü sana açılıyor! Alt menüde yeni \"Astroloji\" sekmesi seni bekliyor.\n"
            "\n"
            "NASIL ÇALIŞIR?\n"
            "• Astroloji 15. seviyede açılır.\n"
            "• 12 burç sırayla açılır: Koç, Boğa, İkizler, Yengeç, Aslan, Başak, Terazi, Akrep, Yay, Oğlak, Kova ve Balık.\n"
            "• Her burç, figürünün üzerine dizilmiş yıldızlardan oluşur. Yıldızları sırayla birleştirdikçe altın çizgiler çekilir ve takımyıldızı adım adım belirir.\n"
            "• Koç 20 yıldızla başlar, her burç 2 yıldız daha fazladır; Balık 42 yıldızdır. Toplam 372 yıldız seni bekliyor.\n"
            "• Bir burcu tamamlayınca sıradaki burç açılır.\n"
            "\n"
            "PASİF BONUSLAR\n"
            "• Birleştirdiğin her yıldız kalıcı bir pasif bonus verir.\n"
            "• Bonuslar sınıfına özeldir: büyü sınıflarında Büyü Hasarı ve Büyü Kritiği, fiziksel sınıflarda Fiziksel Hasar ve Kritik.\n"
            "• Can, savunma, kritik hasarı, blok, sıyrılma, hasar azaltma, zırh delme, can çalma, iyileştirme, kritik direnci, EXP ve altın bonusu da yıldızlardan gelir.\n"
            "• Bir burcu tamamladığında tüm statlardan ek Burç Bonusu kazanırsın.\n"
            "• Üst burçların yıldızları daha pahalıdır ama çok daha güçlü bonuslar verir.\n"
            "• 12 burcu tamamlayan bir kahraman yaklaşık %22 hasar, %22 can ve %22 kritik hasarı bonusu kazanır.\n"
            "\n"
            "YILDIZ PARÇASI\n"
            "• Yıldızları birleştirmek için Yıldız Parçası gerekir.\n"
            "• Dünya Bossu: katılımda 1-3, ilk 3'e girersen 3-6 Yıldız Parçası\n"
            "• Lonca Raidi: zaferde 5-9, yenilgide 1-2 Yıldız Parçası\n"
            "• Macera: canavarlardan ve bosslardan çok düşük şansla\n"
            "• Yıldız Parçası pazarda satılamaz; yıldızlarını kendi emeğinle birleştirirsin.\n"
            "\n"
            "Yıldızlar yolunu aydınlatsın!"
        ),
    },
    {
        "id": "2026-12-peri-muhur",
        "bots": False,   # ödülsüz bilgilendirme
        "title": "Yeni Sistemler: Periler ve Ejder Mührü",
        "body": (
            "Kadim güçler uyanıyor! Savaşlarına iki yeni güç katılıyor: Periler ve Ejder Mührü. Arenada da yepyeni bir haftalık sıralama başladı.\n"
            "\n"
            "PERİLER\n"
            "• Periler 20. seviyede açılır. Alt menüdeki yeni \"Periler\" sekmesinden ulaşabilirsin.\n"
            "• 20 eşsiz peri var: Çiy, Orman, Bozkır, Diken, Demir, Kalkan, Gül, Kızıl Balta, Kum, Yel Ana, Ayaz, Kristal, Kam, Kor, Fırtına, Su Ana, Şimşek, Yıldız, Gün Ana ve Alkım.\n"
            "• Periler elmasla çağrılır: tek çağırma 300, 10'lu çağırma 2700 elmas.\n"
            "• Nadirlikler: Sıradan %47, Yaygın %29, Nadir %15, Epik %6, Efsanevi %2,5, Mitik %0,5.\n"
            "• Her perinin kendine özgü bir yeteneği vardır: iyileştirme, kalkan, sersemletme, kanama, yanma, can emme, zırh delen saldırılar ve çok vuruşlu yıldız yağmurları.\n"
            "• Savaşta seçtiğin peri 2. turda kahramanının arkasından savaş alanına süzülür, yeteneğini kullanır ve kaybolur; 3 tur sonra yeniden gelir.\n"
            "• Periler 50. seviyeye kadar yükseltilir; her seviye perinin yeteneğini güçlendirir.\n"
            "• Aynı periyi tekrar çağırırsan peri bedavaya 1 seviye kazanır.\n"
            "• Periler arenada ve PvP savaşlarında da seninle savaşır.\n"
            "\n"
            "PERİ TOZU\n"
            "• Perileri yükseltmek için Peri Tozu gerekir.\n"
            "• Peri Tozu yalnızca Karanlık Orman'daki (PK modu) yaratıklardan düşer: yaratıklardan 1-3, İblis Lord'dan 8-15.\n"
            "\n"
            "EJDER MÜHRÜ\n"
            "• Yeteneklerine Ejder Mührü takabilirsin. Yetenekler ekranında her yeteneğin bir mühür yuvası vardır.\n"
            "• Ejder Mührü her yetenekte FARKLI bir güç uyandırır: bir yetenekte hasarı artırır, bir başkasında hedefe ek vuruş sıçratır; kimi yetenekte sersemletme, kanama ya da yanma ekler, kiminde kalkanı, iyileştirmeyi, çağrılan yaratıkları ya da etki süresini güçlendirir.\n"
            "• Mührü takmadan önce o yetenekte ne yapacağını görebilirsin.\n"
            "• Üç kademe vardır: Ejder Mührü I, II ve III. Kademe yükseldikçe etki güçlenir.\n"
            "• 3 adet I birleşip 1 adet II, 3 adet II birleşip 1 adet III olur.\n"
            "• Mühürler istediğin an ücretsiz sökülüp başka yeteneğe takılabilir.\n"
            "• Ejder Mührü tüm savaşlarda geçerlidir: macera, kule, arena, PK, zindan, raid ve dünya bossu.\n"
            "• Ejder Mührü yalnızca Arena Sandığından, çok düşük şansla düşer.\n"
            "\n"
            "HAFTALIK ARENA SIRALAMASI\n"
            "• Arena'da yeni \"Haftalık\" bölümü açıldı. Haftalık puan her Pazartesi 00:00'da sıfırlanır.\n"
            "• Saldırıda zafer +30, yenilgi -15 puan. Sana saldırılırsa savunmada zafer +10, yenilgi -15 puan.\n"
            "• Rapor sekmesinde sana kimin saldırdığını, kazanıp kaybettiğini görebilir ve savaşları yeniden izleyebilirsin.\n"
            "• Haftalık ödüller (Arena Sandığı): 1. sıra 10, 2. sıra 8, 3. sıra 6, ilk 10: 4, ilk 20: 3, ilk 50: 2, ilk 100: 1 sandık.\n"
            "• Arena Sandığı altın ve güçlendirme taşı içerir; çok düşük şansla 50-100 elmas, Güçlendirme Taşı V ve Ejder Mührü çıkar.\n"
            "\n"
            "Periler yanında, ejderin mührü yeteneklerinde olsun!"
        ),
    },
    {
        "id": "2026-12-kardes-arkadas",
        "bots": False,   # ödülsüz bilgilendirme
        "title": "Yeni Sistemler: Kan Kardeşliği, Arkadaşlar ve Sandık Deposu",
        "body": (
            "Bozkırda yalnız yürümek bitti! Artık arkadaşlarınla birlikte savaşabilir, kan bağıyla kardeş olabilir ve eşyalarını kasabadaki yeni depoda saklayabilirsin.\n"
            "\n"
            "ARKADAŞLAR\n"
            "• Alt menüye yeni \"Arkadaşlar\" sekmesi eklendi.\n"
            "• Bir oyuncunun profilinden ya da sohbette ismine dokunarak \"Arkadaş Ekle\" diyebilirsin.\n"
            "• Arkadaşlık isteği karşı oyuncunun Arkadaşlar sekmesine düşer ve sekmenin yanında kırmızı bir bildirim görünür. İsteği kabul edebilir ya da reddedebilirsin.\n"
            "• En fazla 60 arkadaşın olabilir. Listede kimin çevrimiçi olduğunu görebilir, arkadaşına doğrudan mesaj gönderebilirsin.\n"
            "• İstemediğin bir arkadaşı listedeki ✕ düğmesiyle ya da profilinden \"Arkadaşlıktan Çıkar\" ile silebilirsin. (Kan kardeşini silmek için önce kan bağını bozman gerekir.)\n"
            "\n"
            "KALP HEDİYESİ (ENERJİ)\n"
            "• Arkadaşının isminin yanındaki ❤ kalbe dokunursan ona +5 enerji gönderirsin.\n"
            "• Kalbi tek tek gönderebilir ya da \"Tümüne Kalp Gönder\" ile bütün arkadaşlarına birden yollayabilirsin.\n"
            "• Her arkadaşına günde 1 kalp gönderebilirsin.\n"
            "• Arkadaşlarından günde en fazla 50 enerji hediye alabilirsin. Gelen enerjiyi Arkadaşlar sekmesinden toplarsın.\n"
            "\n"
            "KAN KARDEŞLİĞİ\n"
            "• Kan Kardeşliği 20. seviyede açılır ve yalnızca arkadaş listendeki biriyle kurulabilir.\n"
            "• Kan bağı kurmak için iki oyuncunun da mağazadan \"Kan Bağı\" (500 elmas) almış olması gerekir. Bağ kurulurken her iki oyuncunun Kan Bağı da harcanır.\n"
            "• Arkadaşlar sekmesinden kardeşlik teklifi gönderilir; teklif 3 gün geçerlidir. Teklif kabul edildiğinde kardeşlik yemini töreni başlar.\n"
            "• Kan bağı kurulduktan sonra mağazada \"Kardeşlik Muskası\" (1.000 elmas) satın alınabilir hale gelir.\n"
            "• Muska, ekipman ekranındaki yeni küçük Muska yuvasına takılır ve bir ekipman gibi pasif güç verir:\n"
            "   – Büyü sınıflarına büyü hasarı, fiziksel sınıflara fiziksel hasar\n"
            "   – Can, savunma ve hasar azaltma\n"
            "• Muska en fazla 30. seviyeye yükselir. 30. seviyede: +%15 hasar, +%12 can, +%10,5 savunma ve +%4,5 hasar azaltma.\n"
            "• Muska kan bağı kardeşinle birlikte kazandığınız Bağ EXP'siyle seviye atlar.\n"
            "\n"
            "ORTAK GÜNLÜK GÖREVLER\n"
            "• Kardeşlik ekranında her gün 5 ortak görev verilir. Görevlere iki kardeşin yaptığı her şey birlikte sayılır.\n"
            "• Örnek görevler: Birlikte 100 yaratık öldürün, 10 boss kesin, Karanlık Orman'da 30 yaratık kesin, arenada 10 savaş yapın, 3 PK zaferi kazanın, 3 grup zindanı tamamlayın, 2 dünya bossuna katılın.\n"
            "• Bağ EXP'sinin asıl kaynağı bu ortak görevlerdir. 5 görevin hepsi biterse ek bonus Bağ EXP'si kazanılır.\n"
            "• Grup zindanı, dünya bossu ve lonca raidine birlikte katılmak da çok az Bağ EXP'si verir.\n"
            "• Görevler her gece 00:00'da (Türkiye saati) yenilenir.\n"
            "\n"
            "KAN BAĞINI BOZMAK\n"
            "• Kan bağını istediğin zaman bozabilirsin.\n"
            "• Bağ bozulduğunda Kardeşlik Muskası kaybolmaz, ancak seviyesi sıfırlanır.\n"
            "• Bağı bozan oyuncu 7 gün boyunca yeni kan bağı kuramaz.\n"
            "• Yeni biriyle kardeş olmak için mağazadan yeniden Kan Bağı alman gerekir; muska zaten sende olduğu için tekrar muska almana gerek yoktur.\n"
            "\n"
            "SANDIK DEPOSU\n"
            "• Kasabadaki İlan Panosu kaldırıldı, yerine yeni bir Sandık Deposu kuruldu.\n"
            "• Depoda 20 eşyalık yer vardır. Çantanda yer açmak için eşyalarını burada saklayabilirsin.\n"
            "• Eşyaya dokunarak çantadan depoya ya da depodan çantaya taşıyabilirsin. Depodaki eşyalar hesabına kaydedilir.\n"
            "\n"
            "BİLDİRİMLER\n"
            "• Kasabadaki binaların üzerinde turuncu ünlem (!) görürsen orada katılabileceğin bir savaş ya da hakkın var demektir: arena hakkı, grup zindanı, dünya bossu kaydı, lonca raidi, yaklaşan turnuva ya da tavernadaki günlük oyunlar.\n"
            "• Kayıt olduğunda ya da hakkını kullandığında ünlem kaybolur. Bina içlerinde de aynı ünlemler bulunur.\n"
            "• Alt menüde kırmızı nokta görürsen: Kristal Madeni hakların dolmuş, kanat, peri ya da astroloji yükseltmesi yapılabilir veya yeni bir arkadaşlık isteğin var demektir.\n"
            "\n"
            "DİĞER YENİLİKLER VE DÜZELTMELER\n"
            "• Kasabaya demirciye, pazara ve diğer mekânlara canlı süs NPC'leri eklendi.\n"
            "• Tavernadaki Bardak Oyunu'na ahşap bardak görselleri eklendi.\n"
            "• Kahramanlar Anıtı küçültüldü ve meydana daha iyi oturtuldu.\n"
            "• Günlük görev ödüllerinde güçlendirme taşlarının tam adı görünüyor; ödüller alındığı anda hesaba kaydediliyor.\n"
            "• Kervan yağmasında bazen kazanılan savaşın \"başarısız yağma\" olarak gösterilmesi düzeltildi. Savaş izlemesi artık her zaman gerçek sonuçla aynı.\n"
            "\n"
            "Kanla kurulan bağ kılıçla kırılmaz. Kardeşinle omuz omuza, bozkır sizindir!"
        ),
    },
    {
        "id": "2026-12-goblin-tuccar",
        "bots": False,   # ödülsüz bilgilendirme
        "title": "Kasabaya Goblin Tüccar Geldi!",
        "body": (
            "Bozkırın en karanlık zindanlarının derinliklerinde, goblinlerin kendi aralarında fısıltıyla andığı bir servet saklıdır: Goblin Cash. Ne hanların hazinesinde bulunur ne de pazar tezgâhlarında; yalnızca zindan bossunu devirip derinliklerden sağ dönebilenlerin heybesine düşer.\n"
            "\n"
            "Gözlükleri burnunun ucunda, şapkasında rengârenk tüylerle kurnaz bir goblin tüccar, gıcırdayan arabasıyla kasabaya geldi. Bu paranın kokusunu fersah fersah öteden alır, ama zindanlara inecek yüreği yoktur. \"Sen in, ben beklerim,\" diyor sırıtarak. \"Getirdiğin her sikkeyi tek tek tartarım.\"\n"
            "\n"
            "Goblinler cimridir, bunu bozkırda bilmeyen yoktur. Ama bu goblin bir kez pazarlığa oturdu mu sözünden dönmez: arabasındaki hazineler Goblin Cash getirenindir.\n"
            "\n"
            "NASIL KATILIRIM?\n"
            "• Goblin Tüccar arabasıyla kasabada, Kahramanlar Anıtı'nın yanında duruyor. Ona dokunduğunda etkinlik penceresi açılır.\n"
            "• Goblin Cash yalnızca BAŞARIYLA tamamlanan grup zindanlarından düşer. Her zaferde 5 ile 10 arası Goblin Cash kazanırsın; kazandığın miktar zindan postasında yazar.\n"
            "• Başarısız biten zindanlar Goblin Cash vermez.\n"
            "• Tüccarın tezgâhında takas edilebilecek bir ürün olduğunda, kasabadaki \"Goblin Tüccar\" yazısının yanında turuncu ünlem (!) görünür.\n"
            "\n"
            "TÜCCARIN TEZGÂHI\n"
            "• Kanat Parçası ×20: 8 Goblin Cash (5 adet)\n"
            "• Peri Tozu ×10: 8 Goblin Cash (5 adet)\n"
            "• Yıldız Parçası ×5: 8 Goblin Cash (5 adet)\n"
            "• 500 Elmas: 50 Goblin Cash (1 adet)\n"
            "Stoklar her oyuncu için ayrıdır. Neyi alacağını iyi seç; cimri goblin hepsini birden vermez!\n"
            "\n"
            "SÜRE\n"
            "• Etkinlik 4 gün sürer. Kalan süreyi tüccarın penceresinde görebilirsin.\n"
            "• Süre bittiğinde Goblin Tüccar arabasıyla kasabadan ayrılır ve heybende kalan Goblin Cash de onunla birlikte kaybolur.\n"
            "• Tüccardan aldığın kanat parçaları, peri tozları, yıldız parçaları ve elmaslar kalıcıdır.\n"
            "\n"
            "AYRICA BU GÜNCELLEMEDE\n"
            "• Sohbet penceresi yenilendi: bronz çerçeve ve Dünya, Krallık, Lonca, Savaş, Özel kanal simgeleri.\n"
            "• Kervan haberleri, boss zaferleri ve dünya bossu sonuçları artık Genel sohbet yerine Savaş sekmesinde görünür.\n"
            "• Karanlık Orman'da bir oyuncu öldürüldüğünde haber hem Genel sohbette hem Savaş sekmesinde kırmızı olarak duyurulur.\n"
            "• Oyun daha hızlı açılıyor: sesler, yetenek ikonları ve oyun kodu birleştirildi, ilk yüklemede çok daha az dosya indiriliyor.\n"
            "\n"
            "Zindanların derinliklerine in, sikkeleri topla ve goblinin tezgâhını boşalt!"
        ),
    },
    {
        "id": "2026-12-yarik",
        "bots": False,   # ödülsüz bilgilendirme
        "title": "Kasabada Yarık Açıldı!",
        "body": (
            "Bir gece bozkırın göğü kızıla boyandı. Bulutları yaran kanlı bir ışık, gökten kasabanın üç yolunun birleştiği yere çarptı; toprak inledi, yer yarıldı. Çatlakların derinliklerinden kızıl bir parıltı ve adı konmamış yaratıkların hırıltısı yükseliyor.\n"
            "\n"
            "Yaşlılar bu yarığın her hafta yeniden açılacağını, içinde 100 kat derinliğe inen bir zindan yattığını söylüyor. Orada en güçlü olan değil, en doğru seçimi yapan ilerliyor.\n"
            "\n"
            "NE ZAMAN AÇIK?\n"
            "• Yarık her CUMARTESİ 00:00'da açılır ve 3 gün açık kalır (Salı 00:00'da kapanır).\n"
            "• Yarık açıkken kasabada, üç patikanın birleştiği yerde kızıl ışığı görürsün. Ona dokunarak ya da Grup Zindanları ekranındaki Yarık kartından içeri girebilirsin.\n"
            "• Her hafta yalnızca 1 koşu hakkın vardır.\n"
            "\n"
            "NASIL OYNANIR?\n"
            "• Her katta önünde 3 kapı vardır ve her kapının ardında bir yaratık bekler. Yaratıklar 1. katta senin gücüne denk başlar.\n"
            "• Yaratıklar her katta güçlenir; her 10. katta o bölgenin bossu seni bekler. Yarık kolay değildir!\n"
            "• Canın bir kattan ötekine taşınır ve kendiliğinden dolmaz. Savaşta pet, peri ya da yeteneklerinle iyileşebilirsin; Yarıkta iksir kullanılamaz.\n"
            "• Her katı geçtiğinde iki kalıcı güçlendirmeden birini seçersin. Her biri bir yanını güçlendirirken başka bir yanını zayıflatır. Ne kazanıp ne kaybedeceğini iyi hesapla: en güçlü kahraman bile yanlış seçimlerle düşebilir.\n"
            "• Yerdeki iskeletler, sandıklar, testiler, sunaklar ve kristaller altın, elmas, anahtar ya da güç verebilir… ya da bir tuzak olabilir.\n"
            "• Her 2-3 katta bir kapılar kilitlidir ve yalnızca Altın Anahtar onları açar. Anahtar bir alt kattadır: bir eşyanın içinde ya da bir kapının ardındaki yaratığın üzerinde. Geri dönüp onu bulman gerekir.\n"
            "• Koşuna Yarık kapanana kadar istediğin zaman kaldığın yerden devam edebilirsin. Bir savaşta yenilirsen koşun biter; o ana kadar kazandığın her şey senin kalır.\n"
            "\n"
            "ÖDÜLLER\n"
            "• Yaratıklar ve yerdeki eşyalar altın, tecrübe puanı ve elmas verir; güçlendirme taşı düşme ihtimali de vardır.\n"
            "• Her 10. kattaki bossu devirdiğinde ek elmas kazanır ve güçlendirme taşı bulma şansın artar.\n"
            "• 100. katı geçen kahraman seviyesine uygun 2 MİTİK ekipman kazanır!\n"
            "\n"
            "AYRICA BU GÜNCELLEMEDE\n"
            "• Sohbet penceresi yenilendi: bronz çerçeve ve Dünya, Krallık, Lonca, Savaş, Özel kanal simgeleri.\n"
            "• Kervan haberleri, boss zaferleri ve dünya bossu sonuçları artık Genel sohbet yerine Savaş sekmesinde görünür.\n"
            "• Karanlık Orman'da bir oyuncu öldürüldüğünde haber hem Genel sohbette hem Savaş sekmesinde kırmızı olarak duyurulur.\n"
            "• Oyun daha hızlı açılıyor: sesler, yetenek ikonları ve oyun kodu birleştirildi, ilk yüklemede çok daha az dosya indiriliyor.\n"
            "\n"
            "Zindanların derinliklerine in, sikkeleri topla ve goblinin tezgâhını boşalt!"
        ),
    },
    {
        "id": "2026-12-yarik",
        "bots": False,   # ödülsüz bilgilendirme
        "title": "Kasabada Yarık Açıldı!",
        "body": (
            "Bir gece bozkırın göğü kızıla boyandı. Bulutları yaran kanlı bir ışık, gökten kasabanın üç yolunun birleştiği yere çarptı; toprak inledi, yer yarıldı. Çatlakların derinliklerinden kızıl bir parıltı ve adı konmamış yaratıkların hırıltısı yükseliyor.\n"
            "\n"
            "Yaşlılar bu yarığın her hafta yeniden açılacağını, içinde 100 kat derinliğe inen bir zindan yattığını söylüyor. Her katta yol ikiye ayrılıyor; birinin sonunda şifa, ötekinin sonunda lanet bekliyor olabilir. Hiçbir şeyin yeri sabit değil, hiçbir yol iki kez aynı çıkmıyor.\n"
            "\n"
            "NE ZAMAN AÇIK?\n"
            "• Yarık her CUMARTESİ 00:00'da açılır ve 3 gün açık kalır (Salı 00:00'da kapanır).\n"
            "• Yarık açıkken kasabada, üç patikanın birleştiği yerde kızıl ışığı görürsün. Ona dokunarak ya da Grup Zindanları ekranındaki Yarık kartından içeri girebilirsin.\n"
            "• Her hafta yalnızca 1 koşu hakkın vardır.\n"
            "\n"
            "NASIL OYNANIR?\n"
            "• Yarıkta 100 aşama vardır. Her aşamada karşına rastgele bir yaratık çıkar; her 10. aşamada ise o bölgenin bossu seni bekler.\n"
            "• Yaratıklar senin gücüne göre şekillenir ve derine indikçe güçlenir. Yarık kolay değildir!\n"
            "• Canın bir aşamadan ötekine taşınır ve zaferden sonra kendiliğinden dolmaz. Yarıkta iyileştirme iksiri kullanılamaz.\n"
            "• Her zaferden sonra yol ikiye ayrılır: Sol Yol ya da Sağ Yol. Yolların sonunda ne olduğu gizlidir; şifalı bir pınar, unutulmuş bir sandık, bir tuzak ya da ağır bir lanet çıkabilir. Yalnızca küçük bir ipucu duyarsın.\n"
            "• Bazen yolunu kurnaz bir goblin ya da bir ork şaman keser ve sana bir pazarlık teklif eder. Kabul edebilir ya da reddedebilirsin; ama her teklifin bir bedeli vardır.\n"
            "• Kazandığın etkiler bir sonraki savaşa ya da koşunun sonuna kadar seninle gelir.\n"
            "• Koşuna Yarık kapanana kadar istediğin zaman kaldığın yerden devam edebilirsin.\n"
            "• Bir savaşta yenilirsen koşun biter; o aşamaya kadar kazandığın her şey senin kalır.\n"
            "\n"
            "YARIĞIN BÖLGELERİ\n"
            "Kızıl Mağara, Kızıl Kristal Geçidi, Kemik Mahzeni, Ruh Kuyusu, Kemik Kral'ın Tahtı, Lav Uçurumu, Cehennem Demirhanesi, Obsidyen Köprü, Boşluğun Kalbi ve en dipte Yarığın Çekirdeği. Kızıl Bekçi, Kemik Kral, Lav Titanı, Boşluk Ana ve Yarığın Kalbi derinliklerde seni bekliyor.\n"
            "\n"
            "ÖDÜLLER\n"
            "• Geçtiğin her aşama altın, tecrübe puanı ve elmas verir; güçlendirme taşı düşme ihtimali de vardır.\n"
            "• Her 10. aşamadaki bossu devirdiğinde ek elmas kazanır ve güçlendirme taşı bulma şansın artar.\n"
            "• 100. aşamayı geçen kahraman seviyesine uygun 2 MİTİK ekipman kazanır!\n"
            "\n"
            "AYRICA BU GÜNCELLEMEDE\n"
            "• Yarık savaşlarını canlı izlersin; istersen \"Geç\" ile sonuca atlayabilirsin.\n"
            "• Peri çağırma ile pet ve binek yumurtası açma artık anında kaydedilir; çağırdığın periler ve yumurtadan çıkan yoldaşlar hiçbir zaman kaybolmaz.\n"
            "• İnternet bağlantın koparsa oyun, bağlantı geri gelene kadar durur ve kaldığın yerden devam eder; ilerlemen korunur.\n"
            "• Ejderhan artık yalnızca hesabınla oynanır; misafir girişi kaldırıldı."
            "\n"
            "Kızıl ışık yanıyor, yarık seni çağırıyor. Ne kadar derine inebileceksin?"
        ),
    },
    {
        "id": "2026-12-talent-battlepass",
        "bots": False,   # ödülsüz bilgilendirme
        "title": "Talent Ağacı ve Yenilenen Battlepass Sezonu!",
        "body": (
            "Kahramanların gücü artık yalnızca kılıçlarında değil, seçtikleri yolda saklı. Gökyüzünde altı renkli bir yıldız ağı belirdi; her biri farklı bir kaderin kapısını aralıyor.\n"
            "\n"
            "YENİ: TALENT AĞACI\n"
            "• Karakter ekranında, Stat Puanı sekmesinin yanında yeni Talent sekmesi seni bekliyor.\n"
            "• Her seviye atladığında 1 Talent Puanı kazanırsın. Şimdiye kadar ulaştığın seviyenin puanları da hemen hesabında!\n"
            "• Ağaç merkezden çıkan altı yoldan oluşur: Savaş Yolu, Kale Yolu, Büyü & Astral, Gölge & Servet, Yaşam & Yoldaş ve Kan & Ateş.\n"
            "• Normal düğümler 5 kademelidir; her kademe 1 puan ister ve bir özelliğini biraz daha güçlendirir.\n"
            "• Yolların ortasında ve sonunda özel düğümler vardır: Büyük Odaklar ve Dev Taşlar. Açmak için 5 puan isterler ama çok daha güçlü pasif özellikler verirler.\n"
            "• Bir düğümü açabilmek için ona bağlı bir düğümün açık olması gerekir. Yollar birbirine köprülerle bağlıdır; kendi yolunu kendin çiz!\n"
            "• Ağaç çok büyüktür: 80. seviyeye ulaşan bir kahraman bile ağacın ancak beşte birini açabilir. Puanlarını nereye harcayacağını iyi seç.\n"
            "• Fikrini değiştirirsen Mağaza › İksirler bölümündeki Talent Sıfırlama Parşömeni (1.000 elmas) tüm puanlarını iade eder.\n"
            "\n"
            "BATTLEPASS YENİLENDİ · ASLAN YÜREK SEZONU\n"
            "• Battlepass penceresi baştan tasarlandı: sezon kartı, seviye çubuğu, Tümü / Büyük Ödüller / Elmas & Taşlar filtreleri ve tek dokunuşla Tüm Ödülleri Al.\n"
            "• Aslan Yürek sezonu yeniden başladı: tüm kahramanlar 1. seviyeden başlıyor. Daha önce kazandığın kostümler sende kalır.\n"
            "• Ücretsiz yolda sezon boyunca toplam 500 elmas, premium yolda toplam 2.000 elmas seni bekliyor.\n"
            "• 10, 40 ve 90. seviyelerde ücretsiz yolda Güçlendirme Taşı III, premium yolda Güçlendirme Taşı V kazanırsın.\n"
            "• 50. seviyede Efsanevi Sandık ve Sezon Şafağı giriş efekti, 100. seviyede Aslan Yürek kostümü ve Mitik Sandık!\n"
            "\n"
            "Yıldızlar yolunu gösteriyor, aslanlar seni bekliyor. Kendi efsaneni yaz!"
        ),
    },
    {
        "id": "2026-12-eserler-uyaniyor",
        "title": "Eserler Uyanıyor!",
        "body": (
            "Kadim topraklarda yer sarsıldı. Diyarın uçsuz bucaksız köşelerinde, çağlar boyunca toprağın altında uyuyan Eserler yeniden meydana çıkıyor. "
            "Eski ustaların ruhlarını mühürlediği bu kalıntılar sıradan bir silah ya da zırh değil; her biri kendi efsanesini taşıyor. "
            "Ama dikkat: bir Eseri dövmek ve kuşanmak herkese nasip olmaz. Yalnızca 40. seviyeye ulaşıp sınavlardan geçen seçilmişler Kadim Örs'ün başına geçebilir.\n"
            "\n"
            "Güncelleme hediyen ekte: 1.000 elmas ve Güçlendirme Taşları (10 adet Taş I, 5 adet Taş II, 3 adet Taş III, 2 adet Taş IV, 1 adet Taş V). "
            "Posta listesindeki \"Tüm Ödülleri Al\" düğmesiyle ya da bu postanın en altındaki \"Ödülü Al\" düğmesiyle alabilirsin.\n"
            "\n"
            "ESERLER NEREDE?\n"
            "• Karakter ekranının alt sekmelerinde yeni \"Eserler\" sekmesi seni bekliyor. 40. seviyede açılır.\n"
            "• Kuşandığın her ekipman yuvasının bir Eser yuvası vardır: kask, zırh, pantolon, eldiven, çizme, kolye, küpe, bilezik, yüzük, kemer, silah ve (kalkan kullanan sınıflarda) kalkan.\n"
            "• Eserler normal ekipmanının yerini almaz; onun üstüne ek güç verir.\n"
            "\n"
            "MALZEMELER\n"
            "• Eser Parçası: Eser dövmek için gerekir. 40. seviye ve üstü macera haritalarındaki (Yakıcı Çöl, Kara Bataklık, Erlik Diyarı, Gök Adaları) yaratık ve bosslardan düşer.\n"
            "• Kadim Öz: Eserlerini yükseltmek için gerekir. Aynı haritalardan düşer.\n"
            "• Harita ne kadar yüksekse o kadar çok Parça ve Öz düşer; Gök Adaları en bereketli topraktır.\n"
            "• Seçilmiş Kristali: Her ödüllü grup zindanı zaferinde 1, dünya bossunda sıralamana göre 1-3 adet gelir; macera bosslarından da nadiren düşer.\n"
            "\n"
            "KADİM ÖRS · ESER DÖVME\n"
            "• Bir yuva seç ve 20 Eser Parçası + 250 altın ile o yuva için Eser döv.\n"
            "• Her Eserin kalitesi rastgeledir: Sıradan %45 · Yaygın %30 · Nadir %16 · Epik %6,5 · Efsanevi %2 · Mitik %0,45 · İlahi %0,05.\n"
            "• Dövmeye 1 Seçilmiş Kristali eklersen yüksek kalite şansın artar: Sıradan %25 · Yaygın %32 · Nadir %25 · Epik %12 · Efsanevi %4,5 · Mitik %1,3 · İlahi %0,2.\n"
            "• Kaderin cilvesi: 40 dövüş boyunca Efsanevi ya da daha iyisi çıkmazsa, bir sonraki dövüş kesin Efsanevi olur.\n"
            "• Her Eserin yuvasına göre bir ana gücü (can, savunma, saldırı, kritik, delme, kaçınma...) vardır; kalite yükseldikçe ek statları da artar (İlahi Eserlerde 4 ek stat).\n"
            "\n"
            "SEVİYE VE KALİTE\n"
            "• Eserlerin bir seviye şartı yoktur: 40. seviyede döktüğün Eser, 80. seviyede döktüğünle aynıdır.\n"
            "• Kalite, Eserin ulaşabileceği en yüksek seviyeyi belirler: Sıradan 15 · Yaygın 30 · Nadir 45 · Epik 60 · Efsanevi 75 · Mitik 80 · İlahi 100.\n"
            "• Eserine Kadim Öz vererek XP kazandırırsın: 1 Öz = 1 XP, her XP için 2 altın. Yükseltmede başarısızlık yoktur.\n"
            "• \"+1 Seviye\", \"+5 Seviye\" ya da \"Özün Yettiği Kadar\" ile tek dokunuşla yükselt. Her seviye Eserin bütün statlarını güçlendirir.\n"
            "• Bir Mitik ya da İlahi Eseri en üst seviyeye çıkarmak aylar süren bir yolculuktur. Gerçek seçilmişler sabırlıdır.\n"
            "\n"
            "EMEĞİN ASLA KAYBOLMAZ\n"
            "• Dolu bir yuvaya yeni bir Eser dövdüğünde iki Eseri yan yana görürsün.\n"
            "• \"Yenisini Kuşan\" dersen eski Eserine harcadığın tüm XP (Kadim Öz ve altın) yeni Esere aktarılır.\n"
            "• Kalite yükseldikçe her seviye daha çok XP istediği için seviye düşebilir; örneğin 15. seviye Sıradan bir Eser, Nadir bir Esere aktarılınca 7. seviye olur. Ama aktarılan XP'nin tamamı yeni Eserde durur.\n"
            "• Yeni Eseri istemezsen \"Parçala\" ile 5 Eser Parçası geri alırsın.\n"
            "\n"
            "Toprak uyanıyor, Eserler seni çağırıyor. Seçilmiş olduğunu kanıtla!"
        ),
        "rew": {"gems": 1000, "mats": {"gt1": 10, "gt2": 5, "gt3": 3, "gt4": 2, "gt5": 1}},
    },
    {
        "id": "2026-12-kostum-kasaba",
        "bots": False,
        "title": "İyileştirmeler ve Yenilik: Kasabada Karakterini Sen Yönet",
        "body": (
            "İYİLEŞTİRMELER\n"
            "• Son eklenen kostümlerin (Azur, Göksel, Yafes'in Laneti) satın alımı düzeltildi. Satın aldığın ya da giydiğin kostüm artık anında kaydedilir; "
            "kostümün kaybolduysa bir sonraki girişinde hesabına ve üzerine geri gelir.\n"
            "• Tüm kostümler, Special Edition kostümler dahil, karakterlerin orijinal boyutlarına getirildi. Arenada ve savaşlarda artık hiçbir kostüm diğerinden büyük ya da küçük görünmez.\n"
            "• Güçlendirilmiş silahların parlama efekti artık tüm kostümlerde çalışıyor.\n"
            "• Mağazadaki Special Edition yazısı küçültüldü; kostümlerin yüzleri artık görünüyor.\n"
            "\n"
            "YENİLİK · KASABADA KARAKTERİNİ SEN YÖNET\n"
            "• Karakterin artık kasabada kendi başına dolaşmıyor. Kasabada boş bir yere dokun, karakterin yol üzerinden oraya yürüsün ve orada dursun.\n"
            "• Dokunduğun yer altın bir halka ile işaretlenir. Yol dışında bir yere dokunursan karakterin oraya en yakın noktaya gider.\n"
            "• Ekranı kaydırırken karakterin yerinden oynamaz; binalara, oyunculara ve NPC'lere dokunmak eskisi gibi onları açar.\n"
            "• Kasabalar artık çok daha kalabalık: bir kasabada aynı anda 40 kahraman bulunabilir. Ana Meydan, Arena ve Macera Kapısı kahramanların toplanma noktaları oldu.\n"
            "\n"
            "İyi oyunlar!"
        ),
    },
    {
        "id": "2027-01-kayip-atlantis",
        "bots": False,
        "title": "🔱 Kayıp Atlantis Bulundu! · 1.000 Elmas Hediyesi",
        "body": (
            "Kayıp Atlantis bulundu! Atlantis'in derinliklerinde seni bekleyen eşsiz ödülleri keşfet, "
            "herkesin peşinde olduğu efsanevi hazine sandığını bul!\n"
            "\n"
            "Güncelleme hediyen ekte: 1.000 Elmas! Posta listesindeki \"Tüm Ödülleri Al\" düğmesiyle ya da "
            "bu postanın en altındaki \"Ödülü Al\" düğmesiyle hediyeni hemen alabilirsin.\n"
            "\n"
            "🔱 KAYIP ATLANTİS ETKİNLİĞİ (1 HAFTA)\n"
            "• Kasabanın sol tarafındaki ATLANTİS ikonuna dokunarak dev su altı haritasına girebilirsin. "
            "Etkinlik 1 hafta sürer; kalan süre ve bitiş saati ikonun altında görünür.\n"
            "• Haritada dokunarak dolaşabilirsin. Su altı yaratıkları sana saldırmaz; savaşmak istediğin yaratığa dokunman yeterli.\n"
            "• 15 farklı Atlantis yaratığı her oyuncunun kendi seviyesine ve gücüne göre şekillenir. "
            "Kesilen yaratıklar 2 saat sonra aynı noktada yeniden doğar.\n"
            "• Yaratıklardan 50–150 Altın, seviyene göre EXP, 1–10 Elmas, 1. Seviye Ekipman Taşı, düşük oranla Matkap "
            "ve Özel Atlantis Hazine Sandığı düşebilir.\n"
            "• Herkesin peşinde olduğu Özel Atlantis Hazine Sandığı açıldığında içinden 500 Elmas, 5 Matkap ve "
            "10 adet 1. Seviye Ekipman Taşı çıkar!\n"
            "\n"
            "🎣 BALIKÇILIK VE YOLDAŞ YÜKSELTME\n"
            "• Maden haritasındaki akarsu işaretinden Balıkçılık alanına gir; 100 hak (her 5 dakikada +1 hak) ile "
            "farklı nadirlikte balıklar yakala, Pazar'da sat veya Pet ve Bineklerini besleyerek güçlerini artır!\n"
            "\n"
            "Derinlikler seni çağırıyor, iyi oyunlar!"
        ),
        "rew": {"gems": 1000},
    },
    {
        "id": "2027-01-meslekler-lonca",
        "bots": False,
        "title": "Meslekler ve Yeni Lonca Salonu · 1.000 Elmas Hediyesi",
        "body": (
            "Büyük meslek güncellemesi geldi! Artık Balıkçılık, Madencilik ve Odunculuk ile kahramanını, yoldaşlarını ve loncanı güçlendirebilirsin.\n"
            "\n"
            "Güncelleme hediyen ekte: 1.000 Elmas! Posta listesindeki \"Tüm Ödülleri Al\" düğmesiyle ya da bu postanın en altındaki \"Ödülü Al\" düğmesiyle hediyeni hemen alabilirsin.\n"
            "\n"
            "MESLEK HAKLARI\n"
            "• Üç meslek de Maden haritasındaki işaretlerden açılır.\n"
            "• Balıkçılık, Madencilik ve Odunculuk için ayrı ayrı 100 hakkın var. Her olta atışı, her kazma ve her balta vuruşu 1 hak harcar; sonuç başarılı ya da başarısız olsa da hak düşer.\n"
            "• Her meslekte 10 dakikada bir 1 hak geri dolar.\n"
            "\n"
            "BALIKÇILIK: PET VE BİNEK BESLEME\n"
            "• Tuttuğun balıklarla petlerini ve bineklerini besleyerek seviyelerini yükseltirsin. Savaşlar artık pet EXP'si vermez.\n"
            "• Nadir balıklar daha çok EXP verir: Efsanevi Altın Ejder Balığı 2.000, Mitik Kadim Leviathan 6.000 EXP.\n"
            "• Petler tüm nadirliklerde en fazla 30. seviyeye çıkar. Yeni sisteme geçişte tüm petlerin seviyesi bir kez 1. seviyeye döndü.\n"
            "• Bineklerin en yüksek seviyesi nadirliğe göre artar: Sıradan 20, Yaygın 30, Nadir 40, Epik 50, Efsanevi 60, Mitik 70, İlahi 80.\n"
            "• Pet ve bineklerin verdiği bonuslar düşük seviyede azdır, seviye atladıkça büyür. Nadirlik yükseldikçe artış daha da fazladır.\n"
            "• Balıkları Pazar'da diğer oyunculara da satabilirsin.\n"
            "\n"
            "MADENCİLİK: İNCİ VE MATKAP\n"
            "• Ekipman taşlarının yeni adı İnci! İnciler ekipmanlarındaki yuvalara yerleştirilir: Yakut (Saldırı), Safir (Savunma), Zümrüt (Can), Kehribar (Kritik Şansı).\n"
            "• Kazdığın kayalardan İnci ya da yuva açan Matkap çıkabilir; bazen maden boş çıkar.\n"
            "• Mitik Ejder Kayası her zaman 1. seviye İnci verir ve Matkap çıkma şansı çok daha yüksektir.\n"
            "\n"
            "ODUNCULUK: ODUN VE REÇİNE\n"
            "• Kestiğin ağaçlardan Odun toplarsın. Odunu loncana bağışla; lonca binaları artık altın ve odun ile yükseltilir.\n"
            "• Efsanevi ve Mitik ağaçlardan düşük ihtimalle Reçine düşer. Reçine, Lonca Talentlerini yükseltmek için kullanılır.\n"
            "\n"
            "YENİ LONCA SALONU VE LONCA TALENTLERİ\n"
            "• Lonca binasına dokununca tam ekran yeni Lonca Salonu açılır: Genel, Üyeler, Binalar, Talentler, Bağış ve Savaş sekmeleri.\n"
            "• Lonca Talentleri tüm üyelere Saldırı, Savunma, Can, EXP ve Altın bonusu verir. Her talent en fazla %10'a çıkar.\n"
            "• Talentleri başkan ve yetkililer Reçine ve altın harcayarak yükseltir; her yükseltmenin bir süresi vardır.\n"
            "• Sıralama Salonunda yeni Lonca Savaşı sıralaması: loncalar lonca savaşlarında topladıkları puana göre sıralanır.\n"
            "\n"
            "DİĞER YENİLİKLER\n"
            "• Kasabada gece: akşam saatlerinde pencerelerde ve sarayda ışıklar yanar, ay ışığı kasabayı aydınlatır, sokak lambalarının etrafında sinekler, ormanlarda ateş böcekleri uçuşur.\n"
            "• Sohbet penceresi daha sade ve okunaklı hale geldi.\n"
            "• Peri, pet, binek, ruh gücü ve lonca bonuslarının savaşa katkısı artık karakter gücünde de görünür.\n"
            "\n"
            "İyi avlar, bereketli madenler ve iyi oyunlar!"
        ),
        "rew": {"gems": 1000},
    },
]
