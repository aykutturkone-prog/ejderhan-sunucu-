"""Oyuncu verisi yedekleme (oyun dosyalarından bağımsız).

Oyuncu kayıtları `veri/` klasöründeki SQLite dosyasında tutulur; oyun kodu güncellense
de bu klasöre dokunulmaz. Sunucunun diski kalıcı değilse (ör. Render ücretsiz plan),
veriler ayrıca özel bir GitHub deposuna yedeklenir ve sunucu açılırken geri yüklenir.

Ortam değişkenleri (isteğe bağlı):
  GH_TOKEN  : yalnızca yedek deposuna "Contents: Read and write" izni olan GitHub anahtarı
  GH_REPO   : yedek deposu, ör. kullaniciadi/ejderhan-veri  (özel/private olmalı)
  GH_BRANCH : dal (varsayılan main)
  YEDEK_DK  : kaç dakikada bir yedeklensin (varsayılan 5)
"""
import base64, gzip, hashlib, json, os, sqlite3, tempfile, threading, time, urllib.request, urllib.error

TOKEN = os.environ.get("GH_TOKEN", "").strip()
REPO = os.environ.get("GH_REPO", "").strip()
BRANCH = os.environ.get("GH_BRANCH", "main").strip() or "main"
EVERY = max(30, int(os.environ.get("YEDEK_SN", "120") or 120))   # saniye: varsayılan 2 dk (YEDEK_SN ile değiştirilebilir, en az 30). Kapanırken ayrıca son yedek alınır.
PATH = "yedek/oyuncular.db.gz"
_last = {"hash": None, "sha": None, "ts": 0, "ok": None, "err": ""}
_kick = threading.Event()
KICK_GAP = max(15, int(os.environ.get("YEDEK_ANINDA_SN", "30") or 30))   # önemli işlemden sonra en geç bu kadar saniyede yedek


def kick():
    """Önemli bir işlem oldu (kayıt, pazar, posta, lonca...): bir sonraki yedeği beklemeden kısa süre içinde al."""
    _kick.set()


def enabled():
    return bool(TOKEN and REPO)


def _req(method, url, body=None, raw=False):
    h = {"Authorization": "Bearer " + TOKEN, "User-Agent": "ejderhan-yedek", "X-GitHub-Api-Version": "2022-11-28",
         "Accept": "application/vnd.github.raw" if raw else "application/vnd.github+json"}
    data = json.dumps(body).encode() if body is not None else None
    if data:
        h["Content-Type"] = "application/json"
    r = urllib.request.Request(url, data=data, headers=h, method=method)
    with urllib.request.urlopen(r, timeout=60) as resp:
        return resp.read()


def _api(p):
    return "https://api.github.com/repos/%s/contents/%s" % (REPO, p)


def _remote_sha():
    try:
        j = json.loads(_req("GET", _api(PATH) + "?ref=" + BRANCH))
        return j.get("sha")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def restore(db_path):
    """Yerel veri yoksa GitHub yedeğinden geri yükler. True dönerse geri yüklendi."""
    if not enabled():
        return False
    if os.path.exists(db_path) and os.path.getsize(db_path) > 0:
        return False
    try:
        blob = _req("GET", _api(PATH) + "?ref=" + BRANCH, raw=True)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            print("[yedek] Uzak yedek yok, yeni veri dosyası oluşturulacak.")
            return False
        # Uzak yedek var ama indirilemedi: boş veritabanıyla devam etmek yedeği ezer. Açılışı durdur, platform yeniden denesin.
        print("[yedek] Geri yükleme hatası, sunucu açılmıyor (yedek korunuyor):", e, flush=True)
        raise SystemExit(1)
    except Exception as e:
        print("[yedek] Geri yükleme hatası, sunucu açılmıyor (yedek korunuyor):", e, flush=True)
        raise SystemExit(1)
    data = gzip.decompress(blob)
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    tmp = db_path + ".geri"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, db_path)
    _last["hash"] = hashlib.sha1(data).hexdigest()
    print("[yedek] Oyuncu verisi GitHub yedeğinden geri yüklendi (%d KB)." % (len(data) // 1024))
    return True


def snapshot(db):
    """Açık veritabanının tutarlı bir kopyasını bayt olarak döndürür."""
    fd, tmp = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    try:
        dst = sqlite3.connect(tmp)
        db.backup(dst)
        # Yedeği küçült: posta tekrarına bağlı olmayan eski savaş raporları yedeğe girmez, boş sayfalar atılır
        try:
            dst.execute("DELETE FROM reports WHERE id NOT IN (SELECT rep FROM mail WHERE rep IS NOT NULL)")
            dst.commit()
            dst.execute("VACUUM")
        except Exception as e:
            print("[yedek] küçültme atlandı:", e)
        dst.close()
        with open(tmp, "rb") as f:
            return f.read()
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass


def backup(db, lock, force=False):
    if not enabled():
        return False
    try:
        with lock:
            data = snapshot(db)
        hs = hashlib.sha1(data).hexdigest()
        if hs == _last["hash"] and not force:
            return True
        if _last["sha"] is None:
            _last["sha"] = _remote_sha()
        body = {"message": "Oyuncu verisi yedeği " + time.strftime("%Y-%m-%d %H:%M", time.gmtime(time.time() + 3 * 3600)),
                "content": base64.b64encode(gzip.compress(data, 6)).decode(), "branch": BRANCH}
        if _last["sha"]:
            body["sha"] = _last["sha"]
        try:
            j = json.loads(_req("PUT", _api(PATH), body))
        except urllib.error.HTTPError as e:
            if e.code in (409, 422):  # sha uyuşmadı: güncelini alıp tekrar dene
                _last["sha"] = _remote_sha()
                if _last["sha"]:
                    body["sha"] = _last["sha"]
                j = json.loads(_req("PUT", _api(PATH), body))
            else:
                raise
        _last.update(hash=hs, sha=j["content"]["sha"], ts=time.time(), ok=True, err="")
        print("[yedek] Oyuncu verisi yedeklendi (%d KB)." % (len(data) // 1024))
        return True
    except Exception as e:
        _last.update(ok=False, err=str(e)[:200])
        print("[yedek] Yedekleme hatası:", e)
        return False


def start(db, lock):
    if not enabled():
        print("[yedek] GH_TOKEN / GH_REPO tanımlı değil; yalnızca yerel veri klasörü kullanılıyor.")
        return

    def loop():
        time.sleep(30)
        while True:
            ok = backup(db, lock)
            t0 = time.time()
            # normalde EVERY saniye bekle; önemli bir işlem olursa (kick) en az KICK_GAP saniye sonra hemen yedekle
            _kick.wait(EVERY if ok else max(EVERY, 120))
            if _kick.is_set():
                _kick.clear()
                time.sleep(max(3, KICK_GAP - (time.time() - t0)))
    threading.Thread(target=loop, daemon=True).start()
    print("[yedek] Otomatik yedekleme açık: %s (%d sn)" % (REPO, EVERY))


def status():
    return {"acik": enabled(), "son": _last["ts"], "ok": _last["ok"], "hata": _last["err"]}


def upload(data, path, message):
    """Verilen veritabanı baytlarını GitHub yedek deposunda ayrı bir dosyaya (gzip) yazar. Başarılıysa True."""
    if not enabled():
        return False
    try:
        try:
            sha = json.loads(_req("GET", _api(path) + "?ref=" + BRANCH)).get("sha")
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
            sha = None
        body = {"message": message, "content": base64.b64encode(gzip.compress(data, 6)).decode(), "branch": BRANCH}
        if sha:
            body["sha"] = sha
        _req("PUT", _api(path), body)
        print("[yedek] %s yazıldı (%d KB)." % (path, len(data) // 1024), flush=True)
        return True
    except Exception as e:
        print("[yedek] %s yazılamadı: %s" % (path, e), flush=True)
        return False
