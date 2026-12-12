"""Kervan sistemi (sunucu): günlük 5 görev, 5 yağma, sikke. Tüm hesaplamalar sunucuda yapılır."""
import json, random, time

SURE = 1800                      # yolculuk: 30 dk
HAK = 5                          # günlük kervan ve yağma hakkı (00:00 İstanbul'da sıfırlanır)
AD = ["Sıradan", "Sağlam", "Nadir", "Destansı", "Efsanevi"]
ORAN = [45, 28, 17, 8, 2]        # nadirlik yüzdeleri (en yüksek: Efsanevi)
PUAN = [20, 40, 80, 130, 200]    # sikke puanı (Efsanevi = 200)
YAGMA_PAY = 0.4                  # başarılı yağmada kervan değerinin payı
ROTA = [("stoneage", "demirkapi"), ("demirkapi", "yesilsu"), ("yesilsu", "stoneage"),
        ("ana", "stoneage"), ("ana", "demirkapi"), ("ana", "yesilsu")]
PAZAR = {                        # sikke marketi: ürün -> (ödül, fiyat)
    "kagit": ({"mats": {"kagit": 1}}, 400), "muhur": ({"mats": {"muhur": 1}}, 700),
    "toz": ({"mats": {"toz": 3}}, 450), "kostum": (None, 10000),
}


def routes(g):
    db, LOCK, kv_get, kv_set = g["db"], g["LOCK"], g["kv_get"], g["kv_set"]
    auth, ist_day, Err = g["auth"], g["ist_day"], g["HTTPException"]
    with LOCK:
        db.executescript("""CREATE TABLE IF NOT EXISTS kervan (id INTEGER PRIMARY KEY AUTOINCREMENT, uid INTEGER NOT NULL,
          name TEXT NOT NULL, rar INTEGER NOT NULL, val INTEGER NOT NULL, rota INTEGER NOT NULL, day TEXT NOT NULL,
          start REAL NOT NULL DEFAULT 0, st TEXT NOT NULL DEFAULT 'teklif', stolen INTEGER NOT NULL DEFAULT 0);
          CREATE INDEX IF NOT EXISTS kervan_u ON kervan(uid, st);
          CREATE TABLE IF NOT EXISTS yagma (kid INTEGER NOT NULL, uid INTEGER NOT NULL, day TEXT NOT NULL, PRIMARY KEY (kid, uid));""")
        db.commit()

    rows = lambda sql, *a: db.execute(sql, a).fetchall()

    def sikke(uid):
        return int(kv_get("sikke:%d" % uid) or 0)

    def add(uid, n):
        kv_set("sikke:%d" % uid, sikke(uid) + n)

    def settle():
        for r in rows("SELECT * FROM kervan WHERE st = 'yolda' AND start <= ?", time.time() - SURE):
            db.execute("UPDATE kervan SET st = 'bitti' WHERE id = ?", (r["id"],))
            n = r["val"] - r["stolen"]
            add(r["uid"], n)
            g["send_mail"](r["uid"], "shop", "Kervanın ulaştı",
                           "%s kervanın hedefe vardı: +%d sikke%s." % (AD[r["rar"]], n, " (yağmalandı)" if r["stolen"] else ""))
        db.commit()

    def view(u):
        uid, d = u["id"], ist_day()
        mine = rows("SELECT * FROM kervan WHERE uid = ? AND st != 'bitti'", uid)
        tried = {r["kid"] for r in rows("SELECT kid FROM yagma WHERE uid = ?", uid)}
        road = rows("SELECT * FROM kervan WHERE st = 'yolda' ORDER BY id DESC LIMIT 150")
        m = None
        if mine:
            r = mine[0]
            m = {"id": r["id"], "rar": r["rar"], "val": r["val"], "rota": r["rota"], "st": r["st"], "start": r["start"], "stolen": r["stolen"]}
        return {"mine": m, "sikke": sikke(uid), "now": time.time(),
                "hak": HAK - len(rows("SELECT 1 FROM kervan WHERE uid = ? AND day = ?", uid, d)),
                "yagma": HAK - len(rows("SELECT 1 FROM yagma WHERE uid = ? AND day = ?", uid, d)),
                "kostum": bool(kv_get("kostum:%d" % uid)), "oran": ORAN, "ad": AD, "puan": PUAN, "sure": SURE,
                "rota": ROTA, "pazar": {k: v[1] for k, v in PAZAR.items()},
                "yol": [{"id": r["id"], "n": r["name"], "rar": r["rar"], "rota": r["rota"], "start": r["start"], "me": r["uid"] == uid,
                         "k": bool(kv_get("kostum:%d" % r["uid"])), "soyuldu": r["stolen"] > 0, "denedin": r["id"] in tried} for r in road]}

    def act(fn):
        def run(b, a, qs):
            u = auth(a)
            with LOCK:
                settle()
                msg = fn(u, b) if fn else None
                db.commit()
                out = view(u)
            if msg:
                out["msg"] = msg
            return out
        return run

    def teklif(u, b):
        if rows("SELECT 1 FROM kervan WHERE uid = ? AND st != 'bitti'", u["id"]):
            raise Err(409, "Zaten bir kervan görevin var")
        if len(rows("SELECT 1 FROM kervan WHERE uid = ? AND day = ?", u["id"], ist_day())) >= HAK:
            raise Err(400, "Bugünkü 5 kervan hakkın bitti. Haklar gece 00:00'da yenilenir.")
        rar = random.choices(range(5), ORAN)[0]
        db.execute("INSERT INTO kervan (uid, name, rar, val, rota, day) VALUES (?, ?, ?, ?, ?, ?)",
                   (u["id"], u["username"], rar, PUAN[rar], random.randrange(len(ROTA)), ist_day()))
        return "Tüccar sana %s bir görev verdi. Görev değiştirilemez." % AD[rar]

    def yola(u, b):
        r = rows("SELECT * FROM kervan WHERE uid = ? AND st = 'teklif'", u["id"])
        if not r:
            raise Err(409, "Bekleyen görev yok")
        db.execute("UPDATE kervan SET st = 'yolda', start = ? WHERE id = ?", (time.time(), r[0]["id"]))
        if r[0]["rar"] == 4:
            g["sys_chat"]("dunya", "%s efsanevi bir kervanla yola çıktı! Haritada görebilirsiniz." % u["username"])
        return "Kervan yola çıktı. Varış: 30 dakika."

    def yagma(u, b):
        r = db.execute("SELECT * FROM kervan WHERE id = ? AND st = 'yolda'", (int(b.get("id", 0)),)).fetchone()
        if not r or r["start"] + SURE <= time.time():
            raise Err(409, "Bu kervan artık yolda değil")
        if r["uid"] == u["id"]:
            raise Err(400, "Kendi kervanını yağmalayamazsın")
        if r["stolen"]:
            raise Err(409, "Bu kervan zaten yağmalandı")
        if rows("SELECT 1 FROM yagma WHERE kid = ? AND uid = ?", r["id"], u["id"]):
            raise Err(409, "Bu kervana zaten saldırdın")
        if len(rows("SELECT 1 FROM yagma WHERE uid = ? AND day = ?", u["id"], ist_day())) >= HAK:
            raise Err(400, "Bugünkü 5 yağma hakkın bitti. Haklar gece 00:00'da yenilenir.")
        owner = db.execute("SELECT meta FROM users WHERE id = ?", (r["uid"],)).fetchone()
        pw = lambda m: max(1.0, float(json.loads(m or "{}").get("p") or 1))
        mine, his = pw(u["meta"]), pw(owner["meta"] if owner else "{}")
        db.execute("INSERT INTO yagma (kid, uid, day) VALUES (?, ?, ?)", (r["id"], u["id"], ist_day()))
        if random.random() >= max(0.1, min(0.9, mine / (mine + his))):
            return "Yağma başarısız: kervan muhafızları seni püskürttü."
        loot = max(1, round(r["val"] * YAGMA_PAY))
        db.execute("UPDATE kervan SET stolen = ? WHERE id = ?", (loot, r["id"]))
        add(u["id"], loot)
        g["send_mail"](r["uid"], "shop", "Kervanın yağmalandı",
                       "%s adlı oyuncu %s kervanına saldırdı ve %d sikke götürdü." % (u["username"], AD[r["rar"]], loot))
        return "Yağma başarılı: +%d sikke" % loot

    def al(u, b):
        key = b.get("k")
        if key not in PAZAR:
            raise Err(400, "Geçersiz ürün")
        rew, price = PAZAR[key]
        if key == "kostum" and kv_get("kostum:%d" % u["id"]):
            raise Err(409, "Kervan kostümü zaten sende")
        if sikke(u["id"]) < price:
            raise Err(400, "Yetersiz sikke")
        add(u["id"], -price)
        if rew:
            g["send_mail"](u["id"], "shop", "Sikke marketi", "Sikke ile aldığın ürün ekte.", rew)
            return "Satın alındı, ürün postana gönderildi."
        kv_set("kostum:%d" % u["id"], 1)
        return "Kervan kostümü açıldı! Mağaza > Kostüm bölümünden giyebilirsin."

    return {("GET", "/api/kervan"): act(None), ("POST", "/api/kervan/teklif"): act(teklif),
            ("POST", "/api/kervan/yola"): act(yola), ("POST", "/api/kervan/yagma"): act(yagma),
            ("POST", "/api/kervan/al"): act(al)}
