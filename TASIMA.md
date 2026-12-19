# Ejderhan sunucusunu yeni bir Render hesabına taşıma

Oyuncu verileri Render'da değil, senin özel GitHub veri deponda (`yedek/oyuncular.db.gz`) duruyor.
Yeni sunucu ilk açılışta bu yedeği kendiliğinden geri yükler. Aynı `GH_TOKEN` ve `GH_REPO` değerlerini girmen yeterli.

1. Güvenlik için GitHub veri deposundan `yedek/oyuncular.db.gz` dosyasını bilgisayarına indir.
2. Bu paketteki dosyaları GitHub kod deposuna yükle (veri deposuna değil). `*.db` ve `veri/` klasörünü yükleme.
3. Yeni Render hesabını aç, GitHub ile bağlan ve kod deposuna erişim izni ver.
4. New → Web Service → kod deposunu seç. Runtime: Docker, Plan: Free.
   Ad olarak eskisinden farklı bir ad yaz (ör. `ejderhan-sunucu-2`); adres `https://<ad>.onrender.com` olur.
5. Environment Variables:
   - `DATA_DIR` = `/app/veri`
   - `GH_REPO`  = eski sunucudaki değerin aynısı (ör. kullaniciadi/ejderhan-veri)
   - `GH_TOKEN` = eski sunucudaki anahtarın aynısı ya da yeni bir anahtar (yalnızca veri deposuna "Contents: Read and write")
   - `ANTHROPIC_API_KEY` = eski değerin aynısı
   - Health Check Path: `/api/health`
6. Deploy et. Loglarda "[yedek] Oyuncu verisi GitHub yedeğinden geri yüklendi" satırını gör, sonra
   `https://<ad>.onrender.com/api/health` adresini aç: `"ok": true` dönmeli.
7. Web sitesi deposundaki (ejderhanonline-3kral) `sunucu.json` dosyasına yeni adresi yaz:
   `{"url": "https://<ad>.onrender.com"}`. Oyun bu dosyayı okuyup yeni sunucuya kendiliğinden geçer;
   itch.io dosyasını değiştirmen gerekmez.
8. ÖNEMLİ: Eski Render servisini sil (Settings → Delete Web Service). Silmezsen ay başında yeniden açılır,
   aynı yedek dosyasına yazar ve yeni sunucunun kayıtlarını eski verilerle ezebilir.
