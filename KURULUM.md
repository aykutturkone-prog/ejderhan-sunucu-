# Ejderhan: Üç Krallık — Sunucu ve Yayın Notları

Bu pakette sunucu dosyaları var (Python, dış paket gerekmez). Oyun istemcisi ayrı pakettedir: "Ejderhan Oyun Netlify için.zip".

## Güncelleme sırası
1. **Önce mevcut veritabanını yedekle** (`oyuncular.db` veya GitHub yedek reposu).
2. Bu klasördeki dosyaların hepsini sunucu reposuna koy (yeni dosyalar: `kervan.py`, `guncelleme.py`; `Dockerfile` ikisini de kopyalıyor).
3. Render ortam değişkenleri: `DATA_DIR=/app/veri`, `GH_REPO`, `GH_TOKEN` (özel yedek reposu, token'da yalnızca o repo için "Contents: Read and write"). Şifre/token'ı hiçbir dosyaya yazma. Render ücretsiz planda disk kalıcı değildir, yedek için GH_* şart.
4. Sağlık kontrolü: `GET /api/health` → 200 dönmeli (UptimeRobot bu adresi izleyebilir).
5. Oyun paketini Netlify'a yükle. İçindeki `_redirects` dosyası `/port/8000/*` isteklerini `https://ejderhan-sunucu.onrender.com` adresine yönlendirir; Render adresin farklıysa bu dosyadaki adresi düzelt. itch.io'ya yüklüyorsan `index.html` içindeki `window.__API_BASE__` değerini sunucunun tam adresi yap (`https://...onrender.com`).

## Güncelleme postası (otomatik)
- `guncelleme.py` içindeki `DUYURULAR` listesi, sunucu her açıldığında kontrol edilir. Daha önce gönderilmemiş her duyuru, O AN KAYITLI tüm hesapların postasına bir kez gider (ödülüyle birlikte).
- Bu güncellemenin postası: 1.000 elmas + 1.000 Noel süsü + 1 Stat Sıfırlama Parşömeni ve güncelleme notları. Sunucuyu yeniden dağıttığında kendiliğinden gider.
- Aynı duyuru ikinci kez gitmez (kayıt veritabanında `upd_mail:<id>` olarak tutulur); sonradan kayıt olan oyuncular almaz.
- Bir sonraki güncellemede listeye YENİ bir kayıt ekle (benzersiz `id`, `title`, `body`, `rew`); eskileri silmene gerek yok.
- Yedekten geri yükleme yapılırsa, mailler ve "gönderildi" işareti aynı veritabanında olduğundan tutarlı kalır.

## Güvenlik
- GM hesapları ve sabit GM isimleri kaldırıldı; `admin*` / `gm*` adıyla kayıt engelli.
- Giriş denemesi sınırı: 5 dakikada 10 hata → 429.
- Kayıt doğrulaması: negatif/aşırı altın-elmas, sahte eşya, fazla stat puanı, geçersiz binek/kostüm/yetenek reddedilir.
- Pazar, bağış ve kervan işlemleri sunucuda doğrulanır.
- SINIRLAMA: savaş ve ödüller hâlâ istemcide hesaplanıyor; sunucu yalnızca kayıt sıçramalarını denetliyor.

## Yetenek / denge
- Yetenek tanımları `sim.py` içindeki `SKILLS` listesindedir. Değiştirirsen oyun klasöründeki `skills.js` dosyasını güncellemek için:
  `python3 sync_skills.py <oyun klasörünün yolu>`
- Ruhban yetenekleri 5 seviyede bir açılır (Lv 1, 1, 5, 10, 15, 20, 25, 30). Denge simülasyonla ayarlandı; `mn` değerleriyle (`hp, atk, tf, dt, t`) ince ayar yapılabilir. Diğer sınıflar bu turda değiştirilmedi (Akıncı/Fedai Lv30 sonrası zayıf, Mistik/Büyücü güçlü kalıyor).

## Geçici görseller (aynı dosya adıyla sonradan değiştir; oyun paketinde `img/` altında)
- Ruhban: `hero_ruhban.jpg`, `sp/h_ruhban_*`, `sp/c_ruhban_*`
- Yaratıklar: `sp/m_ayi|kaplan|siyahkurt|tepegoz|erlik.webp`
- Binekler: `mt/alfakurt|kutupayisi|griffon.webp`
- Petler: `sp/p_akrep|golem|sahmaran{1,2,3}.webp`
- Anka/Güvercin kanat kapalı kareleri: `sp/p_anka{1,2,3}_k.webp`, `sp/p_guvercin{1,2,3}_k.webp`
- Kervan kostümleri `sp/c_<sınıf>_kervan_*`, Kervan Tüccarı `tn/kervanci.webp`
- (Ruhban yetenek ikonları `sk/*.webp` gerçek görsellerle değiştirildi.)

## Bilinen notlar
- Eski oyuncuların stat puanları yeni 12'li sisteme geçerken iade edilir.
- Grup tekrarlarında yaratık vuruşları hâlâ "RUH SAVAŞÇISI" diye yazıyor.
- Testler yalnızca başsız tarayıcı ve Python simülasyonlarıyla yapıldı; gerçek cihaz ve yük testi yapılmadı.

## Bu sürümde sunucuda değişenler (Aralık 2026 · 2. güncelleme)
- Güçlendirme Taşı I–V (gt1–gt5): dünya bossu, grup zindanı ve lonca raidi ödüllerinde düşer; Çelik / Ruh Kabuğu ödülleri kaldırıldı. Eski "Koruma Parşömeni" ödülleri artık Koruma Parşömeni (kagit) olarak verilir.
- Pazar: Güçlendirme Taşları ve eski malzemeler (Çelik, Ruh Kabuğu) satılamaz. Sikke Marketi: Taş I 500, Taş II 1.000, Taş III 1.500 sikke.
- Kervan yağması: saldıran ile kervan sahibi sunucuda savaşır (sim.duel). Kazanırsa taşınan miktarın %30'u; kaybetse de yağma hakkı gider; kervan başına 1 başarılı yağma. İki tarafa izlenebilir savaş kaydı postalanır. Nadir ve üstü kervanlar ile başarılı yağmalar dünya sohbetinde duyurulur.
- Eşya temizliğinde "gt" işareti korunur (yeni sistemde basılmış silah → aura).
- guncelleme.py: ikinci duyuru (200 elmas + 500 Noel süsü) eklendi; sunucu ilk açıldığında o an kayıtlı herkese bir kez gider.
- Render adresi: https://ejderhan-sunucu.onrender.com (Netlify _redirects ve itch.io paketi buna göre ayarlı).

## Bu sürümde sunucuda değişenler (Aralık 2026 · 3. güncelleme)
- Güçlendirme aktarımı: güçlendirme kuşanılan ekipmana yapılır, yeni ekipman kuşanılınca seviye ona aktarılır (oyun tarafında). Sunucu eşyaları her zaman +0 olarak temizler (clean_item); ödül eşyaları artısız verilir.
- Sunucu ilk açıldığında Pazar'daki tüm eşya ilanlarının artısını bir kez +0 yapar (kv: mig:pazar_arti0).
- Profil bilgisinde "au" (aura seviyesi: tüm ekipmanların en düşüğü, +5 ve üstü) taşınır; arena, turnuva ve kervan kayıtlarında rakibin aurası görünür.
- guncelleme.py: üçüncü duyuru (10×Taş I, 5×Taş II, 3×Taş III, 2×Taş IV, 1×Taş V) eklendi; ilk açılışta o an kayıtlı herkese bir kez gider.

## Bu sürümde sunucuda değişenler (Aralık 2026 · 4. güncelleme)
- Pazar: yalnızca Kırmızı İksir satılabilir (MK_MATS = iksir). Güçlendirme taşları, Koruma/Şans Parşömeni, Efsun Tozu ve etkinlik malzemeleri (Noel süsü vb.) satılamaz.
- Sikke Marketi (kervan.py): Koruma Parşömeni ve Efsun Tozu kaldırıldı; Altın Kervan kostümü "Yakında" (satın alma reddedilir, daha önce alanlarınki korunur).
- Dünya bossu: sıralama ve ödüller toplam katkıya göre (hasar + savunma [karşılanan hasar] + iyileştirme). sim.py oyuncu sonucuna "tank", "heal" ve "kt" (katkı yüzdesi) ekler; posta ve "Son Savaş" listesi bunları gösterir.

