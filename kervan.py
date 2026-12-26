"""Kervan sistemi (sunucu): günlük 5 görev, 5 yağma, sikke. Tüm hesaplamalar sunucuda yapılır."""
import json, random, time

SURE = 1800                      # yolculuk: 30 dk
HAK = 5                          # günlük kervan ve yağma hakkı (00:00 İstanbul'da sıfırlanır)
AD = ["Sıradan", "Sağlam", "Nadir", "Destansı", "Efsanevi"]
ORAN = [45, 28, 17, 8, 2]        # nadirlik yüzdeleri (en yüksek: Efsanevi)
PUAN = [20, 40, 80, 130, 200]    # sikke puanı (Efsanevi = 200)
YAGMA_PAY = 0.3                  # başarılı yağmada taşınan miktarın payı (%30)
DUYUR = 2                        # bu nadirlik ve üstü (Nadir, Destansı, Efsanevi) yola çıkınca dünya sohbetinde duyurulur
YAGMA_BG = ["ova", "orman", "dag", "kale", "col", "bataklik", "lav", "gok", "wb"]   # yağma savaşı arka planları (rastgele)
ROTA = [("stoneage", "demirkapi"), ("demirkapi", "yesilsu"), ("yesilsu", "stoneage"),
        ("ana", "stoneage"), ("ana", "demirkapi"), ("ana", "yesilsu")]
PAZAR = {                        # sikke marketi: ürün -> (ödül, fiyat)
    "gt1": ({"mats": {"gt1": 1}}, 500), "gt2": ({"mats": {"gt2": 1}}, 1000), "gt3": ({"mats": {"gt3": 1}}, 1500),
    "muhur": ({"mats": {"muhur": 1}}, 700), "kostum": (None, 10000),
}


def routes(g):
    db, LOCK, kv_get, kv_set = g["db"], g["LOCK"], g["kv_get"], g["kv_set"]
    g.setdefault("kv_last", {})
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
            fight = g["kv_last"].pop(u["id"], None)
            if fight:
                out["fight"] = fight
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
        if r[0]["rar"] >= DUYUR:
            txt = "%s %s bir kervanla yola çıktı (%d sikke)! Haritada görebilirsiniz." % (u["username"], AD[r[0]["rar"]].lower(), r[0]["val"])
            g["sys_chat"]("savas", txt)   # kervan haberleri yalnızca savaş sekmesinde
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
        owner = db.execute("SELECT username, meta FROM users WHERE id = ?", (r["uid"],)).fetchone()
        db.execute("INSERT INTO yagma (kid, uid, day) VALUES (?, ?, ?)", (r["id"], u["id"], ist_day()))   # başarısız yağma da hakkı götürür
        sim = g["sim"]
        ma = json.loads(u["meta"] or "{}")
        mb = json.loads(owner["meta"] if owner and owner["meta"] else "{}")
        an, bn = u["username"], owner["username"] if owner else r["name"]
        ma["n"], mb["n"] = an, bn
        if int(mb.get("hp", 0) or 0) <= 10:   # sahibinin profili yoksa kervanı seviyesine göre muhafızlar korur
            L = int(mb.get("l") or ma.get("l") or 1)
            mb.update({"c": mb.get("c") or "muhafiz", "l": L, **{k: round(v) for k, v in sim.ref_hero(L).items()}})
        res = sim.duel(sim.player_from_meta(ma), sim.player_from_meta(mb), seed=(r["id"], u["id"], time.time()))
        win = bool(res["win"])
        loot = max(1, round(r["val"] * YAGMA_PAY)) if win else 0
        bg = random.choice(YAGMA_BG)
        s_ = ""   # tekrar oynatma kazananı birebir gösterir ama tur sayısı farklı olabilir; bu yüzden tur/can yazılmaz
        clean = lambda m: {k: v for k, v in m.items() if k not in ("fr", "mt", "g")}
        rid = g["store_report"]("pvp", {"kind": "pvp", "title": "Kervan Yağması · %s kervan" % AD[r["rar"]], "an": an, "bn": bn,
                                        "a": clean(ma), "b": clean(mb), "win": win, "t": res["t"], "s": s_, "bg": bg,
                                        "kv": {"rar": r["rar"], "val": r["val"], "loot": loot}})
        if win:
            db.execute("UPDATE kervan SET stolen = ? WHERE id = ?", (loot, r["id"]))
            add(u["id"], loot)
            txt = "%s, %s adlı oyuncunun %s kervanını yağmaladı ve %d sikke götürdü!" % (an, bn, AD[r["rar"]].lower(), loot)
            g["sys_chat"]("savas", txt)   # kervan haberleri yalnızca savaş sekmesinde
        g["send_mail"](u["id"], "kervan", "Yağma %s" % ("başarılı" if win else "başarısız"),
                       ("%s adlı oyuncunun %s kervanına saldırdın ve kazandın: +%d sikke (taşınan %d sikkenin %%30'u)." % (bn, AD[r["rar"]].lower(), loot, r["val"]))
                       if win else ("%s adlı oyuncunun %s kervanına saldırdın ama savaşı kaybettin. Yağma hakkın gitti." % (bn, AD[r["rar"]].lower())),
                       None, rid)
        g["send_mail"](r["uid"], "kervan", "Kervanına saldırı" + (": yağmalandı" if win else ": püskürtüldü"),
                       ("%s kervanına saldırdı ve savaşı kazandı; %d sikke götürdü. Kervanın yoluna devam ediyor." % (an, loot))
                       if win else ("%s kervanına saldırdı ama savaşı kazandın, kervanın korundu." % an), None, rid)
        g["kv_last"][u["id"]] = {"kind": "pvp", "title": "Kervan Yağması · %s kervan" % AD[r["rar"]], "an": an, "bn": bn,
                                 "a": clean(ma), "b": clean(mb), "win": win, "t": res["t"], "s": s_, "bg": bg, "rid": rid,
                                 "kv": {"rar": r["rar"], "val": r["val"], "loot": loot}}
        return ("Yağma başarılı: +%d sikke" % loot) if win else "Yağma başarısız: savaşı kaybettin"

    def al(u, b):
        key = b.get("k")
        if key not in PAZAR:
            raise Err(400, "Geçersiz ürün")
        rew, price = PAZAR[key]
        if key == "kostum":   # Altın Kervan kostümü şimdilik satışta değil ("Yakında")
            raise Err(409, "Kervan kostümü zaten sende" if kv_get("kostum:%d" % u["id"]) else "Altın Kervan kostümü yakında satışa çıkacak")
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
