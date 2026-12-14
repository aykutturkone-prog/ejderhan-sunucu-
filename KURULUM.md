# Ejderhan: Üç Krallık — Tam Paket

Klasörler
- `oyun/`   → istemci (itch.io'ya zip olarak yüklenen oyun). Derleme gerekmez.
- `sunucu/` → Python sunucu (Render/Docker). Dış paket gerekmez.

## Yayına alma sırası
1. **Mevcut veritabanını yedekle** (`oyuncular.db`, veya GitHub yedek reposu). Yedek almadan güncelleme yapma.
2. `sunucu/` klasörünü sunucuya yükle (Dockerfile içinde `kervan.py` de kopyalanıyor).
3. Render ortam değişkenleri: `DATA_DIR=/app/veri`, `GH_REPO`, `GH_TOKEN` (özel yedek reposu).
   Şifre/token'ı hiçbir dosyaya yazma. Render ücretsiz planda disk kalıcı değildir; yedek için GH_* şart.
4. `oyun/index.html` içindeki `window.__API_BASE__ = 'port/8000'` satırını gerçek sunucu adresinle değiştir
   (ör. `https://ejderhan-sunucu.onrender.com`). `port/8000` sadece yer tutucudur.
5. `oyun/` klasörünün içeriğini zipleyip itch.io'ya yükle.
6. Sağlık kontrolü: `GET /api/health` → 200 dönmeli.

## Güvenlik notları
- GM hesapları ve sabit GM isimleri kaldırıldı; `admin*` / `gm*` adlı kayıt engelli.
- Giriş denemesi sınırı: 5 dakikada 10 hata → 429.
- Kayıt (save) doğrulaması: negatif/aşırı altın-elmas, sahte eşya, fazla stat puanı, geçersiz binek/kostüm/yetenek reddedilir.
- Pazar, bağış ve kervan işlemleri sunucu tarafında doğrulanır.
- SINIRLAMA: savaş ve ödüller hâlâ istemcide hesaplanıyor; sunucu yalnızca kayıt sıçramalarını denetliyor.

## Yetenek / denge
- Tüm yetenek tanımları `sunucu/sim.py` içindeki `SKILLS` listesindedir. Değiştirirsen:
  `cd sunucu && python3 sync_skills.py ../oyun` (istemcideki `skills.js` güncellenir).
- Ruhban dengesi kabaca ayarlandı; `mn` değerleri (`hp, atk, tf, dt, t`) ile oynayarak ince ayar yapılabilir.

## Geçici (placeholder) görseller — sonra aynı dosya adıyla değiştir
- Ruhban: `img/hero_ruhban.jpg`, `img/sp/h_ruhban_*`, `img/sp/c_ruhban_*`
- Yaratıklar: `img/sp/m_ayi|kaplan|siyahkurt|tepegoz|erlik.webp`
- Binekler: `img/mt/alfakurt|kutupayisi|griffon.webp`
- Petler: `img/sp/p_akrep|golem|sahmaran{1,2,3}.webp`
- Anka/Güvercin "kanat kapalı" kareleri: `img/sp/p_anka{1,2,3}_k.webp`, `img/sp/p_guvercin{1,2,3}_k.webp`
- Kervan kostümleri: `img/sp/c_<sınıf>_kervan_*`, Kervan Tüccarı: `img/tn/kervanci.webp`
- Yetenek ikonları: `img/sk/{zirhli_ayi,beyaz_kaplan,siyah_kurt,ruh_kalkani_r,tepegoz_ruhu,kutsal_cagri,erlik_ruhu,ruhlar_cagi}.webp`

## Bilinen notlar
- Eski oyuncuların stat puanları yeni 12'li sisteme geçerken iade edilir (yeniden dağıtırlar).
- Grup tekrarlarında yaratık vuruşları hâlâ "RUH SAVAŞÇISI" etiketiyle yazılıyor.
- Kasaba arka plan görselleri keskinleştirildi (orijinaller pakete konmadı).
- Testler yalnızca başsız tarayıcı (Playwright) ve Python simülasyonlarıyla yapıldı; gerçek cihaz ve çok oyunculu yük testi yapılmadı.
