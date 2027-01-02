#!/usr/bin/env python3
"""Ejderhan: Üç Krallık — oyun sunucusu (hesap, bulut kayıt, sohbet, sıralama, arena)."""
import zlib
import datetime, hashlib, hmac, json, math, os, random, re, secrets, sqlite3, threading, time
import sim

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

import gzip, shutil, signal, sys
import yedek
import botlar

# Oyuncu verileri oyun dosyalarından ayrı bir klasörde tutulur (varsayılan: <uygulama>/veri/).
APP_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get("DATA_DIR") or (os.path.dirname(os.environ["DB_PATH"]) if os.environ.get("DB_PATH") else os.path.join(APP_DIR, "veri"))
os.makedirs(DATA_DIR, exist_ok=True)
DB_PATH = os.environ.get("DB_PATH") or os.path.join(DATA_DIR, "oyuncular.db")
_OLD_DB = os.path.join(APP_DIR, "data.db")
if not os.path.exists(DB_PATH) and os.path.exists(_OLD_DB) and os.path.abspath(_OLD_DB) != os.path.abspath(DB_PATH):
    for ext in ("", "-wal", "-shm"):
        if os.path.exists(_OLD_DB + ext):
            shutil.move(_OLD_DB + ext, DB_PATH + ext)
    print("[veri] Eski data.db veri klasörüne taşındı:", DB_PATH)
yedek.restore(DB_PATH)
db = sqlite3.connect(DB_PATH, check_same_thread=False)
db.row_factory = sqlite3.Row
LOCK = threading.RLock()
db.executescript("""
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  username TEXT NOT NULL UNIQUE COLLATE NOCASE,
  pass_hash TEXT NOT NULL, salt TEXT NOT NULL,
  created REAL NOT NULL, last_seen REAL NOT NULL DEFAULT 0,
  meta TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS saves (user_id INTEGER PRIMARY KEY, state TEXT NOT NULL, rev INTEGER NOT NULL DEFAULT 0, updated REAL NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY, user_id INTEGER NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS sess_rev (token TEXT PRIMARY KEY, ts REAL NOT NULL);
CREATE TABLE IF NOT EXISTS google_link (sub TEXT PRIMARY KEY, user_id INTEGER NOT NULL UNIQUE, email TEXT, ts REAL NOT NULL);
CREATE TABLE IF NOT EXISTS messages (
  id INTEGER PRIMARY KEY AUTOINCREMENT, ch TEXT NOT NULL, user TEXT NOT NULL,
  kingdom TEXT, text TEXT NOT NULL, sys INTEGER NOT NULL DEFAULT 0, ts REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS msg_ch ON messages(ch, id);
CREATE TABLE IF NOT EXISTS flags (user_id INTEGER NOT NULL, ts REAL NOT NULL, what TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS slog (user_id INTEGER NOT NULL, ts REAL NOT NULL, d TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS slog_t ON slog(ts);
CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS mail (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, ts REAL NOT NULL, kind TEXT NOT NULL,
  title TEXT NOT NULL, body TEXT NOT NULL, rew TEXT, rep INTEGER, claimed INTEGER NOT NULL DEFAULT 0, read INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS mail_u ON mail(user_id, id);
CREATE TABLE IF NOT EXISTS reports (id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, ts REAL NOT NULL, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS wb_reg (gen INTEGER NOT NULL, user_id INTEGER NOT NULL, ts REAL NOT NULL, PRIMARY KEY (gen, user_id));
CREATE TABLE IF NOT EXISTS dg_queue (dg TEXT NOT NULL, user_id INTEGER NOT NULL PRIMARY KEY, ts REAL NOT NULL);
CREATE TABLE IF NOT EXISTS dg_daily (user_id INTEGER NOT NULL, day TEXT NOT NULL, n INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (user_id, day));
CREATE TABLE IF NOT EXISTS guilds (
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE COLLATE NOCASE, tag TEXT NOT NULL UNIQUE COLLATE NOCASE,
  xp INTEGER NOT NULL DEFAULT 0, b TEXT NOT NULL DEFAULT '{}', created REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS gmembers (user_id INTEGER PRIMARY KEY, guild_id INTEGER NOT NULL, role TEXT NOT NULL, contrib INTEGER NOT NULL DEFAULT 0, joined REAL NOT NULL);
CREATE TABLE IF NOT EXISTS raids (
  id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT NULL, tier INTEGER NOT NULL, starter TEXT NOT NULL,
  start_ts REAL NOT NULL, end_ts REAL NOT NULL, status TEXT NOT NULL DEFAULT 'kayit', win INTEGER, rep INTEGER
);
CREATE TABLE IF NOT EXISTS market (
  id INTEGER PRIMARY KEY AUTOINCREMENT, seller_id INTEGER NOT NULL, seller TEXT NOT NULL, cat TEXT NOT NULL,
  item TEXT, mat TEXT, n INTEGER NOT NULL DEFAULT 1, price INTEGER NOT NULL, created REAL NOT NULL, expires REAL NOT NULL,
  status TEXT NOT NULL DEFAULT 'aktif', buyer_id INTEGER, sold_ts REAL
);
CREATE INDEX IF NOT EXISTS market_s ON market(status, cat, id);
CREATE INDEX IF NOT EXISTS market_u ON market(seller_id, status);
CREATE TABLE IF NOT EXISTS orders (
  id INTEGER PRIMARY KEY AUTOINCREMENT, buyer_id INTEGER NOT NULL, buyer TEXT NOT NULL, spec TEXT NOT NULL,
  created REAL NOT NULL, expires REAL NOT NULL, status TEXT NOT NULL DEFAULT 'aktif', done_ts REAL
);
CREATE INDEX IF NOT EXISTS orders_s ON orders(status, expires);
CREATE TABLE IF NOT EXISTS order_offers (
  id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER NOT NULL, seller_id INTEGER NOT NULL, seller TEXT NOT NULL,
  item TEXT, mat TEXT, n INTEGER NOT NULL DEFAULT 1, price INTEGER NOT NULL, created REAL NOT NULL, status TEXT NOT NULL DEFAULT 'bekliyor'
);
CREATE INDEX IF NOT EXISTS order_offers_o ON order_offers(order_id, status);
CREATE TABLE IF NOT EXISTS tourn_reg (start INTEGER NOT NULL, user_id INTEGER NOT NULL, ts REAL NOT NULL, PRIMARY KEY (start, user_id));
CREATE TABLE IF NOT EXISTS raid_regs (raid_id INTEGER NOT NULL, user_id INTEGER NOT NULL, ts REAL NOT NULL, PRIMARY KEY (raid_id, user_id));
""")
db.commit()

USER_RE = re.compile(r"^[A-Za-z0-9]{3,16}$")
NICK_RE = re.compile(r"^[^\W_]{3,16}$")          # kahraman adı: her dilden harf ve rakam, 3–16 karakter, boşluk/simge yok
NICK_BAN = ("admin", "gm", "sistem", "system", "moderator", "yonetici", "yönetici")

# Giriş adı (login) ile oyunda görünen kahraman adı (username) ayrıdır. Eski hesaplarda ikisi aynıdır.
try:
    db.execute("ALTER TABLE users ADD COLUMN login TEXT")
except Exception:
    pass
db.execute("UPDATE users SET login = username WHERE login IS NULL OR login = ''")
db.execute("CREATE UNIQUE INDEX IF NOT EXISTS users_login ON users (login COLLATE NOCASE)")
db.commit()
KINGDOMS = {"lejyon", "ejder"}   # iki krallık (Bozkır Hanlığı kaldırıldı)
CLASSES = {"muhafiz", "akinci", "buyucu", "mistik", "fedai", "ruhban", "binici"}
ONLINE_SEC = 45
LAST_MSG = {}

class HTTPException(Exception):
    def __init__(self, code, detail):
        self.code, self.detail = code, detail


class Obj:
    def __init__(self, d, **defaults):
        for k, v in defaults.items():
            setattr(self, k, v)
        for k, v in (d or {}).items():
            setattr(self, k, v)


def hash_pw(pw: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 200_000).hex()


# Bu tablolara yazılan değişiklikler yalnızca sunucuda yaşar (oyuncunun cihazında kopyası yok): hemen yedeklenir.
# (Oyuncu kayıtları "saves" her cihazda da tutulur; sunucu geri dönerse cihazdaki yeni kayıt otomatik geri yüklenir.)
import re as _re
_KRITIK = _re.compile(r"^\s*(INSERT|UPDATE|DELETE|REPLACE)\b[^;]*?\b(users|mail|market|orders|order_offers|guilds|gmembers|gdon|kervan|yagma|gwar|gwp|kw_vote|kw_cand)\b", _re.I)


_SIK = _re.compile(r"^\s*UPDATE\s+users\s+SET\s+(last_seen|meta)\b", _re.I)   # her istekte/kayıtta olan sık güncellemeler (cihazda da var)


def q(sql, args=(), one=False, commit=False):
    with LOCK:
        cur = db.execute(sql, args)
        rows = cur.fetchall()
        if commit:
            db.commit()
    if commit and _KRITIK.match(sql) and not _SIK.match(sql):
        yedek.kick()
    return (rows[0] if rows else None) if one else rows


def auth(authorization: str | None):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Oturum gerekli")
    tok = authorization[7:]
    row = q("SELECT u.*, s.created AS s_created FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token = ?", (tok,), one=True)
    smin = kv_get("sess_min") or {}
    if row and float(row["s_created"] or 0) < float(smin.get(str(row["id"])) or 0):
        q("DELETE FROM sessions WHERE token = ?", (tok,), commit=True)
        hw_hedef(row["id"]) and hw_yakala(row["id"])
        row = None
    elif not row:
        # Sunucu yeniden başlarken yedekten açıldıysa son dakikalarda açılan oturumlar kaybolmuş olabilir:
        # imzalı oturum anahtarı doğrulanırsa oturum sessizce geri kurulur (oyuncu oyundan atılmaz).
        uid = sess_uid(tok)
        if uid and int(tok.split(".")[2]) < int(float(smin.get(str(uid)) or 0)):
            uid = 0
        if uid and not q("SELECT 1 FROM sess_rev WHERE token = ?", (tok,), one=True):
            row = q("SELECT * FROM users WHERE id = ?", (uid,), one=True)
            if row:
                q("INSERT OR IGNORE INTO sessions (token, user_id, created) VALUES (?, ?, ?)", (tok, uid, time.time()), commit=True)
                print("[oturum] %s: kayıp oturum imzadan geri kuruldu" % row["username"], flush=True)
    if not row:
        raise HTTPException(401, "Oturum süresi doldu, tekrar giriş yap")
    bl = sanc_left(row["id"], "ban")
    if bl:
        hw_hedef(row["id"]) and hw_yakala(row["id"])
        raise HTTPException(403, ban_text(bl))
    now = time.time()
    if now - NET_SEEN.get(row["id"], 0) > 300:
        NET_SEEN[row["id"]] = now
        try:
            net_note(row["id"])
        except Exception:
            pass
    q("UPDATE users SET last_seen = ? WHERE id = ?", (now, row["id"]), commit=True)
    return row


NET_SEEN = {}


def _sess_key():
    k = os.environ.get("ADMIN_KEY") or os.environ.get("GH_TOKEN") or ""
    return hmac.new(k.encode(), b"ejderhan-oturum-v1", hashlib.sha256).digest() if k else None


_SESS_KEY = _sess_key()


def sess_uid(tok):
    """İmzalı oturum anahtarı 'e1.<uid>.<zaman>.<rastgele>.<imza>' ise kullanıcı kimliğini verir (en çok 180 gün)."""
    if not _SESS_KEY or not isinstance(tok, str) or not tok.startswith("e1."):
        return 0
    p = tok.split(".")
    if len(p) != 5 or not p[1].isdigit() or not p[2].isdigit():
        return 0
    sig = hmac.new(_SESS_KEY, ".".join(p[:4]).encode(), hashlib.sha256).hexdigest()[:32]
    if not hmac.compare_digest(sig, p[4]) or time.time() - int(p[2]) > 180 * 86400:
        return 0
    return int(p[1])


def new_session(uid: int) -> str:
    if _SESS_KEY:
        body = "e1.%d.%d.%s" % (uid, int(time.time()), secrets.token_urlsafe(18).replace(".", "_"))
        tok = body + "." + hmac.new(_SESS_KEY, body.encode(), hashlib.sha256).hexdigest()[:32]
    else:
        tok = secrets.token_urlsafe(32)
    q("INSERT INTO sessions (token, user_id, created) VALUES (?, ?, ?)", (tok, uid, time.time()), commit=True)
    return tok




def health():
    st = dict(botlar.STAT)
    st["son_tur_once_sn"] = round(time.time() - st["son_tur"]) if st["son_tur"] else None
    st["cevrimici_liste"] = len(online_list())
    return {"ok": True, "t": time.time(), "yedek": yedek.status(), "bot": st, "google": google_on()}


FAILS = {}


RUH_MAXV = [[11], [9, 2.2], [9, 0.3], [2.6, 11], [2.6, 2.1], [2.1, 2.6], [1.8, 1.8], [5.5, 5.5]]   # istemcideki RUH_SH mitik değerleri

ESER_MAXV = {"silah": (3, 1), "kask": (2.5, 1), "zirh": (3, 0.8), "eldiven": (1, 3), "cizme": (0.6, 0.1), "kolye": (1, 2), "yuzuk": (0.6, 0.8), "kupe": (2, 2)}   # Eser I · Sıradan taban değerleri


REK_LV = 40   # Ekipman Ruhu: 40. seviyede açılır
REK_SL = {"kask", "zirh", "pantolon", "eldiven", "cizme", "kolye", "kupe", "bilezik", "yuzuk", "kemer", "silah", "kalkan"}
REK_SUBN = [0, 1, 1, 2, 3, 3, 4]   # nadirliğe göre ek stat sayısı
REK_XPMAX = 60000                  # İlahi 100 toplam XP'si ~41.640


def rek_ok(it):
    def q(v):
        return isinstance(v, (int, float)) and not isinstance(v, bool) and 0.79 <= v <= 1.21
    if not isinstance(it, dict) or it.get("sl") not in REK_SL or not isinstance(it.get("r"), int) or not 0 <= it["r"] <= 6:
        return False
    xp = it.get("xp", 0)
    if not isinstance(xp, (int, float)) or isinstance(xp, bool) or not 0 <= xp <= REK_XPMAX or not q(it.get("m")):
        return False
    sub = it.get("s") or []
    return isinstance(sub, list) and len(sub) <= REK_SUBN[it["r"]] and all(isinstance(x, list) and len(x) == 2 and isinstance(x[0], str) and q(x[1]) for x in sub)


def check_state(st):
    """İmkânsız değerleri reddeder."""
    def num(v, hi=10**12):
        return v is None or (isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= hi)
    mats, bag, eq = st.get("mats") or {}, st.get("bag") or [], st.get("eq") or {}
    ok = isinstance(mats, dict) and isinstance(bag, list) and isinstance(eq, dict)
    ok = ok and num(st.get("gold")) and num(st.get("gems"), 10**9) and num(st.get("level"), 80) and all(num(v, 10**8) for v in mats.values())
    for it in (bag + list(eq.values())) if ok else []:
        if it is not None:
            ok = ok and isinstance(it, dict) and num(it.get("plus"), 20) and num(it.get("tier"), 8) and num(it.get("rar"), 6)
    al2 = st.get("alloc2") or {}
    ok = ok and isinstance(al2, dict) and all(isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0 for v in al2.values())
    ok = ok and sum(al2.values() if isinstance(al2, dict) else [0]) <= 5 * max(0, int(st.get("level") or 1) - 1)
    ar = st.get("arena") or {}
    ok = ok and isinstance(ar, dict) and num(ar.get("pts"), 10**7)
    ruh = st.get("ruh") or {}   # Ruh Gücü: çanta en çok 150 top, 8 yuva, seviye en çok 80; taban değerler mitik değerin %20 fazlasını geçemez (seviye çarpanı istemcide)
    if ok and ruh:
        ok = isinstance(ruh, dict) and isinstance(ruh.get("bag") or [], list) and len(ruh.get("bag") or []) <= 150 and len(ruh.get("eq") or []) <= 8
        for b in (list(ruh.get("bag") or []) + [x for x in (ruh.get("eq") or []) if x]) if ok else []:
            ok = ok and isinstance(b, dict) and num(b.get("sh"), 7) and num(b.get("r"), 5) and num(b.get("lv") or 1, 80) and num(b.get("xp") or 0, 600) and isinstance(b.get("v"), list) and len(b["v"]) <= len(RUH_MAXV[min(7, int(b.get("sh") or 0))]) \
                and all(num(v, RUH_MAXV[int(b.get("sh") or 0)][i] * 1.2) for i, v in enumerate(b["v"]))
    rek = st.get("rek") or {}   # Ekipman Ruhu: yuva başına 1 eşya + bekleyen 1 craft sonucu
    if ok and rek:
        eqr = rek.get("eq") if isinstance(rek, dict) else None
        ok = isinstance(rek, dict) and isinstance(eqr or {}, dict) and all(k in REK_SL and (v is None or rek_ok(v)) for k, v in (eqr or {}).items()) \
            and (rek.get("pend") is None or rek_ok(rek.get("pend"))) and num(rek.get("pity") or 0, 1000)
    ms = st.get("ms") or {}   # Eserler: 8 yuva, seviye I–X (0–9), nadirlik 0–5; değerler X · Mitik tavanını geçemez
    if ok and ms:
        es = ms.get("eser") if isinstance(ms, dict) else None
        ok = isinstance(ms, dict) and isinstance(es or {}, dict) and all(k in ESER_MAXV for k in (es or {}))
        for k, e in ((es or {}).items() if ok else []):
            ok = ok and isinstance(e, dict) and num(e.get("t"), 9) and num(e.get("r"), 5) and isinstance(e.get("v"), list) and len(e["v"]) <= 2 \
                and all(num(v, ESER_MAXV[k][i] * 6 * 2.8 * 1.07) for i, v in enumerate(e["v"]))
    if not ok:
        try:   # hangi alan takıldı: sunucu kaydına yazılır
            bad = [k for k in ("gold", "gems", "level") if not num(st.get(k), 10**12 if k == "gold" else 10**9 if k == "gems" else 80)]
            bad += ["mats." + k for k, v in mats.items() if not num(v, 10**8)]
            bad += ["esya:%s" % {kk: it.get(kk) for kk in ("plus", "tier", "rar")} for it in bag + list(eq.values()) if it is not None and not (isinstance(it, dict) and num(it.get("plus"), 20) and num(it.get("tier"), 8) and num(it.get("rar"), 6))][:3]
            print("[check_state] alanlar:", bad[:8], "alloc2:", sum((st.get("alloc2") or {}).values()) if isinstance(st.get("alloc2"), dict) else "?", flush=True)
        except Exception:
            pass
        raise HTTPException(400, "Kayıt reddedildi: geçersiz değer")


# Güçlendirme Taşı (gt1..gt5) düşme tablosu: her seviye için (şans, en az, en çok)
GT_WB_TOP = [(0.5, 2, 4), (0.5, 1, 2), (0.125, 1, 1), (0.025, 1, 1), (0.005, 1, 1)]     # dünya bossu ilk 3 (%50)
GT_WB = [(0.5, 1, 3), (0.25, 1, 1), (0.06, 1, 1), (0.01, 1, 1), (0.002, 1, 1)]          # dünya bossu diğerleri (%50)
GT_DG_WIN = [(0.5, 1, 2), (0.175, 1, 1), (0.04, 1, 1), (0.0075, 1, 1), (0.0015, 1, 1)]  # grup zindanı zafer (%50)
GT_DG_LOSE = [(0.25, 1, 1), (0.025, 1, 1), (0, 0, 0), (0, 0, 0), (0, 0, 0)]             # grup zindanı yenilgi (%50)
GT_RAID = [(0.5, 2, 3), (0.5, 1, 2), (0.125, 1, 1), (0.025, 1, 1), (0.005, 1, 1)]       # lonca raidi zafer (%50)

# Yetenek Kitapları: her sınıfın yeteneklerini yükseltmek için kendi kitabı (kt_<sınıf>). Herkes için tüm sınıfların kitabı eşit şansla düşer.
KITAP_SINIF = ("muhafiz", "akinci", "buyucu", "mistik", "ruhban", "fedai", "binici")
KITAPLAR = tuple("kt_" + c for c in KITAP_SINIF)
KITAP_SANS = {"wb_top": 0.35, "wb": 0.15, "dg": 0.20, "raid": 0.40}   # yalnızca başarıda (dünya bossu her katılımda)


KITAP_FIYAT0 = 17_500   # (yeni ekonomi: 350.000 × %5) başlangıç önerilen pazar fiyatı (adet başı); satışlar oldukça ortalamaya göre kayar
MS_FIYAT0 = {"ms_ruh": 250, "ms_deri": 250, "ms_demir": 250, "ms_ay": 750, "ms_yun": 750, "ms_celik": 750}   # meslek malzemeleri: başlangıç önerilen adet fiyatı


def kitap_fiyat(mat):
    """Yetenek Kitabı için güncel önerilen adet fiyatı: son 14 günün satış ortalaması (son 40 satış).
    3 satıştan azsa başlangıç fiyatı (350.000) eksik satış sayısı kadar ortalamaya katılır; fiyat yükselirse ya da düşerse öneri de kayar."""
    now = time.time()
    since = max(now - 14 * 86400, float((kv_get("eko_ts") or 0)))   # pazar sıfırlamasından önceki (eski ekonomi) satışlar sayılmaz
    rows = q("SELECT price, n FROM market WHERE status = 'satildi' AND mat = ? AND sold_ts > ? ORDER BY sold_ts DESC LIMIT 40", (mat, since))
    up = [r["price"] / max(1, r["n"]) for r in rows if r["n"]]
    k = max(0, 3 - len(up))
    base, step = (MS_FIYAT0[mat], 100) if mat in MS_FIYAT0 else (KITAP_FIYAT0, 1000)
    return int(round((sum(up) + base * k) / max(1, len(up) + k) / step) * step)


def kitap_fiyatlar():
    return {k: kitap_fiyat(k) for k in KITAPLAR}


def kitap_roll(kind, mats=None):
    """Şansa göre rastgele bir sınıfın Yetenek Kitabı'nı mats sözlüğüne ekler."""
    mats = dict(mats or {})
    if R.random() < KITAP_SANS.get(kind, 0):
        k = R.choice(KITAPLAR)
        mats[k] = mats.get(k, 0) + 1
    return mats


# Kanat evrimi malzemeleri: Kanat Parçası (kp) ve evrim için Kanat Ruhu (kr). Dünya bossu ve lonca raidinden düşer.
KANAT_DROP = {"wb_top": ((18, 30), 0.02), "wb": ((8, 15), 0.004), "raid": ((25, 40), 0.03), "raid_kayip": ((4, 8), 0.0)}


# Astroloji malzemesi: Yıldız Parçası (ys). Aynı kaynaklardan, Kanat Parçası'ndan çok daha az düşer.
ASTRO_DROP = {"wb_top": (3, 6), "wb": (1, 3), "raid": (5, 9), "raid_kayip": (1, 2)}


# Matkap: ekipmana taş yuvası açar. Dünya bossu, grup zindanı ve lonca raidinden düşük şansla düşer.
MATKAP_DROP = {"wb_top": 0.12, "wb": 0.03, "raid": 0.10, "raid_kayip": 0.0, "dg": 0.05}


def matkap_roll(kind, mats=None):
    mats = dict(mats or {})
    if R.random() < MATKAP_DROP.get(kind, 0):
        mats["matkap"] = mats.get("matkap", 0) + 1
    return mats


def kanat_roll(kind, mats=None):
    mats = matkap_roll(kind, mats)
    (lo, hi), kr = KANAT_DROP[kind]
    mats["kp"] = mats.get("kp", 0) + R.randint(lo, hi)
    if R.random() < kr:
        mats["kr"] = mats.get("kr", 0) + 1
    a, b = ASTRO_DROP[kind]
    mats["ys"] = mats.get("ys", 0) + R.randint(a, b)
    return mats


def gt_roll(tbl, mats=None):
    """Taş düşmelerini mats sözlüğüne ekler (yoksa yeni sözlük)."""
    mats = dict(mats or {})
    for i, (p, lo, hi) in enumerate(tbl):
        if p and R.random() < p:
            k = "gt%d" % (i + 1)
            mats[k] = mats.get(k, 0) + R.randint(lo, hi)
    return mats


# ================= HİLE KORUMASI =================
# Oyun mantığı tarayıcıda çalıştığı için sunucu her kaydı bir önceki kayıtla karşılaştırır: geçen süreye ve
# sunucunun verdiği ödüllere (posta) göre mümkün olmayan artışlar (altın, elmas, seviye, taş, eşya, arena puanı)
# ve imkânsız eşyalar (efsun değeri, yükseltme, nadirlik) reddedilir; oyuncu sunucudaki son kayda döner.
# PvP'de kullanılan statlar seviyeye göre ulaşılabilecek en yüksek değerle sınırlanır.
GUARD_ON = os.environ.get("GUARD_OFF") != "1"
EFS_NEW = {"st_str": (3, .6), "st_vit": (3, .6), "st_agi": (3, .6), "st_int": (3, .6), "st_wis": (3, .6), "atk": (14, 1.1), "hp": (100, 1.1), "def": (12, 1.1),
           "crit": (3, 0), "ls": (1.5, 0), "dodge": (2.5, 0), "aspd": (8, .3), "resF": (7, .6), "resL": (7, .6), "resP": (7, .6), "resM": (7, .6), "resC": (7, .6)}
EFS_MAX = {"atkP": 8, "pdmg": 8, "mdmg": 8, "hpP": 9, "defP": 9, "crit": 4, "critD": 15, "block": 3, "ls": 3, "dodge": 3, "red": 3, "pen": 6, "mcrit": 4, "healP": 10, "regen": 0.8, "critRes": 6, "ccres": 9, "sumP": 10, "sumH": 10, "expP": 8, "goldP": 10}
TIER_ILVL = [1, 10, 20, 30, 40, 50, 60, 70, 80]
GT_RATE = {"gt1": (30, 400), "gt2": (12, 120), "gt3": (5, 30), "gt4": (2, 8), "gt5": (1, 3)}   # (taban, saatlik)
# seviyeye göre en iyi ekipmanla ulaşılabilecek statlar (oyunun kendi hesabıyla ölçüldü), üstüne pay bırakılır
CAP_L = [1, 5, 10, 20, 30, 40, 50, 60, 70, 80]
CAP_T = {"hp": [14748, 15539, 24948, 38588, 51031, 65656, 82970, 100241, 116658, 120958],
         "atk": [2573, 2656, 4528, 6635, 8829, 11043, 13913, 17234, 20444, 20797],
         "def": [1301, 1323, 2092, 3032, 4021, 5093, 6418, 7568, 8721, 8712],
         "p": [12722, 13049, 21124, 30739, 40802, 51246, 63855, 77924, 91024, 93033]}
CAP_MARGIN = 10.5


def stat_cap(k, L):
    L = max(1, min(80, int(L or 1)))
    t = CAP_T[k]
    for i in range(len(CAP_L) - 1):
        if CAP_L[i] <= L <= CAP_L[i + 1]:
            f = (L - CAP_L[i]) / (CAP_L[i + 1] - CAP_L[i])
            return int((t[i] + (t[i + 1] - t[i]) * f) * CAP_MARGIN)
    return int(t[-1] * CAP_MARGIN)


# Rütbe sistemi: savaş puanı (sp) kazanılır, rütbe atlarken onur harcanır
RT_SP_ARENA = 5          # arena zaferi (istemci)
RT_SP_PK = 8             # Karanlık Orman'da (PK) bir oyuncuyu kesmek
RT_SP_GWAR = 15          # lonca savaşında kazanılan her saldırı
RT_SP_GWAR_WIN = 40      # lonca savaşını kazanan ve saldırı yapan üye
RT_SP_KW, RT_SP_KW_WIN = 60, 120   # krallık savaşına katılım / zafer
RT_MAX = 30
RT_SP = [0] + [int(25 * (r - 1) ** 1.9 + 0.5) for r in range(1, RT_MAX + 1)]   # RT_SP[r]: r. rütbe için toplam savaş puanı
RT_ONUR = [0] + [0 if r == 1 else 100 + 60 * r for r in range(1, RT_MAX + 1)]   # r. rütbeye çıkmanın onur bedeli


def rt_guard(old, new, om, nm, gm):
    """Rütbe yalnızca yeterli savaş puanı varken ve onur harcanarak yükselir."""
    ro = (old.get("rutbe") or {}) if isinstance(old.get("rutbe"), dict) else {}
    rn = (new.get("rutbe") or {}) if isinstance(new.get("rutbe"), dict) else {}
    a, b = int(ro.get("r") or 1), int(rn.get("r") or 1)
    if b < 1 or b > RT_MAX:
        return "rütbe"
    if b <= a:
        return None
    if int(nm.get("sp") or 0) < RT_SP[b]:
        return "rütbe puanı"
    need = sum(RT_ONUR[k] for k in range(a + 1, b + 1))
    spent = int(om.get("onur") or 0) + int(gm.get("onur") or 0) - int(nm.get("onur") or 0)
    if spent < need - 200:   # aynı kayıtta arenadan gelen az miktar onur payı
        return "rütbe onur"
    return None


TL_ID = re.compile(r"^b[0-5][kx]\d{1,2}$")
TL_X_COST, TL_MAXLV = 5, 5


def tl_spent(st):
    """Talent ağacında harcanan puan: normal düğüm her kademe 1 puan (en çok 5), özel düğüm 5 puan. Geçersizse None."""
    tl = st.get("tl")
    if tl is None:
        return 0
    if not isinstance(tl, dict) or not isinstance(tl.get("n", {}), dict) or len(tl.get("n") or {}) > 120:
        return None
    tot = 0
    for k, v in (tl.get("n") or {}).items():
        if not TL_ID.match(str(k)) or not isinstance(v, (int, float)) or v < 0:
            return None
        if "x" in k:
            if v > 1:
                return None
            tot += TL_X_COST * int(v)
        else:
            if v > TL_MAXLV:
                return None
            tot += int(v)
    return tot


def tl_guard(old, new, om, nm, L):
    """Talent: seviye başına 1 puan; harcanan puan seviyeyi aşamaz. Düğüm geri alınması yalnızca Talent Sıfırlama Parşömeni ile."""
    sn = tl_spent(new)
    if sn is None:
        return "talent"
    if sn > max(1, L):
        return "talent puanı"
    on_ = ((old.get("tl") or {}).get("n") or {}) if isinstance(old.get("tl"), dict) else {}
    nn = ((new.get("tl") or {}).get("n") or {}) if isinstance(new.get("tl"), dict) else {}
    if any(int(nn.get(k) or 0) < int(v or 0) for k, v in on_.items() if isinstance(v, (int, float))):
        if int(om.get("tlsifir") or 0) - int(nm.get("tlsifir") or 0) < 1:
            return "talent sıfırlama"
    return None


def grant_add(uid, rew):
    """Sunucunun oyuncuya verdiği ödüller (posta) bir sonraki kayıtta artış payı olarak sayılır."""
    if not rew:
        return
    g = json.loads(kv_get("grant:%d" % uid) or "{}")
    for k in ("gold", "gems", "exp"):
        if rew.get(k):
            g[k] = g.get(k, 0) + int(rew.get(k) or 0)
    for k, v in (rew.get("mats") or {}).items():
        g.setdefault("mats", {})[k] = g.get("mats", {}).get(k, 0) + int(v or 0)
    for k in ("sus", "toz"):   # bu ikisi postada üst düzeyde gelir, istemcide mats içine yazılır
        if rew.get(k):
            g.setdefault("mats", {})[k] = g.get("mats", {}).get(k, 0) + int(rew.get(k) or 0)
    for k, v in (rew.get("mh") or {}).items():   # Ejder Mührü: {"1": adet, "2": adet, "3": adet}
        g.setdefault("mh", {})[str(k)] = g.get("mh", {}).get(str(k), 0) + int(v or 0)
    n = len(rew.get("items") or []) + len(rew.get("xitems") or []) + (1 if rew.get("item") else 0)
    if n:
        g["items"] = g.get("items", 0) + n
    for x in rew.get("xitems") or []:   # posta ile geri dönen eşya (iptal edilen ilan vb.) yeniden kayda girebilir
        if isinstance(x, dict) and x.get("id") is not None:
            q("DELETE FROM item_gone WHERE user_id = ? AND item_id = ?", (uid, str(x.get("id"))), commit=True)
    g["t"] = time.time()
    kv_set("grant:%d" % uid, json.dumps(g))


def grant_use(uid, old, new, old_ts):
    """Kayıt kabul edildi: postadan gelen izinden yalnızca bu kayıtta gerçekten kullanılan kısım düşülür.
    (Ödülü içermeyen bir kayıt — ör. ödül alınırken araya giren otomatik kayıt — izni silmez.) İzin 24 saatte sona erer."""
    raw = kv_get("grant:%d" % uid)
    if not raw or raw == "{}":
        return
    g = json.loads(raw)
    if not old or time.time() - (g.get("t") or 0) > 24 * 3600:
        kv_set("grant:%d" % uid, "{}")
        kv_set("mclaim:%d" % uid, "[]")
        return
    hrs = min(max(0.0, time.time() - (old_ts or time.time())), 48 * 3600) / 3600 + 0.05
    d = lambda k: (new.get(k) or 0) - (old.get(k) or 0)
    if g.get("gems"):
        g["gems"] = max(0, g["gems"] - max(0, d("gems") - (120 + hrs * 400)))
    if g.get("gold"):
        g["gold"] = max(0, g["gold"] - max(0, d("gold") - (300000 + hrs * 500000)))
    om, nm = old.get("mats") or {}, new.get("mats") or {}
    for k, v in list((g.get("mats") or {}).items()):
        base, rate = GT_RATE.get(k, (3000, 4000))
        inc = (nm.get(k) or 0) - (om.get(k) or 0)
        g["mats"][k] = max(0, v - max(0, inc - (base + hrs * rate)))
    if g.get("exp") and int(new.get("level") or 1) > int(old.get("level") or 1):
        g["exp"] = 0
    if g.get("items"):
        oid = {str(x.get("id")) for x in list(old.get("bag") or []) + list((old.get("eq") or {}).values()) if isinstance(x, dict)}
        nn = sum(1 for x in list(new.get("bag") or []) + list((new.get("eq") or {}).values()) if isinstance(x, dict) and str(x.get("id")) not in oid)
        g["items"] = max(0, g["items"] - max(0, nn - (60 + hrs * 400)))
    if g.get("mh"):
        o_, n_ = mh_counts(old), mh_counts(new)
        g["mh"] = {k: v - max(0, n_[int(k)] - o_[int(k)]) for k, v in g["mh"].items() if k in ("1", "2", "3")}
        g["mh"] = {k: v for k, v in g["mh"].items() if v > 0}
    g["mats"] = {k: v for k, v in (g.get("mats") or {}).items() if v > 0}
    left = any(g.get(k) for k in ("gold", "gems", "exp", "items")) or g["mats"] or g.get("mh")
    kv_set("grant:%d" % uid, json.dumps(g) if left else "{}")
    if not left:
        kv_set("mclaim:%d" % uid, "[]")


def item_ok(it, L):
    """Eşya oyunun üretebileceği sınırlarda mı?"""
    if not isinstance(it, dict):
        return "eşya biçimi"
    tier, rar, plus = int(it.get("tier") or 0), int(it.get("rar") or 0), int(it.get("plus") or 0)
    if not (0 <= tier <= 8 and 0 <= rar <= 6 and 0 <= plus <= 15) or (rar == 6 and tier != 8):
        return "eşya değeri"
    efs = it.get("efs") or []
    if not isinstance(efs, list) or len(efs) > 6:
        return "efsun sayısı"
    scale = 1 + tier * 0.15 + rar * 0.08
    for e in efs:
        if not isinstance(e, dict) or (e.get("k") not in EFS_MAX and e.get("k") not in EFS_NEW):
            return "efsun türü"
        v = e.get("v")
        if e["k"] in EFS_NEW:
            mx, g = EFS_NEW[e["k"]]
            lim = mx * (1 + tier * g) * (1 + rar * 0.12) * 1.05 + 1
        else:
            lim = EFS_MAX[e["k"]] * scale * 1.05 + 1
        if not isinstance(v, (int, float)) or isinstance(v, bool) or v < 0 or v > lim:
            return "efsun değeri"
    so = it.get("sockets")
    smax = 4 if rar == 6 else 3     # İlahi: 1 ekstra taş yuvası
    if so is not None and (not isinstance(so, (int, float)) or so > smax):
        return "yuva sayısı"
    op = it.get("so")   # matkapla açılmış yuva sayısı
    if op is not None and (not isinstance(op, (int, float)) or isinstance(op, bool) or op < 0 or op > smax):
        return "açık yuva"
    if len(it.get("stones") or []) > smax:
        return "inci"
    return None


def guard_save(uid, old, new, old_ts):
    """Kaydı bir öncekiyle karşılaştırır; imkânsız bir artış varsa sebebini döndürür (yoksa None)."""
    now = time.time()
    L = int(new.get("level") or 1)
    # yalnızca yeni ya da değişmiş eşyalar denetlenir (eski kayıtlardaki eşyalar olduğu gibi kabul edilir)
    seen = {}
    for x in (list(old.get("bag") or []) + list((old.get("eq") or {}).values()) + list(old.get("store") or [])) if old else []:
        if isinstance(x, dict):
            seen[str(x.get("id"))] = json.dumps([x.get("tier"), x.get("rar"), x.get("plus"), x.get("efs"), x.get("sockets")], sort_keys=True)
    if isinstance(new.get("store"), list) and len(new["store"]) > 20:   # Sandık Deposu: en çok 20 eşya
        return "depo"
    for it in list(new.get("bag") or []) + list((new.get("eq") or {}).values()) + list(new.get("store") or []):
        if it is None:
            continue
        if isinstance(it, dict) and seen.get(str(it.get("id"))) == json.dumps([it.get("tier"), it.get("rar"), it.get("plus"), it.get("efs"), it.get("sockets")], sort_keys=True):
            continue
        why = item_ok(it, L)
        if why:
            return why
    for k, v in (new.get("slp") or {}).items():
        if not isinstance(v, (int, float)) or v < 0 or (v > 10 and v != ((old or {}).get("slp") or {}).get(k)):
            return "yükseltme seviyesi"
    if old is None:   # ilk kayıt: yeni başlayan bir kahraman olmalı
        if L > 5 or (new.get("gold") or 0) > 50000 or (new.get("gems") or 0) > 600:
            return "yeni hesapta yüksek değer"
        return None
    g = json.loads(kv_get("grant:%d" % uid) or "{}")
    oL = int(old.get("level") or 1)
    d = lambda k: (new.get(k) or 0) - (old.get(k) or 0)
    # Yalnızca hiçbir oyun yoluyla mümkün olmayan UÇ değerler reddedilir. Kamp, pazar satışı, posta ödülü gibi büyük ama
    # meşru kazançlar kabul edilir; olağan dışı kazançlar kayda engel olmaz, arka planda (denetim_tick) incelenir.
    if d("gems") > HARD_LIM["gems"] + g.get("gems", 0) + max(0, -d("gold")) / 1500:
        return "elmas artışı: +%d" % d("gems")
    if d("gold") > HARD_LIM["gold"] + g.get("gold", 0) + max(0, -d("gems")) * 1000:
        return "altın artışı: +%d" % d("gold")
    if L - oL > HARD_LIM["level"]:
        return "seviye artışı: +%d" % (L - oL)
    om, nm, gm = old.get("mats") or {}, new.get("mats") or {}, g.get("mats") or {}
    for k, v in nm.items():
        inc = (v or 0) - (om.get(k) or 0)
        if inc > HARD_MAT.get(k, HARD_LIM["mat"]) + gm.get(k, 0):
            return "malzeme artışı: %s +%d" % (k, inc)
    # Kardeşlik: Kan Bağı öğesi (500 elmas, bağ kurulunca harcanır) ve Kardeşlik Muskası (1000 elmas, yalnızca bağ varken alınır)
    if old:
        spent = (old.get("gems") or 0) + g.get("gems", 0) - (new.get("gems") or 0)
        nkb = int(new.get("kanbag") or 0) if isinstance(new.get("kanbag"), (int, float)) else 0
        okb = int(old.get("kanbag") or 0) if isinstance(old.get("kanbag"), (int, float)) else 0
        need = max(0, nkb - okb) * KANBAG_FIYAT
        if new.get("muska") and not old.get("muska"):
            if not kb_of(uid):
                return "muska"
            need += MUSKA_FIYAT
        if need and spent < need - 1:
            return "kardeşlik"
    why = mh_guard(old, new, g) or rt_guard(old, new, om, nm, gm) or tl_guard(old, new, om, nm, L)
    if why:
        return why
    why = evk_guard(old, new, om, nm, gm, L) or as_guard(old, new, om, nm, gm, L) or peri_guard(old, new, om, nm, gm, old.get("gems"), new.get("gems"), g.get("gems", 0), L)
    if why:
        return why
    # Yetenek seviyeleri yalnızca Yetenek Kitabı harcanarak artar: artan seviye sayısı harcanan kitaptan fazla olamaz
    try:
        olv = ((old.get("sk") or {}).get("lv") or {}) if isinstance(old.get("sk"), dict) else {}
        nlv = ((new.get("sk") or {}).get("lv") or {}) if isinstance(new.get("sk"), dict) else {}
        up = sum(max(0, int(v or 0) - int(olv.get(k) or 1 if olv.get(k) is not None else 1)) for k, v in nlv.items() if isinstance(v, (int, float)))
        kb = lambda mm: sum(int(mm.get(k) or 0) for k in mm if str(k).startswith("kt_"))
        can = kb(om) + sum(int(v or 0) for k, v in gm.items() if str(k).startswith("kt_")) + 40 - kb(nm)
        if old.get("sk") is not None and up > max(0, can):
            return "yetenek seviyesi artışı: +%d" % up
    except Exception:
        pass
    oid = set(seen)
    nid = [x for x in list(new.get("bag") or []) + list((new.get("eq") or {}).values()) + list(new.get("store") or []) if isinstance(x, dict)]
    if sum(1 for x in nid if str(x.get("id")) not in oid) > HARD_LIM["items"] + g.get("items", 0):
        return "eşya artışı"
    oslp, nslp = old.get("slp") or {}, new.get("slp") or {}
    for k, v in nslp.items():
        if (v or 0) - (oslp.get(k) or 0) > 10:
            return "yükseltme artışı"
    oa, na = (old.get("arena") or {}).get("pts") or 0, (new.get("arena") or {}).get("pts") or 0
    if na - oa > HARD_LIM["arena"]:
        return "arena puanı artışı"
    return None


# Tek kayıtta kesin reddedilen uç sınırlar (posta/pazar ödülleri ve altın-elmas takası bunlara ayrıca eklenir).
HARD_LIM = {"gems": 50000, "gold": 1_000_000_000, "level": 40, "mat": 500000, "items": 3000, "arena": 20000}
HARD_MAT = {"gt5": 3000, "gt4": 8000, "gt3": 20000, "sp": 50, **{"kt_" + c: 40 for c in ("muhafiz", "akinci", "buyucu", "mistik", "ruhban", "fedai", "binici")}}
# Arka plan denetimi: 24 saatte (posta/pazar ödülleri düşüldükten sonra) bunların üstündeki kazanç incelemeye alınır.
DENETIM_24S = {"gems": 6000, "gold": 150_000_000, "level": 30, "gt5": 40, "gt4": 120}


def save_audit(uid, old, new, used):
    """Kabul edilen kaydın kazançları (posta/pazar ödülünden gelen kısım ayrı) arka plan denetimi için yazılır."""
    if not old:
        return
    d = {}
    for k in ("gold", "gems"):
        v = (new.get(k) or 0) - (old.get(k) or 0)
        if v > 0:
            d[k] = v
    lv = int(new.get("level") or 1) - int(old.get("level") or 1)
    if lv > 0:
        d["level"] = lv
    om, nm = old.get("mats") or {}, new.get("mats") or {}
    for k in ("gt4", "gt5"):
        v = (nm.get(k) or 0) - (om.get(k) or 0)
        if v > 0:
            d[k] = v
    if not d:
        return
    if used:
        d["g"] = used
    q("INSERT INTO slog (user_id, ts, d) VALUES (?, ?, ?)", (uid, time.time(), json.dumps(d)), commit=True)


def admin_incele(qs):
    """Hile şüphesi listesi (yalnızca Render'da ADMIN_KEY tanımlıysa ve ?key= doğruysa)."""
    key = os.environ.get("ADMIN_KEY", "")
    got = (qs.get("key") or [""])[0] if isinstance(qs, dict) else ""
    if not key or not secrets.compare_digest(str(got), key):
        raise HTTPException(404, "Bulunamadı")
    rows = q("SELECT f.ts, f.what, u.username FROM flags f LEFT JOIN users u ON u.id = f.user_id ORDER BY f.ts DESC LIMIT 300")
    return {"kayit": [{"zaman": time.strftime("%Y-%m-%d %H:%M", time.gmtime(r["ts"] + 3 * 3600)), "oyuncu": r["username"], "neden": r["what"]} for r in rows]}


def denetim_tick(now):
    """10 dakikada bir: son 24 saatte olağan dışı kazanç yapan oyuncular 'İNCELE' olarak işaretlenir (kayıtları engellenmez)."""
    last = float(kv_get("denetim_t") or 0)
    if now - last < 600:
        return
    kv_set("denetim_t", str(now))
    q("DELETE FROM slog WHERE ts < ?", (now - 3 * 86400,), commit=True)
    tot = {}
    for r in q("SELECT user_id, d FROM slog WHERE ts >= ?", (now - 86400,)):
        x = json.loads(r["d"])
        t = tot.setdefault(r["user_id"], {})
        gu = x.get("g") or {}
        for k, v in x.items():
            if k == "g":
                continue
            t[k] = t.get(k, 0) + v - (gu.get("mats", {}).get(k, 0) if k.startswith("gt") else gu.get(k, 0))
    day = ist_day(now)
    for uid, t in tot.items():
        over = ["%s +%s" % (k, fnum(int(v))) for k, v in t.items() if k in DENETIM_24S and v > DENETIM_24S[k]]
        if not over:
            continue
        key = "denetim:%d:%s" % (uid, day)
        if kv_get(key):
            continue
        kv_set(key, "1")
        q("INSERT INTO flags (user_id, ts, what) VALUES (?, ?, ?)", (uid, now, "İNCELE (24 saat): " + ", ".join(over)), commit=True)
        print("[denetim] incelenecek oyuncu", uid, over, flush=True)


def flag_jump(uid, old, new):
    """Şüpheli sıçramaları engellemeden kaydeder (inceleme için)."""
    for k, lim in (("gold", 5_000_000), ("gems", 3000), ("level", 10)):
        d = (new.get(k) or 0) - (old.get(k) or 0)
        if d > lim:
            q("INSERT INTO flags (user_id, ts, what) VALUES (?, ?, ?)", (uid, time.time(), "%s +%d" % (k, d)), commit=True)


def take(uid, gold=0, item=None, mat=None, n=0, no_stone=False):
    """Sunucudaki kayıttan altın/eşya/malzeme düşer. Yoksa işlemi reddeder. rev değişmez."""
    with LOCK:
        r = db.execute("SELECT state FROM saves WHERE user_id = ?", (uid,)).fetchone()
        st = json.loads(r["state"]) if r else {}
        found = None
        if gold:
            if (st.get("gold") or 0) < gold:
                raise HTTPException(400, "Yetersiz altın")
            st["gold"] -= gold
        if item is not None:
            bag = st.get("bag") or []
            i = next((i for i, x in enumerate(bag) if x and str(x.get("id")) == str(item.get("id"))), None)
            if i is None:
                raise HTTPException(400, "Bu eşya çantanda yok")
            if no_stone and any(bag[i].get("stones") or []):
                raise HTTPException(400, "Üzerinde inci bulunan ekipmanlar pazara konamaz. Önce incileri sök.")
            found = bag.pop(i)
            db.execute("INSERT OR IGNORE INTO item_gone (user_id, item_id, ts) VALUES (?, ?, ?)", (uid, str(found.get("id")), time.time()))
        if mat:
            if ((st.get("mats") or {}).get(mat) or 0) < n:
                raise HTTPException(400, "Yetersiz malzeme")
            st["mats"][mat] -= n
        # sürüm ilerler: istemcinin elindeki eski kayıt (düşülen altın/eşya/malzeme hâlâ içinde) artık sunucuya yazılamaz
        db.execute("UPDATE saves SET state = ?, rev = rev + 1, updated = ? WHERE user_id = ?", (json.dumps(st, ensure_ascii=False, separators=(",", ":")), time.time(), uid))
        db.commit()
    return found


# ===================== Google ile giriş =====================
# Render ortam değişkenleri: GOOGLE_CLIENT_ID ve GOOGLE_CLIENT_SECRET (Google Cloud > OAuth istemcisi, "Web uygulaması").
# Yönlendirme adresi: <sunucu adresi>/api/google/donus . Oyun itch.io çerçevesinde çalıştığı için giriş ayrı bir
# pencerede yapılır; oyun sonucu /api/google/sonuc ile tek kullanımlık bir anahtarla (n) alır.
class RawResp:
    def __init__(self, code, ctype, body, headers=None):
        self.code, self.ctype, self.body, self.headers = code, ctype, body, headers


G_PEND = {}   # n -> {"t": zaman, "st": "bekle|tamam|isim|hata", ...}
G_RE = re.compile(r"^[A-Za-z0-9_-]{16,64}$")


def google_on():
    return bool(os.environ.get("GOOGLE_CLIENT_ID") and os.environ.get("GOOGLE_CLIENT_SECRET"))


def _g_base():
    return (os.environ.get("RENDER_EXTERNAL_URL") or os.environ.get("PUBLIC_URL") or "http://localhost:8000").rstrip("/")


def _g_clean():
    now = time.time()
    for k in [k for k, v in G_PEND.items() if now - v["t"] > 900]:
        G_PEND.pop(k, None)


def _g_page(title, msg, ok=True):
    col = "#7ee08a" if ok else "#ff7a6e"
    html = ("<!doctype html><html lang=tr><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
            "<title>Ejderhan · Google ile giriş</title></head><body style='margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;"
            "background:#0b090c;color:#e8dcc8;font:16px/1.5 system-ui,sans-serif;text-align:center'><div style='max-width:360px;padding:28px'>"
            "<div style='font:700 26px Georgia,serif;color:#ffcf7a;letter-spacing:3px'>EJDERHAN</div>"
            "<h2 style='color:%s;margin:18px 0 8px'>%s</h2><p style='opacity:.85'>%s</p>"
            "<p style='opacity:.6;font-size:13px'>Bu pencere birazdan kendiliğinden kapanır. Kapanmazsa kapatıp oyuna dönebilirsin.</p></div>"
            "<script>setTimeout(function(){try{window.close()}catch(e){}},%d)</script></body></html>") % (col, title, msg, 1800 if ok else 6000)
    return RawResp(200, "text/html; charset=utf-8", html)


GAME_ORIGINS = [x.strip() for x in (os.environ.get("GAME_ORIGINS") or "https://ejderhan.pages.dev").split(",") if x.strip()]


def _g_kod_page(n, k):
    """Giriş kodu yalnızca bu pencerede görünür; oyunu açan pencere kendi sitesindeyse kod ona otomatik iletilir.
    Başkasının gönderdiği bir bağlantıyla giriş yapılsa bile kod o kişiye gitmez (hesap ele geçirilemez)."""
    og = json.dumps(GAME_ORIGINS)
    html = ("<!doctype html><html lang=tr><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
            "<title>Ejderhan · Google ile giriş</title></head><body style='margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;"
            "background:#0b090c;color:#e8dcc8;font:16px/1.5 system-ui,sans-serif;text-align:center'><div style='max-width:380px;padding:26px'>"
            "<div style='font:700 26px Georgia,serif;color:#ffcf7a;letter-spacing:3px'>EJDERHAN</div>"
            "<h2 style='color:#7ee08a;margin:16px 0 6px'>Google doğrulandı</h2><p style='opacity:.85;margin:0 0 10px'>Oyundaki kutuya bu kodu yaz:</p>"
            "<div style='font:700 38px ui-monospace,monospace;letter-spacing:8px;color:#ffe3a0;background:#1a1410;border:1px solid #6b5230;border-radius:12px;padding:10px 0'>%s</div>"
            "<p style='color:#ff9a8a;font-size:14px;margin-top:14px'><b>Bu kodu kimseyle paylaşma.</b> Girişi sen başlatmadıysan (biri sana bağlantı gönderdiyse) bu pencereyi kapat. "
            "Yöneticiler asla şifre ya da kod istemez.</p></div>"
            "<script>try{var o=window.opener,d={ejg:%s,k:%s};if(o){%s.forEach(function(x){try{o.postMessage(d,x)}catch(e){}})}}catch(e){}</script></body></html>"
            ) % (k, json.dumps(n), json.dumps(k), og)
    return RawResp(200, "text/html; charset=utf-8", html)


def _g_kod_ok(p, k, n):
    if not p.get("k"):
        return False
    if hmac.compare_digest(str(k or ""), p["k"]):
        p["kok"] = 1
        return True
    if k:
        p["kt"] = p.get("kt", 0) + 1
        if p["kt"] >= 5:
            G_PEND.pop(n, None)
            raise HTTPException(400, "Kod 5 kez hatalı girildi, Google girişini baştan başlat")
    return False


def google_basla(qs):
    _g_clean()
    n = (qs.get("n") or [""])[0]
    if not google_on():
        return _g_page("Google girişi kapalı", "Sunucuda Google girişi henüz ayarlanmadı.", False)
    if not G_RE.match(n):
        return _g_page("Geçersiz istek", "Oyundan tekrar dene.", False)
    if len(G_PEND) > 5000:
        return _g_page("Yoğunluk", "Biraz sonra tekrar dene.", False)
    G_PEND[n] = {"t": time.time(), "st": "bekle", **({"bag": 1} if (qs.get("bag") or [""])[0] == "1" else {})}
    from urllib.parse import urlencode
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode({
        "client_id": os.environ["GOOGLE_CLIENT_ID"], "redirect_uri": _g_base() + "/api/google/donus",
        "response_type": "code", "scope": "openid email profile", "state": n, "prompt": "select_account"})
    return RawResp(302, "text/plain; charset=utf-8", "", {"Location": url})


def _g_exchange(code):
    """Yetki kodunu Google'dan kimlik bilgisine çevirir. Yanıt doğrudan Google'dan (TLS) geldiği için kimlik jetonu güvenilirdir."""
    import urllib.request, urllib.parse, base64
    data = urllib.parse.urlencode({"code": code, "client_id": os.environ["GOOGLE_CLIENT_ID"], "client_secret": os.environ["GOOGLE_CLIENT_SECRET"],
                                   "redirect_uri": _g_base() + "/api/google/donus", "grant_type": "authorization_code"}).encode()
    req = urllib.request.Request("https://oauth2.googleapis.com/token", data=data, headers={"Content-Type": "application/x-www-form-urlencoded"})
    j = json.loads(urllib.request.urlopen(req, timeout=15).read())
    p = j["id_token"].split(".")[1]
    info = json.loads(base64.urlsafe_b64decode(p + "=" * (-len(p) % 4)))
    if info.get("aud") != os.environ["GOOGLE_CLIENT_ID"] or info.get("iss") not in ("https://accounts.google.com", "accounts.google.com"):
        raise ValueError("aud/iss")
    if float(info.get("exp") or 0) < time.time() - 60:
        raise ValueError("exp")
    return str(info["sub"]), str(info.get("email") or "")[:120]


def google_donus(qs):
    n = (qs.get("state") or [""])[0]
    p = G_PEND.get(n)
    if not p or p["st"] != "bekle":
        return _g_page("Süre doldu", "Giriş isteğinin süresi doldu. Oyundan tekrar dene.", False)
    if qs.get("error") or not qs.get("code"):
        p.update(st="hata", msg="Google girişi iptal edildi")
        return _g_page("Giriş iptal edildi", "Oyuna dönüp tekrar deneyebilirsin.", False)
    try:
        sub, email = _g_exchange(qs["code"][0])
    except Exception as e:  # noqa
        print("[google] doğrulama hatası:", repr(e)[:200], flush=True)
        p.update(st="hata", msg="Google doğrulaması başarısız oldu")
        return _g_page("Doğrulama başarısız", "Oyuna dönüp tekrar dene.", False)
    k = "%06d" % secrets.randbelow(10 ** 6)
    p.update(st="google", sub=sub, email=email, t=time.time(), k=k, kt=0)
    return _g_kod_page(n, k)


def google_sonuc(qs):
    """Oyun bekleme sırasında bunu yoklar. Google hesabı bağlıysa oturum açılır; değilse isim seçmesi istenir."""
    n = (qs.get("n") or [""])[0]
    p = G_PEND.get(n)
    if not p:
        return {"st": "yok"}
    if p["st"] in ("bekle",):
        return {"st": "bekle"}
    if p["st"] == "hata":
        G_PEND.pop(n, None)
        return {"st": "hata", "msg": p.get("msg") or "Google girişi başarısız"}
    if p.get("bag"):            # hesap bağlama akışı: sonucu /api/google/bagla alır
        return {"st": "bagla"}
    if not p.get("kok") and not _g_kod_ok(p, (qs.get("k") or [""])[0], n):
        return {"st": "kod"}
    link = q("SELECT user_id FROM google_link WHERE sub = ?", (p["sub"],), one=True)
    row = link and q("SELECT * FROM users WHERE id = ?", (link["user_id"],), one=True)
    if row:
        G_PEND.pop(n, None)
        return {"st": "tamam", **login_row(row)}
    p["st"] = "isim"
    return {"st": "isim", "email": p.get("email", "")}


def google_kayit(c):
    """Google hesabı ilk kez geliyorsa yeni oyuncu hesabı açar (şifre rastgele; giriş Google ile yapılır)."""
    p = G_PEND.get(c.n)
    if not p or p["st"] != "isim" or p.get("bag") or not p.get("kok"):
        raise HTTPException(400, "Google girişinin süresi doldu, tekrar dene")
    if q("SELECT 1 FROM google_link WHERE sub = ?", (p["sub"],), one=True):
        raise HTTPException(409, "Bu Google hesabı zaten bir oyuncuya bağlı")
    r = register(Obj({}, username=str(c.username or "")[:16], password=secrets.token_urlsafe(24)))
    uid = q("SELECT id FROM users WHERE login = ? COLLATE NOCASE", (r["username"],), one=True)["id"]
    q("INSERT INTO google_link (sub, user_id, email, ts) VALUES (?, ?, ?, ?)", (p["sub"], uid, p.get("email", ""), time.time()), commit=True)
    G_PEND.pop(c.n, None)
    print("[google] yeni hesap: %s" % r["username"], flush=True)
    r["gms"] = gm_names()
    return r


def google_bagla(c, authorization):
    """Giriş yapmış oyuncu kendi hesabına Google bağlar (sonra şifresiz Google ile girebilir)."""
    u = auth(authorization)
    p = G_PEND.get(c.n)
    if not p:
        raise HTTPException(400, "Google bağlama isteğinin süresi doldu, tekrar dene")
    if p["st"] == "bekle":
        p["bag"] = 1
        return {"st": "bekle"}
    if p["st"] == "hata":
        G_PEND.pop(c.n, None)
        raise HTTPException(400, p.get("msg") or "Google girişi başarısız")
    if not p.get("kok") and not _g_kod_ok(p, getattr(c, "k", ""), c.n):
        return {"st": "kod"}
    other = q("SELECT user_id FROM google_link WHERE sub = ?", (p["sub"],), one=True)
    G_PEND.pop(c.n, None)
    if other and other["user_id"] != u["id"]:
        raise HTTPException(409, "Bu Google hesabı başka bir oyuncuya bağlı")
    q("DELETE FROM google_link WHERE user_id = ?", (u["id"],))
    q("INSERT OR REPLACE INTO google_link (sub, user_id, email, ts) VALUES (?, ?, ?, ?)", (p["sub"], u["id"], p.get("email", ""), time.time()), commit=True)
    return {"st": "tamam", "email": p.get("email", "")}


def google_kaldir(authorization):
    u = auth(authorization)
    q("DELETE FROM google_link WHERE user_id = ?", (u["id"],), commit=True)
    return {"ok": True}


def google_durum(authorization):
    u = auth(authorization)
    r = q("SELECT email FROM google_link WHERE user_id = ?", (u["id"],), one=True)
    return {"on": google_on(), "bagli": bool(r), "email": (r["email"] if r else "")}


def register(c):
    u = c.username.strip()
    if not USER_RE.match(u):
        raise HTTPException(400, "Kullanıcı adı 3–16 karakter olmalı ve yalnızca İngilizce harf (a–z) ile rakam içermeli")
    if u.lower().startswith("admin") or u.lower().startswith("gm"):
        raise HTTPException(400, "Bu kullanıcı adı kullanılamaz")
    if not (6 <= len(c.password) <= 64):
        raise HTTPException(400, "Şifre 6–64 karakter olmalı")
    if u.casefold() in {x.casefold() for x in GM_OWNER_LOGINS + GM_OWNER_LEGACY} or u.casefold() in {x.casefold() for x in gm_names()}:
        raise HTTPException(400, "Bu kullanıcı adı kullanılamaz")
    if q("SELECT 1 FROM users WHERE login = ? COLLATE NOCASE OR username = ? COLLATE NOCASE", (u, u), one=True):
        raise HTTPException(409, "Bu kullanıcı adı alınmış")
    salt = secrets.token_hex(16)
    now = time.time()
    with LOCK:
        # kahraman adı karakter yaratılırken seçilir; o zamana kadar geçici olarak giriş adı kullanılır
        cur = db.execute("INSERT INTO users (username, login, pass_hash, salt, created, last_seen) VALUES (?, ?, ?, ?, ?, ?)", (u, u, hash_pw(c.password, salt), salt, now, now))
        uid = cur.lastrowid
        try:   # yeni kayıt hediyesi (guncelleme.KAYIT_HEDIYESI)
            import guncelleme
            kh = getattr(guncelleme, "KAYIT_HEDIYESI", None)
            if kh:
                db.execute("INSERT INTO mail (user_id, ts, kind, title, body, rew, rep) VALUES (?, ?, ?, ?, ?, ?, NULL)",
                           (uid, now, "guncelleme", kh["title"], kh["body"], json.dumps(kh["rew"], ensure_ascii=False) if kh.get("rew") else None))
        except Exception as e:  # noqa
            print("[kayit] hediye postası eklenemedi:", repr(e), flush=True)
        db.commit()
    return {"token": new_session(uid), "username": u, "state": None, "rev": 0}


def login(c):
    key, now = c.username.strip().lower()[:16], time.time()
    FAILS[key] = [t for t in FAILS.get(key, []) if now - t < 300]
    if len(FAILS[key]) >= 10:
        raise HTTPException(429, "Çok fazla hatalı deneme. 5 dakika sonra tekrar dene.")
    row = q("SELECT * FROM users WHERE login = ? COLLATE NOCASE", (c.username.strip(),), one=True)
    if not row or not hmac.compare_digest(row["pass_hash"], hash_pw(c.password, row["salt"])):
        FAILS[key].append(now)
        raise HTTPException(401, "Kullanıcı adı veya şifre hatalı")
    last = kv_get("lastchar:%d" % row["id"])
    if last and int(last) != row["id"]:
        alt = q("SELECT * FROM users WHERE id = ? AND acc = ?", (int(last), row["id"]), one=True)
        if alt and not sanc_left(alt["id"], "ban"):
            row = alt
    r = login_row(row)
    r["chars"] = chars_of(acc_id(row))
    return r


def login_row(row):
    """Kimliği doğrulanmış kullanıcı için oturum açar (şifreyle ya da Google ile girişte ortak)."""
    bl = sanc_left(row["id"], "ban")
    if bl:
        hw_hedef(row["id"]) and hw_yakala(row["id"])
        raise HTTPException(403, ban_text(bl))
    try:
        net_note(row["id"])
    except Exception:
        pass
    q("UPDATE users SET last_seen = ? WHERE id = ?", (time.time(), row["id"]), commit=True)
    ruler = kv_get("ruler")
    if ruler and ruler.get("uid") == row["id"]:
        txt = f"Hükümdar {row['username']} oyuna giriş yaptı"
        kv_set("ann", {"id": int(time.time() * 1000), "text": txt, "ts": time.time()})
        sys_chat("dunya", txt)
    try:
        han_login_hook(row["id"], row["username"], json.loads(row["meta"] or "{}"))
    except Exception:
        pass
    sv = q("SELECT state, rev FROM saves WHERE user_id = ?", (row["id"],), one=True)
    return {"token": new_session(row["id"]), "username": row["username"], "gms": gm_names(), "state": se_ver(row["id"], json.loads(sv["state"])) if sv else None, "rev": sv["rev"] if sv else 0}


def me(authorization):
    u = auth(authorization)
    try:
        han_login_hook(u["id"], u["username"], json.loads(u["meta"] or "{}"))
    except Exception:
        pass
    sv = q("SELECT state, rev FROM saves WHERE user_id = ?", (u["id"],), one=True)
    return {"username": u["username"], "gms": gm_names(), "state": se_ver(u["id"], json.loads(sv["state"])) if sv else None, "rev": sv["rev"] if sv else 0}


def set_nick(c, authorization):
    """Karakter yaratırken oyunda görünecek kahraman adını seçer (giriş adı değişmez). Yalnızca kahramanı henüz olmayan hesaplar."""
    u = auth(authorization)
    sv = q("SELECT state FROM saves WHERE user_id = ?", (u["id"],), one=True)
    try:
        has_hero = bool(sv and json.loads(sv["state"]).get("cls"))
    except Exception:
        has_hero = False
    if has_hero:
        raise HTTPException(400, "Kahraman adı yalnızca karakter yaratırken seçilebilir")
    n = re.sub(r"\s+", "", str(getattr(c, "nick", "") or ""))
    if not NICK_RE.match(n):
        raise HTTPException(400, "Kahraman adı 3–16 karakter olmalı ve yalnızca harf ile rakam içermeli")
    if n.lower().startswith(NICK_BAN) or n.isdigit() or n.casefold() in {x.casefold() for x in GM_OWNER_LOGINS + GM_OWNER_LEGACY} \
            or n.casefold() in {x.casefold() for x in gm_names()}:
        raise HTTPException(400, "Bu kahraman adı kullanılamaz")
    if n != u["username"]:
        if q("SELECT 1 FROM users WHERE username = ? AND id != ?", (n, u["id"]), one=True) or \
           any(x["username"].casefold() == n.casefold() for x in q("SELECT username FROM users WHERE id != ? AND length(username) = ?", (u["id"], len(n)))):
            raise HTTPException(409, "Bu kahraman adı alınmış")
        q("UPDATE users SET username = ? WHERE id = ?", (n, u["id"]), commit=True)
    return {"username": n}


ISIM_FIYAT = 1000   # İsim Değiştirme Parşömeni (Mağaza, elmas)


def nick_check(n, uid):
    """Kahraman adı kuralları (karakter yaratma ve isim değiştirme ortak)."""
    if not NICK_RE.match(n):
        raise HTTPException(400, "Kahraman adı 3–16 karakter olmalı ve yalnızca harf ile rakam içermeli")
    if n.lower().startswith(NICK_BAN) or n.isdigit() or n.casefold() in {x.casefold() for x in GM_OWNER_LOGINS + GM_OWNER_LEGACY} \
            or n.casefold() in {x.casefold() for x in gm_names()}:
        raise HTTPException(400, "Bu kahraman adı kullanılamaz")
    if q("SELECT 1 FROM users WHERE username = ? AND id != ?", (n, uid), one=True) or \
       any(x["username"].casefold() == n.casefold() for x in q("SELECT username FROM users WHERE id != ? AND length(username) = ?", (uid, len(n)))):
        raise HTTPException(409, "Bu kahraman adı alınmış")


def _save_st(uid, st, cur):
    rev = int(cur["rev"]) + 1
    q("UPDATE saves SET state = ?, rev = ?, updated = ? WHERE user_id = ?", (json.dumps(st, ensure_ascii=False, separators=(",", ":")), rev, time.time(), uid), commit=True)
    return rev


def isim_al(b, authorization):
    """İsim Değiştirme Parşömeni satın alma: elmas sunucudaki kayıttan düşülür, parşömen depoya yazılır."""
    u = auth(authorization)
    with LOCK:
        cur = q("SELECT rev, state FROM saves WHERE user_id = ?", (u["id"],), one=True)
        if not cur:
            raise HTTPException(404, "Kayıt bulunamadı")
        st = json.loads(cur["state"])
        gems = int(st.get("gems") or 0)
        if gems < ISIM_FIYAT:
            raise HTTPException(409, "Yetersiz elmas")
        st["gems"] = gems - ISIM_FIYAT
        mats = st.setdefault("mats", {})
        mats["isimpk"] = int(mats.get("isimpk") or 0) + 1
        rev = _save_st(u["id"], st, cur)
    return {"ok": True, "state": st, "rev": rev}


def isim_degistir(b, authorization):
    """İsim Değiştirme Parşömeni kullanımı: kahraman adı değişir (giriş adı değişmez), parşömen düşülür.
    Oyuncunun adını tutan pazar ilanları, siparişler, hükümdarlık ve han kayıtları da yeni ada geçer."""
    u = auth(authorization)
    n = re.sub(r"\s+", "", str((b or {}).get("nick") or ""))
    if n == u["username"]:
        raise HTTPException(400, "Yeni ad mevcut adınla aynı")
    with LOCK:
        nick_check(n, u["id"])
        cur = q("SELECT rev, state FROM saves WHERE user_id = ?", (u["id"],), one=True)
        if not cur:
            raise HTTPException(404, "Kayıt bulunamadı")
        st = json.loads(cur["state"])
        mats = st.setdefault("mats", {})
        if int(mats.get("isimpk") or 0) < 1:
            raise HTTPException(409, "İsim Değiştirme Parşömenin yok")
        old = u["username"]
        mats["isimpk"] = int(mats["isimpk"]) - 1
        if "name" in st:
            st["name"] = n
        q("UPDATE users SET username = ? WHERE id = ?", (n, u["id"]), commit=True)
        rev = _save_st(u["id"], st, cur)
        for sql in ("UPDATE market SET seller = ? WHERE seller_id = ?", "UPDATE orders SET buyer = ? WHERE buyer_id = ?",
                    "UPDATE order_offers SET seller = ? WHERE seller_id = ?", "UPDATE kervan SET name = ? WHERE uid = ?"):
            try:
                q(sql, (n, u["id"]), commit=True)
            except Exception:
                pass
        r = kv_get("ruler")
        if isinstance(r, dict) and r.get("uid") == u["id"]:
            r["n"] = n
            kv_set("ruler", r)
        for kd in sorted(KINGDOMS):
            h = kv_get("han:" + kd)
            if isinstance(h, dict) and h.get("uid") == u["id"]:
                h["n"] = n
                kv_set("han:" + kd, h)
        try:
            gm_log(u, "isim", "%s -> %s" % (old, n))
        except Exception:
            pass
    return {"ok": True, "state": st, "rev": rev, "username": n, "old": old}


def sifre_degistir(c, authorization):
    """Şifre değiştirme: eski şifre doğrulanır, tüm diğer oturumlar kapanır, bu cihaz için yeni oturum verilir."""
    u = auth(authorization)
    key, now = "pw:%d" % u["id"], time.time()
    FAILS[key] = [t for t in FAILS.get(key, []) if now - t < 600]
    if len(FAILS[key]) >= 5:
        raise HTTPException(429, "Çok fazla hatalı deneme. 10 dakika sonra tekrar dene.")
    m = q("SELECT * FROM users WHERE id = ?", (acc_id(u),), one=True) or u
    if not hmac.compare_digest(m["pass_hash"], hash_pw(str(c.old or ""), m["salt"])):
        FAILS[key].append(now)
        raise HTTPException(401, "Mevcut şifre hatalı")
    nw = str(c.new or "")
    if not (8 <= len(nw) <= 64):
        raise HTTPException(400, "Yeni şifre 8–64 karakter olmalı")
    if nw.casefold() in (str(m["login"] or "").casefold(), str(u["username"] or "").casefold()):
        raise HTTPException(400, "Şifre kullanıcı adınla aynı olamaz")
    salt = secrets.token_hex(16)
    ids = acc_chars(acc_id(u))
    for cid in ids:
        q("UPDATE users SET pass_hash = ?, salt = ? WHERE id = ?", (hash_pw(nw, salt), salt, cid), commit=True)
        sess_kill(cid)
    time.sleep(0.01)
    is_gm_user(u) and gm_log(u, "sifre", u["username"])
    return {"ok": True, "token": new_session(u["id"])}


def logout(authorization):
    if authorization and authorization.startswith("Bearer "):
        q("DELETE FROM sessions WHERE token = ?", (authorization[7:],), commit=True)
        sess_uid(authorization[7:]) and q("INSERT OR IGNORE INTO sess_rev (token, ts) VALUES (?, ?)", (authorization[7:], time.time()), commit=True)
    return {"ok": True}




def clean_sk3(raw, cls, level):
    """[[id, lv]] en fazla 4 aktif + 1 pasif; sınıf/seviye uyumu (seviye sınırı kayıttaki sk.lv ile)."""
    out, spent = [], 0
    if not isinstance(raw, list):
        return []
    for it in raw[:sim.SK_ACT + sim.SK_PAS]:
        try:
            sid, lv = str(it[0]), int(it[1])
        except Exception:
            continue
        d = sim.SK.get(sid)
        if not d or d["cls"] != cls or d["lv"] > level or any(sid == o[0] for o in out) or not sim._excl_ok([o[0] for o in out], d):
            continue
        n_b = sum(1 for o in out if sim.SK[o[0]].get("bs"))
        if (d.get("bs") and n_b >= sim.SK_PAS) or (not d.get("bs") and len(out) - n_b >= sim.SK_ACT):
            continue
        lv = max(1, min(sim.SK_MAX, lv))   # seviyeler Yetenek Kitabı ile alınır; kayıttaki sk.lv ile save() içinde sınırlanır
        out.append([sid, lv])
    return out


def mfnum(m, k, hi):
    try:
        return max(0.0, min(float(hi), round(float(m.get(k) or 0), 1)))
    except Exception:
        return 0.0


def skin_ok(sk: str, username: str) -> str:
    """Kostüm kimliği doğrulama; Hükümdar kostümü yalnızca mevcut Hükümdar'a."""
    if sk in SE_COS:   # Special Edition: yalnızca sahibi giyebilir
        ur = q("SELECT id FROM users WHERE username = ?", (username,), one=True)
        return sk if ur and se_sahip(sk) == ur["id"] else ""
    if not re.match(r"^[a-z]+_(1|2|3|noel|aslan|dolunay|katliam|hukumdar|kervan|ejder|golge|samuray|altinaslan|kutsalisik|hydra|zeus|olu|iblis|anka|kaplan|azur|goksel|yafes)$", sk):
        return ""
    if sk.endswith("_ejder") and sk not in EJDER_KOSTUM:
        return ""
    if sk.endswith("_golge") and sk not in GOLGE_KOSTUM:
        return ""
    if sk.split("_")[0] in KOSTUMSUZ_SINIF and sk not in EJDER_KOSTUM and sk not in GOLGE_KOSTUM and sk not in YENI_KOSTUM:  # bu sınıfların eski kostümleri kaldırıldı
        return ""
    if sk.endswith("_kervan"):
        ur = q("SELECT id FROM users WHERE username = ?", (username,), one=True)
        if not ur or not kv_get("kostum:%d" % ur["id"]):
            return ""
    if sk.endswith("_hukumdar") and (kv_get("ruler") or {}).get("n") != username:
        return ""
    return sk


ILAHI_MT_AD = {"ilahiejder": "İlahi Göksel Ejder", "ilahibalina": "İlahi Göksel Balina", "ilahipegasus": "İlahi Yıldız Pegasusu", "ilahifeniks": "İlahi Alev Feniksi"}
MOUNT_IDS = ("ilahiejder", "ilahibalina", "ilahipegasus", "ilahifeniks", "karaaslan", "akgeyik", "mamut", "karaat", "kerberos", "ayazkurdu", "alevat", "gergedan", "magaraayisi", "golgepars", "gokkoc", "tulpar", "devakrep", "kaplumbaga", "karaejder", "hayaletat", "kilicdis", "altindeve", "semender", "simurg",
             "gecekaplan", "altinayi", "bozgrifon", "doruat", "buzkaplan", "esek", "bozgergedan")


# Set görünümleri: bir setin 8 parçası tamamlanınca karakter o setin görünümüne geçer (kostüm yoksa).
# Görsel: img/sp/c_<sınıf>_set<set>_<poz>.webp · istemcideki SET_LOOKS ile aynı olmalı
SET_LOOKS = {}   # ör. {"muhafiz": ("bozkurt",)}


def set_look(c: str, sp: str) -> str:
    return "%s_set%s" % (c, sp) if sp and sp in SET_LOOKS.get(c, ()) else ""


def clean_meta(m: dict, username: str) -> dict:
    out = _clean_meta(m, username)
    L = out["l"]
    for k in ("hp", "atk", "def", "p"):
        out[k] = min(out[k], stat_cap(k, L))
    out["crit"], out["block"], out["ls"], out["cd"] = min(out["crit"], 60), min(out["block"], 50), min(out["ls"], 40), min(out["cd"], 300)
    if not out["sk"]:  # kostüm yoksa tamamlanmış setin görünümü
        out["sk"] = set_look(out["c"], out["sp"])
    return out


KANAT_IDS = (
    "obsidyen", "tavuskusu", "buzegr", "mantar", "kintsugi", "firtina",
    "derindeniz", "kizilruh", "kozmik", "vitray", "bocek", "origami",
    # karanlık ve ışık serisi (18 yeni kanat)
    "kafes", "ayna", "katedral", "kokdal", "bosluk", "orak", "kukla", "fener", "kasap", "mezar", "dikis", "tutulma",
    "altinmelek", "ankaalev", "aurora", "altinyaprak", "gokcark", "kilicmelek",
)
# Evrimleşen kanat (10. seviyede seçilir): ev_<tür>_<evrim>
EVK_TYPES = ("melek", "iblis", "seytan", "kutsal", "ejder")
EVK_RE = re.compile(r"ev_(%s)_(10|[1-9])" % "|".join(EVK_TYPES))


def kn_ok(x):
    """Eski mağaza kanatları kaldırıldı: yalnızca evrimleşen kanat görünür."""
    return bool(EVK_RE.fullmatch(str(x or "")))


def evk_cost(k):
    """Kanadın bu evrim/seviyeye gelene kadar harcanan toplam (Kanat Parçası, Kanat Ruhu)."""
    if not k:
        return 0, 0
    e, l = int(k.get("e") or 1), int(k.get("l") or 1)
    kp = sum(math.ceil((3 + j) * i ** 1.4) for i in range(1, e) for j in range(1, 10)) + sum(math.ceil(60 * i ** 1.4) for i in range(1, e))
    kp += sum(math.ceil((3 + j) * e ** 1.4) for j in range(1, l))
    return kp, e - 1


PERI_R = {"ciy": 0, "orman": 0, "bozkir": 0, "diken": 0, "demir": 0, "kalkan": 1, "gul": 1, "balta": 1, "kum": 1,
          "yel": 2, "ayaz": 2, "kristal": 2, "kam": 2, "kor": 3, "firtina": 3, "su": 3, "simsek": 4, "yildiz": 4, "gun": 5, "alkim": 5}
PERI_RMUL = (1, 1.15, 1.3, 1.5, 1.75, 2)


def peri_guard(old, new, om, nm, gm, ogems, ngems, ggems, L):
    """Periler: yeni peri ya da kopya (+1 seviye) elmasla çağrılır; diğer seviyeler Peri Tozu ile ödenir."""
    np_, op = new.get("peri"), old.get("peri")
    if np_ is None:
        return None
    if not isinstance(np_, dict) or not isinstance(np_.get("own") or {}, dict):
        return "peri"
    no = np_.get("own") or {}
    oo = (op.get("own") or {}) if isinstance(op, dict) and isinstance(op.get("own"), dict) else {}
    news, steps = 0, []
    for k, v in no.items():
        if k not in PERI_R or not isinstance(v, int) or isinstance(v, bool) or not 1 <= v <= 50:
            return "peri"
        o = oo.get(k) if isinstance(oo.get(k), int) else 0
        if v <= o:
            continue
        if o == 0:
            news += 1
            o = 1
        steps += [math.ceil(5 * 1.07 ** (lv - 1) * PERI_RMUL[PERI_R[k]]) for lv in range(o, v)]
    if not news and not steps:
        return None
    if L < 20:
        return "peri seviyesi"
    summons = max(0, (ogems or 0) + ggems + 100 - (ngems or 0)) // 270   # aynı kayıtta kazanılan az miktar elmas için pay
    free = summons - news
    if free < 0:
        return "peri çağırma"
    steps.sort(reverse=True)
    need = sum(steps[free:])
    spent = (om.get("ptoz") or 0) + gm.get("ptoz", 0) - (nm.get("ptoz") or 0)
    if need > max(0, spent):
        return "peri yükseltmesi"
    return None


def as_cost(i, j):
    return math.ceil(4 * 1.2 ** i * (1 + 0.5 * j / (20 + 2 * i)))


def as_spent(a):
    """Astrolojide bu ilerlemeye kadar harcanan toplam Yıldız Parçası."""
    if not isinstance(a, dict):
        return 0
    b, n = int(a.get("b") or 0), int(a.get("n") or 0)
    t = sum(as_cost(i, j) for i in range(min(b, 12)) for j in range(20 + 2 * i))
    if b < 12:
        t += sum(as_cost(b, j) for j in range(min(n, 20 + 2 * b)))
    return t


def as_guard(old, new, om, nm, gm, L):
    na, oa = new.get("astro"), old.get("astro")
    if na is None:
        return None
    if not isinstance(na, dict):
        return "astroloji"
    b, n = na.get("b"), na.get("n")
    if not all(isinstance(v, int) and not isinstance(v, bool) for v in (b, n)) or not 0 <= b <= 12 or not 0 <= n < (20 + 2 * b if b < 12 else 1):
        return "astroloji"
    inc = as_spent(na) - as_spent(oa)
    if inc > 0:
        if L < 15:
            return "astroloji seviyesi"
        spent = (om.get("ys") or 0) + gm.get("ys", 0) - (nm.get("ys") or 0)
        if inc > max(0, spent):
            return "astroloji yükseltmesi"
    return None


def mh_counts(st):
    """Kayıttaki Ejder Mühürleri kademe başına: envanter + yeteneklere takılı olanlar."""
    out = [0, 0, 0, 0]
    m = st.get("mh") if isinstance(st, dict) else None
    if not isinstance(m, dict):
        return out
    inv = m.get("inv") if isinstance(m.get("inv"), list) else []
    for t in (1, 2, 3):
        try:
            out[t] += max(0, int(inv[t - 1] if len(inv) >= t else 0))
        except Exception:
            out[t] += 10 ** 6
    for v in ((m.get("on") or {}).values() if isinstance(m.get("on"), dict) else ()):
        t = sim.mh_tier(v)
        out[t if t else 1] += 1 if t else 10 ** 6
    return out


def mh_guard(old, new, g):
    """Ejder Mührü yalnızca sunucudan (arena sandığı) gelir. Birleştirme: 3 düşük kademe = 1 üst kademe.
    Takma/sökme sayıyı değiştirmez. Değer = I:1, II:3, III:9; toplam değer artışı sunucu izninden fazla olamaz,
    hiçbir kademe izin + birleştirmeyle açıklanamayacak kadar artamaz."""
    if new.get("mh") is None:
        return None
    if not isinstance(new.get("mh"), dict):
        return "mühür"
    on = new["mh"].get("on") or {}
    if not isinstance(on, dict) or len(on) > 140 or any(k not in sim.SK or "~" in k or not sim.mh_tier(v) for k, v in on.items()):
        return "mühür"
    o, n = mh_counts(old), mh_counts(new)
    gm = g.get("mh") or {}
    gv = [0] + [int(gm.get(str(t)) or 0) for t in (1, 2, 3)]
    val = lambda c: c[1] + 3 * c[2] + 9 * c[3]
    if val(n) - val(o) > val(gv):
        return "mühür artışı"
    if n[3] - o[3] > gv[3] + (o[2] + gv[2] + (o[1] + gv[1]) // 3) // 3:
        return "mühür artışı"
    if n[2] - o[2] > gv[2] + (o[1] + gv[1]) // 3:
        return "mühür artışı"
    return None


def evk_guard(old, new, om, nm, gm, L):
    ne, oe = new.get("evk"), old.get("evk")
    if ne is None:
        return None
    if not isinstance(ne, dict) or ne.get("t") not in EVK_TYPES:
        return "kanat"
    for f in ("e", "l"):
        v = ne.get(f)
        if not isinstance(v, int) or isinstance(v, bool) or not 1 <= v <= 10:
            return "kanat seviyesi"
    if isinstance(oe, dict) and oe.get("t") in EVK_TYPES and oe.get("t") != ne.get("t"):
        return "kanat türü"
    if not isinstance(oe, dict) and L < 10:
        return "kanat seviyesi"
    okp, okr = evk_cost(oe if isinstance(oe, dict) and oe.get("t") in EVK_TYPES else None)
    nkp, nkr = evk_cost(ne)
    spent_kp = (om.get("kp") or 0) + gm.get("kp", 0) - (nm.get("kp") or 0)
    spent_kr = (om.get("kr") or 0) + gm.get("kr", 0) - (nm.get("kr") or 0)
    if nkp - okp > max(0, spent_kp) or nkr - okr > max(0, spent_kr):
        return "kanat yükseltmesi"
    return None


def _clean_meta(m: dict, username: str) -> dict:
    c_cls = m.get("c") if m.get("c") in CLASSES else "muhafiz"
    num = lambda k, lo=0, hi=10**9: max(lo, min(hi, int(m.get(k) or 0)))
    return {
        "n": username,
        "c": m.get("c") if m.get("c") in CLASSES else "muhafiz",
        "kd": m.get("kd") if m.get("kd") in KINGDOMS else kd_assign_name(username),
        "l": num("l", 1, 80), "p": num("p"), "a": num("a"), "k": num("k"),
        "hp": num("hp", 1), "atk": num("atk", 1), "def": num("def"),
        "crit": num("crit", 0, 100), "block": num("block", 0, 100),
        "cd": num("cd", 0, 500), "ls": num("ls", 0, 100),
        "dg": mfnum(m, "dg", 25), "pn": mfnum(m, "pn", 40), "rd": mfnum(m, "rd", 25), "md": mfnum(m, "md", 10000), "pd": mfnum(m, "pd", 10000), "mc": mfnum(m, "mc", 30), "hl": mfnum(m, "hl", 50),
        "as": mfnum(m, "as", 350), "rs": [max(0, min(500, int(v or 0))) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0 for v in (m.get("rs") if isinstance(m.get("rs"), list) else [])[:6]], "rg": mfnum(m, "rg", 3), "cr": 0, "kr": mfnum(m, "kr", 30), "cc": 0, "su": 0, "sh": 0,
        "pt": str(m.get("pt") or "") if re.match(r"^[a-z]{2,10}[1-3]$", str(m.get("pt") or "")) else "",
        "sk": skin_ok(str(m.get("sk") or "")[:24], username),
        "g": str(m.get("g") or "")[:24],
        "wp": num("wp", 0, 15), "au": num("au", 0, 10), "sp": str(m.get("sp") or "") if str(m.get("sp") or "") in sim.SET_PAS else "", "tt": re.sub(r"[^a-z0-9]", "", str(m.get("tt") or "").lower())[:12], "rk": num("rk", 0, 30),
        "sk3": clean_sk3(m.get("sk3"), c_cls, num("l", 1, 80)),
        "skz": clean_sk3(m.get("skz"), c_cls, num("l", 1, 80)) if m.get("skz") else [],   # zindan dizilimi
        "skr": clean_sk3(m.get("skr"), c_cls, num("l", 1, 80)) if m.get("skr") else [],   # lonca raidi ve dünya boss'u dizilimi
        "fr": str(m.get("fr") or "") if str(m.get("fr") or "") in ("ejder", "buz", "alev", "tac", "golge", "noel") else "",
        "mt": str(m.get("mt") or "") if str(m.get("mt") or "") in MOUNT_IDS else "",
        "kn": str(m.get("kn") or "") if kn_ok(str(m.get("kn") or "")) else "",
        # savaşan pet [kimlik, seviye] ve pet bonusları (PvP'de iki tarafın peti de savaşır)
        "pb": [m["pb"][0], max(1, min(30, int(m["pb"][1] or 1)))] if isinstance(m.get("pb", "pr"), list) and len(m["pb"]) >= 2 and m["pb"][0] in sim.PET_SK and isinstance(m["pb"][1], (int, float)) else None,
        "pp": mfnum(m, "pp", 60), "ps": mfnum(m, "ps", 60),
        # savaşan peri [kimlik, seviye] (20. seviyeden itibaren; PvP'de iki tarafın perisi de gelir)
        "mk": 1 if m.get("mk") else 0,
        "kbg": max(0, min(99, int(m.get("kbg") or 0))),
        "mh": {k: sim.mh_tier(v) for k, v in list(m["mh"].items())[:12] if isinstance(k, str) and k in sim.SK and "~" not in k and sim.mh_tier(v)} if isinstance(m.get("mh"), dict) else None,
        "pr": [m["pr"][0], max(1, min(50, int(m["pr"][1] or 1)))] if isinstance(m.get("pr"), list) and len(m["pr"]) >= 2 and m["pr"][0] in sim.PERI and isinstance(m["pr"][1], (int, float)) and num("l", 1, 80) >= 20 else None,
    }


SAVE_TAB = {}   # kullanıcı -> (pencere kimliği, son kayıt zamanı, yazdığı rev) — arada sunucu işlemi olduysa tolerans yok


def save(s, authorization):
    """Kayıt okuma-denetleme-yazma tek parça yapılır: aynı anda gelen başka bir kayıt ya da sunucu işlemi
    (peri çağırma, yumurta, Yarık…) arada araya girip birbirinin üstüne yazamaz."""
    with LOCK:
        return _save(s, authorization)


def _save(s, authorization):
    u = auth(authorization)
    if isinstance(s.state, dict):
        gone_strip(u["id"], s.state)
    se_temizle(u["id"], s.state)
    se_ver(u["id"], s.state)
    data = json.dumps(s.state, ensure_ascii=False, separators=(",", ":"))
    if len(data) > 1_000_000:   # büyük kayıtları izle: hangi bölüm şişiyor
        try:
            big = sorted(((len(json.dumps(v, ensure_ascii=False)), k) for k, v in s.state.items()), reverse=True)[:5]
            print("[buyuk-kayit] %s %d bayt: %s" % (u["username"], len(data), big), flush=True)
        except Exception:
            pass
    if len(data) > 6_000_000:
        raise HTTPException(413, "Kayıt çok büyük")
    try:
        check_state(s.state)
    except HTTPException as e:
        print("[kayit-red] %s: %s" % (u["username"], getattr(e, "detail", e)), flush=True)
        raise
    cur = q("SELECT rev, state, updated FROM saves WHERE user_id = ?", (u["id"],), one=True)
    tab = str(getattr(s, "tab", "") or "")[:40]
    if cur and s.rev != cur["rev"]:
        # İstemcinin kaydı sunucudakinden İLERİDE ise sunucu yeniden başlarken eski bir yedekten açılmıştır:
        # oyuncunun elindeki daha yeni ilerleme kaybolmasın diye kabul edilir (hile denetimi yine uygulanır).
        # AYNI pencereden gelen geride kalmış kayıt (arka plana alınınca yarım kalan / çakışan istek) atma sebebi değildir.
        lt = SAVE_TAB.get(u["id"])
        same_tab = bool(tab) and lt is not None and lt[0] == tab and lt[2] == cur["rev"] and time.time() - lt[1] < 6 * 3600
        if same_tab and isinstance(s.rev, int) and s.rev < cur["rev"]:
            print("[ayni-pencere] %s: geride kalan kayıt (rev %s < %s) kabul edildi" % (u["username"], s.rev, cur["rev"]), flush=True)
        elif not (isinstance(s.rev, int) and cur["rev"] < s.rev <= cur["rev"] + 100000 and float(cur["updated"] or 0) < BOOT_TS):
            # Aynı pencere, ama arada bir sunucu işlemi (peri, yumurta…) kaydı ilerletmiş: istemci sessizce eşitlenir ("~").
            if bool(tab) and lt is not None and lt[0] == tab:
                raise HTTPException(409, "~Kayıt sunucuyla eşitleniyor")
            raise HTTPException(409, "Hesabın başka bir cihazda daha yeni bir kayıtla açık")
        print("[kurtarma] %s: istemci kaydı (rev %s) sunucudakinden (rev %s) yeni, kabul ediliyor" % (u["username"], s.rev, cur["rev"]), flush=True)
    rev = (max(cur["rev"], s.rev) if cur else 0) + 1
    old = json.loads(cur["state"]) if cur else None
    gm_u = is_gm_user(u)
    if GUARD_ON and not gm_u:
        try:
            why = guard_save(u["id"], old, s.state, cur["updated"] if cur else None)
        except Exception:   # denetimdeki beklenmedik bir hata oyuncunun kaydını asla durdurmaz
            import traceback
            print("[guard-hata] %s\n%s" % (u["username"], traceback.format_exc()), flush=True)
            why = None
        if why:
            q("INSERT INTO flags (user_id, ts, what) VALUES (?, ?, ?)", (u["id"], time.time(), "RED: " + why), commit=True)
            print("HILE?", u["username"], why, flush=True)
            back = mail_unclaim_recent(u["id"])
            raise HTTPException(412, "Kayıt doğrulanamadı (%s). Sunucudaki son kaydın yükleniyor." % why + (" Aldığın posta ödülleri postana geri kondu, tekrar alabilirsin." if back else ""))
    try:
        if cur and not gm_u:
            flag_jump(u["id"], old, s.state)
    except Exception as e:  # noqa
        print("[flag-hata]", u["username"], repr(e), flush=True)
    g0 = json.loads(kv_get("grant:%d" % u["id"]) or "{}")
    try:
        grant_use(u["id"], old, s.state, cur["updated"] if cur else None)
    except Exception as e:  # noqa
        print("[grant-hata]", u["username"], repr(e), flush=True)
    g1 = json.loads(kv_get("grant:%d" % u["id"]) or "{}")
    used = {k: g0.get(k, 0) - g1.get(k, 0) for k in ("gold", "gems") if g0.get(k, 0) - g1.get(k, 0) > 0}
    um = {k: v - (g1.get("mats") or {}).get(k, 0) for k, v in (g0.get("mats") or {}).items() if v - (g1.get("mats") or {}).get(k, 0) > 0}
    if um:
        used["mats"] = um
    try:
        save_audit(u["id"], old, s.state, used)
    except Exception as e:  # noqa
        print("AUDIT ERR", repr(e), flush=True)
    meta = dict(s.meta or {})
    meta["l"] = int(s.state.get("level") or 1)          # PvP statları kayıttaki kahramandan
    if s.state.get("cls"):
        meta["c"] = s.state.get("cls")
    q("INSERT INTO saves (user_id, state, rev, updated) VALUES (?, ?, ?, ?) ON CONFLICT(user_id) DO UPDATE SET state = excluded.state, rev = excluded.rev, updated = excluded.updated",
      (u["id"], data, rev, time.time()))
    try:
        cm = clean_meta(meta, u["username"])
    except Exception:   # bozuk bir meta alanı kaydı durdurmaz: kayıt yazılır, meta eski haliyle kalır
        import traceback
        print("[meta-hata] %s\n%s" % (u["username"], traceback.format_exc()), flush=True)
        db.commit()
        tab and SAVE_TAB.__setitem__(u["id"], (tab, time.time(), rev))
        return {"rev": rev, "t": time.time()}
    own = ((s.state.get("sk") or {}).get("lv") or {}) if isinstance(s.state.get("sk"), dict) else {}
    cm["sk3"] = [[i, max(1, min(lv, int(own.get(i) or 1) if isinstance(own.get(i), (int, float)) else 1))] for i, lv in cm.get("sk3") or []]
    cm["mk"] = 1 if s.state.get("muska") else 0
    cm["kbg"] = max(0, min(99, int(s.state.get("kanbag") or 0))) if isinstance(s.state.get("kanbag"), (int, float)) else 0
    mon = ((s.state.get("mh") or {}).get("on") or {}) if isinstance(s.state.get("mh"), dict) else {}
    cm["mh"] = {k: v for k, v in (cm.get("mh") or {}).items() if isinstance(mon, dict) and sim.mh_tier(mon.get(k)) == v} or None
    q("UPDATE users SET meta = ? WHERE id = ?", (json.dumps(cm), u["id"]), commit=True)
    tab and SAVE_TAB.__setitem__(u["id"], (tab, time.time(), rev))
    return {"rev": rev, "t": time.time()}




_RK_CACHE = {}


def chat_ranks(names):
    """Sohbet için oyuncuların rütbesi (60 sn önbellek)."""
    now, out, need = time.time(), {}, []
    for n in names:
        c = _RK_CACHE.get(n)
        if c and now - c[1] < 60:
            out[n] = c[0]
        else:
            need.append(n)
    for i in range(0, len(need), 200):
        part = need[i:i + 200]
        for r in q("SELECT username, meta FROM users WHERE username IN (%s)" % ",".join("?" * len(part)), tuple(part)):
            try:
                k = int((json.loads(r["meta"] or "{}") or {}).get("rk") or 0)
            except Exception:
                k = 0
            _RK_CACHE[r["username"]] = (k, now)
            out[r["username"]] = k
    return out


def visible_ch(meta, uid=None):
    chs = ["dunya", "savas", "krallik:" + kd_of(meta)]
    if uid:
        gm = q("SELECT guild_id FROM gmembers WHERE user_id = ?", (uid,), one=True)
        if gm:
            chs.append(f"lonca:{gm['guild_id']}")
    return chs


def online_list():
    rows = q("SELECT username, meta FROM users WHERE last_seen > ? ORDER BY last_seen DESC LIMIT 250", (time.time() - ONLINE_SEC,))
    out = []
    for r in rows:
        m = json.loads(r["meta"] or "{}")
        out.append({"n": r["username"], "c": m.get("c", "muhafiz"), "l": m.get("l", 1), "kd": kd_of(m)})
    return out


# ---- kasaba (çevrim içi oyuncu odaları, en fazla 10 kişi) ----
# Oyuncu girişte ilk boş yeri olan kasabaya yerleşir (1. kasaba dolunca 2.'ye…); başka kasabaya geçemez, yalnızca göz atabilir (?view=N).
TOWN_MAX = 10   # bir kasabada en fazla 10 kişi; dolunca sıradaki kasaba açılır
TOWN_CH = {}    # kullanıcı id -> kanal numarası (yapışkan)
TOWN_BZ = {}    # kullanıcı id -> (durum, zaman): 1 savaşta, 2 meşgul


def town_state(b, authorization):
    u = auth(authorization)
    try:
        v = int(b.get("b", 0))
    except (TypeError, ValueError):
        v = 0
    with LOCK:
        if v in (1, 2):
            TOWN_BZ[u["id"]] = (v, time.time())
        else:
            TOWN_BZ.pop(u["id"], None)
    return {"ok": True}


TOWN_AREAS = ("kasaba", "taverna", "lonca", "kule", "krallik", "demirci", "arena", "maden", "orman")
OPEN_AREAS = ("kasaba", "maden", "orman")  # açık alanlar: binekler görünür; kapalı alanlarda herkes bineğinden inmiş görünür
TOWN_AREA = {}  # kullanıcı id -> (alan, lonca id, zaman): kapalı alanlar; yoksa kasabada
AREA_TTL = 45   # alanı yoklamayan oyuncu kasabaya döner


def bot_area(uid, gid, now):
    """Botlar da zaman zaman tavernaya, loncaya ya da kalan iç mekânlara uğrar (10 dakikalık dilimlerle, herkes aynı yeri görür)."""
    h = (uid * 2654435761 + int(now // 600) * 40503) % 100
    if h < 8:
        return "taverna"
    for a, lim in (("demirci", 12), ("kule", 16), ("krallik", 19), ("arena", 24), ("maden", 31)):
        if h < lim:
            return a
    if gid and h < 48:
        return "lonca"
    return "kasaba"


def area_of(uid, gid, now, bots):
    a = TOWN_AREA.get(uid)
    if a and now - a[2] < AREA_TTL:
        return a[0], a[1]
    if uid in bots:
        return bot_area(uid, gid, now), gid
    return "kasaba", gid


def town(qs, authorization):
    u = auth(authorization)
    now = time.time()
    rows = q("SELECT id, username, meta FROM users WHERE last_seen > ? ORDER BY id", (now - ONLINE_SEC,))
    area = (qs.get("area") or ["kasaba"])[0]
    if area not in TOWN_AREAS:
        area = "kasaba"
    gm = q("SELECT guild_id FROM gmembers WHERE user_id = ?", (u["id"],), one=True)
    my_gid = gm["guild_id"] if gm else 0
    if area == "lonca" and not my_gid:
        area = "kasaba"
    gids = {r["user_id"]: r["guild_id"] for r in q("SELECT user_id, guild_id FROM gmembers")}
    try:
        bots = set(botlar.bot_ids())
    except Exception:
        bots = set()
    if area == "orman":   # Karanlık Orman: istemci oyuncunun güvenli alanda olup olmadığını bildirir (güvenli alandakine saldırılamaz)
        OR_SAFE_ST[u["id"]] = (1 if (qs.get("safe") or ["0"])[0] == "1" else 0, now)
    with LOCK:
        if area == "kasaba":
            TOWN_AREA.pop(u["id"], None)
        else:
            TOWN_AREA[u["id"]] = (area, my_gid, now)
        for uid in [k for k, v in TOWN_AREA.items() if now - v[2] > AREA_TTL * 4]:
            TOWN_AREA.pop(uid, None)
        online = {r["id"]: r for r in rows}
        for uid in [k for k in TOWN_CH if k not in online]:
            TOWN_CH.pop(uid, None)
        for uid in [k for k, v in TOWN_BZ.items() if now - v[1] > 150]:
            TOWN_BZ.pop(uid, None)

        def count(ch):
            return sum(1 for c in TOWN_CH.values() if c == ch)

        def free_ch():
            ch = 1
            while count(ch) >= TOWN_MAX:
                ch += 1
            return ch

        # göz atılmak istenen kasaba (yalnızca izleme; oyuncunun kasabası değişmez)
        view = 0
        try:
            view = int((qs.get("view") or ["0"])[0] or 0)
        except (TypeError, ValueError):
            view = 0
        for uid in online:
            if uid not in TOWN_CH:
                TOWN_CH[uid] = free_ch()
        if u["id"] not in TOWN_CH:
            TOWN_CH[u["id"]] = free_ch()
        my = TOWN_CH[u["id"]]
        top = max(max(TOWN_CH.values()), 1)
        chs = [count(c) for c in range(1, top + 1)]
        show = view if 1 <= view <= top and view != my and count(view) > 0 else my
        players = []
        here = {}
        for uid in online:
            here[uid] = area_of(uid, gids.get(uid, 0), now, bots)
        for uid, r in online.items():
            ar, ag = here[uid]
            if area == "kasaba":
                if ar != "kasaba" or TOWN_CH.get(uid) != show:
                    continue
            elif area != "lonca":
                if ar != area:
                    continue
            elif ar != "lonca" or gids.get(uid, 0) != my_gid:
                continue
            m = json.loads(r["meta"] or "{}")
            bz = TOWN_BZ.get(uid)
            players.append({"n": r["username"], "c": m.get("c", "muhafiz"), "l": m.get("l", 1), "sk": m.get("sk", ""), "pt": m.get("pt", ""),
                            "mt": m.get("mt", "") if area in OPEN_AREAS else "", "wp": int(m.get("wp", 0) or 0), "au": int(m.get("au", 0) or 0), "g": m.get("g", ""), "bz": bz[0] if bz else 0, "pas": (1 if area == "orman" and orman_en(uid, now)[0] < 1 else 0), "sf": (1 if area == "orman" and orman_safe(uid, now) else 0), "fr": m.get("fr", ""), "tt": m.get("tt", ""), "rk": int(m.get("rk", 0) or 0), "kn": m.get("kn", "")})
        if area != "kasaba":
            players = players[:30]
        inside = {"taverna": sum(1 for v in here.values() if v[0] == "taverna"), "lonca": sum(1 for k, v in here.items() if v[0] == "lonca" and my_gid and gids.get(k) == my_gid)}
    return {"ch": my, "view": show, "chs": chs, "max": TOWN_MAX, "players": players, "now": now, "area": area, "inside": inside}


# ======================= Karanlık Orman (savaş alanı: PK açık) =======================
# Dark Energy: en çok 10, her saatte 1 dolar. Kazanılan her yaratık ve oyuncu savaşı 1 enerji harcar; enerjisi olmayan oyuncu pasiftir
# (saldıramaz, saldırıya uğramaz, sandık alamaz). Yaratıklar oyuncunun kendi seviyesinde ve gücündedir (savaş istemcide, ganimet sunucuda).
# PK'de ölen oyuncu ekipman ya da altın kaybetmez: kaybeden onur kaybeder, kazanan onur kazanır. Ölen oyuncu güvenli alanda yeniden doğar.
OR_EN, OR_EN_SN = 10, 3600
OR_SANDIK_SN = 15 * 60
OR_STONES = ("yakut", "safir", "zumrut", "kehribar")   # istemcideki STONES ile aynı olmalı (yalnızca bu 4 taş var)


def orman_en(uid, now, use=0):
    """Dark Energy: (enerji, sonraki enerjiye kalan sn). Kazma hakkıyla aynı mantık (kv 'oen:uid')."""
    try:
        raw = kv_get("oen:%d" % uid)
        h = json.loads(raw or "null") or {"n": OR_EN, "t": now}
    except Exception:
        raw, h = None, {"n": OR_EN, "t": now}
    if h["n"] >= OR_EN:
        h["t"] = now
    else:
        k = int((now - h["t"]) // OR_EN_SN)
        if k > 0:
            h["n"] = min(OR_EN, h["n"] + k)
            h["t"] = now if h["n"] >= OR_EN else h["t"] + k * OR_EN_SN
    if use:
        if h["n"] >= OR_EN:
            h["t"] = now
        h["n"] = max(0, h["n"] - use)
        kv_set("oen:%d" % uid, json.dumps(h))
    elif raw is None:
        kv_set("oen:%d" % uid, json.dumps(h))
    return h["n"], (0 if h["n"] >= OR_EN else max(0, round(h["t"] + OR_EN_SN - now)))


ORMAN_OPEN = 30   # Karanlık Orman (PK) 30. seviyede açılır


def orman_level(u):
    try:
        return max(1, min(80, int(json.loads(u["meta"] or "{}").get("l", 1))))
    except Exception:
        return 1


def orman_mob_loot(L, boss):
    """Yaratık sandığı: altın, az elmas, güçlendirme taşı (nadiren V), parşömenler, ekipman taşı, efsun tozu; ekipman şansı maceradan çok daha yüksek."""
    m = 2.5 if boss else 1.0
    rw = {"gold": int((400 + L * 140) * random.uniform(0.8, 1.2) * m * GOLD_K), "mats": {}}
    # elmas düşmez (ücretsiz elmas yalnızca Yeraltı Tüneli ve etkinliklerden)
    if random.random() < 0.30 * min(1.6, m):
        x = random.random() * 100
        lv = 5 if x < (4 if boss else 1.2) else 4 if x < 8 else 3 if x < 24 else 2 if x < 52 else 1
        rw["mats"]["gt%d" % lv] = 1 if lv >= 4 else random.randint(1, 6 if boss else 3)
    if random.random() < 0.35 * m:
        rw["mats"]["toz"] = toz_k(random.randint(1, 8 if boss else 4))
    if random.random() < 0.15 * m:
        rw["stones"] = {random.choice(OR_STONES) + "1": 1}
    if boss or random.random() < 0.40:   # Peri Tozu: yalnızca Karanlık Orman yaratıklarından
        rw["mats"]["ptoz"] = random.randint(8, 15) if boss else random.randint(1, 3)
    if random.random() < (1.0 if boss else 0.30):
        r = random.random()
        rw["items"] = [{"t": tier_of(L), "r": 4 if r < 0.04 else 3 if r < 0.18 else 2 if r < 0.5 else 1, "p": 0}]
    if not rw["mats"]:
        rw.pop("mats")
    return rw


def orman_chest_add(uid, rew, kind, now, by=""):
    lst = [c for c in json.loads(kv_get("osand:%d" % uid) or "[]") if now - c["t"] < OR_SANDIK_SN][-19:]
    seq = int(kv_get("osand_seq") or "0") + 1
    kv_set("osand_seq", str(seq))
    lst.append({"id": seq, "rew": rew, "k": kind, "by": by, "t": now})
    kv_set("osand:%d" % uid, json.dumps(lst))
    return seq


def orman_view(uid, now):
    en, sn = orman_en(uid, now)
    ceza = json.loads(kv_get("oceza:%d" % uid) or "[]")
    return {"en": en, "enMax": OR_EN, "enSn": sn, "ceza": ceza, "now": now}


def orman_state(qs, authorization):
    u = auth(authorization)
    return orman_view(u["id"], time.time())


ORMAN_KAPALI = True   # Karanlık Orman (PK haritası) kaldırıldı; bekleyen sandıklar yine alınabilir


def orman_kes(b, authorization):
    if ORMAN_KAPALI:
        raise HTTPException(410, "Karanlık Orman kaldırıldı")
    """Yaratık kesildi: 1 Dark Energy harcanır, yaratığın yerine sandık düşer (ganimet sunucuda belirlenir)."""
    u = auth(authorization)
    now = time.time()
    boss = 1 if b.get("boss") else 0
    with LOCK:
        last = float(kv_get("okes:%d" % u["id"]) or 0)
        if now - last < 6:
            raise HTTPException(429, "Biraz bekle")
        if orman_en(u["id"], now)[0] < 1:
            raise HTTPException(409, "Dark Energy kalmadı")
        orman_en(u["id"], now, use=1)
        kv_set("okes:%d" % u["id"], str(now))
        cid = orman_chest_add(u["id"], orman_mob_loot(orman_level(u), boss), "boss" if boss else "mob", now)
        kb_ilerle(u["id"], "orman", 1)
        out = orman_view(u["id"], now)
    out["sandik"] = cid
    return out


def orman_sandik(b, authorization):
    u = auth(authorization)
    now = time.time()
    with LOCK:
        if orman_en(u["id"], now)[0] < 1 and not b.get("own"):
            pass   # sandık, kazanılırken enerji harcandığı için enerji 0 olsa da alınabilir (o savaşın sandığı)
        lst = [c for c in json.loads(kv_get("osand:%d" % u["id"]) or "[]") if now - c["t"] < OR_SANDIK_SN]
        c = next((x for x in lst if x["id"] == int(b.get("id") or 0)), None)
        if not c:
            raise HTTPException(404, "Sandık bulunamadı ya da süresi doldu")
        lst = [x for x in lst if x["id"] != c["id"]]
        kv_set("osand:%d" % u["id"], json.dumps(lst))
        grant_add(u["id"], c["rew"])
    return {"ok": True, "rew": c["rew"], "k": c["k"], "by": c.get("by", "")}


# ==================== MESLEKLER (Toplama Vadisi) ====================
# Her oyuncu 1 meslek seçer: Bitki Toplayıcı (Ruh Çiçeği / Ay Otu), Avcı (Deri / Yün), Madenci (Demir Cevheri / Kara Çelik).
# Toplama hakkı en çok 10, saatte 1 dolar (kv 'mshak:uid'). Meslek ve seviyesi sunucuda tutulur (kv 'msp:uid').
MS_PROF = {"bitki": ("ms_ruh", "ms_ay"), "avci": ("ms_deri", "ms_yun"), "madenci": ("ms_demir", "ms_celik")}
MS_HAK, MS_HAK_SN, MS_MAXLV, MS_ARA = 10, 3600, 30, 30
MS_ANI = (1.0, 0.8, 1.35, 0.6)   # Koyun, Tilki, Geyik, Tavşan: deri çarpanı (koyun ayrıca yün verir)
ms_need = lambda L: 40 + L * 25


def ms_hak(uid, now, use=0):
    try:
        h = json.loads(kv_get("mshak:%d" % uid) or "null") or {"n": MS_HAK, "t": now}
    except Exception:
        h = {"n": MS_HAK, "t": now}
    if h["n"] >= MS_HAK:
        h["t"] = now
    else:
        k = int((now - h["t"]) // MS_HAK_SN)
        if k > 0:
            h["n"] = min(MS_HAK, h["n"] + k)
            h["t"] = now if h["n"] >= MS_HAK else h["t"] + k * MS_HAK_SN
    if use:
        if h["n"] >= MS_HAK:
            h["t"] = now
        h["n"] = max(0, h["n"] - use)
    kv_set("mshak:%d" % uid, json.dumps(h))
    return h["n"], (0 if h["n"] >= MS_HAK else int(MS_HAK_SN - (now - h["t"])))


def ms_get(uid):
    try:
        p = json.loads(kv_get("msp:%d" % uid) or "null")
    except Exception:
        p = None
    return p if isinstance(p, dict) else {"p": None, "lv": 1, "xp": 0}


def ms_view(uid, now):
    p = ms_get(uid)
    n, sn = ms_hak(uid, now)
    return {"ok": True, "p": p.get("p"), "lv": p.get("lv", 1), "xp": p.get("xp", 0), "need": ms_need(p.get("lv", 1)), "hak": n, "sn": sn}


def meslek_state(authorization):
    u = auth(authorization)
    with LOCK:
        return ms_view(u["id"], time.time())


def meslek_sec(b, authorization):
    """Meslek seçimi; meslek değiştirmek seviyeyi sıfırlar."""
    u = auth(authorization)
    k = str(b.get("p") or "")
    if k not in MS_PROF:
        raise HTTPException(400, "Geçersiz meslek")
    with LOCK:
        p = ms_get(u["id"])
        if p.get("p") != k:
            kv_set("msp:%d" % u["id"], json.dumps({"p": k, "lv": 1, "xp": 0}))
        return ms_view(u["id"], time.time())


def ms_reward(uid, p, kind, at):
    """Toplama ödülü (sunucuda belirlenir) ve meslek EXP'si. LOCK içinde çağrılır."""
    L = int(p.get("lv") or 1)
    a, v = MS_PROF[kind]
    ch = min(60, 15 + L * 1.5) / 100
    base = 2 + L // 8
    mats = {}
    if kind == "avci":
        t = min(3, max(0, int(at or 0)))
        mats[a] = max(1, round(base * MS_ANI[t]))
        nv = (1 if t == 0 else 0) + ((1 + (1 if L >= 20 else 0)) if R.random() < (ch if t == 0 else ch / 2) else 0)
    else:
        mats[a] = base
        nv = (1 + (1 if L >= 20 else 0)) if R.random() < ch else 0
    if nv:
        mats[v] = nv
    up = False
    if L < MS_MAXLV:
        p["xp"] = int(p.get("xp") or 0) + 15
        while L < MS_MAXLV and p["xp"] >= ms_need(L):
            p["xp"] -= ms_need(L)
            L += 1
            up = True
        if L >= MS_MAXLV:
            p["xp"] = 0
    p["lv"] = L
    kv_set("msp:%d" % uid, json.dumps(p))
    rew = {"mats": mats}
    grant_add(uid, rew)
    return rew, up


# ---------- Toplama Vadisi: herkesin gördüğü ortak toplama noktaları ve hayvanlar (Kristal Madeni gibi) ----------
# Bir noktayı aynı anda yalnızca bir oyuncu toplar. Bitki ve cevher 2 kez toplanır, hayvan 1 kez avlanır; tükenen nokta
# kısa bir süre görünür, sonra kaybolur ve kendi bölgesinin başka bir yerinde yenisi çıkar.
VD_REG = {"bitki": [[0.08, 0.30], [0.13, 0.45], [0.22, 0.22], [0.30, 0.40], [0.36, 0.25], [0.62, 0.62], [0.72, 0.78], [0.82, 0.70], [0.90, 0.86], [0.58, 0.88], [0.68, 0.92]],
          "madenci": [[0.10, 0.80], [0.18, 0.72], [0.22, 0.90], [0.30, 0.78], [0.38, 0.88], [0.42, 0.70], [0.34, 0.62], [0.27, 0.68]],
          "avci": [[0.60, 0.30], [0.70, 0.38], [0.80, 0.26], [0.88, 0.40], [0.95, 0.30], [0.66, 0.70], [0.85, 0.62], [0.76, 0.52]]}
VD_N = {"bitki": 8, "madenci": 7, "avci": 7}
VD_SURE = {"bitki": 60, "madenci": 60, "avci": 40}
VD_BOS, VD_YENI = 8, (20, 60)
VADI = {"nodes": [], "seq": 0, "wait": []}


def vd_spawn(kind, now):
    used = [(n["x"], n["y"]) for n in VADI["nodes"]]
    ok = [sp for sp in VD_REG[kind] if all(abs(sp[0] - x) > 0.05 or abs(sp[1] - y) > 0.06 for x, y in used)]
    sx, sy = R.choice(ok or VD_REG[kind])
    VADI["seq"] += 1
    VADI["nodes"].append({"id": VADI["seq"], "k": kind, "a": R.randrange(4) if kind == "avci" else 0, "x": round(sx + R.uniform(-0.01, 0.01), 4),
                          "y": round(sy + R.uniform(-0.015, 0.015), 4), "s": 0, "by": 0, "byn": "", "bt": 0, "et": 0})


def vd_tick(now):
    if not VADI["nodes"] and not VADI["wait"]:
        for kind, n in VD_N.items():
            for _ in range(n):
                vd_spawn(kind, now)
    for n in VADI["nodes"]:
        if n["by"] and now - n["bt"] > VD_SURE[n["k"]] + 40:   # yarıda bırakılmış toplama kilidi
            n["by"], n["byn"], n["bt"] = 0, "", 0
    for n in [n for n in VADI["nodes"] if n["s"] >= 2 and now - n["et"] > VD_BOS]:
        VADI["nodes"].remove(n)
        VADI["wait"].append([now + R.uniform(*VD_YENI), n["k"]])
    for w in [w for w in VADI["wait"] if w[0] <= now]:
        VADI["wait"].remove(w)
        if sum(1 for n in VADI["nodes"] if n["k"] == w[1]) < VD_N[w[1]]:
            vd_spawn(w[1], now)


def vd_view(uid, now):
    out = ms_view(uid, now)
    out["now"] = now
    out["nodes"] = [{"id": n["id"], "k": n["k"], "a": n["a"], "x": n["x"], "y": n["y"], "s": n["s"], "by": n["byn"], "mine": n["by"] == uid,
                     "left": max(0, round(n["bt"] + VD_SURE[n["k"]] - now)) if n["by"] else 0} for n in VADI["nodes"]]
    return out


def vadi_info(authorization):
    u = auth(authorization)
    now = time.time()
    with LOCK:
        vd_tick(now)
        return vd_view(u["id"], now)


def vadi_basla(b, authorization):
    """Toplamaya başla: nokta bu oyuncuya kilitlenir (aynı anda tek nokta)."""
    u = auth(authorization)
    now = time.time()
    with LOCK:
        vd_tick(now)
        p = ms_get(u["id"])
        n = next((x for x in VADI["nodes"] if x["id"] == int(b.get("id") or 0)), None)
        if not n or n["s"] >= 2:
            raise HTTPException(409, "Bu nokta tükenmiş")
        if not p.get("p"):
            raise HTTPException(409, "Önce bir meslek seç")
        if n["k"] != p["p"]:
            raise HTTPException(409, "Bunu yalnızca kendi mesleğinle toplayabilirsin")
        if n["by"] and n["by"] != u["id"]:
            raise HTTPException(409, "Bu noktayı şu an %s topluyor" % n["byn"])
        if ms_hak(u["id"], now)[0] < 1:
            raise HTTPException(409, "Toplama hakkın bitti; her saat 1 hak dolar")
        for o in VADI["nodes"]:
            if o["by"] == u["id"] and o is not n:
                o["by"], o["byn"], o["bt"] = 0, "", 0
        if n["by"] != u["id"]:
            n["by"], n["byn"], n["bt"] = u["id"], u["username"], now
        return vd_view(u["id"], now)


def vadi_iptal(authorization):
    u = auth(authorization)
    now = time.time()
    with LOCK:
        for o in VADI["nodes"]:
            if o["by"] == u["id"]:
                o["by"], o["byn"], o["bt"] = 0, "", 0
        return vd_view(u["id"], now)


def vadi_bitir(b, authorization):
    """Toplama bitti: süre sunucuda denetlenir, 1 hak harcanır, malzeme sunucuda belirlenir."""
    u = auth(authorization)
    now = time.time()
    with LOCK:
        vd_tick(now)
        n = next((x for x in VADI["nodes"] if x["id"] == int(b.get("id") or 0)), None)
        if not n or n["by"] != u["id"]:
            raise HTTPException(409, "Toplama yarıda kaldı")
        if now - n["bt"] < VD_SURE[n["k"]] - 2:
            raise HTTPException(409, "Toplama henüz bitmedi")
        p = ms_get(u["id"])
        if p.get("p") != n["k"]:
            raise HTTPException(409, "Bunu yalnızca kendi mesleğinle toplayabilirsin")
        if ms_hak(u["id"], now)[0] < 1:
            raise HTTPException(409, "Toplama hakkın bitti; her saat 1 hak dolar")
        ms_hak(u["id"], now, use=1)
        rew, up = ms_reward(u["id"], p, n["k"], n["a"])
        n["s"] = 2 if n["k"] == "avci" else n["s"] + 1
        n["by"], n["byn"], n["bt"] = 0, "", 0
        if n["s"] >= 2:
            n["et"] = now
        out = vd_view(u["id"], now)
    out["rew"], out["up"] = rew, up
    return out

YK_SIFIR_FIYAT = 1000  # Yetenek Sıfırlama Parşömeni (Mağaza, elmas)


PERI_ODDS = (47.25, 29, 15, 6, 2.5, 0.25)   # Sıradan → Mitik (%) — istemcideki peri.js ile aynı (Mitik %0,5 → %0,25)
PERI_MAXLV, PERI_COST1, PERI_COST10 = 50, 300, 2700


def peri_cagir(b, authorization):
    """Peri çağırma sunucuda yapılır: elmas kayıttan düşülür, periler kayda yazılır (rev artar), istemci dönen kaydı yükler.
    Böylece çağrılan periler ve harcanan elmas hiçbir zaman kaybolmaz ya da geri sarılmaz."""
    u = auth(authorization)
    n = 10 if int((b or {}).get("n") or 1) >= 10 else 1
    cost = PERI_COST10 if n == 10 else PERI_COST1
    with LOCK:
        cur = q("SELECT rev, state FROM saves WHERE user_id = ?", (u["id"],), one=True)
        if not cur:
            raise HTTPException(404, "Kayıt bulunamadı")
        st = json.loads(cur["state"])
        if int(st.get("level") or 1) < 20:
            raise HTTPException(409, "Periler 20. seviyede açılır")
        gems = int(st.get("gems") or 0)
        if gems < cost:
            raise HTTPException(409, "Yetersiz elmas")
        P = st.get("peri") if isinstance(st.get("peri"), dict) else {}
        own = P.get("own") if isinstance(P.get("own"), dict) else {}
        own = {k: max(1, min(PERI_MAXLV, int(v))) for k, v in own.items() if k in PERI_R and isinstance(v, (int, float)) and not isinstance(v, bool)}
        gems -= cost
        got = []
        for _ in range(n):
            x, r = R.random() * 100, 0
            while r < 5 and x >= PERI_ODDS[r]:
                x -= PERI_ODDS[r]
                r += 1
            pid = R.choice([k for k, v in PERI_R.items() if v == r])
            if pid not in own:
                own[pid] = 1
                tag = "YENİ"
                if not P.get("on"):
                    P["on"] = pid
            elif own[pid] < PERI_MAXLV:
                own[pid] += 1
                tag = "+1 seviye (%d)" % own[pid]
            else:
                gems += 50
                tag = "+50 elmas"
            got.append([pid, tag])
        P["own"] = own
        if P.get("on") not in own:
            P["on"] = next(iter(own), None)
        st["peri"], st["gems"] = P, gems
        rev = int(cur["rev"]) + 1
        q("UPDATE saves SET state = ?, rev = ?, updated = ? WHERE user_id = ?", (json.dumps(st, ensure_ascii=False, separators=(",", ":")), rev, time.time(), u["id"]), commit=True)
    return {"ok": True, "state": st, "rev": rev, "got": got}


# Pet ve binek yumurtaları: açma sunucuda yapılır (istemcideki data.js ile aynı oranlar ve havuzlar)
EGG_ODDS = (47.05, 29, 15, 6, 2.5, 0.25, 0.2)   # Mitik %0,25 · İlahi %0,2 (yalnızca binekte; pet yumurtasında İlahi yok, o pay Sıradan sayılır)
EGG_REFUND = (0.2, 0.3, 0.4, 0.6, 0.8, 1, 1)
EGG_COST = {"pet": 500, "mount": 1000}
EGG_POOL = {
    "pet": [["penguen", "kirkurt", "yaban", "deve"], ["maymun", "koc", "vasak"], ["panda", "leopar", "kizilpanda"], ["kartal", "baykus", "tosbaga"],
            ["bozayi", "ateskurt", "gecepars"], ["grifon", "tuncejder", "buzejder", "ateskusu"]],
    "mount": [["altindeve", "esek", "bozgergedan"], ["ayazkurdu", "magaraayisi", "gokkoc", "devakrep", "doruat"], ["golgepars", "kaplumbaga", "semender", "bozgrifon"],
              ["gergedan", "tulpar", "hayaletat", "kilicdis", "buzkaplan"], ["karaaslan", "karaat", "kerberos", "alevat", "simurg", "altinayi"], ["akgeyik", "mamut", "karaejder", "gecekaplan"], ["ilahiejder", "ilahibalina", "ilahipegasus", "ilahifeniks"]],
}


def yumurta_ac(b, authorization):
    """Pet / Binek Yumurtası açma: elmas (ya da ücretsiz yumurta) kayıttan düşülür, çıkan yoldaş kayda yazılır (rev artar)."""
    u = auth(authorization)
    t = str((b or {}).get("t") or "")
    if t not in EGG_COST:
        raise HTTPException(400, "Geçersiz yumurta")
    with LOCK:
        cur = q("SELECT rev, state FROM saves WHERE user_id = ?", (u["id"],), one=True)
        if not cur:
            raise HTTPException(404, "Kayıt bulunamadı")
        st = json.loads(cur["state"])
        eggs = st.get("eggs") if isinstance(st.get("eggs"), dict) else {}
        eggs = {"pet": int(eggs.get("pet") or 0), "mount": int(eggs.get("mount") or 0)}
        gems = int(st.get("gems") or 0)
        free = eggs[t] > 0
        if free:
            eggs[t] -= 1
        else:
            if gems < EGG_COST[t]:
                raise HTTPException(409, "Yetersiz elmas")
            gems -= EGG_COST[t]
        pets = st.get("pets") if isinstance(st.get("pets"), dict) else {}
        owned = [x for x in (pets.get("owned") or []) if isinstance(x, str)]
        x, r = R.random() * 100, 0
        for i, o in enumerate(EGG_ODDS):
            x -= o
            if x < 0:
                r = i
                break
        if r >= len(EGG_POOL[t]):
            r = 0
        pool = [p for p in EGG_POOL[t][r] if p not in owned]
        out = {"t": t, "r": r}
        if pool:
            pid = R.choice(pool)
            if t == "mount" and r == 6:
                sys_chat("dunya", f"✨ {u['username']} Binek Yumurtası'ndan İLAHİ binek çıkardı: {ILAHI_MT_AD.get(pid, pid)}!")
            owned.append(pid)
            key = "pet" if t == "pet" else "mount"
            if not pets.get(key):
                pets[key] = pid
            out["id"] = pid
        else:
            ref = round(EGG_COST[t] * EGG_REFUND[r])
            gems += ref
            out["ref"] = ref
        pets["owned"] = owned
        st["pets"], st["eggs"], st["gems"] = pets, eggs, gems
        rev = int(cur["rev"]) + 1
        q("UPDATE saves SET state = ?, rev = ?, updated = ? WHERE user_id = ?", (json.dumps(st, ensure_ascii=False, separators=(",", ":")), rev, time.time(), u["id"]), commit=True)
    return {"ok": True, "state": st, "rev": rev, "egg": out}


def yetenek_sifirla(authorization):
    """Yetenek Sıfırlama Parşömeni: sunucudaki kayıtta tüm yetenekler 1. seviyeye döner, harcanan Yetenek Kitapları iade edilir.
    Kayıt doğrudan sunucuda değişir (rev artar); istemci dönen kaydı yükler."""
    u = auth(authorization)
    with LOCK:
        cur = q("SELECT rev, state FROM saves WHERE user_id = ?", (u["id"],), one=True)
        if not cur:
            raise HTTPException(404, "Kayıt bulunamadı")
        st = json.loads(cur["state"])
        mats = st.setdefault("mats", {})
        if int(mats.get("yksifir") or 0) < 1:
            raise HTTPException(409, "Yetenek Sıfırlama Parşömenin yok")
        sk = st.get("sk") if isinstance(st.get("sk"), dict) else {}
        lv = sk.get("lv") if isinstance(sk.get("lv"), dict) else {}
        back = sum(max(0, int(v) - 1) for v in lv.values() if isinstance(v, (int, float)) and not isinstance(v, bool))
        if back < 1:
            raise HTTPException(409, "Sıfırlanacak yetenek seviyesi yok")
        key = "kt_" + str(st.get("cls") or "muhafiz")
        sk["lv"] = {}
        st["sk"] = sk
        mats["yksifir"] = int(mats["yksifir"]) - 1
        mats[key] = int(mats.get(key) or 0) + back
        rev = int(cur["rev"]) + 1
        q("UPDATE saves SET state = ?, rev = ?, updated = ? WHERE user_id = ?", (json.dumps(st, ensure_ascii=False, separators=(",", ":")), rev, time.time(), u["id"]), commit=True)
        m = json.loads(u["meta"] or "{}")
        if isinstance(m.get("sk3"), list):
            m["sk3"] = [[x[0], 1] for x in m["sk3"] if isinstance(x, list) and x]
            q("UPDATE users SET meta = ? WHERE id = ?", (json.dumps(m), u["id"]), commit=True)
    return {"ok": True, "state": st, "rev": rev, "back": back, "book": key}


def orman_ceza_ok(b, authorization):
    """Ölen oyuncu sandıkla kaybettiklerini kendi kaydından düştü."""
    u = auth(authorization)
    ids = {int(x) for x in (b.get("ids") or []) if str(x).isdigit()}
    with LOCK:
        lst = [c for c in json.loads(kv_get("oceza:%d" % u["id"]) or "[]") if c["id"] not in ids]
        kv_set("oceza:%d" % u["id"], json.dumps(lst))
    return {"ok": True}


OR_ONUR_W, OR_ONUR_L = 30, 20   # PK: kazanan onur kazanır, kaybeden onur kaybeder (ekipman ve altın düşmez)


def orman_drop_of(uid, is_bot):
    """PK'de ölen oyuncu ekipman ya da altın kaybetmez; yalnızca biraz onur puanı kaybeder (0'ın altına düşmez)."""
    st = botlar.load_state(uid) if is_bot else (lambda r: json.loads(r["state"]) if r else {})(q("SELECT state FROM saves WHERE user_id = ?", (uid,), one=True))
    lose = min(OR_ONUR_L, int((st.get("mats") or {}).get("onur") or 0))
    rew = {"mats": {"onur": OR_ONUR_W, "sp": RT_SP_PK}}   # PK: az miktarda savaş puanı da verir
    pen = {"onur": lose} if lose else None
    if is_bot and lose:
        st.setdefault("mats", {})["onur"] = max(0, int(st["mats"].get("onur") or 0) - lose)
        botlar.store_state(uid, st, time.time())
        pen = None
    return rew, pen, lose


OR_SAFE_ST = {}   # kullanıcı id -> (güvenli alanda mı, zaman)


def orman_safe(uid, now):
    v = OR_SAFE_ST.get(uid)
    return bool(v and v[0] and now - v[1] < 30)


def orman_in(uid, now, bots):
    a = TOWN_AREA.get(uid)
    if a and now - a[2] < AREA_TTL:
        return a[0] == "orman"
    return uid in bots and bot_area(uid, 0, now) == "orman"


def orman_saldir(b, authorization):
    if ORMAN_KAPALI:
        raise HTTPException(410, "Karanlık Orman kaldırıldı")
    """PK: Karanlık Orman'daki bir oyuncuya saldırı. Kazanan 1 Dark Energy harcar ve onur kazanır; kaybeden onur kaybeder ve güvenli alanda yeniden doğar."""
    u = auth(authorization)
    now = time.time()
    ma = json.loads(u["meta"] or "{}")
    if not ma.get("hp"):
        raise HTTPException(400, "Önce oyuna girip kahramanını kaydetmelisin")
    if int(ma.get("l") or 1) < ORMAN_OPEN:
        raise HTTPException(409, "Karanlık Orman %d. seviyede açılır" % ORMAN_OPEN)
    t = q("SELECT id, username, meta FROM users WHERE username = ?", (str(b.get("n") or "")[:32],), one=True)
    if not t or t["id"] == u["id"]:
        raise HTTPException(404, "Oyuncu bulunamadı")
    try:
        bots = set(botlar.bot_ids())
    except Exception:
        bots = set()
    with LOCK:
        if orman_en(u["id"], now)[0] < 1:
            raise HTTPException(409, "Dark Energy kalmadı: pasif durumdasın")
        if not orman_in(t["id"], now, bots) or now - (q("SELECT last_seen FROM users WHERE id = ?", (t["id"],), one=True)["last_seen"] or 0) > ONLINE_SEC * 3:
            raise HTTPException(409, "Bu oyuncu artık Karanlık Orman'da değil")
        if orman_en(t["id"], now)[0] < 1:
            raise HTTPException(409, "Bu oyuncu pasif durumda (Dark Energy yok), saldırılamaz")
        if orman_safe(t["id"], now):
            raise HTTPException(409, "Bu oyuncu güvenli alanda, saldırılamaz")
        key = "opk:%d:%d" % (u["id"], t["id"])
        if now - float(kv_get(key) or 0) < 60:
            raise HTTPException(429, "Aynı oyuncuya 1 dakika içinde tekrar saldıramazsın")
        kv_set(key, str(now))
        mb = json.loads(t["meta"] or "{}")
        if int(mb.get("hp", 0) or 0) <= 10:
            L = int(mb.get("l") or 1)
            mb.update({"c": mb.get("c") or "muhafiz", "l": L, **{k: round(v) for k, v in sim.ref_hero(L).items()}})
        ma["n"], mb["n"] = u["username"], t["username"]
        res = sim.duel(sim.player_from_meta(ma), sim.player_from_meta(mb), seed=(u["id"], t["id"], now))
        win = bool(res["win"])
        wid, lid = (u["id"], t["id"]) if win else (t["id"], u["id"])
        wn, ln = (u["username"], t["username"]) if win else (t["username"], u["username"])
        rew, pen, lost = orman_drop_of(lid, lid in bots)
        if pen:
            seq = int(kv_get("oceza_seq") or "0") + 1
            kv_set("oceza_seq", str(seq))
            pen.update({"id": seq, "by": wn, "t": now})
            lst = json.loads(kv_get("oceza:%d" % lid) or "[]")[-20:] + [pen]
            kv_set("oceza:%d" % lid, json.dumps(lst))
        cid = 0
        if wid not in bots and orman_en(wid, now)[0] >= 1:
            orman_en(wid, now, use=1)
            if win:
                grant_add(wid, rew)   # onur hemen verilir (istemci yanıttaki rew'i uygular)
            else:
                send_mail(wid, "orman", "Karanlık Orman: saldırıyı püskürttün", f"{ln} sana Karanlık Orman'da saldırdı ve kaybetti. +{OR_ONUR_W} onur kazandın.", rew)
        out = orman_view(u["id"], now)
    kb_ilerle(wid, "pk", 1)   # PK zaferi kardeşlerin ortak görevine sayılır
    pk_txt = f"{wn}, Karanlık Orman'da {ln} adlı oyuncuyu öldürdü ve {OR_ONUR_W} onur kazandı!"
    sys_chat("dunya", pk_txt, red=True)   # PK öldürmeleri genel sohbette ve savaş sekmesinde kırmızı görünür
    sys_chat("savas", pk_txt, red=True)
    pub = lambda mm: {k: mm.get(k) for k in ("c", "l", "p", "hp", "atk", "def", "crit", "block", "cd", "ls", "sk", "sk3", "wp", "au", "tt", "rk", "sp", "dg", "pn", "rd", "md", "mc", "hl", "rg", "kr", "cc", "su", "sh", "as", "rs", "pb", "pr", "mh", "pp", "ps", "pt", "kn")}
    out.update({"win": win, "t": res["t"], "a": pub(ma), "b": pub(mb), "hpf": [res["pa"], res["pb"]], "sandik": 0, "rew": rew if win and wid not in bots else None, "onurW": OR_ONUR_W, "onurL": lost,
                "me": {"n": u["username"], "c": ma.get("c"), "l": ma.get("l", 1)}, "foe": {"n": t["username"], "c": mb.get("c"), "l": mb.get("l", 1)}})
    return out


def dostluk(b, authorization):
    """Dostluk maçı: iki oyuncunun da sunucudaki kayıtlı statlarıyla, sunucuda tek bir simülasyon (arena ve PK ile aynı).
    Böylece sonucu kim başlatırsa başlatsın iki taraf için de aynı kurallarla hesaplanır; kazanan bir şey kazanmaz, kaybeden bir şey kaybetmez."""
    u = auth(authorization)
    name = str(b.get("n") or "").strip()
    t = q("SELECT id, username, meta FROM users WHERE username = ? COLLATE NOCASE", (name,), one=True)
    if not t:
        raise HTTPException(404, "Oyuncu bulunamadı")
    if t["id"] == u["id"]:
        raise HTTPException(409, "Kendinle dostluk maçı yapamazsın")
    ma, mb = json.loads(u["meta"] or "{}"), json.loads(t["meta"] or "{}")
    if int(ma.get("hp", 0) or 0) <= 10:
        raise HTTPException(409, "Karakterin henüz düelloya hazır değil")
    if int(mb.get("hp", 0) or 0) <= 10 or not mb.get("c"):
        raise HTTPException(409, "Bu oyuncu henüz düelloya hazır değil")
    ma["n"], mb["n"] = u["username"], t["username"]
    res = sim.duel(sim.player_from_meta(ma), sim.player_from_meta(mb), seed=(u["id"], t["id"], time.time()))
    pub = lambda mm: {k: mm.get(k) for k in ("c", "l", "p", "hp", "atk", "def", "crit", "block", "cd", "ls", "sk", "sk3", "wp", "au", "tt", "rk", "sp", "dg", "pn", "rd", "md", "mc", "hl", "rg", "kr", "cc", "su", "sh", "as", "rs", "cr", "kn", "pt", "pb", "pr", "mh", "pp", "ps")}
    return {"ok": True, "win": bool(res["win"]), "t": res["t"], "a": pub(ma), "b": pub(mb), "hpf": [res["pa"], res["pb"]],
            "me": {"n": u["username"]}, "foe": {"n": t["username"]}}


# ======================= Kristal Madeni (sunucuda ortak kristaller) =======================
# Haritada aynı anda MADEN_N kristal bulunur; herkes aynı kristalleri görür. Bir kristali aynı anda yalnızca bir oyuncu kazar.
# Kazma 60 sn sürer; iptal edilirse ödül yok. Oyuncunun 10 kazma hakkı vardır, her saatte 1 dolar; tamamlanan kazma 1 hak harcar. Her kristal 2 kez kazılır (dolu -> yarı -> tükenmiş); tükenen kristal bir süre
# 3. karede görünür, sonra kaybolur ve haritanın rastgele boş, uygun bir noktasında yenisi belirir.
MADEN_SPOTS = [[84.9, 59.8], [8.9, 30.5], [45.3, 64.6], [22.4, 76.8], [66.1, 81.7], [29.7, 32.9], [55.7, 30.5], [76.6, 30.5], [81.8, 89.0], [52.6, 89.0], [9.9, 72.0], [34.9, 81.7], [42.2, 35.4], [95.3, 50.0], [19.3, 40.2], [55.7, 54.9], [28.6, 57.3], [75.5, 67.1], [18.2, 59.8], [37.0, 59.8], [48.4, 47.6], [78.6, 47.6], [74.5, 84.1], [27.6, 89.0], [58.9, 79.3], [35.9, 42.7], [15.1, 81.7], [68.2, 67.1], [48.4, 30.5], [82.8, 35.4]]   # (x %, y %) kristalin yere bastığı nokta
MADEN_N, MADEN_SURE, MADEN_BOS, MADEN_YENI = 12, 60, 45, (30, 90)
MADEN = {"nodes": [], "seq": 0, "wait": []}
MADEN_HAK, MADEN_HAK_SN = 10, 3600   # kazma hakkı: en çok 10; her saatte 1 dolar (tamamlanan her kazma 1 hak harcar)


def maden_hak(uid, now, use=0):
    """Oyuncunun kazma hakkı: (hak, sonraki hakka kalan sn). use=1 ise bir hak düşer."""
    try:
        raw = kv_get("mhak:%d" % uid)
        h = json.loads(raw or "null") or {"n": MADEN_HAK, "t": now}
    except Exception:
        raw, h = None, {"n": MADEN_HAK, "t": now}
    full0 = h["n"] >= MADEN_HAK
    if h["n"] >= MADEN_HAK:
        h["t"] = now
    else:
        k = int((now - h["t"]) // MADEN_HAK_SN)
        if k > 0:
            h["n"] = min(MADEN_HAK, h["n"] + k)
            h["t"] = now if h["n"] >= MADEN_HAK else h["t"] + k * MADEN_HAK_SN
    if use:
        if h["n"] >= MADEN_HAK:
            h["t"] = now
        h["n"] = max(0, h["n"] - use)
    if use or raw is None or not (full0 and h["n"] >= MADEN_HAK) and json.dumps(h) != raw:
        kv_set("mhak:%d" % uid, json.dumps(h))
    return h["n"], (0 if h["n"] >= MADEN_HAK else max(0, round(h["t"] + MADEN_HAK_SN - now)))


def maden_free_spot(now):
    used = [(n["x"], n["y"]) for n in MADEN["nodes"]]
    ok = [sp for sp in MADEN_SPOTS if all(abs(sp[0] - x) > 6 or abs(sp[1] - y) > 10 for x, y in used)]
    return R.choice(ok or MADEN_SPOTS)


def maden_spawn(now):
    x, y = maden_free_spot(now)
    MADEN["seq"] += 1
    MADEN["nodes"].append({"id": MADEN["seq"], "x": x, "y": y, "s": 0, "by": 0, "byn": "", "bt": 0, "et": 0, "born": now})


def maden_tick(now):
    if not MADEN["nodes"] and not MADEN["wait"]:
        try:
            old = json.loads(kv_get("maden") or "{}")
            if old.get("nodes"):
                MADEN.update(old)
        except Exception:
            pass
        while len(MADEN["nodes"]) < MADEN_N:
            maden_spawn(now)
    for n in MADEN["nodes"]:
        if n["by"] and now - n["bt"] > MADEN_SURE + 40:   # terk edilmiş kazma kilidi
            n["by"], n["byn"], n["bt"] = 0, "", 0
    gone = [n for n in MADEN["nodes"] if n["s"] >= 2 and now - n["et"] > MADEN_BOS]
    for n in gone:
        MADEN["nodes"].remove(n)
        MADEN["wait"].append(now + R.uniform(*MADEN_YENI))
    due = [w for w in MADEN["wait"] if w <= now]
    for w in due:
        MADEN["wait"].remove(w)
        if len(MADEN["nodes"]) < MADEN_N:
            maden_spawn(now)


def maden_save():
    kv_set("maden", json.dumps(MADEN))


def maden_view(uid, now):
    hak, sonraki = maden_hak(uid, now)
    return {"now": now, "sure": MADEN_SURE, "hak": hak, "hakMax": MADEN_HAK, "hakSn": sonraki, "nodes": [{"id": n["id"], "x": n["x"], "y": n["y"], "s": n["s"], "by": n["byn"], "left": max(0, round(n["bt"] + MADEN_SURE - now)) if n["by"] else 0,
                                                       "mine": n["by"] == uid, "gone": max(0, round(n["et"] + MADEN_BOS - now)) if n["s"] >= 2 else 0} for n in MADEN["nodes"]]}


def maden_info(authorization):
    u = auth(authorization)
    now = time.time()
    with LOCK:
        maden_tick(now)
        return maden_view(u["id"], now)


MADEN_OPEN = 20   # Kristal Madeni 20. seviyede açılır


def maden_kaz(c, authorization):
    u = auth(authorization)
    now = time.time()
    if orman_level(u) < MADEN_OPEN:
        raise HTTPException(409, "Kristal Madeni %d. seviyede açılır" % MADEN_OPEN)
    with LOCK:
        maden_tick(now)
        n = next((x for x in MADEN["nodes"] if x["id"] == int(c.id or 0)), None)
        if not n or n["s"] >= 2:
            raise HTTPException(409, "Bu kristal tükenmiş")
        if n["by"] and n["by"] != u["id"]:
            raise HTTPException(409, "Bu kristali şu an %s kazıyor" % n["byn"])
        if maden_hak(u["id"], now)[0] < 1:
            raise HTTPException(409, "Kazma hakkın kalmadı. Her saatte 1 hak dolar (en çok 10).")
        for o in MADEN["nodes"]:   # aynı anda tek kristal
            if o["by"] == u["id"] and o is not n:
                o["by"], o["byn"], o["bt"] = 0, "", 0
        if n["by"] != u["id"]:
            n["by"], n["byn"], n["bt"] = u["id"], u["username"], now
        maden_save()
        return maden_view(u["id"], now)


def maden_iptal(authorization):
    u = auth(authorization)
    now = time.time()
    with LOCK:
        for o in MADEN["nodes"]:
            if o["by"] == u["id"]:
                o["by"], o["byn"], o["bt"] = 0, "", 0
        maden_save()
        return maden_view(u["id"], now)


RUH_RN = {4: "Efsanevi", 5: "Mitik"}


def ruh_duyur(c, authorization):
    """Ruh Gücü'nde Efsanevi ya da Mitik top çıkınca tüm oyunculara duyuru (sohbet + tüm ekranlarda sarı bant).
    Top kayıtta gerçekten olmalı; aynı top bir kez duyurulur."""
    u = auth(authorization)
    now = time.time()
    oid = str(getattr(c, "id", "") or "")[:40]
    sv = q("SELECT state FROM saves WHERE user_id = ?", (u["id"],), one=True)
    try:
        st = json.loads(sv["state"]) if sv else {}
    except Exception:
        st = {}
    ruh = st.get("ruh") if isinstance(st.get("ruh"), dict) else {}
    tops = [b for b in list(ruh.get("bag") or []) + list(ruh.get("eq") or []) if isinstance(b, dict)]
    b = next((x for x in tops if str(x.get("id")) == oid), None)
    if not b or int(b.get("r") or 0) not in RUH_RN:
        raise HTTPException(404, "Ruh topu bulunamadı")
    k = "ruhann:%d" % u["id"]
    seen = kv_get(k) or {"ids": [], "t": 0}
    if oid in seen["ids"]:
        return {"ok": True}
    if now - seen.get("t", 0) < 5:
        raise HTTPException(429, "Biraz bekle")
    seen["ids"] = (seen["ids"] + [oid])[-200:]
    seen["t"] = now
    kv_set(k, seen)
    txt = f"{u['username']} Ruh Gücü'nde {RUH_RN[int(b['r'])]} ruh taşı buldu!"
    kv_set("ann", {"id": int(now * 1000), "text": txt, "ts": now, "k": "ruh"})
    sys_chat("dunya", txt)
    return {"ok": True}


def maden_bitir(c, authorization):
    u = auth(authorization)
    now = time.time()
    with LOCK:
        maden_tick(now)
        n = next((x for x in MADEN["nodes"] if x["id"] == int(c.id or 0)), None)
        if not n or n["by"] != u["id"]:
            raise HTTPException(409, "Kazma yarıda kaldı")
        if now - n["bt"] < MADEN_SURE - 2:
            raise HTTPException(409, "Kazma henüz bitmedi")
        if maden_hak(u["id"], now)[0] < 1:
            raise HTTPException(409, "Kazma hakkın kalmadı")
        maden_hak(u["id"], now, use=1)
        k = 1   # her kazma 1 Kristal Özü
        n["s"] += 1
        n["by"], n["byn"], n["bt"] = 0, "", 0
        if n["s"] >= 2:
            n["et"] = now
        maden_save()
        grant_add(u["id"], {"mats": {"koz": k}})
        out = maden_view(u["id"], now)
    out["rew"] = {"koz": k}
    return out


def chat(since, authorization):
    u = auth(authorization)
    meta = json.loads(u["meta"] or "{}")
    chs = visible_ch(meta, u["id"])
    if since <= 0:
        rows = []
        for ch in chs:
            rows += q("SELECT * FROM (SELECT * FROM messages WHERE ch = ? ORDER BY id DESC LIMIT 60) ORDER BY id", (ch,))
        rows.sort(key=lambda r: r["id"])
    else:
        rows = q(f"SELECT * FROM messages WHERE id > ? AND ch IN ({','.join('?' * len(chs))}) ORDER BY id LIMIT 200", (since, *chs))
    last = q("SELECT MAX(id) m FROM messages", one=True)["m"] or 0
    msgs = [{"id": r["id"], "ch": r["ch"] if r["ch"] in ("dunya", "savas") else "lonca" if r["ch"].startswith("lonca:") else "krallik", "who": r["user"], "kd": r["kingdom"], "msg": r["text"], "sys": bool(r["sys"]), "red": r["sys"] == 2, "t": r["ts"]} for r in rows]
    rkm = chat_ranks({m["who"] for m in msgs if not m["sys"]})   # sohbette ismin başında küçük rütbe ikonu
    for m in msgs:
        if rkm.get(m["who"]):
            m["rk"] = rkm[m["who"]]
    mail_n = q("SELECT COUNT(*) n FROM mail WHERE user_id = ? AND (read = 0 OR (rew IS NOT NULL AND claimed = 0))", (u["id"],), one=True)["n"]
    return {"msgs": msgs, "last": max(last, since), "online": online_list(), "mail": mail_n, "now": time.time(), "ann": kv_get("ann"), "ruler": (kv_get("ruler") or {}).get("n"), "gms": gm_names(), "dm": dm_unread(u["id"]),
            "hans": han_names(), "kwown": (kv_get("kw") or {}).get("own"), "live": LIVE.get(u["id"])}


def chat_post(c, authorization):
    u = auth(authorization)
    meta = json.loads(u["meta"] or "{}")
    text = re.sub(r"[\x00-\x1f\x7f]", " ", c.text).strip()[:200]
    if not text:
        raise HTTPException(400, "Boş mesaj")
    if c.ch not in ("dunya", "krallik", "lonca", "savas") or (c.ch == "savas" and not c.sys):
        raise HTTPException(400, "Geçersiz kanal")     # Savaş kanalı yalnızca bildirimler içindir, oyuncular yazamaz
    ml = sanc_left(u["id"], "mute")
    if ml and not c.sys:
        raise HTTPException(403, "Susturuldun. Kalan süre: " + dur_text(ml))
    gch = None
    if c.ch == "lonca":
        gm = q("SELECT guild_id FROM gmembers WHERE user_id = ?", (u["id"],), one=True)
        if not gm:
            raise HTTPException(400, "Bir loncaya üye değilsin")
        gch = f"lonca:{gm['guild_id']}"
    now = time.time()
    key = (u["id"], c.sys)
    if now - LAST_MSG.get(key, 0) < (3 if c.sys else 0.7):
        raise HTTPException(429, "Çok hızlı yazıyorsun, biraz bekle")
    if c.sys and u["username"].lower() not in text.lower():
        raise HTTPException(400, "Geçersiz sistem mesajı")
    LAST_MSG[key] = now
    ch = gch or (c.ch if c.ch in ("dunya", "savas") else "krallik:" + kd_of(meta))
    q("INSERT INTO messages (ch, user, kingdom, text, sys, ts) VALUES (?, ?, ?, ?, ?, ?)", (ch, "Sistem" if c.sys else u["username"], meta.get("kd"), text, 1 if c.sys else 0, now), commit=True)
    q("DELETE FROM messages WHERE id < (SELECT MAX(id) - 5000 FROM messages)", commit=True)
    if not c.sys:
        botlar.on_player_chat(u, c.ch, text)
    return {"ok": True}


def players(authorization):
    auth(authorization)
    cutoff = time.time() - ONLINE_SEC
    rows = q("SELECT id, username, login, meta, last_seen FROM users WHERE meta != '{}'")
    out = []
    for r in rows:
        if is_gm_user(r):
            continue
        m = json.loads(r["meta"])
        out.append({"n": r["username"], "c": m.get("c"), "l": m.get("l", 1), "p": m.get("p", 0), "a": m.get("a", 0), "k": m.get("k", 0), "kd": m.get("kd"), "rk": int(m.get("rk", 0) or 0), "on": r["last_seen"] > cutoff})
    out.sort(key=lambda x: -x["p"])
    return {"players": out[:100], "total": len(out), "online": sum(1 for x in out if x["on"])}


HEYKEL = {"t": 0, "top": []}


def heykel(authorization):
    """Kasabadaki heykeller: güç sıralamasındaki ilk 3 oyuncu (görünümleriyle). 60 sn önbellek."""
    auth(authorization)
    now = time.time()
    if now - HEYKEL["t"] > 60:
        out = []
        for r in q("SELECT id, username, login, meta FROM users WHERE meta != '{}'"):
            if is_gm_user(r):
                continue
            m = json.loads(r["meta"] or "{}")
            out.append({"n": r["username"], "c": m.get("c"), "l": m.get("l", 1), "p": m.get("p", 0), "sk": m.get("sk", ""), "kn": m.get("kn", ""), "kd": m.get("kd"), "wp": int(m.get("wp", 0) or 0), "au": int(m.get("au", 0) or 0), "tt": m.get("tt", ""), "rk": int(m.get("rk", 0) or 0)})
        out.sort(key=lambda x: -(x["p"] or 0))
        HEYKEL.update(t=now, top=out[:3])
    return {"top": HEYKEL["top"]}


def arena(authorization):
    u = auth(authorization)
    me = json.loads(u["meta"] or "{}")
    rows = q("SELECT id, username, login, meta FROM users WHERE id != ? AND meta != '{}'", (u["id"],))
    cands = [json.loads(r["meta"]) for r in rows if not is_gm_user(r)]
    cands = [m for m in cands if m.get("hp", 0) > 10 and m.get("atk", 0) > 1]
    # Rakip bul: güce bakmadan tüm kayıtlı oyuncular ve botlar arasından tamamen rastgele tek rakip
    if not cands:
        return {"opp": None, "opps": []}
    m = secrets.SystemRandom().choice(cands)
    return {"opp": m, "opps": [m]}



# ======================= Haftalık Arena Sıralaması ve Arena Sandığı =======================
# Hafta Pazartesi 00:00 (İstanbul) başlar. Haftalık arena puanı sunucuda tutulur (kv 'apuan:uid'); her hafta 0'dan başlar, oyuncu
# kayıtlarına dokunulmaz. Arena savaşları sunucuda yapılır; saldırılan oyuncuya rapor yazılır (kv 'arap:uid').
# Hafta bitince ilk 100'e Arena Sandığı verilir (sunucuda tutulur: kv 'asand:uid').
AH_ODUL = ((1, 10), (2, 8), (3, 6), (10, 4), (20, 3), (50, 2), (100, 1))
AH_CACHE = {"t": 0, "rows": None}


def ah_week(now):
    return (int((now + 10800) // 86400) + 3) // 7


def ah_end(w):
    return ((w + 1) * 7 - 3) * 86400 - 10800


def ah_chests_for(rank):
    for lim, n in AH_ODUL:
        if rank <= lim:
            return n
    return 0


AP_ATK_W, AP_ATK_L, AP_DEF_W, AP_DEF_L = 30, -15, 10, -15   # saldıran kazanır +30 / kaybeder −15 · savunan kazanır +10 / kaybeder −15
AB_MAX, AB_SN = 5, 1800                                        # arena hakkı: en fazla 5, 30 dakikada 1 dolar (sunucuda)


def ap_get(uid, w):
    v = kv_get("apuan:%d" % uid) or {}
    return int(v.get("p") or 0) if v.get("w") == w else 0


def ap_add(uid, w, d):
    p_ = max(0, ap_get(uid, w) + d)
    kv_set("apuan:%d" % uid, {"w": w, "p": p_})
    return p_


def ah_rows(w):
    pts = {}
    for r in q("SELECT k, v FROM kv WHERE k LIKE 'apuan:%'"):
        try:
            v = json.loads(r["v"])
            if v.get("w") == w and int(v.get("p") or 0) > 0:
                pts[int(r["k"].split(":")[1])] = int(v["p"])
        except Exception:
            pass
    if not pts:
        return []
    out = []
    ids = list(pts)
    for k in range(0, len(ids), 400):
        part = ids[k:k + 400]
        for r in q("SELECT id, username, login, meta FROM users WHERE id IN (%s)" % ",".join("?" * len(part)), tuple(part)):
            if is_gm_user(r):
                continue
            m = json.loads(r["meta"] or "{}")
            out.append({"id": r["id"], "n": r["username"], "c": m.get("c"), "l": m.get("l", 1), "g": pts[r["id"]]})
    out.sort(key=lambda x: (-x["g"], x["id"]))
    return out


def arena_hafta_tick(now):
    if now - AH_CACHE.get("tick", 0) < 60:
        return
    AH_CACHE["tick"] = now
    w = ah_week(now)
    st = kv_get("ahafta")
    if not st:
        kv_set("ahafta", {"w": w})
        return
    if st.get("w", w) >= w:
        return
    rows = ah_rows(st.get("w"))[:100]
    son = []
    with LOCK:
        for i, x in enumerate(rows, 1):
            n = ah_chests_for(i)
            if n < 1:
                continue
            kv_set("asand:%d" % x["id"], int(kv_get("asand:%d" % x["id"]) or 0) + n)
            send_mail(x["id"], "turnuva", "Haftalık Arena Ödülü",
                      "Geçen haftanın arena sıralamasında %d. oldun (%d puan). %d Arena Sandığı kazandın! Sandıklarını Arena > Haftalık bölümünden açabilirsin." % (i, x["g"], n))
            son.append({"r": i, "n": x["n"], "c": x["c"], "g": x["g"], "s": n})
        kv_set("ahafta_son", {"w": st.get("w"), "top": son[:10]})
        kv_set("ahafta", {"w": w})
    AH_CACHE["t"] = 0


def ab_tickets(uid, now, use=0):
    v = kv_get("abilet:%d" % uid) or {"n": AB_MAX, "t": now}
    n, t0 = int(v.get("n", AB_MAX)), float(v.get("t", now))
    if n < AB_MAX:
        add = int((now - t0) // AB_SN)
        if add:
            n, t0 = min(AB_MAX, n + add), t0 + add * AB_SN
    else:
        t0 = now
    if use:
        if n < use:
            return None
        if n >= AB_MAX:
            t0 = now
        n -= use
    kv_set("abilet:%d" % uid, {"n": n, "t": t0})
    return n, t0


AR_PUB = ("c", "l", "p", "hp", "atk", "def", "crit", "block", "cd", "ls", "sk", "sk3", "wp", "au", "tt", "rk", "sp", "dg", "pn", "rd", "md", "mc", "hl", "rg", "kr", "cc", "su", "sh", "as", "rs", "pb", "pr", "mh", "pp", "ps", "pt", "kn")


def arena_fight(aid, bid, now, onur=True):
    """Arena savaşı (sunucuda): iki tarafın haftalık puanı güncellenir, iki tarafa da rapor yazılır. Botlar da aynı yoldan savaşır."""
    ra = q("SELECT username, meta FROM users WHERE id = ?", (aid,), one=True)
    rb = q("SELECT username, meta FROM users WHERE id = ?", (bid,), one=True)
    if not ra or not rb:
        return None
    ma, mb = json.loads(ra["meta"] or "{}"), json.loads(rb["meta"] or "{}")
    ma["n"], mb["n"] = ra["username"], rb["username"]
    res = sim.duel(sim.player_from_meta(ma), sim.player_from_meta(mb), seed=(aid, bid, now))
    win = bool(res["win"])
    w = ah_week(now)
    da, db_ = (AP_ATK_W, AP_DEF_L) if win else (AP_ATK_L, AP_DEF_W)
    with LOCK:
        pa, pb = ap_add(aid, w, da), ap_add(bid, w, db_)
        rid = store_report("arena", {"an": ra["username"], "bn": rb["username"], "a": {k: ma.get(k) for k in AR_PUB}, "b": {k: mb.get(k) for k in AR_PUB}, "win": win, "hpf": [res["pa"], res["pb"]]})
        for uid, kind, other, om, won, d in ((aid, "atk", rb["username"], mb, win, da), (bid, "def", ra["username"], ma, not win, db_)):
            lst = (kv_get("arap:%d" % uid) or [])[-39:]
            lst.append({"t": now, "k": kind, "n": other, "c": om.get("c"), "l": om.get("l", 1), "w": 1 if won else 0, "d": d, "id": rid})
            kv_set("arap:%d" % uid, lst)
    AH_CACHE["t"] = 0
    onur_ = random.randint(24, 38) if win and onur else 0
    return {"win": win, "a": {k: ma.get(k) for k in AR_PUB}, "b": {k: mb.get(k) for k in AR_PUB}, "an": ra["username"], "bn": rb["username"], "hpf": [res["pa"], res["pb"]],
            "d": da, "p": pa, "fd": db_, "fp": pb, "onur": onur_, "rid": rid}


def arena_saldir(b, authorization):
    """Oyuncunun arena saldırısı: rastgele rakip (oyuncu ya da bot), 1 arena hakkı harcanır."""
    u = auth(authorization)
    now = time.time()
    me = json.loads(u["meta"] or "{}")
    if not (me.get("hp", 0) > 10 and me.get("atk", 0) > 1):
        raise HTTPException(409, "Kahraman bilgilerin henüz kaydedilmedi, biraz sonra tekrar dene")
    with LOCK:
        if ab_tickets(u["id"], now, use=1) is None:
            raise HTTPException(409, "Arena hakkın yok (30 dakikada 1 dolar)")
    rows = q("SELECT id, username, login, meta FROM users WHERE id != ? AND meta != '{}'", (u["id"],))
    cands = [r for r in rows if not is_gm_user(r)]
    cands = [r for r in cands if (lambda m: m.get("hp", 0) > 10 and m.get("atk", 0) > 1)(json.loads(r["meta"] or "{}"))]
    if not cands:
        with LOCK:
            v = ab_tickets(u["id"], now)
            kv_set("abilet:%d" % u["id"], {"n": min(AB_MAX, v[0] + 1), "t": v[1]})
        raise HTTPException(404, "Şu an arenada rakip yok")
    t = secrets.SystemRandom().choice(cands)
    out = arena_fight(u["id"], t["id"], now)
    kb_ilerle(u["id"], "arena", 1)
    if out["onur"]:
        grant_add(u["id"], {"mats": {"onur": out["onur"]}})
    n, t0 = ab_tickets(u["id"], now)
    out.update({"bilet": n, "biletT": t0 + AB_SN if n < AB_MAX else 0})
    if out["win"]:
        sys_chat("savas", f"{u['username']} arenada {t['username']} oyuncusunu yendi.")
    return out


def arena_rapor(authorization):
    u = auth(authorization)
    lst = list(reversed(kv_get("arap:%d" % u["id"]) or []))
    w = ah_week(time.time())
    return {"list": lst, "p": ap_get(u["id"], w)}


def arena_rapor_one(rid, authorization):
    u = auth(authorization)
    if not any(x.get("id") == rid for x in (kv_get("arap:%d" % u["id"]) or [])):
        raise HTTPException(404, "Savaş kaydı bulunamadı")
    r = q("SELECT * FROM reports WHERE id = ?", (rid,), one=True)
    if not r:
        raise HTTPException(404, "Savaş kaydı silinmiş")
    return {"id": r["id"], "kind": r["kind"], "ts": r["ts"], "data": json.loads(r["data"])}


def arena_hafta(authorization):
    u = auth(authorization)
    now = time.time()
    w = ah_week(now)
    if now - AH_CACHE["t"] > 20 or AH_CACHE["rows"] is None or AH_CACHE.get("w") != w:
        AH_CACHE["rows"] = ah_rows(w)
        AH_CACHE["t"], AH_CACHE["w"] = now, w
    rows = AH_CACHE["rows"]
    me = next((i for i, x in enumerate(rows, 1) if x["id"] == u["id"]), 0)
    n, t0 = ab_tickets(u["id"], now)
    return {"end": ah_end(w), "top": [{"r": i, "n": x["n"], "c": x["c"], "l": x["l"], "g": x["g"], "s": ah_chests_for(i)} for i, x in enumerate(rows[:100], 1)],
            "me": {"r": me, "g": ap_get(u["id"], w), "s": ah_chests_for(me) if me else 0}, "bilet": n, "biletT": t0 + AB_SN if n < AB_MAX else 0,
            "odul": AH_ODUL, "sandik": int(kv_get("asand:%d" % u["id"]) or 0), "son": kv_get("ahafta_son"),
            "kural": [AP_ATK_W, AP_ATK_L, AP_DEF_W, AP_DEF_L]}


def ah_roll(L):
    """Bir Arena Sandığı: altın her zaman; güçlendirme taşı; çok düşük şansla 50–100 elmas, Taş V ve Ejder Mührü."""
    R = secrets.SystemRandom()
    rw = {"gold": int((3000 + L * 1200) * R.uniform(0.8, 1.2) * GOLD_K), "mats": {}}
    for i in range(2):
        if i and R.random() >= 0.5:
            break
        x = R.random() * 100
        lv = 5 if x < 0.8 else 4 if x < 6 else 3 if x < 22 else 2 if x < 52 else 1
        rw["mats"]["gt%d" % lv] = rw["mats"].get("gt%d" % lv, 0) + {1: R.randint(3, 8), 2: R.randint(2, 5), 3: R.randint(1, 3), 4: 1, 5: 1}[lv]
    # arena sandığından elmas çıkmaz
    if R.random() < 0.03:
        y = R.random() * 100
        rw["mh"] = {"3" if y < 3 else "2" if y < 20 else "1": 1}
    return rw


def arena_sandik(b, authorization):
    u = auth(authorization)
    L = int(json.loads(u["meta"] or "{}").get("l") or 1)
    with LOCK:
        have = int(kv_get("asand:%d" % u["id"]) or 0)
        n = max(1, min(10, int(b.get("n") or 1)))
        if have < 1:
            raise HTTPException(409, "Açılacak Arena Sandığın yok")
        n = min(n, have)
        kv_set("asand:%d" % u["id"], have - n)
    lst = [ah_roll(L) for _ in range(n)]
    tot = {"gold": 0, "gems": 0, "mats": {}, "mh": {}}
    for r in lst:
        tot["gold"] += r.get("gold", 0)
        tot["gems"] += r.get("gems", 0)
        for k, v in r.get("mats", {}).items():
            tot["mats"][k] = tot["mats"].get(k, 0) + v
        for k, v in (r.get("mh") or {}).items():
            tot["mh"][k] = tot["mh"].get(k, 0) + v
    tot = {k: v for k, v in tot.items() if v}
    grant_add(u["id"], tot)
    return {"ok": True, "rew": tot, "list": lst, "left": have - n}


# ======================= Goblin Tüccar (süreli etkinlik) =======================
# Tüccar kasabaya gelir; Goblin Cash yalnızca başarıyla tamamlanan grup zindanlarından düşer (5-10).
# Etkinlik bitince tüccar ve kalan Goblin Cash kaybolur (bakiye etkinlik kimliğine bağlıdır); alınan ürünler kalıcıdır.
GOBLIN_ID = "2026-12-g1"     # yeni bir etkinlik için kimliği değiştirmek yeterli
GOB_DAYS = 3                 # ilk gece 00:00'dan sonra kaç gün daha kalır (başladığı günle birlikte 4 gün)
GOB_ITEMS = [
    {"id": "kanat", "n": "Kanat Parçası ×20", "rew": {"mats": {"kp": 20}}, "p": 8, "s": 5, "ic": "kp"},
    {"id": "peri", "n": "Peri Tozu ×10", "rew": {"mats": {"ptoz": 10}}, "p": 8, "s": 5, "ic": "ptoz"},
    {"id": "yildiz", "n": "Yıldız Parçası ×5", "rew": {"mats": {"ys": 5}}, "p": 8, "s": 5, "ic": "ys"},
]


def gob_ev(now=None):
    now = now or time.time()
    ev = kv_get("goblin")
    if not ev or ev.get("id") != GOBLIN_ID:
        mid = (int((now + IST_OFS) // 86400) + 1) * 86400 - IST_OFS   # bir sonraki gece 00:00 (Türkiye)
        ev = {"id": GOBLIN_ID, "start": now, "end": mid + GOB_DAYS * 86400}
        kv_set("goblin", ev)
    return ev


def gob_on(now=None):
    now = now or time.time()
    ev = gob_ev(now)
    return ev["start"] <= now < ev["end"]


def gob_st(uid):
    return kv_get("gob:%s:%d" % (GOBLIN_ID, uid)) or {"c": 0, "b": {}}


def gob_cash_win(uid):
    try:
        if not gob_on():
            return 0
        n = R.randint(5, 10)
        with LOCK:
            st = gob_st(uid)
            st["c"] = int(st.get("c", 0)) + n
            kv_set("gob:%s:%d" % (GOBLIN_ID, uid), st)
        return n
    except Exception:
        return 0


def gob_view(uid, now=None):
    now = now or time.time()
    ev, on = gob_ev(now), gob_on(now)
    st = gob_st(uid) if on else {"c": 0, "b": {}}
    items = [{"id": it["id"], "n": it["n"], "p": it["p"], "s": it["s"], "left": it["s"] - int(st["b"].get(it["id"], 0)), "ic": it["ic"], "rew": it["rew"]} for it in GOB_ITEMS]
    return {"on": on, "start": ev["start"], "end": ev["end"], "now": now, "cash": int(st.get("c", 0)), "items": items}


def goblin(authorization):
    u = auth(authorization)
    return gob_view(u["id"])


def goblin_al(b, authorization):
    u = auth(authorization)
    now = time.time()
    if not gob_on(now):
        raise HTTPException(409, "Goblin Tüccar kasabadan ayrıldı")
    it = next((x for x in GOB_ITEMS if x["id"] == str(b.get("id"))), None)
    if not it:
        raise HTTPException(400, "Böyle bir ürün yok")
    with LOCK:
        k = "gob:%s:%d" % (GOBLIN_ID, u["id"])
        st = gob_st(u["id"])
        got = int(st["b"].get(it["id"], 0))
        if got >= it["s"]:
            raise HTTPException(409, "Bu ürünün stoğu bitti")
        if int(st.get("c", 0)) < it["p"]:
            raise HTTPException(409, f"Yeterli Goblin Cash yok ({it['p']} gerekli)")
        st["c"] = int(st["c"]) - it["p"]
        st["b"][it["id"]] = got + 1
        kv_set(k, st)
        grant_add(u["id"], it["rew"])   # istemci yanıttaki rew'i uygular, sonraki kayıtta artış payı sayılır
    out = gob_view(u["id"], now)
    out["rew"] = it["rew"]
    return out


# ======================= Yarık (100 aşamalı roguelike) =======================
# Haftada 1 kez: cumartesi 00:00 (Türkiye) açılır, 3 gün açık kalır (salı 00:00'da kapanır). Her oyuncu haftada yalnızca 1 kez
# katılabilir; ölen oyuncu sonraki haftayı bekler. Koşu açık olduğu 3 gün boyunca kaldığı yerden sürer. Düşmanlar oyuncunun kendi gücünden türetilir (aşama ilerledikçe güçlenir, her 10. aşama boss).
# Her zaferden sonra oyuncu 2 seçenekten birini seçer: iyi ve kötü etkiler karışık (can, lanet, kutsama).
# Can aşamadan aşamaya taşınır. Ölünce koşu biter; her aşamanın küçük ödülü anında verilir, 100. aşamada 2 Mitik ekipman.
YR_MAX = 100
YR_K0, YR_K1 = 0.40, 1.50   # düşman gücü: aşama 1'de oyuncunun %40'ı, aşama 100'de %150'si
YR_REGEN = 0.0              # zaferden sonra can yenilenmez
YR_GT = [(0.06, 1, 1), (0.02, 1, 1), (0.004, 1, 1), (0.00075, 1, 1), (0.00015, 1, 1)]     # her aşama (%50)
YR_GT10 = [(0.5, 1, 2), (0.225, 1, 1), (0.06, 1, 1), (0.0125, 1, 1), (0.0025, 1, 1)]       # her 10. aşama (%50)
YR_CLS = ("muhafiz", "akinci", "buyucu", "mistik", "fedai", "ruhban", "binici")
# Yarık yaratıkları (görsel anahtarı, ad, savaş tarzı). Her koşuda rastgele karşına çıkarlar.
YR_MOB = [("kurt", "Yarık Kurdu", "fedai"), ("orumcek", "Dev Örümcek", "fedai"), ("golem", "Kristal Golem", "muhafiz"), ("gulyabani", "Gulyabani", "binici"),
          ("kurtadam", "Kurtadam", "binici"), ("cin", "Boşluk Cini", "buyucu"), ("or_cadi", "Yarık Cadısı", "buyucu"), ("mumya", "Kadim Mumya", "ruhban"),
          ("or_abasi", "Abası", "fedai"), ("buzkurdu", "Buz Kurdu", "fedai"), ("cehennemkurdu", "Cehennem Kurdu", "binici"), ("trol", "Mağara Trolü", "muhafiz"),
          ("ork", "Kara Ork", "binici"), ("akrep", "Dev Akrep", "fedai"), ("lavelem", "Lav Elementali", "buyucu"), ("gokmuhafiz", "Yarık Muhafızı", "muhafiz"),
          ("or_agac", "Kara Ağaç", "muhafiz"), ("or_pars", "Gölge Pars", "akinci"), ("or_yelbegen", "Yelbegen", "binici"), ("kizilcan", "Kızılcan", "mistik"),
          ("sovalye", "Düşmüş Şövalye", "muhafiz"), ("albasti", "Albastı", "ruhban"), ("karabas", "Karabasan", "ruhban"), ("bocek", "Yarık Böceği", "fedai")]
YR_BOSSM = [("erlik", "Erlik Han", "ruhban"), ("akejder", "Ak Ejder", "buyucu"), ("hidra", "Yarık Hidrası", "binici"), ("tepegoz", "Tepegöz", "muhafiz"),
            ("sahmaran", "Şahmaran", "mistik"), ("iblis", "İblis Lord", "ruhban"), ("wb_alaz", "Lav Devi Alaz", "muhafiz"), ("dagdevi", "Dağ Devi", "muhafiz"),
            ("or_tepegoz", "Tepegöz Reisi", "binici"), ("or_sahmeran", "Kara Şahmeran", "mistik")]
# Yarık bölgeleri: (son aşama, ad, arka plan(lar), yaratıklar, boss). Her bölgenin kendi yaratıkları; %25 ihtimalle eski yaratıklardan biri.
YR_BIOME = [
    (20, "Yarığın Ağzı", ["yr_agiz"], [("yr_imp", "Ateş İmpi", "fedai"), ("yr_magaraiblis", "Mağara İblisi", "binici"),
                                        ("yr_akrep", "Kristal Akrep", "fedai"), ("yr_cehennemit", "Cehennem Tazısı", "akinci")], ("yr_b_bekci", "Kızıl Bekçi", "muhafiz")),
    (50, "Kemik Mahzeni", ["yr_mahzen"], [("yr_iskelet", "İskelet Savaşçı", "muhafiz"), ("yr_gul", "Kukuletalı Gul", "fedai"),
                                         ("yr_hayalet", "Zincirli Hayalet", "ruhban"), ("yr_kemikgolem", "Kemik Golem", "muhafiz")], ("yr_b_kemikkral", "Kemik Kral", "ruhban")),
    (80, "Lav Uçurumu", ["yr_lav", "yr_ocak"], [("yr_lavruh", "Lav Elementali", "buyucu"), ("yr_semender", "Ateş Semenderi", "binici"),
                                               ("yr_magma", "Magma Zorbası", "muhafiz"), ("yr_kabus", "Kâbus Atı", "akinci")], ("yr_b_lavtitan", "Lav Titanı", "muhafiz")),
    (100, "Boşluğun Kalbi", ["yr_bosluk"], [("yr_tentakul", "Boşluk Dehşeti", "mistik"), ("yr_golgesuikast", "Gölge Suikastçı", "akinci"),
                                           ("yr_goz", "Göz Canavarı", "buyucu"), ("yr_bosluksovalye", "Boşluk Şövalyesi", "muhafiz")], ("yr_b_boslukana", "Boşluk Ana", "mistik")),
]
YR_FINAL = ("yr_b_yarikkalbi", "Yarığın Kalbi", "ruhban")


def yr_biome(stg):
    for b in YR_BIOME:
        if stg <= b[0]:
            return b
    return YR_BIOME[-1]


# Her 10 aşamanın kendi arka planı: (ad, görsel, görsel henüz yoksa kullanılacak olan)
YR_BAND = [("Yarığın Ağzı", "yr_agiz", None), ("Kızıl Kristal Geçidi", "yr_kristal", "yr_agiz"),
           ("Kemik Mahzeni", "yr_mahzen", None), ("Ruh Kuyusu", "yr_ruhkuyu", "yr_mahzen"), ("Kemik Kral'ın Tahtı", "yr_taht", "yr_mahzen"),
           ("Lav Uçurumu", "yr_lav", None), ("Cehennem Demirhanesi", "yr_ocak", None), ("Obsidyen Köprü", "yr_kopru", "yr_lav"),
           ("Boşluğun Kalbi", "yr_bosluk", None), ("Yarığın Çekirdeği", "yr_cekirdek", "yr_bosluk")]
YR_BG_READY = {"yr_agiz", "yr_kristal", "yr_mahzen", "yr_ruhkuyu", "yr_taht", "yr_lav", "yr_ocak", "yr_kopru", "yr_bosluk", "yr_cekirdek"}   # oyuna eklenmiş arka planlar


def yr_band(stg):
    return YR_BAND[max(0, min(9, (int(stg) - 1) // 10))]


def yr_bg(stg):
    b = yr_band(stg)
    return "img/bt/%s.webp" % (b[1] if b[1] in YR_BG_READY or not b[2] else b[2])


YR_DAYS = 3
YR_VER = 6   # Yarık 2.0: kural değişince tüm oyuncuların haftalık hakkı sıfırlanır

# ---- Yarık 2.0: her katta 3 gizli kapı (biri güç, biri lanet, biri düşman), haritada nesneler, kilitli kapılar,
# ---- her kat sonunda iki yönlü kalıcı güçlendirme seçimi. Düşman gücü 1. katta oyuncunun gücüne eşit başlar ve her katta artar.
YR_E0 = 1.0          # 1. kat düşman gücü: oyuncunun Yarık öncesi gücüne denk
YR_G = 0.01          # her katta düşman gücü artışı (1. kata göre doğrusal: 100. katta ~2 kat)
YR_BOSSK = 1.12      # her 10. kattaki boss
YR_FINALK = 1.25     # 100. kat: Yarığın Kalbi
YR_LOCK_P = 0.14     # bir katın kapılarının kilitli gelme şansı
YR_CLS_K = {"muhafiz": 1.0, "akinci": 1.0, "buyucu": 1.0, "mistik": 1.0, "fedai": 1.0, "ruhban": 1.0, "binici": 1.0}

# Kalıcı iki yönlü güçlendirmeler: (id, ad, (artı alanı, en az, en çok), (eksi alanı, en az, en çok))
# atk/hp/def/gold → oran (0.10 = %10) · crit/block/cd/ls/dg/rd → puan
YR_UP = [
    ("kilic", "Kılıç Ustası", ("atk", .12, .18), ("def", .06, .09)),
    ("tas", "Taş Kabuk", ("def", .16, .24), ("atk", .05, .08)),
    ("yurek", "Dev Yürek", ("hp", .12, .18), ("atk", .05, .08)),
    ("ofke", "Öfke", ("atk", .16, .22), ("hp", .07, .10)),
    ("kartal", "Kartal Gözü", ("crit", 3, 6), ("hp", .04, .07)),
    ("olum", "Ölümcül Vuruş", ("crit", 4, 7), ("def", .05, .08)),
    ("duvar", "Kalkan Duvarı", ("def", .14, .20), ("atk", .04, .07)),
    ("kan", "Kan Emici", ("ls", 3, 6), ("hp", .05, .08)),
    ("golge", "Gölge Adım", ("dg", 2, 4), ("hp", .04, .07)),
    ("demir", "Demir Deri", ("hp", .10, .15), ("atk", .05, .08)),
    ("kanbagi", "Kan Bağı", ("ls", 4, 7), ("def", .07, .10)),
    ("kalkan", "Ruh Kalkanı", ("sh", .07, .11), ("atk", .05, .08)),
    ("diken", "Diken Zırhı", ("th", .04, .07), ("hp", .04, .07)),
    ("hirs", "Hırs", ("gold", .15, .25), ("def", .05, .08)),
]
YR_UPD = {o[0]: o for o in YR_UP}
# Güç kapısı: küçük ve saf güçlendirme (şifa çok nadir: 100 katta ortalama 2-3 kez)
YR_BUFF = [("atk", .02, .04, "Savaşçının Lütfu", 14), ("hp", .02, .04, "Yaşam Kıvılcımı", 14), ("def", .03, .05, "Taş Muska", 14),
           ("crit", 1, 2, "Keskin Göz", 12), ("def", .02, .04, "Kalkan Tılsımı", 12), ("ls", 1, 2, "Kan Damlası", 12), ("dg", 1, 2, "Rüzgâr Tılsımı", 12),
           ("heal", .10, .10, "Şifa Pınarı", 8)]
# Lanet kapısı: güçlendirmeden yaklaşık iki kat ağır
YR_CURSE = [("atk", .05, .08, "Zayıflık Laneti", 14), ("hp", .05, .08, "Çürüme Laneti", 14), ("def", .07, .11, "Kırık Zırh Laneti", 14),
            ("crit", 2, 4, "Bulanık Göz Laneti", 10), ("dg", 2, 3, "Ağır Adım Laneti", 10),
            ("hurt", .08, .14, "Diken Tuzağı", 12), ("bleed", 4, 6, "Kara Kan", 12), ("wk", 4, 6, "Halsizlik", 12)]
YR_FLD = {"atk": "saldırı", "hp": "can", "def": "savunma", "crit": "kritik şansı", "block": "blok", "cd": "kritik hasarı", "ls": "can çalma",
          "dg": "kaçınma", "rd": "hasar azaltma", "sh": "savaş başı kalkan (canına göre)", "th": "hasar yansıtma", "gold": "ganimet"}
YR_PCT = ("atk", "hp", "def", "gold", "sh", "th")
# Haritadaki nesneler: (ad, sonuç ağırlıkları)
YR_OBJ = {
    "iskelet": ("Kayanın Altındaki İskelet", [("gold", 30), ("gem", 15), ("trap", 35), ("none", 20)]),
    "sandik": ("Eski Sandık", [("gold", 45), ("gem", 25), ("trap", 20), ("none", 10)]),
    "testi": ("Kırık Testi", [("gold", 40), ("trap", 25), ("none", 35)]),
    "sunak": ("Kanlı Sunak", [("blood", 100)]),
    "ceset": ("Kâşifin Cesedi", [("gold", 35), ("gem", 20), ("trap", 15), ("none", 30)]),
    "kristal": ("Kızıl Kristal", [("buff", 40), ("trap", 40), ("none", 20)]),
    "fener": ("Sönük Fener", [("buff", 25), ("trap", 30), ("none", 45)]),
    "kese": ("Düşmüş Kese", [("gold", 55), ("gem", 25), ("trap", 20)]),
    "parsomen": ("Mühürlü Parşömen", [("buff", 35), ("curse", 35), ("none", 30)]),
    "hancer": ("Kanlı Hançer", [("buff", 30), ("curse", 30), ("trap", 20), ("none", 20)]),
    "mangal": ("Közlü Mangal", [("gold", 25), ("trap", 40), ("none", 35)]),
}


# Erken açılış: bu zamandan itibaren bir sonraki cumartesiye kadar Yeraltı Tüneli ve Yarık açık sayılır,
# erken açılış o hafta sonunun etkinliğine bağlanır (ilerleme cumartesi sıfırlanmaz, Pazartesi 23:59'da biter).
TN_ERKEN = datetime.datetime(2026, 12, 31, 11, 0, tzinfo=datetime.timezone.utc).timestamp()   # 31 Aralık 14:00 TSİ


def yr_win(now=None):
    """(açık mı, hafta kimliği, kapanış zamanı, sonraki açılış zamanı). Hafta kimliği: o haftanın cumartesi gün numarası."""
    now = now or time.time()
    day = int((now + IST_OFS) // 86400)
    since = (((day + 3) % 7) - 5) % 7          # cumartesiden bu yana geçen gün (1970-01-01 perşembe)
    sat = day - since
    start = sat * 86400 - IST_OFS
    is_open = since < YR_DAYS
    nxt = start + (0 if is_open else 7 * 86400)
    if not is_open and TN_ERKEN <= now < nxt and nxt - TN_ERKEN < 7 * 86400:     # erken açılış: gelecek haftanın yarığı şimdiden açık
        return True, sat + 7, nxt + YR_DAYS * 86400, nxt
    return is_open, sat, start + YR_DAYS * 86400, nxt


def yr_key(uid):
    return "yarik:%d" % uid


def yr_fresh(raw, wid):
    return {"w": wid, "v": YR_VER, "on": False, "used": False, "st": 0, "at": 0, "hp": 1.0, "b": {}, "nx": {}, "rooms": {}, "keys": [],
            "phase": "", "pick": None, "ev": None, "last": None, "best": int(raw.get("best", 0) or 0), "tot": {}}


def yr_state(uid):
    raw = kv_get(yr_key(uid)) or {}
    is_open, wid, end, nxt = yr_win()
    st = raw
    if raw.get("w") != wid or raw.get("v") != YR_VER:
        st = yr_fresh(raw, wid)
    if st["on"] and not is_open:   # yarık kapandı: koşu biter, verilen ödüller kalır
        st["on"], st["phase"] = False, "kapandi"
    st["open"], st["end"], st["next"] = is_open, end, nxt
    st["d"] = wid
    yr_fix_b(st.setdefault("b", {}))
    return st


def yr_rng(st, *k):
    return random.Random("%s:%s" % (st.get("sd", 0), ":".join(str(x) for x in k)))


def yr_locks(st):
    """Kilitli katlar: her 2-3 katta bir (koşu başında belirlenir)."""
    if not isinstance(st.get("locks"), list):
        rng, out, n = yr_rng(st, "kilit"), [], 3
        while n < YR_MAX:
            out.append(n)
            n += rng.choice([2, 3])
        st["locks"] = out
    return st["locks"]


def yr_room(st, n):
    """n. katın odası (bir kez üretilir, kayıtta durur). Her kapının ardında bir yaratık vardır."""
    key = str(n)
    if key in st["rooms"]:
        return st["rooms"][key]
    rng = yr_rng(st, "oda", n)
    nd = 1 if n >= YR_MAX else 3
    doors = ["enemy"] * nd
    dk = [round(rng.uniform(0.94, 1.08), 3) for _ in range(nd)]   # kapıların ardındaki yaratıkların gücü biraz farklıdır (gizli)
    locks = yr_locks(st)
    objs = []
    for _ in range(rng.choices([0, 1, 2], weights=[30, 45, 25])[0]):
        objs.append({"k": rng.choice(list(YR_OBJ)), "done": False})
    room = {"n": n, "doors": doors, "dk": dk, "opened": [False] * nd, "res": [None] * nd, "objs": objs, "lock": n in locks, "keyAt": None, "lockNext": (n + 1) in locks}
    # bir sonraki kat kilitliyse Altın Anahtar bu odada: ya bir eşyada ya da kapılardan birinin ardındaki yaratıkta
    if room["lockNext"]:
        if objs and rng.random() < 0.4:
            room["keyAt"] = "obj:%d" % rng.randrange(len(objs))
        elif rng.random() < 0.35:
            objs.append({"k": rng.choice(["iskelet", "ceset", "sandik", "kese"]), "done": False})
            room["keyAt"] = "obj:%d" % (len(objs) - 1)
        else:
            room["keyAt"] = "door:%d" % rng.randrange(nd)
    st["rooms"][key] = room
    # yalnızca bu oda ile bir öncekini tut
    for k in list(st["rooms"]):
        if int(k) < n - 1:
            del st["rooms"][k]
    return room


def yr_fmt(f, v):
    return ("%%%d" % round(v * 100)) if f in YR_PCT else ("%d" % round(v))


def yr_apply(st, f, v):
    """Kalıcı etki: b[f] += v (oran ya da puan)."""
    b = st["b"]
    b[f] = round(float(b.get(f, 0)) + v, 4)


def yr_pick_opts(st):
    rng = yr_rng(st, "secim", st["st"], len(st.get("tot", {}).get("ups", [])))
    out = []
    for u in rng.sample(YR_UP, 2):
        (pf, plo, phi), (mf, mlo, mhi) = u[2], u[3]
        pv = round(rng.uniform(plo, phi), 3) if pf in YR_PCT else rng.randint(int(plo), int(phi))
        mv = round(rng.uniform(mlo, mhi), 3) if mf in YR_PCT else rng.randint(int(mlo), int(mhi))
        out.append({"id": u[0], "ad": u[1], "p": [pf, pv], "m": [mf, mv],
                    "txt": "+%s %s · −%s %s" % (yr_fmt(pf, pv), YR_FLD[pf], yr_fmt(mf, mv), YR_FLD[mf])})
    return out


def yr_me(u):
    me = json.loads(u["meta"] or "{}")
    if int(me.get("hp", 0) or 0) <= 10:
        raise HTTPException(409, "Karakter bilgin henüz sunucuya kaydedilmedi. Biraz oyna, sonra tekrar dene.")
    me["n"] = u["username"]
    return me


YR_OLD = {"block": ("def", 0.02), "cd": ("crit", 0.15), "rd": ("hp", 0.012)}   # kaldırılan eski statlar → yenileri


def yr_fix_b(b):
    for o, (n, k) in YR_OLD.items():
        if o in b:
            v = float(b.pop(o) or 0) * k
            b[n] = round(float(b.get(n, 0)) + v, 4)
    return b


def yr_build(me, b):
    """Oyuncunun Yarık içindeki gücü: kalıcı güçlendirme ve lanetler uygulanmış hali."""
    yr_fix_b(b)
    a = dict(me)
    for f in ("atk", "hp", "def"):
        a[f] = max(1, round(float(a.get(f, 0) or 0) * max(0.25, 1 + float(b.get(f, 0)))))
    for f, cap in (("crit", 40), ("block", 30), ("cd", 150), ("ls", 40), ("dg", 20), ("rd", 20)):
        if b.get(f):
            a[f] = max(0, float(a.get(f, 0) or 0) + min(cap, float(b[f])))
    a["ls"] = int(round(float(a.get("ls", 0) or 0)))
    a["cd"] = int(round(float(a.get("cd", 60) or 60)))
    return a


def yr_foe(me, stg, sd=0):
    """Düşman: 1. katta oyuncunun kendi (Yarık öncesi) gücüne eşit, sonra her katta artar; her 10. katta boss."""
    rng = random.Random("%s:%s:%s" % (me.get("n"), stg, sd))
    boss = stg % 10 == 0
    k = YR_E0 * (1 + YR_G * (max(1, stg) - 1)) * rng.uniform(0.95, 1.05) * YR_CLS_K.get(me.get("c"), 1.0)
    if stg >= YR_MAX:
        k *= YR_FINALK
    elif boss:
        k *= YR_BOSSK
    bi = yr_biome(stg)
    if stg >= YR_MAX:
        mk, mn, _c = YR_FINAL
    elif boss:
        mk, mn, _c = bi[4]
    else:
        mk, mn, _c = rng.choice(bi[3])
    c = me.get("c") if me.get("c") in YR_CLS else _c   # yaratık oyuncunun kendi savaş tarzını taklit eder: her sınıf için adil
    f = {"n": mn, "c": c, "l": int(me.get("l") or 1), "mi": "img/sp/e_%s.webp" % mk}
    for x in ("hp", "atk", "def"):
        f[x] = max(1, round(float(me.get(x, 0) or 0) * k))
    for x in ("crit", "block", "cd", "ls"):
        f[x] = me.get(x, 0)
    return f


def yr_rew(L, stg, mult=1.0):
    gold = round(gold_unit(L) * (3 + stg * 0.12) * mult)
    exp = round(exp_unit(L) * (1 + stg * 0.04))
    gems = R.randint(1, 3) + (R.randint(8, 15) if stg % 10 == 0 else 0)
    rew = {"gold": gold, "exp": exp, "gems": gems, "mats": gt_roll(YR_GT10 if stg % 10 == 0 else YR_GT)}
    if not rew["mats"]:
        del rew["mats"]
    if stg >= YR_MAX:
        t = tier_of(L)
        rew["items"] = [{"r": 5, "t": t, "p": 0}, {"r": 5, "t": t, "p": 0}]   # 100. kat: garanti 2 Mitik ekipman
    return rew


def yr_give(u, st, rew):
    if not rew:
        return
    grant_add(u["id"], rew)
    tot = st.setdefault("tot", {})
    for k in ("gold", "exp", "gems"):
        if rew.get(k):
            tot[k] = tot.get(k, 0) + rew[k]
    for k, v in (rew.get("mats") or {}).items():
        tot.setdefault("mats", {})
        tot["mats"][k] = tot["mats"].get(k, 0) + v
    if rew.get("items"):
        tot["items"] = tot.get("items", 0) + len(rew["items"])


def yr_duel(a, foe, b, nx, hp, seed):
    """Yarık savaşı: kalan can, kalıcı korumalar (kalkan, diken) ve bir sonraki savaşa taşınan lanetler uygulanır."""
    hold = {}

    def pre(X, Y):
        X["cur"] = max(1, round(X["hp"] * hp))
        if b.get("sh"):
            X["sh"], X["shT"] = round(X["hp"] * min(0.6, float(b["sh"]))), 99
        if b.get("th"):
            X["th"], X["thT"] = min(0.3, float(b["th"])), 99
        if nx.get("bleed"):
            X["dots"].append({"d": round(X["hp"] * 0.06), "left": int(nx["bleed"]), "kind": "bleed"})
        if nx.get("wk"):
            X["wk"], X["wkT"] = 0.35, int(nx["wk"])
        hold["X"] = X

    res = sim.duel(sim.player_from_meta(a), sim.player_from_meta(foe), seed=seed, max_turns=30, pre=pre)
    X = hold.get("X")
    win = bool(res["win"])
    left = (X["cur"] / X["hp"]) if X and win else 0.0
    return win, max(0.0, min(1.0, left)), res


def yr_fight(u, st, stg, dk=1.0, di=0):
    me = yr_me(u)
    foe = yr_foe(me, stg, "%s:%s" % (st.get("sd", 0), di))
    if dk != 1.0:
        for x in ("hp", "atk", "def"):
            foe[x] = max(1, round(foe[x] * dk))
    a = yr_build(me, st.get("b", {}))
    win, left, res = yr_duel(a, foe, st.get("b", {}), st.get("nx", {}), st["hp"], (u["id"], st["d"], stg, st.get("sd", 0)))
    clean = lambda m: {k: v for k, v in m.items() if k not in ("fr", "mt", "g")}
    rep = {"kind": "pvp", "title": "Yarık · %d. kat" % stg, "an": u["username"], "bn": foe["n"], "a": clean(a), "b": foe,
           "win": win, "t": res["t"], "s": "", "bg": yr_bg(stg), "yr": {"st": stg, "hp": st["hp"]}}
    return win, left, foe, rep


def yr_pub(st):
    at = st.get("at") or st.get("st") or 0
    room = st["rooms"].get(str(at)) if st.get("on") else None
    out = {"day": st["d"], "open": st.get("open"), "end": st.get("end"), "next": st.get("next"), "now": time.time(), "on": st["on"], "used": st["used"],
           "st": st["st"], "at": at, "hp": round(st["hp"], 4), "max": YR_MAX, "best": st.get("best", 0), "phase": st.get("phase", ""),
           "b": st.get("b", {}), "nx": st.get("nx", {}), "tot": st.get("tot", {}), "ev": st.get("ev"), "last": st.get("last"), "pick": st.get("pick"),
           "bio": yr_band(max(1, at))[0], "bg": yr_bg(max(1, at))}
    if room:
        has_key = room["n"] in st.get("keys", [])
        out["room"] = {"n": room["n"], "boss": room["n"] % 10 == 0, "lock": bool(room["lock"] and not has_key), "key": has_key and room["lock"],
                       "doors": [{"open": room["opened"][i], "t": room["doors"][i] if room["opened"][i] else None, "res": room["res"][i]} for i in range(len(room["doors"]))],
                       "objs": [{"i": i, "k": o["k"], "ad": YR_OBJ[o["k"]][0], "done": o["done"], "out": o.get("out")} for i, o in enumerate(room["objs"])]}
        if room["lock"] and not has_key and at == st["st"]:
            prev = st["rooms"].get(str(at - 1)) or {}
            out["room"]["keyHint"] = ("Anahtar bir önceki odada, kapılardan birinin ardındaki bir yaratığın boynunda parlıyordu."
                                      if str(prev.get("keyAt") or "").startswith("door") else "Anahtar bir önceki odada, yerdeki eşyaların arasında bir yerde.")
        out["canBack"] = bool(st["phase"] == "oda" and at == st["st"] and at > 1 and str(at - 1) in st["rooms"])
        out["low"] = at < st["st"]   # bir alt kattayız: kapılardan biri yeniden üst kata çıkarır
        out["hasKey"] = any(int(k) >= st["st"] for k in st.get("keys", []))
    return out


def yarik(authorization):
    u = auth(authorization)
    return yr_pub(yr_state(u["id"]))


def yr_load(u, need_on=True):
    st = yr_state(u["id"])
    if need_on and not st["on"]:
        raise HTTPException(409, "Aktif bir Yarık koşun yok")
    return st


def yarik_basla(b, authorization):
    u = auth(authorization)
    yr_me(u)
    with LOCK:
        st = yr_state(u["id"])
        if st["on"]:
            return yr_pub(st)
        if not st["open"]:
            raise HTTPException(409, "Yarık şu an kapalı. Her cumartesi 00:00'da açılır ve 3 gün açık kalır.")
        if st["used"]:
            raise HTTPException(409, "Bu haftaki Yarık hakkını kullandın. Yarık bir sonraki cumartesi yeniden açılır.")
        best, d, o_, e_, n_ = st.get("best", 0), st["d"], st["open"], st["end"], st["next"]
        st = yr_fresh({"best": best}, st["w"])
        st.update(on=True, used=True, st=1, at=1, phase="oda", sd=R.randint(1, 10 ** 9), d=d, open=o_, end=e_, next=n_)
        yr_room(st, 1)
        st["ev"] = {"txt": "Yarığa adım attın. Önünde üç kapı var ve her birinin ardında bir yaratık bekliyor. Hangisinin daha güçlü olduğu bilinmez."}
        kv_set(yr_key(u["id"]), st)
    return yr_pub(st)


def yr_obj_out(u, st, room, o, idx):
    """Nesne ile etkileşim sonucu."""
    L = int(json.loads(u["meta"] or "{}").get("l") or 1)
    rng = R
    if room.get("keyAt") == "obj:%d" % idx:
        st.setdefault("keys", []).append(room["n"] + 1)
        return {"t": "key", "txt": "Bir üst kattaki kilitli kapıları açar."}
    kind = rng.choices([x[0] for x in YR_OBJ[o["k"]][1]], weights=[x[1] for x in YR_OBJ[o["k"]][1]])[0]
    gm = 1 + float(st["b"].get("gold", 0))
    if kind == "gold":
        g = round(gold_unit(L) * rng.uniform(1.0, 2.5) * gm)
        rew = {"gold": g}
        yr_give(u, st, rew)
        return {"t": "gold", "txt": "%s altın buldun." % fmt_n(g), "rew": rew}
    if kind == "gem":
        g = rng.randint(2, 5)
        rew = {"gems": g}
        yr_give(u, st, rew)
        return {"t": "gem", "txt": "%d elmas buldun." % g, "rew": rew}
    if kind == "trap":
        if rng.random() < 0.35:   # zehirli diken: bir sonraki savaşta kanama
            n = rng.randint(3, 5)
            st["nx"]["bleed"] = max(int(st["nx"].get("bleed", 0)), n)
            return {"t": "trap", "txt": "Zehirli bir diken battı: bir sonraki savaşta %d tur kanama alacaksın." % n}
        d = round(rng.uniform(0.05, 0.12), 3)
        st["hp"] = max(0.01, st["hp"] - d)
        return {"t": "trap", "txt": "Canından %%%d gitti." % round(d * 100)}
    if kind == "blood":
        st["hp"] = max(0.01, st["hp"] - 0.10)
        v = round(rng.uniform(0.02, 0.03), 3)
        yr_apply(st, "atk", v)
        return {"t": "blood", "txt": "Sunağa kanını akıttın: canından %%10 gitti, kalıcı +%%%d saldırı kazandın." % round(v * 100)}
    if kind == "buff":
        f, lo, hi, ad, _w = rng.choice([x for x in YR_BUFF if x[0] != "heal"])
        v = round(rng.uniform(lo, hi), 3) if f in YR_PCT else rng.randint(int(lo), int(hi))
        yr_apply(st, f, v)
        return {"t": "buff", "txt": "%s: kalıcı +%s %s." % (ad, yr_fmt(f, v), YR_FLD[f])}
    if kind == "curse":
        f, lo, hi, ad, _w = rng.choice([x for x in YR_CURSE if x[0] in ("atk", "hp", "def")])
        v = round(rng.uniform(lo, hi) * 0.6, 3)
        yr_apply(st, f, -v)
        return {"t": "curse", "txt": "%s: kalıcı −%s %s." % (ad, yr_fmt(f, v), YR_FLD[f])}
    return {"t": "none", "txt": "Hiçbir şey çıkmadı."}


def fmt_n(n):
    return "{:,}".format(int(n)).replace(",", ".")


def yarik_nesne(b, authorization):
    u = auth(authorization)
    with LOCK:
        st = yr_load(u)
        if st["phase"] != "oda":
            raise HTTPException(409, "Önce güçlendirmeni seç")
        room = st["rooms"].get(str(st["at"]))
        i = int((b or {}).get("i", -1))
        if not room or not (0 <= i < len(room["objs"])) or room["objs"][i]["done"]:
            raise HTTPException(409, "Bu nesneyle artık etkileşemezsin")
        o = room["objs"][i]
        out = yr_obj_out(u, st, room, o, i)
        o["done"], o["out"] = True, out["t"]
        st["ev"] = out
        kv_set(yr_key(u["id"]), st)
    r = yr_pub(st)
    r["rew"] = out.get("rew")
    return r


def yr_door_effect(st, t, rng):
    if t == "buff":
        it = rng.choices(YR_BUFF, weights=[x[4] for x in YR_BUFF])[0]
        f, lo, hi, ad, _w = it
        if f == "heal":
            st["hp"] = min(1.0, st["hp"] + lo)
            return {"t": "buff", "txt": "%s: canın %%10 doldu." % ad}
        v = round(rng.uniform(lo, hi), 3) if f in YR_PCT else rng.randint(int(lo), int(hi))
        yr_apply(st, f, v)
        return {"t": "buff", "txt": "%s: kalıcı +%s %s." % (ad, yr_fmt(f, v), YR_FLD[f])}
    it = rng.choices(YR_CURSE, weights=[x[4] for x in YR_CURSE])[0]
    f, lo, hi, ad, _w = it
    if f == "hurt":
        v = round(rng.uniform(lo, hi), 3)
        st["hp"] = max(0.01, st["hp"] - v)
        return {"t": "curse", "txt": "%s: canından %%%d gitti." % (ad, round(v * 100))}
    if f in ("bleed", "wk"):
        v = rng.randint(int(lo), int(hi))
        st["nx"][f] = max(int(st["nx"].get(f, 0)), v)
        return {"t": "curse", "txt": ("%s: bir sonraki savaşta %d tur kan kaybedeceksin." if f == "bleed" else "%s: bir sonraki savaşta %d tur zayıf düşeceksin (hasarın azalır).") % (ad, v)}
    v = round(rng.uniform(lo, hi), 3) if f in YR_PCT else rng.randint(int(lo), int(hi))
    yr_apply(st, f, -v)
    return {"t": "curse", "txt": "%s: kalıcı −%s %s." % (ad, yr_fmt(f, v), YR_FLD[f])}


def yarik_kapi(b, authorization):
    u = auth(authorization)
    rep, rew = None, None
    with LOCK:
        st = yr_load(u)
        if st["phase"] != "oda":
            raise HTTPException(409, "Önce güçlendirmeni seç")
        at = st["at"]
        room = st["rooms"].get(str(at))
        i = int((b or {}).get("i", -1))
        if not room or not (0 <= i < len(room["doors"])):
            raise HTTPException(409, "Bu kapı açılamaz")
        if room["opened"][i]:
            if at != st["st"] - 1:
                raise HTTPException(409, "Bu kapı artık açılamaz")
            st["at"] = st["st"]   # alt kattan, açık kapıdan yeniden üst kata
            nr = st["rooms"].get(str(st["at"])) or {}
            has = st["st"] in st.get("keys", [])
            st["ev"] = {"t": "ileri", "txt": "Kapıdan geçip yeniden %d. kata çıktın." % st["at"] + (" Altın Anahtar kilitleri açtı!" if nr.get("lock") and has else " Kapılar hâlâ kilitli." if nr.get("lock") else "")}
            kv_set(yr_key(u["id"]), st)
            return yr_pub(st)
        if room["lock"] and room["n"] not in st.get("keys", []):
            raise HTTPException(409, "Kapılar kilitli. Anahtarı bir önceki odada bulmalısın.")
        frontier = at == st["st"]
        t = room["doors"][i]
        room["opened"][i] = True
        rng = yr_rng(st, "kapi", at, i, sum(room["opened"]))
        if t == "enemy":
            win, left, foe, rep = yr_fight(u, st, at, float((room.get("dk") or [1.0] * 3)[i]), i)
            st["nx"] = {}
            st["last"] = {"st": at, "win": win, "foe": foe["n"], "mi": foe.get("mi"), "boss": at % 10 == 0}
            if not win:
                st["on"], st["phase"], st["hp"] = False, "bitti", 0.0
                room["res"][i] = "yenilgi"
                st["ev"] = {"t": "death", "txt": "%s seni yendi. Yarık koşun %d. katta sona erdi; o ana kadar kazandıkların senin." % (foe["n"], at)}
                kv_set(yr_key(u["id"]), st)
                out = yr_pub(st)
                out["rep"] = rep
                return out
            st["hp"] = left
            L = int(json.loads(u["meta"] or "{}").get("l") or 1)
            rew = yr_rew(L, at, 1 + float(st["b"].get("gold", 0)))
            yr_give(u, st, rew)
            room["res"][i] = "zafer"
            ev = {"t": "win", "txt": "%s yenildi!" % foe["n"], "rew": rew}
            if room.get("keyAt") in ("door", "door:%d" % i) and (at + 1) not in st.get("keys", []):
                st.setdefault("keys", []).append(at + 1)
                ev["txt"] += " Üzerinden Altın Anahtar düştü; bir üst kattaki kilitli kapıları açar."
            if at >= YR_MAX:
                st["on"], st["phase"], st["best"] = False, "tamam", YR_MAX
                ev["txt"] = "Yarığın Kalbi yok edildi! 100 katın hepsini geçtin ve 2 Mitik ekipman kazandın."
                st["ev"] = ev
                kv_set(yr_key(u["id"]), st)
                sys_chat("dunya", f"{u['username']} Yarık'ın 100 katının hepsini geçti ve 2 Mitik ekipman kazandı!")
                out = yr_pub(st)
                out["rep"], out["rew"] = rep, rew
                return out
        else:
            ev = yr_door_effect(st, t, rng)
            room["res"][i] = ev["t"]
        if not frontier:   # alt kattaki yeni kapıdan da üst kata çıkılır (yeni güçlendirme seçimi olmaz)
            st["at"] = st["st"]
            nr = st["rooms"].get(str(st["at"])) or {}
            ev = dict(ev, txt=ev["txt"] + " Kapının ardından yeniden %d. kata çıktın." % st["at"] + (" Altın Anahtar kilitleri açtı!" if nr.get("lock") and st["st"] in st.get("keys", []) else ""))
        st["ev"] = ev
        if frontier:   # kat geçildi: iki yönlü kalıcı güçlendirme seçimi
            st["phase"] = "secim"
            st["pick"] = yr_pick_opts(st)
            st["best"] = max(int(st.get("best", 0)), at)
        kv_set(yr_key(u["id"]), st)
    out = yr_pub(st)
    out["rep"], out["rew"] = rep, rew
    return out


def yarik_sec(b, authorization):
    u = auth(authorization)
    with LOCK:
        st = yr_load(u)
        if st["phase"] != "secim" or not st.get("pick"):
            raise HTTPException(409, "Şu an seçilecek bir güçlendirme yok")
        i = int((b or {}).get("i", -1))
        if i not in (0, 1):
            raise HTTPException(400, "Geçersiz seçim")
        o = st["pick"][i]
        yr_apply(st, o["p"][0], o["p"][1])
        yr_apply(st, o["m"][0], -o["m"][1])
        st.setdefault("tot", {}).setdefault("ups", []).append(o["id"])
        st["st"] += 1
        st["at"] = st["st"]
        st["pick"], st["phase"] = None, "oda"
        room = yr_room(st, st["st"])
        txt = "%s seçildi. %d. kata indin." % (o["ad"], st["st"])
        if room["lock"]:
            txt += (" Bu katın kapıları kilitli, ama anahtarın var." if room["n"] in st.get("keys", []) else " Bu katın kapıları kilitli! Anahtar bir önceki odada kaldı.")
        if st["st"] % 10 == 0:
            txt += " Bu katın kapılarının ardında bölgenin bossu bekliyor."
        if st["st"] >= YR_MAX:
            txt = "%s seçildi. Yarığın Kalbi'ne ulaştın: önünde tek bir kapı var." % o["ad"]
        st["ev"] = {"t": "pick", "txt": txt}
        if st["st"] >= 30 and st["st"] % 10 == 0:
            sys_chat("savas", f"{u['username']} Yarık'ta {st['st']}. kata ulaştı.")
        kv_set(yr_key(u["id"]), st)
    return yr_pub(st)


def yarik_geri(b, authorization):
    u = auth(authorization)
    with LOCK:
        st = yr_load(u)
        room = st["rooms"].get(str(st["at"]))
        if st["phase"] != "oda" or not room or st["at"] != st["st"] or st["at"] <= 1 or str(st["at"] - 1) not in st["rooms"]:
            raise HTTPException(409, "Şu an geri dönemezsin")
        st["at"] -= 1
        st["ev"] = {"t": "geri", "txt": "Bir alt kata indin. Geldiğin kapıdan yeniden yukarı çıkabilir ya da başka bir kapı seçebilirsin; aranmamış eşyalar da hâlâ burada."}
        kv_set(yr_key(u["id"]), st)
    return yr_pub(st)


def yarik_ileri(b, authorization):
    u = auth(authorization)
    with LOCK:
        st = yr_load(u)
        if st["phase"] != "oda" or st["at"] != st["st"] - 1:
            raise HTTPException(409, "Şu an ilerleyemezsin")
        st["at"] = st["st"]
        has = st["st"] in st.get("keys", [])
        st["ev"] = {"t": "ileri", "txt": "Kilitli odaya döndün." + (" Anahtarla kapıların kilidi açıldı!" if has else " Anahtar hâlâ sende değil.")}
        kv_set(yr_key(u["id"]), st)
    return yr_pub(st)


# ======================= Bildirim durumu (bina ünlemleri) =======================
def durum(authorization):
    """Kasaba binalarındaki turuncu ünlemler ve alt menü bildirimleri için tek seferde durum: savaşa katılabileceği yerler."""
    u = auth(authorization)
    now = time.time()
    m = json.loads(u["meta"] or "{}")
    L = int(m.get("l") or 1)
    out = {}
    def safe(k, fn):
        try:
            out[k] = bool(fn())
        except Exception:
            out[k] = False
    safe("arena", lambda: ab_tickets(u["id"], now)[0] > 0)
    safe("zindan", lambda: dg_used(u["id"]) < DG_LIMIT and not q("SELECT 1 FROM dg_queue WHERE user_id = ?", (u["id"],), one=True))
    def wb_ok():
        c = kv_get("wb_cyc")
        if not c or wb_state(c, now) != "kayit":
            return False
        return not q("SELECT 1 FROM wb_reg WHERE gen = ? AND user_id = ?", (c["gen"], u["id"]), one=True)
    safe("dunyaboss", wb_ok)
    def raid_ok():
        gm = q("SELECT guild_id FROM gmembers WHERE user_id = ?", (u["id"],), one=True)
        if not gm:
            return False
        r = q("SELECT id FROM raids WHERE guild_id = ? AND status = 'kayit' AND end_ts > ? ORDER BY id DESC LIMIT 1", (gm["guild_id"], now), one=True)
        return bool(r) and not q("SELECT 1 FROM raid_regs WHERE raid_id = ? AND user_id = ?", (r["id"], u["id"]), one=True)
    safe("lonca", raid_ok)
    def tn_ok():
        if L < 10:
            return False
        T, N = tourn_starts(now)
        if N - now > 6 * 3600:   # kayıt hep açık; ünlem yalnızca turnuvaya 6 saatten az kalınca
            return False
        return not q("SELECT 1 FROM tourn_reg WHERE start = ? AND user_id = ?", (N, u["id"]), one=True)
    safe("turnuva", tn_ok)
    safe("maden_full", lambda: maden_hak(u["id"], now)[0] >= MADEN_HAK)
    try:
        ys = yr_state(u["id"])
        out["yarik"] = bool(ys["open"] and (ys["on"] or not ys["used"]))
    except Exception:
        pass
    try:
        if gob_on(now):
            gv = gob_view(u["id"], now)
            out["goblin"] = 1 + any(x["left"] > 0 and gv["cash"] >= x["p"] for x in gv["items"])   # 1: tüccar kasabada, 2: alınabilecek ürün var
    except Exception:
        pass
    try:
        out["ark_teklif"] = len(kv_get("arkt:%d" % u["id"]) or [])   # gelen arkadaşlık istekleri (Arkadaşlar sekmesinde kırmızı nokta)
    except Exception:
        out["ark_teklif"] = 0
    return out


# ======================= Arkadaşlar =======================
# Karşılıklı arkadaşlık: kv 'ark:uid' = [arkadaş id]. İstekler: kv 'arkt:uid' = [{f, t}].
# Kalp: arkadaşa günde 1 kez +5 dayanıklılık gönderilir; bir oyuncu günde en çok 50 dayanıklılık hediye alabilir.
# Gelen hediye havuzda bekler (kv 'aen:uid' = {d, got, pool}); oyuncu girince dolu olmayan kısmı alır.
ARK_MAX, ARK_KALP, ARK_GUN_MAX = 60, 5, 50


def ark_list(uid):
    v = kv_get("ark:%d" % uid)
    return [int(x) for x in v] if isinstance(v, list) else []


def ark_is(a, b):
    return b in ark_list(a)


def ark_en(uid):
    day = ist_day()
    v = kv_get("aen:%d" % uid) or {}
    if v.get("d") != day:
        v = {"d": day, "got": 0, "pool": int(v.get("pool", 0) or 0)}
    return v


def arkadas_state(authorization):
    u = auth(authorization)
    now = time.time()
    day = ist_day()
    sent = set(kv_get("akalp:%d:%s" % (u["id"], day)) or [])
    k = kb_of(u["id"])
    out = []
    ids = ark_list(u["id"])
    if ids:
        for r in q("SELECT id, username, meta, last_seen FROM users WHERE id IN (%s)" % ",".join("?" * len(ids)), tuple(ids)):
            m = json.loads(r["meta"] or "{}")
            out.append({"n": r["username"], "c": m.get("c"), "l": m.get("l", 1), "p": m.get("p", 0), "kd": m.get("kd"), "sk": m.get("sk", ""),
                        "on": (r["last_seen"] or 0) > now - ONLINE_SEC, "ls": r["last_seen"] or 0, "kalp": r["id"] in sent, "kb": bool(k and k["p"] == r["id"]),
                        "full": ark_en(r["id"])["got"] >= ARK_GUN_MAX})
    out.sort(key=lambda x: (not x["kb"], not x["on"], -x["ls"]))
    inc = []
    for x in (kv_get("arkt:%d" % u["id"]) or []):
        r = q("SELECT username, meta FROM users WHERE id = ?", (x.get("f"),), one=True)
        if r:
            m = json.loads(r["meta"] or "{}")
            inc.append({"n": r["username"], "c": m.get("c"), "l": m.get("l", 1), "t": x.get("t")})
    e = ark_en(u["id"])
    return {"list": out, "teklif": inc, "max": ARK_MAX, "en": {"got": e["got"], "max": ARK_GUN_MAX, "pool": e["pool"], "kalp": ARK_KALP}}


def ark_target(b, u):
    t = q("SELECT id, username FROM users WHERE username = ?", (str(b.get("n") or "")[:32],), one=True)
    if not t or t["id"] == u["id"]:
        raise HTTPException(404, "Oyuncu bulunamadı")
    return t


def arkadas_ekle(b, authorization):
    u = auth(authorization)
    t = ark_target(b, u)
    with LOCK:
        if ark_is(u["id"], t["id"]):
            raise HTTPException(409, "Zaten arkadaşsınız")
        if len(ark_list(u["id"])) >= ARK_MAX:
            raise HTTPException(409, "Arkadaş listen dolu (en çok %d)" % ARK_MAX)
        mine = kv_get("arkt:%d" % u["id"]) or []
        if any(x.get("f") == t["id"] for x in mine):   # o da bana istek atmışsa doğrudan arkadaş olunur
            return arkadas_kabul({"n": t["username"]}, authorization)
        lst = [x for x in (kv_get("arkt:%d" % t["id"]) or []) if x.get("f") != u["id"]][-29:]
        lst.append({"f": u["id"], "t": time.time()})
        kv_set("arkt:%d" % t["id"], lst)
    return {"ok": True, "msg": "Arkadaşlık isteği gönderildi"}


def arkadas_kabul(b, authorization):
    u = auth(authorization)
    t = ark_target(b, u)
    with LOCK:
        mine = kv_get("arkt:%d" % u["id"]) or []
        if not any(x.get("f") == t["id"] for x in mine):
            raise HTTPException(404, "Bu istek bulunamadı")
        if len(ark_list(u["id"])) >= ARK_MAX or len(ark_list(t["id"])) >= ARK_MAX:
            raise HTTPException(409, "Arkadaş listesi dolu")
        kv_set("arkt:%d" % u["id"], [x for x in mine if x.get("f") != t["id"]])
        kv_set("arkt:%d" % t["id"], [x for x in (kv_get("arkt:%d" % t["id"]) or []) if x.get("f") != u["id"]])
        a, c = ark_list(u["id"]), ark_list(t["id"])
        if t["id"] not in a:
            a.append(t["id"])
        if u["id"] not in c:
            c.append(u["id"])
        kv_set("ark:%d" % u["id"], a)
        kv_set("ark:%d" % t["id"], c)
    return arkadas_state(authorization)


def arkadas_red(b, authorization):
    u = auth(authorization)
    t = ark_target(b, u)
    with LOCK:
        kv_set("arkt:%d" % u["id"], [x for x in (kv_get("arkt:%d" % u["id"]) or []) if x.get("f") != t["id"]])
    return arkadas_state(authorization)


def arkadas_sil(b, authorization):
    u = auth(authorization)
    t = ark_target(b, u)
    k = kb_of(u["id"])
    if k and k["p"] == t["id"]:
        raise HTTPException(409, "Kan kardeşini arkadaş listenden çıkaramazsın; önce kan bağını bozmalısın")
    with LOCK:
        kv_set("ark:%d" % u["id"], [x for x in ark_list(u["id"]) if x != t["id"]])
        kv_set("ark:%d" % t["id"], [x for x in ark_list(t["id"]) if x != u["id"]])
    return arkadas_state(authorization)


def arkadas_kalp(b, authorization):
    """Arkadaşa +5 dayanıklılık: her arkadaşa günde 1 kez; alıcı günde en çok 50 alabilir."""
    u = auth(authorization)
    t = ark_target(b, u)
    if not ark_is(u["id"], t["id"]):
        raise HTTPException(409, "Bu oyuncu arkadaşın değil")
    if same_owner(t["id"], u["id"]):
        raise HTTPException(403, "Aynı hesaba bağlı karakterler birbirine hediye gönderemez")
    day = ist_day()
    key = "akalp:%d:%s" % (u["id"], day)
    with LOCK:
        sent = kv_get(key) or []
        if t["id"] in sent:
            raise HTTPException(409, "Bu arkadaşına bugün zaten kalp gönderdin")
        e = ark_en(t["id"])
        if e["got"] >= ARK_GUN_MAX:
            raise HTTPException(409, "%s bugün alabileceği en fazla hediyeyi aldı" % t["username"])
        n = min(ARK_KALP, ARK_GUN_MAX - e["got"])
        e["got"] += n
        e["pool"] = min(500, int(e.get("pool", 0)) + n)
        kv_set("aen:%d" % t["id"], e)
        sent.append(t["id"])
        kv_set(key, sent)
    return {"ok": True, "n": n}


def arkadas_enerji(b, authorization):
    """Bekleyen hediye dayanıklılığından istenen kadarı alınır (dolu olmayan kısım)."""
    u = auth(authorization)
    want = max(0, min(500, int(b.get("n") or 0)))
    with LOCK:
        e = ark_en(u["id"])
        n = min(want, int(e.get("pool", 0)))
        e["pool"] = int(e.get("pool", 0)) - n
        kv_set("aen:%d" % u["id"], e)
    return {"n": n, "pool": e["pool"]}


# ======================= Kan Kardeşliği =======================
# 20. seviyede açılır. İki oyuncu da mağazadan Kardeşlik Muskası almış olmalıdır (kayıtta S.muska). Kardeşler aynı grup zindanında,
# aynı dünya bossunda ya da aynı lonca raidinde birlikte savaştıkça kan bağı EXP'si kazanır; bağ (ve muska) en çok 30. seviyeye çıkar.
# Bağ sunucuda tutulur: kv 'kardes:uid' = {p: kardeş id, t}, kv 'kbag:a_b' = {lv, exp, t}. Bağı bozan 7 gün yeni bağ kuramaz.
KB_OPEN, KB_MAX, KB_BOZ_CD = 40, 30, 7 * 86400   # kan kardeşliği 40. seviyede açılır (iki taraf için de)
MUSKA_FIYAT, KANBAG_FIYAT = 1000, 500   # Elmas Mağazası › Kardeşlik (istemcideki fiyatlarla aynı)
KB_EXP = {"zindan": 2, "wb": 1, "raid": 3}   # birlikte katılınan etkinlikler çok az bağ EXP'si verir; asıl EXP günlük ortak görevlerden gelir
# Günlük ortak görevler: her gün (İstanbul) kardeş çiftine 5 görev; iki kardeşin yaptıkları toplanır. Görev bitince bağ EXP'si gelir.
KB_GOREV = {   # id: (tür, hedef, bağ EXP, metin)
    "kill": ("kill", 100, 50, "Birlikte 100 yaratık öldürün"),
    "boss": ("boss", 10, 50, "Birlikte 10 boss kesin"),
    "orman": ("orman", 30, 50, "Karanlık Orman'da 30 yaratık kesin"),
    "arena": ("arena", 10, 40, "Arenada 10 savaş yapın"),
    "pk": ("pk", 3, 60, "Karanlık Orman'da 3 PK zaferi kazanın"),
    "dg": ("dg", 3, 50, "3 grup zindanı tamamlayın"),
    "wb": ("wb", 2, 40, "2 dünya bossuna katılın"),
}
KB_GUN_BONUS = 60          # 5 görevin hepsi bitince ek bağ EXP'si
KB_RAPOR_MAX = {"kill": 400, "boss": 60}   # istemcinin bildirdiği öldürmeler: oyuncu başına günlük üst sınır
KB_TEKLIF_SN = 3 * 86400


def kb_need(lv):
    return int(round(120 * 1.09 ** (lv - 1)))


def kb_add_exp(key, n):
    with LOCK:
        b = kv_get(key) or {"lv": 1, "exp": 0, "t": time.time()}
        if b.get("lv", 1) >= KB_MAX:
            return b
        b["exp"] = int(b.get("exp", 0)) + int(n)
        while b["lv"] < KB_MAX and b["exp"] >= kb_need(b["lv"]):
            b["exp"] -= kb_need(b["lv"])
            b["lv"] += 1
        if b["lv"] >= KB_MAX:
            b["exp"] = 0
        kv_set(key, b)
        return b


def kb_gun(key):
    """Bugünün ortak görevleri (gün değişince yenilenir): 'kill' her gün vardır, kalan 4'ü rastgele seçilir."""
    day = ist_day()
    g = kv_get("kbgun:" + key)
    if not isinstance(g, dict) or g.get("d") != day:
        R = random.Random(key + day)
        rest = [k for k in KB_GOREV if k != "kill"]
        R.shuffle(rest)
        g = {"d": day, "q": ["kill"] + rest[:4], "p": {}, "done": [], "bonus": 0}
        kv_set("kbgun:" + key, g)
    return g


def kb_ilerle(uid, kind, n=1):
    """Kardeşlerden biri görev türünde ilerleme yaptı: ortak sayaç artar, görev bitince bağ EXP'si verilir."""
    try:
        k = kb_of(uid)
        if not k or n <= 0:
            return
        key = kb_key(uid, k["p"])
        with LOCK:
            g = kb_gun(key)
            gain = 0
            for qid in g["q"]:
                t, need, ex, _ = KB_GOREV[qid]
                if t != kind or qid in g["done"]:
                    continue
                g["p"][qid] = min(need, int(g["p"].get(qid, 0)) + int(n))
                if g["p"][qid] >= need:
                    g["done"].append(qid)
                    gain += ex
            if gain and len(g["done"]) >= len(g["q"]) and not g.get("bonus"):
                g["bonus"] = 1
                gain += KB_GUN_BONUS
            kv_set("kbgun:" + key, g)
        if gain:
            kb_add_exp(key, gain)
    except Exception as e:  # noqa
        print("KARDES GOREV ERR", repr(e), flush=True)


def kardes_ilerle(b, authorization):
    """İstemcinin bildirdiği öldürmeler (macera, kule, orman yaratıkları): oyuncu başına günlük üst sınırla."""
    u = auth(authorization)
    kind = str(b.get("k") or "")
    if kind not in KB_RAPOR_MAX:
        raise HTTPException(400, "Geçersiz")
    n = max(0, min(50, int(b.get("n") or 0)))
    day = ist_day()
    key = "kbrap:%d:%s" % (u["id"], day)
    with LOCK:
        r = kv_get(key) or {}
        left = KB_RAPOR_MAX[kind] - int(r.get(kind, 0))
        n = max(0, min(n, left))
        r[kind] = int(r.get(kind, 0)) + n
        kv_set(key, r)
    if n:
        kb_ilerle(u["id"], kind, n)
    return {"ok": True}


def kb_key(a, b):
    return "kbag:%d_%d" % (min(a, b), max(a, b))


def kb_of(uid):
    k = kv_get("kardes:%d" % uid)
    return k if isinstance(k, dict) and k.get("p") else None


def kardes_ortak(uids, kind):
    """Aynı etkinlikte birlikte savaşan kan kardeşleri çok az bağ EXP'si kazanır; her katılım günlük ortak göreve de sayılır."""
    try:
        S_ = set(int(x) for x in uids if x)
        seen = set()
        for uid in S_:
            k = kb_of(uid)
            if not k:
                continue
            kb_ilerle(uid, {"zindan": "dg", "wb": "wb", "raid": "raid"}.get(kind, kind), 1)
            if k["p"] not in S_:
                continue
            key = kb_key(uid, k["p"])
            if key not in seen:
                seen.add(key)
                kb_add_exp(key, KB_EXP.get(kind, 1))
    except Exception as e:  # noqa
        print("KARDES ERR", repr(e), flush=True)


def kb_user(uid):
    r = q("SELECT id, username, meta FROM users WHERE id = ?", (uid,), one=True)
    if not r:
        return None
    m = json.loads(r["meta"] or "{}")
    return {"id": r["id"], "n": r["username"], "c": m.get("c"), "l": int(m.get("l") or 1), "mk": 1 if m.get("mk") else 0, "kbg": int(m.get("kbg") or 0),
            "sk": m.get("sk", ""), "kn": m.get("kn", ""), "wp": int(m.get("wp", 0) or 0), "au": int(m.get("au", 0) or 0), "tt": m.get("tt", ""), "rk": int(m.get("rk", 0) or 0)}


def ist_day_end(t=None):
    t = t or time.time()
    return (int((t + 10800) // 86400) + 1) * 86400 - 10800


def kardes_state(authorization):
    u = auth(authorization)
    now = time.time()
    me = kb_user(u["id"])
    k = kb_of(u["id"])
    bag = None
    if k:
        o = kb_user(k["p"])
        b = kv_get(kb_key(u["id"], k["p"])) or {"lv": 1, "exp": 0}
        if o:
            g = kb_gun(kb_key(u["id"], k["p"]))
            bag = {"n": o["n"], "c": o["c"], "l": o["l"], "lv": b["lv"], "exp": b["exp"], "need": kb_need(b["lv"]) if b["lv"] < KB_MAX else 0, "t": k.get("t"),
                   "o": {kk: o.get(kk) for kk in ("sk", "kn", "wp", "au", "tt", "rk")},
                   "gun": {"q": [{"id": qid, "txt": KB_GOREV[qid][3], "need": KB_GOREV[qid][1], "exp": KB_GOREV[qid][2], "cur": int(g["p"].get(qid, 0)), "done": qid in g["done"]} for qid in g["q"]],
                           "bonus": KB_GUN_BONUS, "bonusOk": bool(g.get("bonus")), "end": ist_day_end()}}
    tk = [x for x in (kv_get("kteklif:%d" % u["id"]) or []) if now - x.get("t", 0) < KB_TEKLIF_SN]
    out_t = []
    for x in tk:
        o = kb_user(x["f"])
        if o:
            out_t.append({"n": o["n"], "c": o["c"], "l": o["l"], "t": x["t"]})
    return {"open": KB_OPEN, "max": KB_MAX, "me": {"l": me["l"], "mk": me["mk"], "kbg": me["kbg"]}, "bag": bag, "teklif": out_t, "cd": float(kv_get("kbozcd:%d" % u["id"]) or 0), "now": now}


def kb_ready(x, who):
    if x["l"] < KB_OPEN:
        raise HTTPException(409, "%s %d. seviyeye ulaşmamış; Kan Kardeşliği %d. seviyede açılır" % (who, KB_OPEN, KB_OPEN))
    if x["kbg"] < 1:
        raise HTTPException(409, "%s Kan Bağı öğesine sahip değil (Mağaza › Kardeşlik)" % who)
    if kb_of(x["id"]):
        raise HTTPException(409, "%s zaten bir kan kardeşine sahip" % who)
    if float(kv_get("kbozcd:%d" % x["id"]) or 0) > time.time():
        raise HTTPException(409, "%s yakın zamanda kan bağını bozdu, şimdilik yeni bağ kuramaz" % who)


def kardes_teklif(b, authorization):
    u = auth(authorization)
    now = time.time()
    t = q("SELECT id FROM users WHERE username = ?", (str(b.get("n") or "")[:32],), one=True)
    if not t or t["id"] == u["id"]:
        raise HTTPException(404, "Oyuncu bulunamadı")
    if same_owner(t["id"], u["id"]):
        raise HTTPException(403, "Aynı hesaba bağlı karakterler kan kardeşi olamaz")
    me, o = kb_user(u["id"]), kb_user(t["id"])
    if not ark_is(me["id"], o["id"]):
        raise HTTPException(409, "Kan kardeşliği için önce arkadaş olmalısınız")
    kb_ready(me, "Sen")
    kb_ready(o, o["n"])
    with LOCK:
        lst = [x for x in (kv_get("kteklif:%d" % o["id"]) or []) if now - x.get("t", 0) < KB_TEKLIF_SN and x.get("f") != u["id"]][-9:]
        lst.append({"f": u["id"], "t": now})
        kv_set("kteklif:%d" % o["id"], lst)
    send_mail(o["id"], "kardes", "Kan Kardeşliği Teklifi", "%s sana kan kardeşliği teklif etti. Kabul etmek için Karakter > Ekipman bölümündeki Kardeşlik Muskası yuvasına dokun." % me["n"])
    return {"ok": True}


def kardes_kabul(b, authorization):
    u = auth(authorization)
    now = time.time()
    t = q("SELECT id FROM users WHERE username = ?", (str(b.get("n") or "")[:32],), one=True)
    if not t:
        raise HTTPException(404, "Oyuncu bulunamadı")
    with LOCK:
        lst = [x for x in (kv_get("kteklif:%d" % u["id"]) or []) if now - x.get("t", 0) < KB_TEKLIF_SN]
        if not any(x.get("f") == t["id"] for x in lst):
            raise HTTPException(404, "Bu teklif bulunamadı ya da süresi doldu")
        me, o = kb_user(u["id"]), kb_user(t["id"])
        if not ark_is(me["id"], o["id"]):
            raise HTTPException(409, "Kan kardeşliği için önce arkadaş olmalısınız")
        kb_ready(me, "Sen")
        kb_ready(o, o["n"])
        kv_set("kardes:%d" % me["id"], {"p": o["id"], "t": now})
        kv_set("kardes:%d" % o["id"], {"p": me["id"], "t": now})
        kv_set(kb_key(me["id"], o["id"]), {"lv": 1, "exp": 0, "t": now})
        kv_set("kteklif:%d" % me["id"], [])
        kv_set("kteklif:%d" % o["id"], [x for x in (kv_get("kteklif:%d" % o["id"]) or []) if x.get("f") != me["id"]])
    send_mail(o["id"], "kardes", "Kan Kardeşliği Kuruldu", "%s teklifini kabul etti. Artık kan kardeşisiniz! Birlikte savaştıkça kan bağınız güçlenecek." % me["n"])
    sys_chat("dunya", f"{me['n']} ve {o['n']} kan kardeşi oldu!")
    return kardes_state(authorization)


def kardes_red(b, authorization):
    u = auth(authorization)
    t = q("SELECT id FROM users WHERE username = ?", (str(b.get("n") or "")[:32],), one=True)
    with LOCK:
        kv_set("kteklif:%d" % u["id"], [x for x in (kv_get("kteklif:%d" % u["id"]) or []) if not t or x.get("f") != t["id"]])
    return kardes_state(authorization)


def kardes_boz(authorization):
    u = auth(authorization)
    now = time.time()
    with LOCK:
        k = kb_of(u["id"])
        if not k:
            raise HTTPException(409, "Kan kardeşin yok")
        q("DELETE FROM kv WHERE k IN (?, ?, ?)", ("kardes:%d" % u["id"], "kardes:%d" % k["p"], kb_key(u["id"], k["p"])), commit=True)
        kv_set("kbozcd:%d" % u["id"], now + KB_BOZ_CD)
    me = kb_user(u["id"])
    send_mail(k["p"], "kardes", "Kan Bağı Bozuldu", "%s kan kardeşliği yeminini bozdu. Kardeşlik Muskan seninle kalır; yeni bir kan kardeşi edinebilirsin." % (me["n"] if me else "Kardeşin"))
    return kardes_state(authorization)


# ======================= ortak yardımcılar =======================
WB_LIFE = int(os.environ.get("WB_LIFE") or 2 * 3600)      # dünya bossu doğduktan 2 saat sonra süresi dolar
WB_CLOSE = int(os.environ.get("WB_CLOSE") or 300)          # son 5 dakikada kayıt kapanır, savaş yapılır
WB_RESPAWN = int(os.environ.get("WB_RESPAWN") or 600)      # savaş bittikten 10 dk sonra yeni boss doğar
DG_WAIT = int(os.environ.get("DG_WAIT") or 1800)           # 30 dk içinde grup dolmazsa bot eklenir
RAID_SEC = int(os.environ.get("RAID_SEC") or 12 * 3600)     # lonca raidi katılım süresi
DG_LIMIT = 3
NOEL = (1796504400, 1800392400)  # 6 Ara 2026 – 20 Oca 2027 (+03)
MAX_TIER = 8
G_MAX = 20       # bir loncada en fazla 20 oyuncu (mevcut fazla üyeler çıkarılmaz; yalnızca yeni katılım kapanır)
ROLE_TR = {"baskan": "Başkan", "yetkili": "Yetkili", "uye": "Üye"}


def ist_day(t=None):
    return time.strftime("%Y-%m-%d", time.gmtime((t or time.time()) + 3 * 3600))


def kv_get(k, d=None):
    r = q("SELECT v FROM kv WHERE k = ?", (k,), one=True)
    return json.loads(r["v"]) if r else d


def kv_set(k, v):
    q("INSERT INTO kv (k, v) VALUES (?, ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v", (k, json.dumps(v, ensure_ascii=False)), commit=True)


def meta_of(uid):
    r = q("SELECT username, meta FROM users WHERE id = ?", (uid,), one=True)
    if not r:
        return None
    m = json.loads(r["meta"] or "{}")
    m["n"] = r["username"]
    return m


# ---------- canlı izleme (dünya bossu, grup zindanı, lonca raidi) ----------
# Oyuncu o an oyundaysa ekranında 10 sn geri sayım çıkar, ardından savaşı canlı izler; ödül postası savaş bitince düşer.
# Çevrim dışı oyuncular için her şey eskisi gibi: posta hemen gelir.
db.executescript("""
CREATE TABLE IF NOT EXISTS mail_later (id INTEGER PRIMARY KEY AUTOINCREMENT, at REAL NOT NULL, user_id INTEGER NOT NULL, lid TEXT, kind TEXT, title TEXT, body TEXT, rew TEXT, rep INTEGER);
CREATE INDEX IF NOT EXISTS mail_later_at ON mail_later(at);
""")
_LV_TL = threading.local()
LIVE = {}            # uid → {"id","k","name","sub","at","rid"}
LIVE_ON = 30         # son 30 sn içinde sunucuya uğrayan oyuncu "oyunda" sayılır
LIVE_MAX = 900       # izleme bitmese de posta en geç 15 dk sonra düşer


def live_online(uids):
    uids = [u for u in uids if u]
    if not uids:
        return set()
    bots = set(int(x) for x in (kv_get("bots") or []))
    rows = q("SELECT id FROM users WHERE last_seen > ? AND id IN (%s)" % ",".join("?" * len(uids)), (time.time() - LIVE_ON, *uids))
    return {r["id"] for r in rows if r["id"] not in bots}


def live_set(uids, k, name, sub, at, rid=None, lid=None):
    lid = lid or secrets.token_hex(5)
    for u in uids:
        LIVE[u] = {"id": lid, "k": k, "name": name, "sub": sub, "at": at, "rid": rid}
    return lid


class live_defer:
    """with live_defer({uid: (lid, at)}): içindeki send_mail çağrıları bu oyuncular için ertelenir"""
    def __init__(self, m):
        self.m = m

    def __enter__(self):
        _LV_TL.defer = self.m

    def __exit__(self, *a):
        _LV_TL.defer = None


def live_tick(now):
    # süresi dolan ya da oyundan çıkmış oyuncuların bekleyen postalarını gönder
    rows = q("SELECT ml.* FROM mail_later ml LEFT JOIN users u ON u.id = ml.user_id WHERE ml.at <= ? OR u.last_seen < ? OR u.id IS NULL", (now, now - 90))
    for r in rows:
        q("DELETE FROM mail_later WHERE id = ?", (r["id"],), commit=True)
        q("INSERT INTO mail (user_id, ts, kind, title, body, rew, rep) VALUES (?, ?, ?, ?, ?, ?, ?)", (r["user_id"], now, r["kind"], r["title"], r["body"], r["rew"], r["rep"]), commit=True)
    for u in [u for u, e in LIVE.items() if now > e["at"] + LIVE_MAX]:
        LIVE.pop(u, None)


def live_get(authorization):
    u = auth(authorization)
    e = LIVE.get(u["id"])
    return {"live": e, "now": time.time()}


def live_done(c, authorization):
    u = auth(authorization)
    lid = str(c.id or "")
    e = LIVE.get(u["id"])
    if e and e["id"] == lid:
        LIVE.pop(u["id"], None)
    if lid:
        q("UPDATE mail_later SET at = 0 WHERE user_id = ? AND lid = ?", (u["id"], lid), commit=True)
        live_tick(time.time())
    return {"ok": True}



# ======================= Noel Kızağı (yılbaşı mini oyunu) =======================
# Noel Baba'nın kızağıyla engellerden sağa sola kayarak kaçılır. Sınırsız oynanır; oyuncunun en yüksek skoru
# sıralamaya yazılır. Botlar da akşam boyunca oynar ve ödül alır. Gece yarısı etkinlik kapanır, ilk 100'e ödül postası gider.
KZ_ID = "kizak2027"
KZ_START = datetime.datetime(2026, 12, 31, 14, 0, tzinfo=datetime.timezone.utc).timestamp()   # 31 Aralık 17:00 TSİ
KZ_END = datetime.datetime(2026, 12, 31, 21, 0, tzinfo=datetime.timezone.utc).timestamp()     # 1 Ocak 00:00 TSİ
KZ_RATE = 70          # sn başına en fazla puan (yol + hediye + yıldız; istemcide en yüksek hızda ~45)


def kz_prize(i):
    """Sıra (0'dan) → ödül. 1.: 1000 elmas + 10 Pet + 10 Binek Yumurtası."""
    T = [(1, 1000, 10, 10), (2, 700, 7, 7), (3, 500, 5, 5), (10, 300, 3, 3), (25, 200, 2, 2), (50, 150, 1, 1), (100, 100, 1, 0)]
    for upto, g, pe, mo in T:
        if i < upto:
            r = {"gems": g, "eggs": {}}
            if pe:
                r["eggs"]["pet"] = pe
            if mo:
                r["eggs"]["mount"] = mo
            return r
    return None


def kz_open(now=None):
    now = now or time.time()
    return KZ_START <= now < KZ_END


def kz_board():
    return kv_get("kizak_top:" + KZ_ID) or {}


def kz_list(n=100):
    b = kz_board()
    return sorted(({"n": k, "s": v} for k, v in b.items()), key=lambda x: (-x["s"], x["n"]))[:n]


def kz_info(authorization):
    u = auth(authorization)
    L = kz_list(100)
    rank = next((i + 1 for i, x in enumerate(L) if x["n"] == u["username"]), None)
    return {"open": kz_open(), "start": KZ_START, "end": KZ_END, "now": time.time(), "best": kz_board().get(u["username"], 0),
            "rank": rank, "top": L, "count": len(kz_board()), "paid": bool(kv_get("kizak_paid:" + KZ_ID))}


def kz_basla(authorization):
    u = auth(authorization)
    if not kz_open():
        raise HTTPException(403, "Noel Kızağı etkinliği sona erdi")
    sid = secrets.token_hex(6)
    kv_set("kizak_s:%d" % u["id"], {"sid": sid, "t0": time.time()})
    return {"sid": sid}


def kz_bitir(b, authorization):
    u = auth(authorization)
    b = b or {}
    se = kv_get("kizak_s:%d" % u["id"]) or {}
    if not se.get("sid") or se["sid"] != str(b.get("sid") or ""):
        raise HTTPException(409, "Oyun oturumu bulunamadı")
    kv_set("kizak_s:%d" % u["id"], {})
    el = time.time() - float(se.get("t0") or 0)
    score = max(0, min(int(b.get("score") or 0), int(el * KZ_RATE) + 50, 99999))
    new = False
    with LOCK:
        bd = kz_board()
        if kz_open() and not is_gm(u["username"]) and score > bd.get(u["username"], 0):
            bd[u["username"]] = score
            kv_set("kizak_top:" + KZ_ID, bd)
            new = True
    L = kz_list(100)
    rank = next((i + 1 for i, x in enumerate(L) if x["n"] == u["username"]), None)
    return {"score": score, "best": kz_board().get(u["username"], 0), "new": new, "rank": rank, "top": L[:10]}


def kz_bots(now):
    """Botlar akşam boyunca ara ara oynar: becerisine göre skor yapar, en iyisi sıralamaya yazılır."""
    if not kz_open(now):
        return
    last = kv_get("kizak_bt:" + KZ_ID) or 0
    if now - last < 60:
        return
    kv_set("kizak_bt:" + KZ_ID, now)
    ids = [int(x) for x in (kv_get("bots") or [])]
    if not ids:
        return
    rows = q("SELECT username FROM users WHERE id IN (%s)" % ",".join("?" * len(ids)), tuple(ids))
    prog = min(1.0, max(0.0, (now - KZ_START) / (KZ_END - KZ_START)))
    with LOCK:
        bd = kz_board()
        ch = False
        for r in rows:
            nm = r["username"]
            if R.random() > 0.022:          # bot başına dakikada ~%2 → akşam boyunca ~8-9 oyun
                continue
            sk = (zlib.crc32(("kz" + nm).encode()) % 1000) / 1000.0
            sc = int((250 + 3400 * sk ** 1.35) * R.uniform(0.45, 1.12) * (0.9 + 0.2 * prog))
            if sc > bd.get(nm, 0):
                bd[nm] = sc
                ch = True
        if ch:
            kv_set("kizak_top:" + KZ_ID, bd)


def kz_tick(now):
    kz_bots(now)
    if now < KZ_END or now > KZ_END + 7 * 86400 or kv_get("kizak_paid:" + KZ_ID):
        return
    kv_set("kizak_paid:" + KZ_ID, 1)
    bots = set(int(x) for x in (kv_get("bots") or []))
    i = 0
    for x in kz_list(100000):
        r = q("SELECT id FROM users WHERE username = ?", (x["n"],), one=True)
        if not r or is_gm(x["n"]):
            continue
        pr = kz_prize(i)
        if not pr:
            break
        egg = pr.get("eggs") or {}
        ek = (" + %d Pet Yumurtası" % egg["pet"] if egg.get("pet") else "") + (" + %d Binek Yumurtası" % egg["mount"] if egg.get("mount") else "")
        send_mail(r["id"], "odul", "🛷 Noel Kızağı · %d. sıra" % (i + 1),
                  "Noel Kızağı yarışını %d puanla %d. sırada bitirdin. Mutlu yıllar!\nÖdülün: %d elmas%s." % (x["s"], i + 1, pr["gems"], ek), pr)
        i += 1
    print("[kizak] ödüller %d oyuncuya gönderildi" % i, flush=True)


def store_report(kind, data):
    with LOCK:
        cur = db.execute("INSERT INTO reports (kind, ts, data) VALUES (?, ?, ?)", (kind, time.time(), json.dumps(data, ensure_ascii=False, separators=(",", ":"))))
        db.commit()
        return cur.lastrowid


def send_mail(uid, kind, title, body, rew=None, rep=None):
    dfr = getattr(_LV_TL, "defer", None)
    if dfr and uid in dfr:   # canlı izleyen oyuncu: posta savaş kaydı bitince (ya da en geç yedek süre dolunca) düşer
        lid, at = dfr[uid]
        q("INSERT INTO mail_later (at, user_id, lid, kind, title, body, rew, rep) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
          (at, uid, lid, kind, title, body, json.dumps(rew, ensure_ascii=False) if rew else None, rep), commit=True)
        return
    q("INSERT INTO mail (user_id, ts, kind, title, body, rew, rep) VALUES (?, ?, ?, ?, ?, ?, ?)",
      (uid, time.time(), kind, title, body, json.dumps(rew, ensure_ascii=False) if rew else None, rep), commit=True)


# ---------- Special Edition kostümler (kişiye özel) ----------
# Her biri tek bir oyuncuya aittir: sahibine bir kez postayla gönderilir, başka hiçbir hesap sahip olamaz.
# "owner": oyuncunun kullanıcı adı. Posta gidince sahiplik hesap numarasıyla kaydedilir (isim değişse de kostüm onda kalır).
SE_COS = {
    "akinci_se1": {"owner": "ImErsins", "name": "Kızıl Kabus"},
    "fedai_se1": {"owner": "Zagred", "name": "Buz Celladı"},
    "binici_se1": {"owner": "FreeX", "name": "Hiçlik Lordu"},
}


def se_sahip(cid):
    r = kv_get("se:" + cid)
    try:
        return int(json.loads(r)["uid"]) if r else None
    except Exception:
        return None


def se_kostum_gonder():
    for cid, c in SE_COS.items():
        if not c.get("owner") or kv_get("se:" + cid):
            continue
        ur = q("SELECT id, username FROM users WHERE username = ? COLLATE NOCASE", (c["owner"],), one=True)
        if not ur:
            print("[special-edition] %s: '%s' adlı oyuncu bulunamadı, posta gönderilmedi" % (cid, c["owner"]), flush=True)
            continue
        send_mail(ur["id"], "shop", "✨ Special Edition: " + c["name"],
                  "Tebrikler %s! Sadece sana özel hazırlanan Special Edition kostüm \"%s\" ekte. Ödülü alınca kostüm Mağaza → Kostüm "
                  "sekmesinde aktif olur, oradan giyebilirsin. Bu kostüm dünyada yalnızca sende var; başka hiçbir oyuncu satın alamaz." % (ur["username"], c["name"]),
                  {"cos": cid})
        kv_set("se:" + cid, json.dumps({"uid": ur["id"], "ts": time.time()}))
        print("[special-edition] %s -> %s postayla gönderildi" % (cid, ur["username"]), flush=True)


KOSTUM_TELAFI = {"diva": "yafes"}   # mağazadan alıp kaydı kaybolan kostümler: kullanıcı adı (küçük harf) -> set; kendi sınıfının kostümü verilir


def kostum_telafi(uid, st):
    try:
        ur = q("SELECT username FROM users WHERE id = ?", (uid,), one=True)
        suf = KOSTUM_TELAFI.get(str(ur["username"]).lower()) if ur else None
        cls = st.get("cls")
        if not suf or cls not in KOSTUMSUZ_SINIF:
            return
        cid = f"{cls}_{suf}"
        if cid not in YENI_KOSTUM:
            return
        cos = st.setdefault("costumes", {})
        own = cos.setdefault("owned", [])
        if not isinstance(own, list):
            return
        if cid not in own:
            own.append(cid)
        k = "telafi_cos:%d:%s" % (uid, cid)
        if not kv_get(k):
            on = cos.setdefault("on", {})
            if isinstance(on, dict):
                on[cls] = cid
            kv_set(k, {"ts": time.time()})
            print("[kostum-telafi] %s -> %s verildi ve giyildi" % (ur["username"], cid), flush=True)
    except Exception:
        pass


def se_ver(uid, st):
    """Special Edition kostümün sahibi her girişte kostüme sahip olur (posta ödülü alınamamış ya da kaybolmuş olsa bile)."""
    try:
        if not isinstance(st, dict):
            return st
        kostum_telafi(uid, st)
        mine = [cid for cid in SE_COS if se_sahip(cid) == uid]
        if not mine:
            return st
        cos = st.setdefault("costumes", {})
        if not isinstance(cos, dict):
            return st
        own = cos.setdefault("owned", [])
        if not isinstance(own, list):
            return st
        for cid in mine:
            if cid not in own:
                own.append(cid)
                print("[special-edition] %s sahibine (%d) verildi" % (cid, uid), flush=True)
    except Exception:
        pass
    return st


def se_temizle(uid, st):
    """Kayıtta sahibi olunmayan Special Edition kostüm varsa çıkarılır (hile koruması)."""
    cos = st.get("costumes") if isinstance(st, dict) else None
    if not isinstance(cos, dict) or not isinstance(cos.get("owned"), list):
        return
    bad = [x for x in cos["owned"] if x in SE_COS and se_sahip(x) != uid]
    if not bad:
        return
    cos["owned"] = [x for x in cos["owned"] if x not in bad]
    if isinstance(cos.get("on"), dict):
        for k in list(cos["on"]):
            if cos["on"][k] in bad:
                cos["on"][k] = None
    print("[special-edition] %d kişiye özel kostüm başka hesaptan çıkarıldı: %s" % (uid, bad), flush=True)


def pazar_arti_sifirla():
    """Yuva güçlendirmesine geçiş: Pazar'daki (aktif ya da değil) tüm eşya ilanlarının artı seviyesi bir kez 0 yapılır."""
    key = "mig:pazar_arti0"
    with LOCK:
        if db.execute("SELECT 1 FROM kv WHERE k = ?", (key,)).fetchone():
            return 0
        n = 0
        for r in db.execute("SELECT id, item FROM market WHERE item IS NOT NULL").fetchall():
            try:
                it = json.loads(r["item"])
            except Exception:
                continue
            if isinstance(it, dict) and (it.get("plus") or it.get("gt")):
                it["plus"] = 0
                it.pop("gt", None)
                db.execute("UPDATE market SET item = ? WHERE id = ?", (json.dumps(it, ensure_ascii=False, separators=(",", ":")), r["id"]))
                n += 1
        db.execute("INSERT INTO kv (k, v) VALUES (?, ?)", (key, json.dumps({"ts": time.time(), "n": n})))
        db.commit()
    print("[gecis] Pazar'daki %d eşyanın artısı sıfırlandı" % n, flush=True)
    return n


ONARIM_DUYURU = "2026-12-yumurta-mekanlar"


ONARIM_BASLIK = "Güncelleme Hediyesi Yeniden Gönderildi"
ONARIM_METIN = ("Güncelleme hediyeni aldıktan sonra sunucudaki bir hata yüzünden kaydın reddedildi ve ödüllerin geri alındı. Bunun için özür dileriz.\n"
                "Hata düzeltildi; hediyen ekte yeniden gönderildi. \"Ödülü Al\" düğmesiyle alabilirsin.\n"
                "\n"
                "İyi oyunlar!")


def hediye_onar():
    """Tek seferlik: güncelleme hediyesini ALDIKTAN sonra kaydı hile korumasına takılan (ödülü geri alınan) oyunculara hediye
    ikinci bir postayla yeniden gönderilir. Hediyeyi hiç almamış olanlara (postası hâlâ açık) ikinci posta gitmez."""
    key = "onarim:" + ONARIM_DUYURU
    with LOCK:
        if db.execute("SELECT 1 FROM kv WHERE k = ?", (key,)).fetchone():
            return 0
        r = db.execute("SELECT v FROM kv WHERE k = ?", ("upd_mail:" + ONARIM_DUYURU,)).fetchone()
        if not r:
            return 0
        t0 = float(json.loads(r["v"]).get("ts") or 0)
        rows = db.execute("""SELECT DISTINCT m.user_id, m.rew FROM mail m
                             WHERE m.kind = 'guncelleme' AND m.ts >= ? AND m.claimed = 1 AND m.rew IS NOT NULL
                               AND EXISTS (SELECT 1 FROM flags f WHERE f.user_id = m.user_id AND f.ts >= ? AND f.what LIKE 'RED:%')""", (t0 - 1, t0)).fetchall()
        now = time.time()
        try:
            for x in rows:
                db.execute("INSERT INTO mail (user_id, ts, kind, title, body, rew, rep) VALUES (?, ?, 'guncelleme', ?, ?, ?, NULL)",
                           (x["user_id"], now, ONARIM_BASLIK, ONARIM_METIN, x["rew"]))
                db.execute("INSERT OR REPLACE INTO kv (k, v) VALUES (?, ?)", ("grant:%d" % x["user_id"], "{}"))
            db.execute("INSERT INTO kv (k, v) VALUES (?, ?)", (key, json.dumps({"ts": now, "n": len(rows)})))
            db.commit()
        except Exception:
            db.rollback()
            raise
    print("[onarim] %d oyuncuya güncelleme hediyesi ikinci postayla yeniden gönderildi" % len(rows), flush=True)
    return len(rows)


KOSTUMSUZ_SINIF = ("muhafiz", "akinci", "buyucu", "ruhban", "binici", "mistik", "fedai")
EJDER_KOSTUM = ("akinci_ejder", "mistik_ejder", "muhafiz_ejder", "fedai_ejder", "buyucu_ejder", "ruhban_ejder", "binici_ejder")
GOLGE_KOSTUM = ("muhafiz_golge", "akinci_golge", "buyucu_golge", "mistik_golge", "ruhban_golge", "fedai_golge", "binici_golge")
YENI_KOSTUM = tuple(
    f"{c}_{s}" for s in ("samuray", "altinaslan", "kutsalisik", "noel", "hydra", "olu", "iblis", "aslan", "anka", "kaplan", "azur", "yafes") for c in KOSTUMSUZ_SINIF
) + ("akinci_zeus", "fedai_zeus", "buyucu_zeus", "binici_zeus") + tuple(f"{c}_goksel" for c in ("akinci", "fedai", "muhafiz", "buyucu", "ruhban", "binici"))
# Kaldırılan kostümlerin iadesi: elmas (gems) ya da Noel Süsü (sus). Aslan Yürek (sezon ödülü), Hükümdar (ücretsiz) ve
# Altın Kervan (tek alımla tüm sınıflara açılır, diğer sınıflarda duruyor) iade edilmez.
KOSTUM_IADE = {"_1": ("gems", 1500), "_2": ("gems", 2000), "_3": ("gems", 2500), "_dolunay": ("gems", 5000),
               "_katliam": ("gems", 5000)}


def altin_gecis():
    """Tek seferlik (altın %5): tüm kayıtlardaki (oyuncu + bot) altın %5'ine indirilir, alınmamış posta ödüllerindeki altın da.
    Kayıt rev'i bir artırılır: açık oyun eski altınla üzerine yazamaz, sunucudan yeniden yüklenir. İstemci de 'gc5' işaretiyle aynısını yapar (çift indirim olmaz)."""
    key = "mig:altin5"
    with LOCK:
        if db.execute("SELECT 1 FROM kv WHERE k = ?", (key,)).fetchone():
            return 0
        n = 0
        for r in db.execute("SELECT user_id, state, rev FROM saves").fetchall():
            try:
                st = json.loads(r["state"])
            except Exception:
                continue
            if not isinstance(st, dict) or st.get("gc5"):
                continue
            st["gold"] = int(int(st.get("gold") or 0) * 0.05)
            st["gc5"] = 1
            st["gcNote"] = 1
            db.execute("UPDATE saves SET state = ?, rev = ? WHERE user_id = ?", (json.dumps(st, ensure_ascii=False, separators=(",", ":")), int(r["rev"] or 0) + 1, r["user_id"]))
            n += 1
        m = 0
        for r in db.execute("SELECT id, rew FROM mail WHERE rew IS NOT NULL AND claimed = 0").fetchall():
            try:
                rw = json.loads(r["rew"])
            except Exception:
                continue
            if isinstance(rw, dict) and rw.get("gold"):
                rw["gold"] = int(int(rw["gold"]) * 0.05)
                db.execute("UPDATE mail SET rew = ? WHERE id = ?", (json.dumps(rw, ensure_ascii=False), r["id"]))
                m += 1
        db.execute("INSERT INTO kv (k, v) VALUES (?, ?)", (key, json.dumps({"ts": time.time(), "saves": n, "mail": m})))
        db.commit()
    print("[altin5] %d kayıttaki ve %d postadaki altın %%5'e indirildi" % (n, m), flush=True)
    yedek.kick()
    return n


def kostum_iade():
    """Tek seferlik: tüm sınıfların (Muhafız, Akıncı, Büyücü, Şifacı, Suikastçı, Ölü Çağırıcı, Ejder Binici) eski kostümleri kaldırıldı. Satın alınmış olanların bedeli postayla iade edilir.
    Oyuncu kayıtları yalnızca OKUNUR, hiçbir kayıt değiştirilmez; iade postanın ekinden alınır."""
    key = "iade:kostum_2026_12"
    with LOCK:
        if db.execute("SELECT 1 FROM kv WHERE k = ?", (key,)).fetchone():
            return 0
        rows = db.execute("SELECT user_id, state FROM saves").fetchall()
        now, n = time.time(), 0
        try:
            for r in rows:
                try:
                    st = json.loads(r["state"])
                    owned = set(((st.get("costumes") or {}).get("owned")) or [])
                except Exception:
                    continue
                rew, adlar = {}, 0
                for x in owned:
                    if not isinstance(x, str) or x.split("_")[0] not in KOSTUMSUZ_SINIF:
                        continue
                    for suf, (cur, amt) in KOSTUM_IADE.items():
                        if x.endswith(suf) and x.count("_") == 1:
                            rew[cur] = rew.get(cur, 0) + amt
                            adlar += 1
                if not rew:
                    continue
                parca = []
                if rew.get("gems"):
                    parca.append("%d elmas" % rew["gems"])
                if rew.get("sus"):
                    parca.append("%d Noel Süsü" % rew["sus"])
                db.execute("INSERT INTO mail (user_id, ts, kind, title, body, rew, rep) VALUES (?, ?, 'guncelleme', ?, ?, ?, NULL)",
                           (r["user_id"], now, "Kostüm iadesi",
                            "Tüm sınıflar yeni görünümlerine kavuştu ve eski kostümlerin hepsi kaldırıldı. "
                            "Satın aldığın %d kostümün bedeli (%s) ekte iade edildi." % (adlar, " ve ".join(parca)),
                            json.dumps(rew)))
                n += 1
            db.execute("INSERT INTO kv (k, v) VALUES (?, ?)", (key, json.dumps({"ts": now, "n": n})))
            db.commit()
        except Exception:
            db.rollback()
            raise
    print("[iade] %d oyuncuya kaldırılan kostümlerin bedeli iade edildi" % n, flush=True)
    return n


def kanat_iade():
    """Tek seferlik: mağazadaki 30 eski kanat kaldırıldı (yerine evrimleşen kanat geldi). Satın alınmış her kanadın
    bedeli (2000 elmas) postayla iade edilir. Oyuncu kayıtları yalnızca OKUNUR, hiçbir kayıt değiştirilmez."""
    key = "iade:kanat_2026_12"
    with LOCK:
        if db.execute("SELECT 1 FROM kv WHERE k = ?", (key,)).fetchone():
            return 0
        rows = db.execute("SELECT user_id, state FROM saves").fetchall()
        now, n = time.time(), 0
        try:
            for r in rows:
                try:
                    st = json.loads(r["state"])
                    owned = {x for x in (((st.get("wings") or {}).get("owned")) or []) if isinstance(x, str) and x in KANAT_IDS}
                except Exception:
                    continue
                if not owned:
                    continue
                rew = {"gems": 2000 * len(owned)}
                db.execute("INSERT INTO mail (user_id, ts, kind, title, body, rew, rep) VALUES (?, ?, 'guncelleme', ?, ?, ?, NULL)",
                           (r["user_id"], now, "Kanat iadesi",
                            "Mağazadaki eski kanatlar kaldırıldı; yerine 10. seviyede açılan, yükseltilip evrimleştirilen yeni kanat sistemi geldi (Karakter > Kanat). "
                            "Satın aldığın %d kanadın bedeli (%d elmas) ekte iade edildi." % (len(owned), rew["gems"]),
                            json.dumps(rew)))
                n += 1
            db.execute("INSERT INTO kv (k, v) VALUES (?, ?)", (key, json.dumps({"ts": now, "n": n})))
            db.commit()
        except Exception:
            db.rollback()
            raise
    print("[iade] %d oyuncuya kaldırılan kanatların bedeli iade edildi" % n, flush=True)
    return n


def meslek_kaldir():
    """Tek seferlik: Meslek ve Eser sistemi kaldırıldı. Pazarda bekleyen meslek malzemesi ilanları ve
    meslek malzemesi siparişleri kapatılır; ürünler satıcılarına postayla geri döner. Oyuncu kayıtları değiştirilmez."""
    key = "kaldir:meslek_2026_12"
    with LOCK:
        if db.execute("SELECT 1 FROM kv WHERE k = ?", (key,)).fetchone():
            return 0
        rows = db.execute("SELECT * FROM market WHERE status = 'aktif' AND mat LIKE 'ms\\_%' ESCAPE '\\'").fetchall()
        for r in rows:
            db.execute("UPDATE market SET status = 'iptal' WHERE id = ?", (r["id"],))
        db.commit()
    for r in rows:
        try:
            send_mail(r["seller_id"], "pazar", f"İlan kaldırıldı: {mk_name(r)}", "Meslek sistemi oyundan kaldırıldığı için bu malzeme artık pazarda satılamıyor. İlanın kapatıldı, ürün ekte.", mk_rew(r))
        except Exception:
            pass
    n_or = 0
    for o in q("SELECT * FROM orders WHERE status = 'aktif'"):
        try:
            sp = json.loads(o["spec"])
        except Exception:
            continue
        if str(sp.get("mat") or "").startswith("ms_"):
            _order_close(o, "iptal")
            n_or += 1
    with LOCK:
        db.execute("INSERT OR REPLACE INTO kv (k, v) VALUES (?, ?)", (key, json.dumps({"ts": time.time(), "ilan": len(rows), "siparis": n_or})))
        db.commit()
    print("[meslek] %d meslek malzemesi ilanı ve %d sipariş kapatıldı" % (len(rows), n_or), flush=True)
    return len(rows)


ESKI_KANATLAR = ("buz", "anka", "golge", "ejder", "kutsal", "peri")


def eski_kanat_kaldir():
    """Tek seferlik: kaldırılan 6 eski kanadı tüm kayıtlı hesapların (saves.state ve users.meta) üzerinden temizler."""
    key = "mig:eski_kanat_kaldir_2026_12"
    with LOCK:
        if db.execute("SELECT 1 FROM kv WHERE k = ?", (key,)).fetchone():
            return 0
        now, n = time.time(), 0
        try:
            for r in db.execute("SELECT user_id, state FROM saves").fetchall():
                try:
                    st = json.loads(r["state"]) if r["state"] else None
                except Exception:
                    continue
                if isinstance(st, dict) and isinstance(st.get("wings"), dict):
                    w = st["wings"]
                    owned = w.get("owned") or []
                    new_owned = [x for x in owned if x in KANAT_IDS]
                    changed = False
                    if new_owned != owned:
                        w["owned"] = new_owned
                        changed = True
                    if w.get("on") and w.get("on") not in new_owned:
                        w["on"] = None
                        changed = True
                    if changed:
                        db.execute("UPDATE saves SET state = ? WHERE user_id = ?", (json.dumps(st, ensure_ascii=False), r["user_id"]))
                        n += 1
            for r in db.execute("SELECT id, meta FROM users").fetchall():
                try:
                    meta = json.loads(r["meta"]) if r["meta"] else None
                except Exception:
                    continue
                if isinstance(meta, dict) and meta.get("kn") and not kn_ok(meta.get("kn")):
                    meta["kn"] = ""
                    db.execute("UPDATE users SET meta = ? WHERE id = ?", (json.dumps(meta, ensure_ascii=False), r["id"]))
            db.execute("INSERT INTO kv (k, v) VALUES (?, ?)", (key, json.dumps({"ts": now, "n": n})))
            db.commit()
        except Exception:
            db.rollback()
            raise
    print("[kanat] %d hesaptan eski kanatlar tamamen kaldırıldı" % n, flush=True)
    return n


# ---------- Büyük sıfırlama (bir kerelik) ----------
# Tüm oyuncuların ilerlemesi sıfırlanır; giriş bilgileri (kullanıcı adı, şifre) korunur, herkes yeni karakter oluşturur.
# Güvenlik: yalnızca Render'da SIFIRLA_ONAY ortam değişkeni SIFIRLAMA değerine eşitse çalışır ve önce tam yedek alır
# (GitHub'da yedek/sifirlama_oncesi_<SIFIRLAMA>.db.gz + veri klasöründe kopya). Yedek yazılamazsa hiçbir şey silinmez.
SIFIRLAMA = "2026_12_ko"   # KO statları + yeni ekipman sistemi: herkes 1. seviyeden başlar (loncalar ve özel mesajlar korunur)
SIFIR_TABLO = ("saves", "sessions", "messages", "slog", "mail", "wb_reg", "dg_queue", "dg_daily", "raids", "market", "orders",
               "order_offers", "tourn_reg", "raid_regs", "gwreg", "gwmem", "gwar", "gwp", "gdon", "kw_cand", "kw_vote", "kw_reg", "kervan", "yagma")
SIFIR_KV = ("ruler", "kw", "el", "wb_cyc", "wb_last", "piyasa", "ahafta", "ahafta_son")
SIFIR_KV_ON = ("han:", "mclaim:", "grant:", "sikke:", "kostum:", "stam:", "denetim:", "tn:", "natg:",
               "apuan:", "abilet:", "aen:", "asand:", "arap:", "akalp:", "tunel:", "ark:", "arkt:", "kardes:", "kteklif:", "kbgun:", "kbozcd:",
               "osand:", "oen:", "oceza:", "okes:", "obotpk:", "msp:", "mhak:", "mshak:", "giris:", "gob:", "yarik:")


def sezon_sifirla():
    key = "sifirlama:" + SIFIRLAMA
    if kv_get(key):
        return
    if os.environ.get("SIFIRLA_ONAY", "").strip() != SIFIRLAMA:
        print("[sifirlama] SIFIRLA_ONAY=%s tanımlı değil; hesaplar sıfırlanmadı." % SIFIRLAMA, flush=True)
        return
    with LOCK:
        db.commit()
        data = yedek.snapshot(db)
    try:
        with open(os.path.join(DATA_DIR, "sifirlama_oncesi_%s.db.gz" % SIFIRLAMA), "wb") as f:
            f.write(gzip.compress(data, 6))
    except Exception as e:
        print("[sifirlama] yerel kopya yazılamadı:", e, flush=True)
    if yedek.enabled() and not yedek.upload(data, "yedek/sifirlama_oncesi_%s.db.gz" % SIFIRLAMA, "Sıfırlama öncesi tam yedek " + SIFIRLAMA):
        print("[sifirlama] Yedek alınamadı: sıfırlama YAPILMADI, sonraki açılışta tekrar denenecek.", flush=True)
        return
    now = time.time()
    with LOCK:
        have = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        for t in SIFIR_TABLO:
            if t in have:
                db.execute("DELETE FROM %s" % t)
        for k in SIFIR_KV:
            db.execute("DELETE FROM kv WHERE k = ?", (k,))
        for p_ in SIFIR_KV_ON:
            db.execute("DELETE FROM kv WHERE k LIKE ?", (p_ + "%",))
        db.execute("UPDATE users SET meta = '{}'")
        db.execute("UPDATE gmembers SET contrib = 0")   # loncalar kalır, katkı puanları sıfırlanır
        # botlar: hepsi 1. seviyeden yeniden başlar ve oyuna günde ~10 tane, yavaş yavaş katılır
        r = db.execute("SELECT v FROM kv WHERE k = 'bots'").fetchone()
        ids = [int(x) for x in (json.loads(r[0]) if r else [])]
        for uid in ids:
            rb = db.execute("SELECT v FROM kv WHERE k = ?", ("bot:%d" % uid,)).fetchone()
            if rb:
                db.execute("UPDATE kv SET v = ? WHERE k = ?", (json.dumps(botlar.bot_sifir(json.loads(rb[0])), ensure_ascii=False), "bot:%d" % uid))
        db.execute("UPDATE users SET last_seen = 0 WHERE id IN (%s)" % ",".join("?" * len(ids)), tuple(ids)) if ids else None
        db.execute("INSERT OR REPLACE INTO kv (k, v) VALUES ('bot_rel', ?)", (json.dumps(botlar.rel_plan(ids, now)),))
        # sıfırlama anında kayıtlı her gerçek hesaba (botlar hariç) bir kez yeni dönem hediyesi
        nh = 0
        try:
            import guncelleme
            sh = getattr(guncelleme, "SIFIRLAMA_HEDIYESI", None)
        except Exception:
            sh = None
        if sh:
            bset = set(ids)
            rj = json.dumps(sh["rew"], ensure_ascii=False)
            for (uid_,) in db.execute("SELECT id FROM users").fetchall():
                if uid_ in bset:
                    continue
                db.execute("INSERT INTO mail (user_id, ts, kind, title, body, rew, rep) VALUES (?, ?, ?, ?, ?, ?, NULL)", (uid_, now, "guncelleme", sh["title"], sh["body"], rj))
                nh += 1
        db.execute("INSERT INTO kv (k, v) VALUES (?, ?)", (key, json.dumps({"ts": now, "bots": len(ids), "hediye": nh})))
        db.commit()
    print("[sifirlama] Tüm hesaplar sıfırlandı; %d bot sırayla oyuna katılacak." % len(ids), flush=True)


def duyuru_postala():
    """guncelleme.py'deki yeni duyuruları, o an kayıtlı TÜM hesapların postasına bir kez gönderir.
    Postalar ve "gönderildi" işareti tek işlemde yazılır: yarım kalırsa hiçbiri yazılmaz, tekrar açılışta ikinci kez gitmez."""
    try:
        import guncelleme
        liste = list(guncelleme.DUYURULAR)
    except Exception as e:  # noqa
        print("[duyuru] guncelleme.py okunamadı:", repr(e), flush=True)
        return 0
    toplam = 0
    for d in liste:
        key = "upd_mail:" + str(d["id"])
        if d.get("sifirlama") and not kv_get("sifirlama:" + (d["sifirlama"] if isinstance(d["sifirlama"], str) else SIFIRLAMA)):
            continue   # sıfırlama duyurusu: hesaplar gerçekten sıfırlanmadıysa gönderilmez
        with LOCK:
            if db.execute("SELECT 1 FROM kv WHERE k = ?", (key,)).fetchone():
                continue
            if d.get("users"):
                targets = [str(x).strip() for x in d["users"] if str(x).strip()]
                if not targets:
                    continue
                ph = ",".join("?" * len(targets))
                ids = [r["id"] for r in db.execute(
                    f"SELECT DISTINCT id FROM users WHERE username IN ({ph}) COLLATE NOCASE OR login IN ({ph}) COLLATE NOCASE",
                    tuple(targets) + tuple(targets),
                )]
                if not ids:
                    print("[duyuru] '%s' için hedef hesap bulunamadı: %s" % (d["id"], targets), flush=True)
                    continue
            else:
                ids = [r["id"] for r in db.execute("SELECT id FROM users")]
                if d.get("bots") is False:
                    rb = db.execute("SELECT v FROM kv WHERE k = 'bots'").fetchone()
                    bset = {int(x) for x in (json.loads(rb[0]) if rb else [])}
                    ids = [i for i in ids if i not in bset]
            now = time.time()
            rew = json.dumps(d["rew"], ensure_ascii=False) if d.get("rew") else None
            rows = [(uid, now, "guncelleme", d["title"], d["body"], rew) for uid in ids]
            meta_up = []
            if d.get("kitap_telafi"):
                # Yetenek sistemi kitaba geçti: her oyuncuya toplam yetenek puanının (seviye - 1) 3'te 1'i kadar kendi sınıfının kitabı.
                # Sunucudaki PvP kopyasındaki (meta.sk3) yetenek seviyeleri de 1'e iner; oyun kaydındaki seviyeler istemcide bir kez sıfırlanır.
                rows = []
                for uid in ids:
                    r_ = db.execute("SELECT s.state, u.meta FROM users u LEFT JOIN saves s ON s.user_id = u.id WHERE u.id = ?", (uid,)).fetchone()
                    try:
                        st = json.loads(r_["state"]) if r_ and r_["state"] else {}
                    except Exception:
                        st = {}
                    L = int(st.get("level") or 1) if isinstance(st.get("level"), (int, float)) else 1
                    c = st.get("cls") if st.get("cls") in KITAP_SINIF else None
                    n = max(0, L - 1) // 3
                    if c and n > 0:
                        rr = json.dumps({"mats": {"kt_" + c: n}}, ensure_ascii=False)
                        ek = "TELAFİN\n• %d yetenek puanın vardı; karşılığında ekte %d adet %s gönderildi. Postanın altındaki \"Ödülü Al\" düğmesiyle alabilirsin." % (max(0, L - 1), n, MK_MAT_NAME.get("kt_" + c, "Yetenek Kitabı"))
                        body = d["body"].replace("\n\nİyi oyunlar!", "\n\n" + ek + "\n\nİyi oyunlar!") if "\n\nİyi oyunlar!" in d["body"] else d["body"] + "\n\n" + ek
                    else:
                        rr, body = None, d["body"]
                    rows.append((uid, now, "guncelleme", d["title"], body, rr))
                    try:
                        mt = json.loads(r_["meta"]) if r_ and r_["meta"] else None
                        if not d.get("users") and isinstance(mt, dict) and isinstance(mt.get("sk3"), list):   # tek oyuncuya telafide PvP kopyasına dokunulmaz
                            mt["sk3"] = [[x[0], 1] for x in mt["sk3"] if isinstance(x, list) and x]
                            meta_up.append((json.dumps(mt), uid))
                    except Exception:
                        pass
            try:
                db.executemany("INSERT INTO mail (user_id, ts, kind, title, body, rew, rep) VALUES (?, ?, ?, ?, ?, ?, NULL)", rows)
                if meta_up:
                    db.executemany("UPDATE users SET meta = ? WHERE id = ?", meta_up)
                db.execute("INSERT INTO kv (k, v) VALUES (?, ?)", (key, json.dumps({"ts": now, "n": len(ids)})))
                db.commit()
            except Exception:
                db.rollback()
                raise
        toplam += len(ids)
        print("[duyuru] '%s' %d hesaba postalandı" % (d["id"], len(ids)), flush=True)
    return toplam


def sys_chat(ch, text, red=False):
    """red=True: sohbette kırmızı gösterilir (PK öldürme)."""
    q("INSERT INTO messages (ch, user, kingdom, text, sys, ts) VALUES (?, 'Sistem', NULL, ?, ?, ?)", (ch, text, 2 if red else 1, time.time()), commit=True)


def noel_on():
    return NOEL[0] <= time.time() < NOEL[1]


fnum = lambda n: f"{int(n):,}".replace(",", ".")
exp_unit = lambda L: 14 + L * 8
TOZ_K = 0.05   # Efsun Tozu düşüşü önceki değerin %5'i (beklenen değer korunarak olasılıksal yuvarlanır)


def toz_k(n):
    x = max(0, n) * TOZ_K
    return int(x) + (1 if random.random() < x - int(x) else 0)


DROP_K = 0.3   # tüm ekipman düşme oranları önceki değerin %30'u (Dünya Bossu, grup zindanı, lonca raidi; macera istemcide)
GOLD_K = 0.025   # altın değerli: tüm altın kazancı önceki değerin %5'i (önce %50 indirilmişti: 0.5 × 0.05)
gold_unit = lambda L: max(1, round((8 + L * 6) * GOLD_K))
tier_of = lambda L: max(0, min(MAX_TIER, L // 10))
R = random.SystemRandom()


def ilahi_ok(L, t):
    """İlahi (6) yalnızca 80. seviyedeki oyuncuya, 80. seviye (Tengri) ödülünde düşer."""
    return int(L or 0) >= 80 and int(t or 0) >= MAX_TIER


def ilahi_duyur(name, where):
    try:
        if name:
            sys_chat("dunya", f"{name} {where} ödülünden İlahi ekipman kazandı!")
    except Exception:
        pass


def roll_rar(w):
    x = R.random() * sum(w)
    for i, v in enumerate(w):
        x -= v
        if x <= 0:
            return i
    return len(w) - 1


def fight_players(uids, mode=""):
    """mode: 'zindan' ya da 'raid' — oyuncunun o iş için seçtiği yetenek dizilimi kullanılır (yoksa PvP dizilimi)."""
    out = []
    for uid in uids:
        m = meta_of(uid)
        key = {"zindan": "skz", "raid": "skr"}.get(mode)
        if m and key and m.get(key):
            m = dict(m, sk3=m[key])
        if m and int(m.get("hp", 0)) > 10:
            p = sim.player_from_meta(m)
            p["uid"] = uid
            out.append(p)
    return out


def strip_uid(players):
    return [{k: v for k, v in p.items() if k != "uid"} for p in players]


# ======================= posta =======================
def mail_list(authorization):
    u = auth(authorization)
    q("DELETE FROM mail WHERE (ts < ? AND (rew IS NULL OR claimed = 1)) OR ts < ?", (time.time() - 15 * 86400, time.time() - 60 * 86400), commit=True)
    rows = q("SELECT * FROM mail WHERE user_id = ? ORDER BY id DESC LIMIT 100", (u["id"],))
    return {"mails": [{"id": r["id"], "ts": r["ts"], "kind": r["kind"], "title": r["title"], "body": r["body"],
                       "rew": json.loads(r["rew"]) if r["rew"] else None, "rep": r["rep"], "claimed": bool(r["claimed"]), "read": bool(r["read"])} for r in rows]}


def mail_read(c, authorization):
    u = auth(authorization)
    q("UPDATE mail SET read = 1 WHERE id = ? AND user_id = ?", (int(c.id), u["id"]), commit=True)
    return {"ok": True}


MAIL_KINDS_OK = {"kervan", "wb", "dg", "raid", "lsavas", "krallik", "turnuva"}


def mail_readall(c, authorization):
    """Posta'daki Savaş Kayıtları sekmesine girilince o sekmedeki tüm postalar okundu sayılır."""
    u = auth(authorization)
    kinds = [k for k in (getattr(c, "kinds", None) or []) if isinstance(k, str) and k in MAIL_KINDS_OK]
    if kinds:
        q(f"UPDATE mail SET read = 1 WHERE user_id = ? AND read = 0 AND kind IN ({','.join('?' * len(kinds))})", (u["id"], *kinds), commit=True)
    return {"ok": True}


# ---------- Noel Hediye Paketi ----------
# Postadan depoya gelir; açınca her ödül türünden biri mutlaka çıkar, miktarı rastgeledir (küçük miktarlar daha sık).
NOELPK = [
    ("gems", None, [3000, 5000, 7000, 10000], [50, 30, 15, 5]),
    ("mats", "gt5", [3, 5, 7, 10], [50, 30, 15, 5]),
    ("mats", "kp", [100, 200, 300, 400, 500], [38, 28, 18, 11, 5]),
    ("mats", "kr", [1, 2, 3, 4, 5], [38, 28, 18, 11, 5]),
    ("mats", "ptoz", [100, 200, 300, 400, 500], [38, 28, 18, 11, 5]),
]


def noelpk_ac(authorization):
    u = auth(authorization)
    with LOCK:
        al = int(kv_get("noelpk_al:%d" % u["id"]) or 0)
        ac = int(kv_get("noelpk_ac:%d" % u["id"]) or 0)
        if ac >= al:
            raise HTTPException(400, "Açılacak Noel Hediye Paketin yok")
        kv_set("noelpk_ac:%d" % u["id"], ac + 1)
    rew = noelpk_roll()
    grant_add(u["id"], rew)
    return {"rew": rew, "left": al - ac - 1}


def noelpk_roll(rew=None, n=1):
    rew = rew if rew is not None else {}
    rew.setdefault("mats", {})
    for _ in range(max(1, n)):
        for k, sub, vals, w in NOELPK:
            v = R.choices(vals, weights=w)[0]
            if sub:
                rew["mats"][sub] = rew["mats"].get(sub, 0) + v
            else:
                rew[k] = rew.get(k, 0) + v
    return rew


def noelpk_onar():
    """Noel Hediye Paketi artık postada açılır. Önceden ödülü alıp paketi depoda göremeyen oyunculara
    açılmamış paketleri yeni bir postayla bir kez geri gönderilir; bekleyen paket postalarının metni güncellenir."""
    try:
        import guncelleme
        d = next((x for x in guncelleme.DUYURULAR if x.get("id") == "2026-12-noel-hediye-paketi"), None)
        if d:
            q("UPDATE mail SET body = ? WHERE kind = 'guncelleme' AND title = ? AND claimed = 0", (d["body"], d["title"]), commit=True)
        n = 0
        for r in q("SELECT k, v FROM kv WHERE k LIKE 'noelpk_al:%'"):
            uid = int(r["k"].split(":")[1])
            if kv_get("noelpk_onar:%d" % uid):
                continue
            al = int(json.loads(r["v"]) if r["v"] else 0)
            ac = int(kv_get("noelpk_ac:%d" % uid) or 0)
            kv_set("noelpk_onar:%d" % uid, 1)
            if al > ac:
                kv_set("noelpk_ac:%d" % uid, al)   # depodaki eski paket artık açılamaz; paket postada açılır
                send_mail(uid, "guncelleme", "🎁 Noel Hediye Paketin",
                          "Noel Hediye Paketin depoya ulaşmadığı için yeniden gönderildi. Bu postadaki pakete dokununca paket açılır ve içindeki tüm ödüller hemen hesabına eklenir. \"Ödülü Al\" ya da \"Tüm Ödülleri Al\" düğmesi de paketi açar.",
                          {"mats": {"noelpk": al - ac}})
                n += 1
        if n:
            print("[noel] %d oyuncuya Noel Hediye Paketi postada yeniden gönderildi" % n, flush=True)
    except Exception as e:  # noqa
        print("[noel] onarım hatası:", repr(e), flush=True)


def mail_claim(c, authorization):
    u = auth(authorization)
    with LOCK:
        r = db.execute("SELECT * FROM mail WHERE id = ? AND user_id = ?", (int(c.id), u["id"])).fetchone()
        if not r:
            raise HTTPException(404, "Posta bulunamadı")
        if not r["rew"]:
            raise HTTPException(400, "Bu postada ödül yok")
        if r["claimed"]:
            raise HTTPException(409, "Ödül zaten alındı")
        db.execute("UPDATE mail SET claimed = 1, read = 1 WHERE id = ?", (r["id"],))
        db.commit()
    rew = json.loads(r["rew"])
    try:
        npk = int((rew.get("mats") or {}).get("noelpk") or 0)
        if npk > 0:   # Noel Hediye Paketi postada açılır: paket yerine içinden çıkan ödüller verilir ve postaya yazılır
            rew["mats"].pop("noelpk", None)
            rew = noelpk_roll(rew, npk)
            rew["npk"] = npk
            q("UPDATE mail SET rew = ? WHERE id = ?", (json.dumps(rew, ensure_ascii=False), r["id"]), commit=True)
        grant_add(u["id"], rew)
        lst = [x for x in json.loads(kv_get("mclaim:%d" % u["id"]) or "[]") if time.time() - x[1] < 1800][-30:]
        kv_set("mclaim:%d" % u["id"], json.dumps(lst + [[r["id"], time.time()]]))
    except Exception:
        pass
    return {"id": r["id"], "rew": rew}


def mail_unclaim_recent(uid):
    """Kayıt reddedildiyse, son 30 dakikada alınıp henüz kayda geçmemiş posta ödülleri postaya geri konur (ödül kaybolmaz)."""
    g = json.loads(kv_get("grant:%d" % uid) or "{}")
    if not any(g.get(k) for k in ("gold", "gems", "exp", "items")) and not g.get("mats"):
        return 0
    ids = [x[0] for x in json.loads(kv_get("mclaim:%d" % uid) or "[]") if time.time() - x[1] < 1800]
    if not ids:
        return 0
    q(f"UPDATE mail SET claimed = 0 WHERE user_id = ? AND id IN ({','.join('?' * len(ids))})", (uid, *ids), commit=True)
    kv_set("mclaim:%d" % uid, "[]")
    kv_set("grant:%d" % uid, "{}")
    return len(ids)


def shop_stamina(authorization):
    """Günde 1 kez yeşil dayanıklılık iksiri: postaya gönderilir (elmas istemcide düşülür)."""
    u = auth(authorization)
    k = "stam:%d" % u["id"]
    with LOCK:
        if kv_get(k) == ist_day():
            raise HTTPException(409, "Bugün dayanıklılık iksirini zaten aldın. Yarın tekrar gel.")
        kv_set(k, ist_day())
    send_mail(u["id"], "shop", "Yeşil Dayanıklılık İksiri",
              "Mağazadan aldığın yeşil dayanıklılık iksiri ekte. Ödülü alınca malzeme deposuna gelir; süresi yoktur, istediğin zaman içip +100 dayanıklılık kazanabilirsin.",
              {"mats": {"yesil": 1}})
    return {"ok": True, "day": ist_day()}


def mail_delete(c, authorization):
    u = auth(authorization)
    r = q("SELECT rew, claimed FROM mail WHERE id = ? AND user_id = ?", (int(c.id), u["id"]), one=True)
    if not r:
        raise HTTPException(404, "Posta bulunamadı")
    if r["rew"] and not r["claimed"]:
        raise HTTPException(400, "Önce ödülü al")
    q("DELETE FROM mail WHERE id = ?", (int(c.id),), commit=True)
    return {"ok": True}


def report(rid, authorization):
    u = auth(authorization)
    if not q("SELECT 1 FROM mail WHERE user_id = ? AND rep = ?", (u["id"], rid), one=True) and not q("SELECT 1 FROM mail_later WHERE user_id = ? AND rep = ?", (u["id"], rid), one=True):
        raise HTTPException(404, "Savaş kaydı bulunamadı")
    r = q("SELECT * FROM reports WHERE id = ?", (rid,), one=True)
    if not r:
        raise HTTPException(404, "Savaş kaydı silinmiş")
    return {"id": r["id"], "kind": r["kind"], "ts": r["ts"], "data": json.loads(r["data"])}


# ======================= dünya bossu =======================
def wb_new(spawn, prev=None):
    keys = [b["key"] for b in sim.WBS if b["key"] != prev] or [sim.WBS[0]["key"]]
    spawn = float(spawn)
    c = {"gen": int(spawn), "spawn": spawn, "close": spawn + WB_LIFE - WB_CLOSE, "end": spawn + WB_LIFE, "boss": R.choice(keys)}
    kv_set("wb_cyc", c)
    return c


def wb_cycle():
    with LOCK:
        c = kv_get("wb_cyc")
        if not c:
            c = wb_new(time.time())
        return c


def wb_state(c, now=None):
    now = now or time.time()
    if now < c["spawn"]:
        return "olu"
    if now < c["close"]:
        return "kayit"
    if now < c["end"]:
        return "savas"
    return "bitti"


def wb_pub(b):
    return {"key": b["key"], "name": b["name"], "mname": b["mname"], "ab": b["ab"], "bg": b["bg"]}


def wb_info(authorization):
    u = auth(authorization)
    c = wb_cycle()
    gen = c["gen"]
    rows = q("SELECT u.username FROM wb_reg w JOIN users u ON u.id = w.user_id WHERE w.gen = ? ORDER BY w.ts", (gen,))
    me = q("SELECT 1 FROM wb_reg WHERE gen = ? AND user_id = ?", (gen, u["id"]), one=True)
    return {"now": time.time(), "state": wb_state(c), "spawn": c["spawn"], "close": c["close"], "end": c["end"], "gen": gen,
            "life": WB_LIFE, "closeSec": WB_CLOSE, "respawn": WB_RESPAWN, "boss": wb_pub(sim.WBK.get(c["boss"], sim.WBS[0])),
            "bosses": [wb_pub(b) for b in sim.WBS], "count": len(rows), "names": [r["username"] for r in rows[:40]],
            "joined": bool(me), "last": kv_get("wb_last")}


def wb_join(authorization):
    u = auth(authorization)
    m = json.loads(u["meta"] or "{}")
    if int(m.get("hp", 0)) <= 10:
        raise HTTPException(400, "Önce kahramanını oluştur ve oyunu kaydet")
    c = wb_cycle()
    st = wb_state(c)
    if st != "kayit":
        raise HTTPException(400, "Kayıtlar kapandı, savaş sürüyor" if st == "savas" else "Boss henüz doğmadı")
    q("INSERT OR IGNORE INTO wb_reg (gen, user_id, ts) VALUES (?, ?, ?)", (c["gen"], u["id"], time.time()), commit=True)
    return wb_info(authorization)


def wb_leave(authorization):
    u = auth(authorization)
    c = wb_cycle()
    if wb_state(c) != "kayit":
        raise HTTPException(400, "Kayıtlar kapandı, kayıt iptal edilemez")
    q("DELETE FROM wb_reg WHERE gen = ? AND user_id = ?", (c["gen"], u["id"]), commit=True)
    return wb_info(authorization)


LIVE_PRE = 25    # canlı izleme uyarısı savaştan bu kadar sn önce gönderilir (ekranda son 10 sn geri sayılır)


def wb_tick():
    c = wb_cycle()
    now = time.time()
    wb = sim.WBK.get(c["boss"], sim.WBS[0])
    if c["close"] - LIVE_PRE <= now < c["close"] and not c.get("pre"):
        with LOCK:
            c2 = kv_get("wb_cyc")
            if not c2 or c2["gen"] != c["gen"] or c2.get("pre"):
                return
            c2["pre"] = 1
            kv_set("wb_cyc", c2)
        uids = [r["user_id"] for r in q("SELECT user_id FROM wb_reg WHERE gen = ?", (c["gen"],))]
        on = live_online(uids)
        if on:
            c2["lid"] = live_set(on, "wb", wb["name"], "Dünya Bossuna katılıyorsun", c["close"])
            kv_set("wb_cyc", c2)
        return
    if now >= c["close"] and not c.get("ran"):   # kayıt kapanınca savaş başlar: oyundakiler canlı izler
        with LOCK:
            c2 = kv_get("wb_cyc")
            if not c2 or c2["gen"] != c["gen"] or c2.get("ran"):
                return
            c2["ran"] = 1
            kv_set("wb_cyc", c2)
        wb_run(c["gen"], wb, lid=c2.get("lid"))
        return
    if now < c["end"]:
        return
    with LOCK:
        c2 = kv_get("wb_cyc")
        if not c2 or c2["gen"] != c["gen"]:
            return
        wb_new(max(c["end"] + WB_RESPAWN, now), c["boss"])
    if not c.get("ran"):
        wb_run(c["gen"], wb)


WB_TEAM = 15     # dünya bossu savaş kaydı ekip büyüklüğü: herkes aynı anda saldırır, her oyuncu kendi 15 kişilik ekibinin kaydını izler


def wb_run(gen, wb=None, lid=None):
    wb = wb or sim.WBS[0]
    uids = [r["user_id"] for r in q("SELECT user_id FROM wb_reg WHERE gen = ? ORDER BY ts", (gen,))]
    q("DELETE FROM wb_reg WHERE gen = ?", (gen,), commit=True)
    ps = fight_players(uids, "raid")
    if not ps:
        return
    now0 = time.time()
    on = live_online(uids)
    lid = lid or secrets.token_hex(5)
    with live_defer({u: (lid, now0 + LIVE_MAX) for u in on}):
        _wb_run(gen, wb, ps, uids, on, lid)


def _wb_run(gen, wb, ps, uids, on, lid):
    kardes_ortak(uids, "wb")
    n = len(ps)
    k = max(1, -(-n // WB_TEAM))
    teams = [list(range(i, n, k)) for i in range(k)]          # dengeli ekipler (16 kişi → 8 + 8)
    team_of, rp_of, rid_of, wins, turns, hp_tot, dmg_tot = {}, {}, {}, [], 0, 0, 0
    for ti, idxs in enumerate(teams):
        res = sim.wb_fight(strip_uid([ps[i] for i in idxs]), gen, wb=wb)
        res.update({"kind": "wb", "title": "Dünya Bossu · " + wb["name"] + (f" · Ekip {ti + 1}" if k > 1 else ""), "bg": wb["bg"], "gen": gen,
                    "team": ti + 1, "teams": k, "total": n})
        rid = store_report("wb", res)
        for j, i in enumerate(idxs):
            team_of[i], rp_of[i], rid_of[i] = ti, res["players"][j], rid
            if ps[i]["uid"] in on:
                live_set([ps[i]["uid"]], "wb", wb["name"], "Dünya Bossuna katılıyorsun", max(time.time(), (LIVE.get(ps[i]["uid"]) or {}).get("at", 0)), rid, lid)
        wins.append(bool(res["win"]))
        turns = max(turns, res["nt"])
        hp_tot += res["boss"]["hp"]
        dmg_tot += res["boss"]["hp"] - res["boss"]["end"]
    # Sıralama tüm katılımcılar arasında toplam katkıya göre: hasar + savunma (karşılanan hasar) + iyileştirme
    contrib = {i: rp_of[i]["dealt"] + rp_of[i].get("tank", 0) + rp_of[i].get("heal", 0) for i in range(n)}
    tot = sum(contrib.values()) or 1
    kt = {i: round(100 * contrib[i] / tot, 1) for i in range(n)}
    order = sorted(range(n), key=lambda i: (-contrib[i], -rp_of[i]["dealt"]))
    for rank, i in enumerate(order, 1):
        p, rp = ps[i], rp_of[i]
        L = p["l"]
        f = min(3.0, 0.6 + kt[i] / 100 * n * 0.4)
        gems = 40 if rank == 1 else 25 if rank <= 3 else 15 if rank <= 10 else 5
        rew = {"exp": round(exp_unit(L) * 20 * f), "gold": round(gold_unit(L) * 40 * f), "toz": toz_k(4 if rank <= 3 else 2), "items": []}
        if R.random() < (0.9 if rank <= 3 else 0.4) * DROP_K:
            rew["items"].append({"r": R.choices([3, 4, 5], weights=[5, 5, 2])[0] if rank <= 3 else R.choice([3, 3, 4]), "t": tier_of(L), "p": 0})   # Mitik 1/3 → 1/6
        if ilahi_ok(L, tier_of(L)) and R.random() < (0.005 if rank <= 3 else 0.001) * DROP_K:
            rew["items"].append({"r": 6, "t": MAX_TIER, "p": 0})
            ilahi_duyur(p.get("n"), "Dünya Bossu")
        rew["mats"] = kanat_roll("wb_top" if rank <= 3 else "wb", kitap_roll("wb_top" if rank <= 3 else "wb", gt_roll(GT_WB_TOP if rank <= 3 else GT_WB, rew.get("mats"))))
        if L >= REK_LV:   # Ekipman Ruhu: dünya bossu 1–3 Ruh Kristali
            rew["mats"]["rkr"] = rew["mats"].get("rkr", 0) + (3 if rank <= 3 else 2 if rank <= 10 else 1)
        if noel_on():
            rew["sus"] = R.randint(20, 40)
        rew["wbDmg"] = rp["dealt"]
        ekip = f" Bossa {n} kahraman {k} ekip halinde aynı anda saldırdı; savaş kaydında kendi ekibini (Ekip {team_of[i] + 1}, {len(teams[team_of[i]])} kişi) izleyebilirsin." if k > 1 else ""
        send_mail(p["uid"], "wb", "Dünya Bossu · Savaş Raporu",
                  f"{wb['name']} savaşı sona erdi.{ekip} Toplam katkın: %{kt[i]} · Sıran: {rank}/{n}.\nHasar: {fnum(rp['dealt'])} · Savunma: {fnum(rp.get('tank', 0))} · İyileştirme: {fnum(rp.get('heal', 0))}\nSıralama tüm katılımcılar arasında hasar, savunma ve iyileştirmedeki toplam katkıya göre yapılır. Ödüllerin ektedir.", rew, rid_of[i])
    top = [[rp_of[i]["n"], kt[i], rp_of[i]["c"], rp_of[i]["dealt"], rp_of[i].get("tank", 0), rp_of[i].get("heal", 0)] for i in order[:10]]
    kv_set("wb_last", {"gen": gen, "ts": time.time(), "boss": wb["name"], "key": wb["key"], "n": n, "teams": k, "turns": turns, "win": any(wins), "top": top,
                       "pct": round(100 * dmg_tot / max(1, hp_tot), 1)})
    sys_chat("savas", f"{wb['name']} savaşı bitti: {n} kahraman" + (f" ({k} ekip)" if k > 1 else "") + f" katıldı. En çok katkı: {top[0][0]} (%{top[0][1]}). Ödüller postaya gönderildi.")


# ======================= grup zindanları =======================
def dg_used(uid):
    r = q("SELECT n FROM dg_daily WHERE user_id = ? AND day = ?", (uid, ist_day()), one=True)
    return r["n"] if r else 0


def dg_info(authorization):
    u = auth(authorization)
    rows = q("SELECT d.dg, d.ts, u.username, u.meta FROM dg_queue d JOIN users u ON u.id = d.user_id ORDER BY d.ts")
    qs, since = {}, {}
    for r in rows:
        since.setdefault(r["dg"], r["ts"])
        m = json.loads(r["meta"] or "{}")
        qs.setdefault(r["dg"], []).append({"n": r["username"], "c": m.get("c"), "l": m.get("l", 1)})
    mine = q("SELECT dg FROM dg_queue WHERE user_id = ?", (u["id"],), one=True)
    return {"limit": DG_LIMIT, "used": dg_used(u["id"]), "mine": mine["dg"] if mine else None, "queues": qs, "since": since, "wait": DG_WAIT, "now": time.time(), "day": ist_day()}


def dg_join(c, authorization):
    u = auth(authorization)
    d = sim.DG.get(c.id)
    if not d:
        raise HTTPException(400, "Geçersiz zindan")
    m = json.loads(u["meta"] or "{}")
    if int(m.get("hp", 0)) <= 10:
        raise HTTPException(400, "Önce kahramanını oluştur ve oyunu kaydet")
    if int(m.get("l", 1)) < d["lv"]:
        raise HTTPException(400, f"Bu zindan için en az seviye {d['lv']} olmalısın")
    run_ids = None
    with LOCK:
        if db.execute("SELECT 1 FROM dg_queue WHERE user_id = ?", (u["id"],)).fetchone():
            raise HTTPException(409, "Zaten bir zindan sırasındasın")
        # Girişler sınırsız; günlük ödül hakkı (3) savaş bitince, başarı ya da başarısızlıkla düşer (dg_run)
        db.execute("INSERT INTO dg_queue (dg, user_id, ts) VALUES (?, ?, ?)", (d["id"], u["id"], time.time()))
        rows = db.execute("SELECT user_id FROM dg_queue WHERE dg = ? ORDER BY ts LIMIT 3", (d["id"],)).fetchall()
        if len(rows) >= 3:
            run_ids = [r["user_id"] for r in rows]
            db.execute(f"DELETE FROM dg_queue WHERE user_id IN ({','.join('?' * 3)})", run_ids)
        db.commit()
    out = dg_info(authorization)
    if run_ids:
        dg_run(d, run_ids)
        out = dg_info(authorization)
        out["started"] = True
    return out


def dg_leave(authorization):
    u = auth(authorization)
    with LOCK:
        r = db.execute("SELECT dg FROM dg_queue WHERE user_id = ?", (u["id"],)).fetchone()
        if r:
            db.execute("DELETE FROM dg_queue WHERE user_id = ?", (u["id"],))
            db.commit()
    return dg_info(authorization)


BOT_NAMES = ["Alp Er", "Kara Yiğit", "Bilge Han", "Ak Kurt", "Demir Bey", "Tuna Alp", "Gök Börü", "Atilla", "Kaya Bey", "Ertuğ", "Oğuz Alp", "Turan"]


def dg_tick():
    now = time.time()
    for r in q("SELECT dg, MIN(ts) AS t FROM dg_queue GROUP BY dg"):
        if r["t"] > now - DG_WAIT:
            continue
        d = sim.DG.get(r["dg"])
        with LOCK:
            rows = db.execute("SELECT user_id FROM dg_queue WHERE dg = ? ORDER BY ts LIMIT 3", (r["dg"],)).fetchall()
            ids = [x["user_id"] for x in rows]
            if not ids:
                continue
            db.execute(f"DELETE FROM dg_queue WHERE user_id IN ({','.join('?' * len(ids))})", ids)
            db.commit()
        if d:
            dg_run(d, ids, bots=True)


def make_bots(ps, n):
    keys = ("hp", "atk", "def", "crit", "block", "cd", "ls", "l")
    avg = {k: sum(p[k] for p in ps) / len(ps) for k in keys}
    used = {p["c"] for p in ps}
    classes = [c for c in ("muhafiz", "akinci", "buyucu", "mistik", "fedai", "ruhban", "binici") if c not in used] or ["muhafiz", "akinci", "buyucu", "mistik", "fedai"]
    names = R.sample(BOT_NAMES, n)
    out = []
    for i in range(n):
        b = {k: (round(avg[k]) if k in ("hp", "atk", "def", "cd", "ls", "l") else round(avg[k], 1)) for k in keys}
        b.update({"n": names[i] + " (Bot)", "c": classes[i % len(classes)], "sk": "", "uid": None, "bot": True})
        out.append(b)
    return out


def dg_run(d, uids, bots=False):
    on = live_online(uids)
    lid = secrets.token_hex(5)
    with live_defer({u: (lid, time.time() + LIVE_MAX) for u in on}):
        rid = _dg_run(d, uids, bots)
    if rid and on:
        live_set(on, "dg", d["name"], "30 dakika doldu, takım botlarla tamamlandı" if bots and len(uids) < 3 else "Takım tamamlandı", time.time() + 18, rid, lid)
    return rid


def _dg_run(d, uids, bots=False):
    ps = fight_players(uids, "zindan")
    if not ps:
        return
    kardes_ortak(uids, "zindan")
    nb = 3 - len(ps) if bots else 0
    if nb > 0:
        ps = ps + make_bots(ps, nb)
    ps.sort(key=lambda p: sim.dg_role_rank(p.get("c")))
    res = sim.dungeon_fight(d, [{k: x for k, x in p.items() if k not in ("uid", "bot")} for p in ps])
    for i, p in enumerate(ps):
        if p.get("bot"):
            res["players"][i]["bot"] = True
    res.update({"kind": "dg", "title": f"Grup Zindanı · {d['name']}", "bg": d["zone"], "dg": d["id"]})
    rid = store_report("dg", res)
    Ld = d["lv"]
    names = ", ".join(p["n"] for p in ps)
    bot_note = f" Grup 30 dakikada dolmadığı için {nb} bot eklendi." if nb > 0 else ""
    for i, p in enumerate(ps):
        if p.get("bot"):
            continue
        with LOCK:   # günlük ödül hakkı: ilk 3 savaş (zafer ya da yenilgi) ödüllü, sonrakiler ödülsüz
            r_ = db.execute("SELECT n FROM dg_daily WHERE user_id = ? AND day = ?", (p["uid"], ist_day())).fetchone()
            hak = (r_["n"] if r_ else 0) < DG_LIMIT
            if hak:
                db.execute("INSERT INTO dg_daily (user_id, day, n) VALUES (?, ?, 1) ON CONFLICT(user_id, day) DO UPDATE SET n = n + 1", (p["uid"], ist_day()))
                db.commit()
        if not hak:
            sonuc = f"5 aşamayı geçip {d['bname']} bossunu {res['nt']} turda devirdi" if res["win"] else f"{res.get('reached', 1)}/{len(res.get('stages') or [1] * 5)}. aşamada düştü"
            send_mail(p["uid"], "dg", f"{d['name']} · {'Zafer' if res['win'] else 'Yenilgi'} (ödülsüz)",
                      f"Grubun ({names}) {sonuc}. Hasarın: {fnum(res['players'][i]['dealt'])}.{bot_note} Bugünkü 3 ödül hakkını kullandığın için bu savaştan ödül verilmedi. Haklar 00:00'da (İstanbul) yenilenir.", None, rid)
            continue
        over = p["l"] > Ld + 10
        if res["win"]:
            rew = {"exp": round(exp_unit(Ld) * 30 * (0.5 if over else 1)), "gold": round(gold_unit(Ld) * 50),
                   "toz": toz_k(R.randint(1, 2)), "items": []}
            for _ in range(2):
                if R.random() >= DROP_K:
                    continue
                t = min(MAX_TIER, tier_of(Ld) + (1 if R.random() < 0.25 else 0))
                rr = roll_rar([0, 0, 30, 45, 20, 2.5, 0.2 if ilahi_ok(p["l"], t) else 0])   # Mitik %5 → %2,5
                rew["items"].append({"r": rr, "t": MAX_TIER if rr == 6 else t, "p": 0})
                if rr == 6:
                    ilahi_duyur(p.get("n"), d["name"])
            rew["mats"] = matkap_roll("dg", kitap_roll("dg", gt_roll(GT_DG_WIN, rew.get("mats"))))
            if p["l"] >= REK_LV:   # Ekipman Ruhu: ödüllü zindan zaferi 1 Ruh Kristali
                rew["mats"]["rkr"] = rew["mats"].get("rkr", 0) + 1
            if noel_on():
                rew["sus"] = R.randint(40, 60)
            gc = gob_cash_win(p["uid"])   # Goblin Tüccar etkinliği: başarılı zindan 5-10 Goblin Cash
            gc_note = f" Goblin Tüccar etkinliği: +{gc} Goblin Cash kazandın." if gc else ""
            title, body = f"{d['name']} · Zafer", f"Grubun ({names}) 5 aşamayı geçip {d['bname']} bossunu {res['nt']} turda devirdi. Hasarın: {fnum(res['players'][i]['dealt'])}.{bot_note}{gc_note} Ödüllerin ektedir."
        else:
            rew = {"exp": round(exp_unit(Ld) * 9), "gold": round(gold_unit(Ld) * 15), "items": [], "mats": gt_roll(GT_DG_LOSE)}
            if R.random() < 0.25 * DROP_K:
                rew["items"].append({"r": 2, "t": tier_of(Ld), "p": 0})
            title, body = f"{d['name']} · Yenilgi", f"Grubun ({names}) {res.get('reached', 1)}/{len(res.get('stages') or [1] * 5)}. aşamada düştü ({d['bname']} zindanı). Hasarın: {fnum(res['players'][i]['dealt'])}.{bot_note} Teselli ödülün ektedir."
        send_mail(p["uid"], "dg", title, body, rew, rid)
    return rid


# ======================= lonca =======================
def g_level(xp):
    return min(10, 1 + math.isqrt(int(xp) // 500))


def g_next(lv):
    return None if lv >= 10 else 500 * lv * lv


def my_member(uid):
    return q("SELECT * FROM gmembers WHERE user_id = ?", (uid,), one=True)


def need_member(u):
    m = my_member(u["id"])
    if not m:
        raise HTTPException(400, "Bir loncaya üye değilsin")
    return m


def raid_active(gid):
    return q("SELECT * FROM raids WHERE guild_id = ? AND status = 'kayit' ORDER BY id DESC LIMIT 1", (gid,), one=True)


def raid_view(r, uid):
    if not r:
        return None
    rd = sim.RAID[r["tier"]]
    regs = q("SELECT u.username, u.meta, rr.user_id FROM raid_regs rr JOIN users u ON u.id = rr.user_id WHERE rr.raid_id = ? ORDER BY rr.ts", (r["id"],))
    return {"id": r["id"], "tier": r["tier"], "name": rd["name"], "boss": rd["boss"], "lv": rd["lv"], "starter": r["starter"], "start": r["start_ts"], "end": r["end_ts"],
            "status": r["status"], "win": r["win"], "rep": r["rep"],
            "regs": [{"n": x["username"], "c": json.loads(x["meta"] or "{}").get("c"), "l": json.loads(x["meta"] or "{}").get("l", 1)} for x in regs],
            "joined": any(x["user_id"] == uid for x in regs)}


def guild_info(authorization):
    u = auth(authorization)
    m = my_member(u["id"])
    if not m:
        rows = q("SELECT g.*, (SELECT COUNT(*) FROM gmembers WHERE guild_id = g.id) cnt FROM guilds g ORDER BY xp DESC LIMIT 30")
        return {"guild": None, "list": [{"id": r["id"], "name": r["name"], "tag": r["tag"], "em": r["em"], "lv": g_level(r["xp"]), "members": r["cnt"]} for r in rows], "now": time.time()}
    g = q("SELECT * FROM guilds WHERE id = ?", (m["guild_id"],), one=True)
    mem = q("SELECT gm.*, u.username, u.meta, u.last_seen FROM gmembers gm JOIN users u ON u.id = gm.user_id WHERE gm.guild_id = ? ORDER BY CASE gm.role WHEN 'baskan' THEN 0 WHEN 'yetkili' THEN 1 ELSE 2 END, gm.contrib DESC", (g["id"],))
    lv = g_level(g["xp"])
    last = q("SELECT * FROM raids WHERE guild_id = ? AND status = 'bitti' ORDER BY id DESC LIMIT 1", (g["id"],), one=True)
    cut = time.time() - ONLINE_SEC
    return {"now": time.time(), "guild": {"id": g["id"], "name": g["name"], "tag": g["tag"], "em": g["em"], "xp": g["xp"], "lv": lv, "next": g_next(lv), "b": json.loads(g["b"] or "{}"),
            "members": [{"n": x["username"], "role": x["role"], "contrib": x["contrib"], "c": json.loads(x["meta"] or "{}").get("c", "muhafiz"), "l": json.loads(x["meta"] or "{}").get("l", 1), "on": x["last_seen"] > cut} for x in mem]},
            "role": m["role"], "contrib": m["contrib"], "raid": raid_view(raid_active(g["id"]), u["id"]), "last": raid_view(last, u["id"]) if last else None,
            "raids": [{"tier": r["tier"], "name": r["name"], "boss": r["boss"], "lv": r["lv"], "glv": r["glv"], "zone": r["zone"]} for r in sim.RAIDS], "raidSec": RAID_SEC}


GNAME_RE = re.compile(r"^[0-9A-Za-zÇĞİÖŞÜçğıöşü ]{3,20}$")
GTAG_RE = re.compile(r"^[A-Za-z0-9]{2,4}$")
GEMBLEMS = ("kurukafa", "aslan", "kurt", "ejder", "kartal", "hilal", "kilic", "anka", "agac", "yilan")


def guild_create(c, authorization):
    u = auth(authorization)
    name, tag = re.sub(r"\s+", " ", str(c.name)).strip(), str(c.tag).strip().upper()
    if not GNAME_RE.match(name):
        raise HTTPException(400, "Lonca adı 3–20 karakter olmalı (harf, rakam, boşluk)")
    if not GTAG_RE.match(tag):
        raise HTTPException(400, "Etiket 2–4 karakter olmalı (İngilizce harf ve rakam)")
    with LOCK:
        if db.execute("SELECT 1 FROM gmembers WHERE user_id = ?", (u["id"],)).fetchone():
            raise HTTPException(409, "Zaten bir loncadasın")
        if db.execute("SELECT 1 FROM guilds WHERE name = ? OR tag = ?", (name, tag)).fetchone():
            raise HTTPException(409, "Bu lonca adı veya etiketi alınmış")
        em = str(getattr(c, "em", "") or "kurukafa")
        if em not in GEMBLEMS:
            em = "kurukafa"
        cur = db.execute("INSERT INTO guilds (name, tag, xp, b, created, em) VALUES (?, ?, 0, '{}', ?, ?)", (name, tag, time.time(), em))
        db.execute("INSERT INTO gmembers (user_id, guild_id, role, contrib, joined) VALUES (?, ?, 'baskan', 0, ?)", (u["id"], cur.lastrowid, time.time()))
        db.commit()
    sys_chat(f"lonca:{cur.lastrowid}", f"{u['username']} loncayı kurdu. Başkan: {u['username']}.")
    return guild_info(authorization)


def guild_join(c, authorization):
    u = auth(authorization)
    gid = int(c.id)
    with LOCK:
        if db.execute("SELECT 1 FROM gmembers WHERE user_id = ?", (u["id"],)).fetchone():
            raise HTTPException(409, "Zaten bir loncadasın")
        if not db.execute("SELECT 1 FROM guilds WHERE id = ?", (gid,)).fetchone():
            raise HTTPException(404, "Lonca bulunamadı")
        if db.execute("SELECT COUNT(*) n FROM gmembers WHERE guild_id = ?", (gid,)).fetchone()["n"] >= G_MAX:
            raise HTTPException(400, "Lonca dolu")
        db.execute("INSERT INTO gmembers (user_id, guild_id, role, contrib, joined) VALUES (?, ?, 'uye', 0, ?)", (u["id"], gid, time.time()))
        db.commit()
    sys_chat(f"lonca:{gid}", f"{u['username']} loncaya katıldı. Hoş geldin.")
    return guild_info(authorization)


def guild_leave(authorization):
    u = auth(authorization)
    m = need_member(u)
    gid = m["guild_id"]
    with LOCK:
        db.execute("DELETE FROM gmembers WHERE user_id = ?", (u["id"],))
        rest = db.execute("SELECT user_id FROM gmembers WHERE guild_id = ? ORDER BY CASE role WHEN 'yetkili' THEN 0 ELSE 1 END, contrib DESC", (gid,)).fetchall()
        if not rest:
            db.execute("DELETE FROM guilds WHERE id = ?", (gid,))
            db.execute("DELETE FROM raid_regs WHERE raid_id IN (SELECT id FROM raids WHERE guild_id = ?)", (gid,))
            db.execute("DELETE FROM raids WHERE guild_id = ?", (gid,))
        elif m["role"] == "baskan":
            db.execute("UPDATE gmembers SET role = 'baskan' WHERE user_id = ?", (rest[0]["user_id"],))
        db.execute("DELETE FROM raid_regs WHERE user_id = ? AND raid_id IN (SELECT id FROM raids WHERE status = 'kayit')", (u["id"],))
        db.commit()
    if rest:
        sys_chat(f"lonca:{gid}", f"{u['username']} loncadan ayrıldı.")
    return guild_info(authorization)


def guild_role(c, authorization):
    u = auth(authorization)
    m = need_member(u)
    tgt = q("SELECT gm.*, u.username FROM gmembers gm JOIN users u ON u.id = gm.user_id WHERE u.username = ? AND gm.guild_id = ?", (str(c.user), m["guild_id"]), one=True)
    if not tgt or tgt["user_id"] == u["id"]:
        raise HTTPException(404, "Üye bulunamadı")
    act = str(c.role)
    if act == "kick":
        if m["role"] == "uye" or (m["role"] == "yetkili" and tgt["role"] != "uye"):
            raise HTTPException(403, "Bu üyeyi çıkarma yetkin yok")
        q("DELETE FROM gmembers WHERE user_id = ?", (tgt["user_id"],), commit=True)
        q("DELETE FROM raid_regs WHERE user_id = ? AND raid_id IN (SELECT id FROM raids WHERE status = 'kayit')", (tgt["user_id"],), commit=True)
        sys_chat(f"lonca:{m['guild_id']}", f"{tgt['username']} loncadan çıkarıldı ({u['username']}).")
        return guild_info(authorization)
    if m["role"] != "baskan":
        raise HTTPException(403, "Rütbeleri yalnızca başkan değiştirebilir")
    if act not in ("yetkili", "uye", "baskan"):
        raise HTTPException(400, "Geçersiz rütbe")
    with LOCK:
        db.execute("UPDATE gmembers SET role = ? WHERE user_id = ?", (act, tgt["user_id"]))
        if act == "baskan":
            db.execute("UPDATE gmembers SET role = 'yetkili' WHERE user_id = ?", (u["id"],))
        db.commit()
    sys_chat(f"lonca:{m['guild_id']}", f"{tgt['username']} artık {ROLE_TR[act]} ({u['username']}).")
    return guild_info(authorization)


GB_IDS = {"kisla", "demirhane", "hazine", "mabet"}


def guild_build(c, authorization):
    u = auth(authorization)
    m = need_member(u)
    if c.b not in GB_IDS:
        raise HTTPException(400, "Geçersiz bina")
    with LOCK:
        g = db.execute("SELECT * FROM guilds WHERE id = ?", (m["guild_id"],)).fetchone()
        b = json.loads(g["b"] or "{}")
        lv = int(b.get(c.b, 0))
        if lv >= 10:
            raise HTTPException(400, "Bina en yüksek seviyede")
        cost = round(5000 * (lv + 1) ** 1.6)
        b[c.b] = lv + 1
        db.execute("UPDATE guilds SET b = ?, xp = xp + ? WHERE id = ?", (json.dumps(b), cost // 50, g["id"]))
        db.execute("UPDATE gmembers SET contrib = contrib + ? WHERE user_id = ?", (cost // 50, u["id"]))
        db.commit()
    return guild_info(authorization)


def guild_donate(c, authorization):
    u = auth(authorization)
    m = need_member(u)
    gold = int(c.gold)
    if gold not in (10000, 50000):
        raise HTTPException(400, "Geçersiz bağış")
    pts = gold // 50
    q("UPDATE guilds SET xp = xp + ? WHERE id = ?", (pts, m["guild_id"]), commit=True)
    q("UPDATE gmembers SET contrib = contrib + ? WHERE user_id = ?", (pts, u["id"]), commit=True)
    return guild_info(authorization)


def raid_start(c, authorization):
    u = auth(authorization)
    m = need_member(u)
    if m["role"] not in ("baskan", "yetkili"):
        raise HTTPException(403, "Raidi yalnızca başkan veya yetkili başlatabilir")
    rd = sim.RAID.get(int(c.tier))
    if not rd:
        raise HTTPException(400, "Geçersiz raid")
    g = q("SELECT * FROM guilds WHERE id = ?", (m["guild_id"],), one=True)
    if g_level(g["xp"]) < rd["glv"]:
        raise HTTPException(400, f"Bu raid için lonca seviyesi en az {rd['glv']} olmalı")
    with LOCK:
        if db.execute("SELECT 1 FROM raids WHERE guild_id = ? AND status = 'kayit'", (g["id"],)).fetchone():
            raise HTTPException(409, "Zaten devam eden bir raid var")
        now = time.time()
        cur = db.execute("INSERT INTO raids (guild_id, tier, starter, start_ts, end_ts, status) VALUES (?, ?, ?, ?, ?, 'kayit')", (g["id"], rd["tier"], u["username"], now, now + RAID_SEC))
        db.execute("INSERT INTO raid_regs (raid_id, user_id, ts) VALUES (?, ?, ?)", (cur.lastrowid, u["id"], now))
        db.commit()
    sys_chat(f"lonca:{g['id']}", f"{u['username']} {rd['name']} raidini başlattı. Katılım {RAID_SEC // 3600 or 1} saat açık.")
    return guild_info(authorization)


def raid_join(authorization):
    u = auth(authorization)
    m = need_member(u)
    r = raid_active(m["guild_id"])
    if not r:
        raise HTTPException(400, "Aktif raid yok")
    mt = json.loads(u["meta"] or "{}")
    if int(mt.get("hp", 0)) <= 10:
        raise HTTPException(400, "Önce kahramanını oluştur ve oyunu kaydet")
    q("INSERT OR IGNORE INTO raid_regs (raid_id, user_id, ts) VALUES (?, ?, ?)", (r["id"], u["id"], time.time()), commit=True)
    return guild_info(authorization)


RAID_PRE_DONE = set()


def raid_uids(r):
    return [x["user_id"] for x in q("SELECT rr.user_id FROM raid_regs rr JOIN gmembers gm ON gm.user_id = rr.user_id AND gm.guild_id = ? WHERE rr.raid_id = ? ORDER BY rr.ts", (r["guild_id"], r["id"]))]


def raid_pre(r):
    if r["id"] in RAID_PRE_DONE:
        return
    RAID_PRE_DONE.add(r["id"])
    on = live_online(raid_uids(r))
    rd = sim.RAID.get(r["tier"])
    if on and rd:
        live_set(on, "raid", rd["name"], "Lonca Raidi başlıyor", r["end_ts"], None, "raid%d" % r["id"])


def raid_run(r):
    uids = raid_uids(r)
    on = live_online(uids)
    lid = "raid%d" % r["id"]
    with live_defer({u: (lid, time.time() + LIVE_MAX) for u in on}):
        rid = _raid_run(r, uids)
    rd = sim.RAID.get(r["tier"])
    if rid and on and rd:
        for u in on:
            live_set([u], "raid", rd["name"], "Lonca Raidi başlıyor", max(time.time(), (LIVE.get(u) or {}).get("at", 0)), rid, lid)


def _raid_run(r, uids):
    rd = sim.RAID[r["tier"]]
    ps = fight_players(uids, "raid")
    if ps:
        kardes_ortak(uids, "raid")
    if not ps:
        q("UPDATE raids SET status = 'bitti', win = 0 WHERE id = ?", (r["id"],), commit=True)
        return
    res = sim.raid_fight(rd, strip_uid(ps))
    g = q("SELECT * FROM guilds WHERE id = ?", (r["guild_id"],), one=True)
    res.update({"kind": "raid", "title": f"Lonca Raidi · {rd['name']}", "bg": rd["zone"], "guild": g["name"] if g else ""})
    rid = store_report("raid", res)
    gpts = 1500 * rd["tier"] if res["win"] else 0
    if res["win"]:
        q("UPDATE guilds SET xp = xp + ? WHERE id = ?", (gpts, r["guild_id"]), commit=True)
    for i, p in enumerate(ps):
        L = p["l"]
        dealt = res["players"][i]["dealt"]
        if res["win"]:
            cp = 300 * rd["tier"]
            q("UPDATE gmembers SET contrib = contrib + ? WHERE user_id = ?", (cp, p["uid"]), commit=True)
            rew = {"exp": round(exp_unit(max(L, rd["lv"])) * 60), "gold": round(gold_unit(max(L, rd["lv"])) * 60), "toz": toz_k(2 + rd["tier"]),
                   "items": [{"r": 4, "t": tier_of(max(L, rd["lv"])), "p": 0}] if R.random() < DROP_K else [], "katki": cp}
            if R.random() < 0.5 * DROP_K:
                rew["items"].append({"r": 3, "t": tier_of(max(L, rd["lv"])), "p": 0})
            if R.random() < 0.05 * DROP_K:   # Mitik %10 → %5
                rew["items"].append({"r": 5, "t": tier_of(max(L, rd["lv"])), "p": 0})
            if ilahi_ok(L, tier_of(max(L, rd["lv"]))) and R.random() < 0.004 * DROP_K:
                rew["items"].append({"r": 6, "t": MAX_TIER, "p": 0})
                ilahi_duyur(p.get("n"), rd["name"])
            rew["mats"] = kanat_roll("raid", kitap_roll("raid", gt_roll(GT_RAID)))
            if noel_on():
                rew["sus"] = R.randint(60, 90)
            title = f"Lonca Raidi · {rd['name']} · Zafer"
            body = f"{len(ps)} lonca üyesi 10 aşamayı geçip {rd['name']} bossunu {res['nt']} turda devirdi. Hasarın: {fnum(dealt)}. Loncaya +{fnum(gpts)} katkı puanı, sana +{fnum(cp)} katkı. Ödüllerin ektedir."
        else:
            rew = {"exp": round(exp_unit(max(L, rd["lv"])) * 15), "gold": round(gold_unit(max(L, rd["lv"])) * 18), "toz": toz_k(1), "items": [], "mats": kanat_roll("raid_kayip")}
            title = f"Lonca Raidi · {rd['name']} · Yenilgi"
            body = f"{len(ps)} lonca üyesi {rd['name']} raidinde {res.get('reached', 1)}/{len(res.get('stages') or [1] * 10)}. aşamada düştü. Hasarın: {fnum(dealt)}. Daha fazla üyeyle tekrar deneyin. Teselli ödülün ektedir."
        send_mail(p["uid"], "raid", title, body, rew, rid)
    q("UPDATE raids SET status = 'bitti', win = ?, rep = ? WHERE id = ?", (1 if res["win"] else 0, rid, r["id"]), commit=True)
    sys_chat(f"lonca:{r['guild_id']}", f"{rd['name']} raidi {'kazanıldı' if res['win'] else 'kaybedildi'}. Raporlar ve ödüller postada.")
    return rid


# ======================= zamanlayıcı =======================

# ======================= pazar =======================
MK_CATS = {"silah": ["silah"], "zirh": ["kask", "zirh", "pantolon", "eldiven", "cizme", "kalkan"], "kolye": ["kolye"], "kupe": ["kupe", "bilezik", "yuzuk", "kemer"]}
MK_SLOT_CAT = {s_: c_ for c_, l_ in MK_CATS.items() for s_ in l_}
MK_MATS = {"iksir", "kt_muhafiz", "kt_akinci", "kt_buyucu", "kt_mistik", "kt_ruhban", "kt_fedai", "kt_binici"}   # Pazar: iksir ve Yetenek Kitapları; taşlar, parşömenler, efsun tozu ve etkinlik malzemeleri satılamaz
MK_MAT_NAME = {"balik_sazan": "Gümüş Sazan", "balik_alabalik": "Dere Alabalığı", "balik_turna": "Zümrüt Turna", "balik_kilic": "Kraliyet Kılıçbalığı", "balik_altin": "Altın Ejder Balığı", "balik_levyatan": "Kadim Levyatan", "ms_ruh": "Ruh Çiçeği", "ms_ay": "Ay Otu", "ms_deri": "Deri", "ms_yun": "Yün", "ms_demir": "Demir Cevheri", "ms_celik": "Kara Çelik", "gt1": "Güçlendirme Taşı I", "gt2": "Güçlendirme Taşı II", "gt3": "Güçlendirme Taşı III", "gt4": "Güçlendirme Taşı IV", "gt5": "Güçlendirme Taşı V",
               "celik": "Çelik", "kabuk": "Ruh Kabuğu", "toz": "Efsun Tozu", "kagit": "Koruma Parşömeni", "muhur": "Şans Parşömeni", "iksir": "Kırmızı İksir", "sus": "Noel Süsü", "koz": "Kristal Özü", "kp": "Kanat Parçası", "kr": "Kanat Ruhu", "ys": "Yıldız Parçası", "ptoz": "Peri Tozu", "matkap": "Matkap",
               "kt_muhafiz": "Muhafız Yetenek Kitabı", "kt_akinci": "Akıncı Yetenek Kitabı", "kt_buyucu": "Büyücü Yetenek Kitabı", "kt_mistik": "Şifacı Yetenek Kitabı",
               "kt_ruhban": "Ölü Çağırıcı Yetenek Kitabı", "kt_fedai": "Suikastçı Yetenek Kitabı", "kt_binici": "Ejder Binici Yetenek Kitabı"}
MK_MAX, MK_DAYS, MK_FEE, MK_PRICE_MAX = 10, 3, 0.10, 999_999_999
TIER_NAME = ["Çırak", "Demir", "Çelik", "Kristal", "Obsidyen", "Ejder Pulu", "Kızıl Ejder", "Gök Ejder", "Kadim Ejder"]
SLOT_NAME = {"kask": "Kask", "zirh": "Zırh", "eldiven": "Eldiven", "cizme": "Çizme", "kolye": "Kolye", "kupe": "Küpe", "bilezik": "Bilezik", "yuzuk": "Yüzük", "silah": "Silah", "kalkan": "Kalkan", "pantolon": "Pantolon", "kemer": "Kemer"}
WEAPON_NAME = {"kilic": "Kılıç", "cift": "Çift El Kılıcı", "yay": "Yay", "asa": "Asa", "hancer": "Hançer"}
ARMOR_NAME = {"a": "Ağır", "d": "Deri", "h": "Hafif"}
ARMOR_SLOTS = ("kask", "zirh", "pantolon", "eldiven", "cizme")
# ekipman setleri (istemcideki ITEM_SETS ile aynı): kimlik → (kademe, ad)
SET_INFO = {"bozkurt": (1, "Demir Savaşçı"), "boru": (1, "Demir Bekçi"), "ayaz": (2, "Buzlu Çelik"), "akdogan": (2, "Çelik Kartal"), "kul": (3, "Kor Kristal"), "alaz": (3, "Alev Kristal"),
            "serap": (4, "Serap Obsidyen"), "turan": (4, "Akıncı Obsidyen"), "sahmeran": (5, "Yılan Pulu"), "sigin": (5, "Orman Pulu"), "erlik": (6, "Kızıl Cellat"), "kizilhan": (6, "Kızıl Kan"),
            "ejder": (7, "Gök Ejder"), "ulker": (7, "Yıldız Ejder"), "tengri": (8, "Kadim Gök"), "umay": (8, "Kadim Melek"), "kayra": (8, "Kadim Kader"), "tunga": (8, "Kadim Hükümdar")}
KEY_RE = re.compile(r"^[a-z0-9_]{1,16}$")


def clean_item(it):
    if not isinstance(it, dict):
        raise HTTPException(400, "Geçersiz eşya")
    slot = it.get("slot")
    if slot not in MK_SLOT_CAT:
        raise HTTPException(400, "Geçersiz eşya")
    tier, rar, plus = int(it.get("tier", 0)), int(it.get("rar", 0)), int(it.get("plus", 0))
    if not (0 <= tier <= MAX_TIER and 0 <= rar <= 6 and 0 <= plus <= 20) or (rar == 6 and tier != MAX_TIER):
        raise HTTPException(400, "Geçersiz eşya")
    efs = []
    for e in (it.get("efs") or [])[: (6 if rar == 6 else 5 if rar == 5 else 4)]:
        if isinstance(e, dict) and KEY_RE.match(str(e.get("k", ""))):
            efs.append({"k": str(e["k"]), "v": max(0, min(9999, round(float(e.get("v", 0) or 0), 1)))})
    stones = []
    for st in (it.get("stones") or [])[:(4 if rar == 6 else 3)]:
        if isinstance(st, dict) and KEY_RE.match(str(st.get("t", ""))):
            stones.append({"t": str(st["t"]), "l": max(1, min(10, int(st.get("l", 1))))})
        else:
            stones.append(None)
    out = {"id": re.sub(r"[^A-Za-z0-9]", "", str(it.get("id", "")))[:24] or secrets.token_hex(4), "slot": slot, "tier": tier, "rar": rar, "plus": plus,
           "efs": efs, "sockets": max(1, min(4 if rar == 6 else 3, int(it.get("sockets", 1)))), "stones": stones}
    out["so"] = max(len([x for x in stones if x]), min(out["sockets"], int(it.get("so", 0) or 0)))   # açılan yuvalar eşyada kalır (pazarda da)
    try:
        ec = max(0, min(5, int(it.get("ec", 0) or 0)))
    except (TypeError, ValueError):
        ec = 0
    if ec:
        out["ec"] = ec
    if slot == "silah":
        out["w"] = it.get("w") if it.get("w") in WEAPON_NAME else "kilic"
    if slot in ARMOR_SLOTS and it.get("at") in ARMOR_NAME:
        out["at"] = it["at"]
    out["plus"] = 0   # yuva güçlendirmesi: eşyanın kendi artısı yoktur, kuşanınca yuvanın seviyesini alır
    return out


def item_label(it):
    base = WEAPON_NAME.get(it.get("w"), "Silah") if it["slot"] == "silah" else SLOT_NAME[it["slot"]]
    pre = SET_INFO[it["set"]][1] if it.get("set") in SET_INFO else TIER_NAME[it["tier"]]
    at = ARMOR_NAME.get(it.get("at")) + " " if it["slot"] in ARMOR_SLOTS and it.get("at") in ARMOR_NAME else ""
    return f"{'+' + str(it['plus']) + ' ' if it['plus'] else ''}{pre} {at}{base}"


def mk_row(r, uid=None):
    d = {"id": r["id"], "seller": r["seller"], "cat": r["cat"], "price": r["price"], "expires": r["expires"], "mine": r["seller_id"] == uid}
    if r["item"]:
        d["item"] = json.loads(r["item"])
    else:
        d["mat"], d["n"] = r["mat"], r["n"]
    return d


def market_list_view(cat, authorization, slot=""):
    """cat: 'tum' (tüm ekipmanlar) | eski grup adları | 'malzeme'. slot: tek yuva filtresi (kask, silah, yuzuk…)."""
    u = auth(authorization)
    now = time.time()
    if slot:
        if slot not in MK_SLOT_CAT:
            raise HTTPException(400, "Geçersiz kategori")
        rows = q("SELECT * FROM market WHERE status = 'aktif' AND expires > ? AND cat = ? ORDER BY price * 1.0 / n ASC, id DESC LIMIT 300", (now, MK_SLOT_CAT[slot]))
        rows = [r for r in rows if r["item"] and json.loads(r["item"]).get("slot") == slot][:80]
    elif cat == "tum":
        rows = q("SELECT * FROM market WHERE status = 'aktif' AND expires > ? AND cat != 'malzeme' ORDER BY id DESC LIMIT 120", (now,))
    elif cat in MK_CATS or cat == "malzeme":
        rows = q("SELECT * FROM market WHERE status = 'aktif' AND expires > ? AND cat = ? ORDER BY price * 1.0 / n ASC, id DESC LIMIT 80", (now, cat))
    else:
        raise HTTPException(400, "Geçersiz kategori")
    return {"now": now, "list": [mk_row(r, u["id"]) for r in rows], "count": MK_MAX, **({"kfiyat": kitap_fiyatlar()} if cat == "malzeme" else {})}


def market_mine(authorization):
    u = auth(authorization)
    now = time.time()
    rows = q("SELECT * FROM market WHERE seller_id = ? AND status = 'aktif' AND expires > ? ORDER BY id DESC", (u["id"], now))
    return {"now": now, "list": [mk_row(r, u["id"]) for r in rows], "max": MK_MAX, "fee": MK_FEE, "days": MK_DAYS}


MK_ILVL, MK_RMULT = [1, 10, 20, 30, 40, 50, 60, 70, 80], [0.75, 1.0, 1.5, 3.5, 6.0, 10.2, 14.5]


def mk_floor(it):
    """Sistemin eşyaya verdiği satış fiyatı (nadirlik + seviye + güçlendirme): pazarda bunun altına ilan verilemez."""
    t, r, p = max(0, min(8, int(it.get("tier", 0)))), max(0, min(6, int(it.get("rar", 0)))), int(it.get("plus") or 0)
    return max(1, round((40 + MK_ILVL[t] * 25) * MK_RMULT[r] * (1 + 0.18 * p + 0.008 * p * p) * (1 + p * 0.3)))


def mk_quote_of(it):
    now = time.time()
    rows = q("SELECT item, price FROM market WHERE status = 'satildi' AND sold_ts > ? AND cat = ? AND item IS NOT NULL ORDER BY id DESC LIMIT 400",
             (now - 14 * 86400, MK_SLOT_CAT[it["slot"]]))
    ps = []
    for r in rows:
        x = json.loads(r["item"])
        if x.get("slot") == it["slot"] and x.get("tier") == it["tier"] and x.get("rar") == it["rar"]:
            ps.append(r["price"])
    floor = mk_floor(it)
    if ps:
        ps.sort()
        avg, src = ps[len(ps) // 2], "satis"
    else:
        try:
            avg, src = round(botlar.pz_value(it)), "tahmin"
        except Exception:
            avg, src = floor * 3, "tahmin"
    avg = max(floor, int(round(avg, -2) if avg >= 1000 else avg))
    try:
        tr = botlar.pz_trend(it)
    except Exception:
        tr = 0
    return {"avg": avg, "n": len(ps), "lo": ps[0] if ps else None, "hi": ps[-1] if ps else None, "floor": floor, "src": src, "trend": tr}


def market_quote(c, authorization):
    """İlan verirken öneri: son 14 günde pazarda satılan aynı tür eşyaların orta fiyatı (satış yoksa piyasa tahmini) ve en düşük fiyat."""
    auth(authorization)
    if not c.item:
        raise HTTPException(400, "Eşya seçmedin")
    return mk_quote_of(clean_item(c.item))


def market_post(c, authorization):
    u = auth(authorization)
    price = int(c.price)
    if not (1 <= price <= MK_PRICE_MAX):
        raise HTTPException(400, "Geçersiz fiyat")
    now = time.time()
    with LOCK:
        n = db.execute("SELECT COUNT(*) n FROM market WHERE seller_id = ? AND status = 'aktif' AND expires > ?", (u["id"], now)).fetchone()["n"]
        if n >= MK_MAX:
            raise HTTPException(400, f"Aynı anda en fazla {MK_MAX} ilanın olabilir")
        if c.item:
            if any(clean_item(c.item).get("stones") or []):
                raise HTTPException(400, "Üzerinde inci bulunan ekipmanlar pazara konamaz. Önce incileri sök.")
            fl = mk_floor(clean_item(c.item))
            if price < fl:
                raise HTTPException(400, f"Bu eşya için en düşük ilan fiyatı {fnum(fl)} altın")
            it = clean_item(take(u["id"], item=clean_item(c.item), no_stone=True))
            cat, item, mat, cnt = MK_SLOT_CAT[it["slot"]], json.dumps(it, ensure_ascii=False, separators=(",", ":")), None, 1
        elif c.mat in MK_MATS:
            cnt = int(c.n)
            if not (1 <= cnt <= 9999):
                raise HTTPException(400, "Geçersiz adet")
            take(u["id"], mat=c.mat, n=cnt)
            cat, item, mat = "malzeme", None, c.mat
        else:
            raise HTTPException(400, "Geçersiz ilan")
        cur = db.execute("INSERT INTO market (seller_id, seller, cat, item, mat, n, price, created, expires) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                         (u["id"], u["username"], cat, item, mat, cnt, price, now, now + MK_DAYS * 86400))
        db.commit()
    return {"ok": True, "id": cur.lastrowid, "expires": now + MK_DAYS * 86400}


def mk_rew(r):
    return {"xitems": [json.loads(r["item"])]} if r["item"] else {"mats": {r["mat"]: r["n"]}}


def mk_name(r):
    return item_label(json.loads(r["item"])) if r["item"] else f"{MK_MAT_NAME.get(r['mat'], r['mat'])} ×{r['n']}"


def market_buy(c, authorization):
    u = auth(authorization)
    now = time.time()
    with LOCK:
        r = db.execute("SELECT * FROM market WHERE id = ?", (int(c.id),)).fetchone()
        if not r or r["status"] != "aktif" or r["expires"] <= now:
            raise HTTPException(409, "Bu ilan artık satışta değil")
        if r["seller_id"] == u["id"]:
            raise HTTPException(400, "Kendi ilanını satın alamazsın")
        if same_owner(r["seller_id"], u["id"]):
            raise HTTPException(403, "Aynı hesaba (ya da aynı cihaza) bağlı karakterler birbirinin ilanını satın alamaz")
        take(u["id"], gold=r["price"])
        db.execute("UPDATE market SET status = 'satildi', buyer_id = ?, sold_ts = ? WHERE id = ?", (u["id"], now, r["id"]))
        db.commit()
    fee = max(1, round(r["price"] * MK_FEE))
    nm = mk_name(r)
    if r["item"] and r["seller_id"] not in set(botlar.bot_ids()):
        botlar.pz_learn(json.loads(r["item"]), r["price"], "satis")

    send_mail(u["id"], "pazar", f"Satın alındı: {nm}", f"{r['seller']} oyuncusundan {fnum(r['price'])} altına satın aldığın ürün ekte.", mk_rew(r))
    send_mail(r["seller_id"], "pazar", f"Satıldı: {nm}", f"{u['username']} ilanını {fnum(r['price'])} altına satın aldı. %{int(MK_FEE * 100)} komisyon ({fnum(fee)} altın) kesildi.", {"gold": r["price"] - fee})
    return {"ok": True, "price": r["price"]}


def market_cancel(c, authorization):
    u = auth(authorization)
    with LOCK:
        r = db.execute("SELECT * FROM market WHERE id = ? AND seller_id = ?", (int(c.id), u["id"])).fetchone()
        if not r or r["status"] != "aktif":
            raise HTTPException(409, "İlan bulunamadı")
        db.execute("UPDATE market SET status = 'iptal' WHERE id = ?", (r["id"],))
        db.commit()
    send_mail(u["id"], "pazar", f"İlan iptal edildi: {mk_name(r)}", "İlanını geri çektin, ürün ekte.", mk_rew(r))
    return {"ok": True}


# ---------- SİPARİŞLER: oyuncu aradığı eşyayı/malzemeyi ister, satıcılar teklif koyar, alıcı birini onaylar ----------
OR_DAYS, OR_MAX, OR_OFFERS = 3, 5, 12


def order_spec(sp):
    if not isinstance(sp, dict):
        raise HTTPException(400, "Geçersiz sipariş")
    note = re.sub(r"[<>]", "", str(sp.get("note") or ""))[:80].strip()
    if sp.get("k") == "mat":
        mat, n = str(sp.get("mat") or ""), int(sp.get("n") or 0)
        if mat not in MK_MATS or not (1 <= n <= 9999):
            raise HTTPException(400, "Bu malzeme sipariş edilemez")
        return {"k": "mat", "mat": mat, "n": n, "note": note}
    slot, tier = str(sp.get("slot") or ""), int(sp.get("tier", -1))
    if slot not in MK_SLOT_CAT or not (0 <= tier <= MAX_TIER):
        raise HTTPException(400, "Geçersiz sipariş")
    out = {"k": "item", "slot": slot, "tier": tier, "rmin": max(0, min(5, int(sp.get("rmin", 0) or 0))), "note": note}
    if slot == "silah" and sp.get("w") in WEAPON_NAME:
        out["w"] = sp["w"]
    if sp.get("set") in SET_INFO and SET_INFO[sp["set"]][0] == tier:
        out["set"] = sp["set"]
    return out


def order_match(sp, it):
    return (sp["k"] == "item" and it["slot"] == sp["slot"] and it["tier"] == sp["tier"] and it["rar"] >= sp.get("rmin", 0)
            and (not sp.get("w") or it.get("w") == sp["w"]) and (not sp.get("set") or it.get("set") == sp["set"]))


def order_label(sp):
    if sp["k"] == "mat":
        return f"{MK_MAT_NAME.get(sp['mat'], sp['mat'])} ×{sp['n']}"
    base = WEAPON_NAME.get(sp.get("w"), "Silah") if sp["slot"] == "silah" else SLOT_NAME[sp["slot"]]
    pre = SET_INFO[sp["set"]][1] if sp.get("set") in SET_INFO else f"Lv {[1, 10, 20, 30, 40, 50, 60, 70, 80][sp['tier']]}"
    return f"{pre} {base}"


def of_rew(o):
    return {"xitems": [json.loads(o["item"])]} if o["item"] else {"mats": {o["mat"]: o["n"]}}


def of_name(o):
    return item_label(json.loads(o["item"])) if o["item"] else f"{MK_MAT_NAME.get(o['mat'], o['mat'])} ×{o['n']}"


def or_row(r, uid, offers):
    d = {"id": r["id"], "buyer": r["buyer"], "spec": json.loads(r["spec"]), "created": r["created"], "expires": r["expires"], "mine": r["buyer_id"] == uid}
    mine_of = [o for o in offers if o["seller_id"] == uid]
    d["offers"] = len(offers)
    d["myOffer"] = ({"id": mine_of[0]["id"], "price": mine_of[0]["price"]} if mine_of else None)
    if d["mine"]:
        d["list"] = [{"id": o["id"], "seller": o["seller"], "price": o["price"], **({"item": json.loads(o["item"])} if o["item"] else {"mat": o["mat"], "n": o["n"]})} for o in offers]
    return d


def orders_view(authorization):
    u = auth(authorization)
    now = time.time()
    rows = q("SELECT * FROM orders WHERE status = 'aktif' AND expires > ? ORDER BY id DESC LIMIT 150", (now,))
    ids = [r["id"] for r in rows]
    offs = {}
    if ids:
        for o in q(f"SELECT * FROM order_offers WHERE status = 'bekliyor' AND order_id IN ({','.join('?' * len(ids))})", tuple(ids)):
            offs.setdefault(o["order_id"], []).append(o)
    return {"now": now, "list": [or_row(r, u["id"], offs.get(r["id"], [])) for r in rows], "max": OR_MAX, "days": OR_DAYS, "fee": MK_FEE}


def order_new(c, authorization):
    u = auth(authorization)
    sp = order_spec(c.spec)
    now = time.time()
    with LOCK:
        n = db.execute("SELECT COUNT(*) n FROM orders WHERE buyer_id = ? AND status = 'aktif' AND expires > ?", (u["id"], now)).fetchone()["n"]
        if n >= OR_MAX:
            raise HTTPException(400, f"Aynı anda en fazla {OR_MAX} siparişin olabilir")
        cur = db.execute("INSERT INTO orders (buyer_id, buyer, spec, created, expires) VALUES (?, ?, ?, ?, ?)",
                         (u["id"], u["username"], json.dumps(sp, ensure_ascii=False), now, now + OR_DAYS * 86400))
        db.commit()
    return {"ok": True, "id": cur.lastrowid}


def _order_close(r, status, keep_offer=None):
    """Siparişi kapatır; bekleyen (seçilmeyen) tekliflerdeki ürünler satıcılarına postayla geri döner."""
    with LOCK:
        db.execute("UPDATE orders SET status = ?, done_ts = ? WHERE id = ?", (status, time.time(), r["id"]))
        offs = db.execute("SELECT * FROM order_offers WHERE order_id = ? AND status = 'bekliyor'", (r["id"],)).fetchall()
        offs = [o for o in offs if not keep_offer or o["id"] != keep_offer]
        for o in offs:
            db.execute("UPDATE order_offers SET status = 'iade' WHERE id = ?", (o["id"],))
        db.commit()
    why = {"eko": "Pazar yeni altın ekonomisine göre sıfırlandı", "iptal": "sipariş sahibi siparişi iptal etti", "sure": f"sipariş {OR_DAYS} günlük süresini doldurdu", "tamam": "sipariş sahibi başka bir teklifi seçti"}[status]
    for o in offs:
        send_mail(o["seller_id"], "pazar", f"Sipariş teklifin iade edildi: {of_name(o)}", f"{r['buyer']} oyuncusunun siparişine koyduğun ürün geri geldi: {why}. Ürün ekte.", of_rew(o))


def order_cancel(c, authorization):
    u = auth(authorization)
    r = q("SELECT * FROM orders WHERE id = ? AND buyer_id = ?", (int(c.id), u["id"]), one=True)
    if not r or r["status"] != "aktif":
        raise HTTPException(409, "Sipariş bulunamadı")
    _order_close(r, "iptal")
    return {"ok": True}


def order_offer(c, authorization):
    u = auth(authorization)
    price = int(c.price)
    if not (1 <= price <= MK_PRICE_MAX):
        raise HTTPException(400, "Geçersiz fiyat")
    now = time.time()
    with LOCK:
        r = db.execute("SELECT * FROM orders WHERE id = ?", (int(c.id),)).fetchone()
        if not r or r["status"] != "aktif" or r["expires"] <= now:
            raise HTTPException(409, "Bu sipariş artık açık değil")
        if r["buyer_id"] == u["id"]:
            raise HTTPException(400, "Kendi siparişine teklif veremezsin")
        if same_owner(r["buyer_id"], u["id"]):
            raise HTTPException(403, "Aynı hesaba (ya da aynı cihaza) bağlı karakterler birbirleriyle ticaret yapamaz")
        sp = json.loads(r["spec"])
        offs = db.execute("SELECT seller_id FROM order_offers WHERE order_id = ? AND status = 'bekliyor'", (r["id"],)).fetchall()
        if any(o["seller_id"] == u["id"] for o in offs):
            raise HTTPException(400, "Bu siparişe zaten teklif verdin")
        if len(offs) >= OR_OFFERS:
            raise HTTPException(400, "Bu siparişin teklif listesi dolu")
        if sp["k"] == "item":
            if not c.item:
                raise HTTPException(400, "Eşya seçmedin")
            want = clean_item(c.item)
            if not order_match(sp, want):
                raise HTTPException(400, "Bu eşya siparişe uymuyor")
            it = clean_item(take(u["id"], item=want))
            if want.get("set") and SET_INFO.get(want["set"], (-1,))[0] == it["tier"]:
                it["set"] = want["set"]
            if not order_match(sp, it):
                raise HTTPException(400, "Bu eşya siparişe uymuyor")
            item, mat, n = json.dumps(it, ensure_ascii=False, separators=(",", ":")), None, 1
        else:
            take(u["id"], mat=sp["mat"], n=sp["n"])
            item, mat, n = None, sp["mat"], sp["n"]
        cur = db.execute("INSERT INTO order_offers (order_id, seller_id, seller, item, mat, n, price, created) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                         (r["id"], u["id"], u["username"], item, mat, n, price, now))
        db.commit()
    if item and u["id"] not in set(botlar.bot_ids()):
        botlar.pz_learn(json.loads(item), price, "teklif")     # botlar oyuncuların verdiği teklifleri görüp piyasayı öğrenir
    send_mail(r["buyer_id"], "pazar", f"Siparişine teklif geldi: {order_label(sp)}", f"{u['username']} siparişin için {fnum(price)} altınlık bir teklif verdi. Pazar › Siparişler › Siparişlerim bölümünden inceleyip onaylayabilirsin.")
    return {"ok": True, "id": cur.lastrowid}


def order_accept(c, authorization):
    u = auth(authorization)
    now = time.time()
    with LOCK:
        o = db.execute("SELECT * FROM order_offers WHERE id = ?", (int(c.id),)).fetchone()
        r = o and db.execute("SELECT * FROM orders WHERE id = ?", (o["order_id"],)).fetchone()
        if not o or not r or r["buyer_id"] != u["id"] or r["status"] != "aktif" or r["expires"] <= now or o["status"] != "bekliyor":
            raise HTTPException(409, "Bu teklif artık geçerli değil")
        if same_owner(o["seller_id"], u["id"]):
            raise HTTPException(403, "Aynı hesaba (ya da aynı cihaza) bağlı karakterler birbirleriyle ticaret yapamaz")
        take(u["id"], gold=o["price"])
        db.execute("UPDATE order_offers SET status = 'kabul' WHERE id = ?", (o["id"],))
        db.commit()
    _order_close(r, "tamam", keep_offer=o["id"])
    if o["item"]:
        botlar.pz_learn(json.loads(o["item"]), o["price"], "kabul")   # onaylanan fiyat: botlar için en güçlü piyasa bilgisi
    fee = max(1, round(o["price"] * MK_FEE))
    nm = of_name(o)
    send_mail(u["id"], "pazar", f"Sipariş tamamlandı: {nm}", f"{o['seller']} oyuncusunun teklifini {fnum(o['price'])} altına onayladın. Ürün ekte.", of_rew(o))
    send_mail(o["seller_id"], "pazar", f"Sipariş satışı: {nm}", f"{u['username']} teklifini onayladı ve {fnum(o['price'])} altın ödedi. %{int(MK_FEE * 100)} komisyon ({fnum(fee)} altın) kesildi.", {"gold": o["price"] - fee})
    return {"ok": True, "price": o["price"]}


def order_reject(c, authorization):
    u = auth(authorization)
    with LOCK:
        o = db.execute("SELECT * FROM order_offers WHERE id = ?", (int(c.id),)).fetchone()
        r = o and db.execute("SELECT * FROM orders WHERE id = ?", (o["order_id"],)).fetchone()
        if not o or not r or r["buyer_id"] != u["id"] or o["status"] != "bekliyor":
            raise HTTPException(409, "Bu teklif artık geçerli değil")
        db.execute("UPDATE order_offers SET status = 'red' WHERE id = ?", (o["id"],))
        db.commit()
    send_mail(o["seller_id"], "pazar", f"Sipariş teklifin reddedildi: {of_name(o)}", f"{r['buyer']} teklifini kabul etmedi. Ürün ekte sana geri gönderildi.", of_rew(o))
    return {"ok": True}


def orders_expire(now):
    rows = q("SELECT * FROM orders WHERE status = 'aktif' AND expires <= ?", (now,))
    for r in rows:
        _order_close(r, "sure")
        send_mail(r["buyer_id"], "pazar", f"Siparişin kapandı: {order_label(json.loads(r['spec']))}", f"Siparişin {OR_DAYS} günlük süresini doldurdu. Onaylanmayan teklifler satıcılarına iade edildi.")
    q("DELETE FROM order_offers WHERE status != 'bekliyor' AND order_id IN (SELECT id FROM orders WHERE status != 'aktif' AND done_ts < ?)", (now - 7 * 86400,), commit=True)
    q("DELETE FROM orders WHERE status != 'aktif' AND done_ts < ?", (now - 7 * 86400,), commit=True)


def pazar_eko_sifirla():
    """Tek seferlik (altın %5 ekonomisi): Pazar'daki tüm aktif ilanlar kapatılır, ürünler satıcılara postayla döner;
    açık siparişler kapatılır, bekleyen teklifler satıcılara döner; botların öğrendiği eski piyasa fiyatları silinir.
    Böylece fiyatlar yeni ekonomide sıfırdan oluşur."""
    key = "mig:pazar_eko1"
    if kv_get(key):
        return 0
    now = time.time()
    with LOCK:
        rows = db.execute("SELECT * FROM market WHERE status = 'aktif'").fetchall()
        for r in rows:
            db.execute("UPDATE market SET status = 'sure' WHERE id = ?", (r["id"],))
        db.execute("DELETE FROM kv WHERE k = 'piyasa'")
        db.commit()
    for r in rows:
        send_mail(r["seller_id"], "pazar", f"İlanın geri geldi: {mk_name(r)}",
                  "Altın artık çok daha değerli: Pazar yeni ekonomiye göre sıfırlandı ve tüm ilanlar kapatıldı. Ürünün ekte; yeni fiyatlarla tekrar satışa koyabilirsin.", mk_rew(r))
    ords = q("SELECT * FROM orders WHERE status = 'aktif'")
    for r in ords:
        _order_close(r, "eko")
    kv_set("eko_ts", now)
    kv_set(key, json.dumps({"ts": now, "ilan": len(rows), "siparis": len(ords)}))
    print("[pazar-eko] %d ilan ve %d sipariş kapatıldı, ürünler postayla iade edildi; piyasa hafızası sıfırlandı" % (len(rows), len(ords)), flush=True)
    yedek.kick()
    return len(rows)


def market_expire(now):
    with LOCK:
        rows = db.execute("SELECT * FROM market WHERE status = 'aktif' AND expires <= ?", (now,)).fetchall()
        for r in rows:
            db.execute("UPDATE market SET status = 'sure' WHERE id = ?", (r["id"],))
        db.commit()
    for r in rows:
        send_mail(r["seller_id"], "pazar", f"İlan süresi doldu: {mk_name(r)}", f"{MK_DAYS} gün içinde satılmayan ürünün ekte sana geri gönderildi.", mk_rew(r))
    q("DELETE FROM market WHERE status != 'aktif' AND COALESCE(sold_ts, expires) < ?", (now - 7 * 86400,), commit=True)


# ======================= turnuva =======================
IST_OFS = 3 * 3600
T_ROUND = int(os.environ.get("TOURN_ROUND_SEC") or 300)
T_MAX = 64


def tourn_starts(now):
    day0 = int((now + IST_OFS) // 86400) * 86400 - IST_OFS
    cands = []
    for d in range(-8, 9):
        base = day0 + d * 86400
        if time.gmtime(base + IST_OFS).tm_wday in (0, 3):
            cands.append(base + 20 * 3600)
    return max(c for c in cands if c <= now), min(c for c in cands if c > now)


def round_name(n):
    return {2: "Final", 4: "Yarı Final", 8: "Çeyrek Final"}.get(n, f"Son {n}")


def make_round(players, start, idx):
    """players: [(uid, name)] sıralı; 2'nin kuvvetine tamamlanır."""
    n = len(players)
    size = 1
    while size < n:
        size *= 2
    byes = size - n
    ms = []
    i = 0
    for k in range(size // 2):
        if k < byes:
            a, b = players[i], None
            i += 1
        else:
            a, b = players[i], players[i + 1]
            i += 2
        ms.append({"a": a[0], "an": a[1], "b": b[0] if b else None, "bn": b[1] if b else None, "w": None})
    return {"name": round_name(size), "start": start + idx * T_ROUND, "end": start + (idx + 1) * T_ROUND, "m": ms, "size": size}


def tourn_reward(L, r):
    return {"gold": max(1, round((300 + L * 45) * (1 + 0.6 * r) * GOLD_K)), "exp": round((400 + L * 70) * (1 + 0.6 * r))}


def tourn_resolve_round(rec, now):
    rd = rec["rounds"][-1]
    ridx = len(rec["rounds"]) - 1
    winners = []
    for m in rd["m"]:
        if m["b"] is None:
            m["w"], m["s"] = m["a"], "Rakipsiz tur atladı"
            winners.append((m["a"], m["an"]))
            continue
        ma, mb = meta_of(m["a"]), meta_of(m["b"])
        if ma and mb and int(ma.get("hp", 0)) > 10 and int(mb.get("hp", 0)) > 10:
            res = sim.duel(sim.player_from_meta(ma), sim.player_from_meta(mb), seed=(rec["start"], ridx, m["a"], m["b"]))
            wa = res["win"]
            m["s"] = f"{res['t']} tur · kalan can %{res['pa'] if wa else res['pb']}"
            try:
                keep = ("c", "sk", "l", "hp", "atk", "def", "crit", "block", "cd", "ls", "sk3", "wp", "au", "kn", "sp", "tt", "rk", "dg", "pn", "rd", "md", "pd", "mc", "hl", "pt", "pb", "pr", "mh", "pp", "ps")
                m["rep"] = store_report("pvp", {"kind": "pvp", "title": f"Turnuva · {rd['name']}", "an": m["an"], "bn": m["bn"],
                                                "a": {k: ma.get(k) for k in keep}, "b": {k: mb.get(k) for k in keep}, "win": bool(wa), "t": res["t"], "s": m["s"]})
            except Exception:
                m["rep"] = None
        else:
            wa = bool(ma) or not mb
            m["s"] = "Rakip savaşa katılamadı"
        wid, wn, lid, ln = (m["a"], m["an"], m["b"], m["bn"]) if wa else (m["b"], m["bn"], m["a"], m["an"])
        m["w"] = wid
        winners.append((wid, wn))
        L = int((meta_of(wid) or {}).get("l", 1))
        rew = tourn_reward(L, ridx)
        rp = m.get("rep")
        send_mail(wid, "turnuva", f"Turnuva · {rd['name']}: Zafer", f"{ln} karşısında kazandın ({m['s']}). Ödüller ekte.", rew, rp)
        if rd["size"] > 2:
            send_mail(lid, "turnuva", f"Turnuva · {rd['name']}: Elendin", f"{wn} karşısında kaybettin ({m['s']}). Bir sonraki turnuvada görüşürüz.", None, rp)
        else:
            send_mail(lid, "turnuva", "Turnuva · Final: İkinci oldun", f"Finalde {wn} karşısında kaybettin. Ödül yok ama onurlu bir mücadeleydi.", None, rp)
    if len(winners) == 1:
        wid, wn = winners[0]
        L = int((meta_of(wid) or {}).get("l", 1))
        send_mail(wid, "turnuva", "Turnuva Şampiyonu: Hükümdar!", "Turnuvayı kazandın ve Hükümdar unvanını aldın. Unvan bir sonraki turnuvaya kadar sende kalır.",
                  {"gold": round((20000 + L * 1500) * GOLD_K), "exp": 20000 + L * 1000})
        kv_set("ruler", {"uid": wid, "n": wn, "start": rec["start"]})
        sys_chat("dunya", f"{wn} turnuvayı kazandı ve Hükümdar unvanını aldı")
        rec["status"], rec["champ"] = "bitti", wn
    else:
        rec["rounds"].append(make_round(winners, rec["start"], ridx + 1))
        sys_chat("dunya", f"Turnuva: {rec['rounds'][-1]['name']} başladı")


def tourn_tick(now=None):
    now = now or time.time()
    T, N = tourn_starts(now)
    key = f"tn:{T}"
    rec = kv_get(key)
    if rec is None and now - T < 6 * 3600:
        regs = q("SELECT r.user_id, u.username FROM tourn_reg r JOIN users u ON u.id = r.user_id WHERE r.start = ? ORDER BY r.ts", (T,))
        pl = [(r["user_id"], r["username"]) for r in regs]
        pl = [p for p in pl if (meta_of(p[0]) or {}).get("hp")]
        if len(pl) < 2:
            rec = {"start": T, "status": "iptal", "rounds": []}
            for p in pl:
                send_mail(p[0], "turnuva", "Turnuva iptal edildi", "Yeterli oyuncu kayıt olmadığı için turnuva yapılamadı. Bir sonraki turnuvada görüşürüz.")
            sys_chat("dunya", "Turnuva yeterli katılımcı olmadığı için iptal edildi")
        else:
            R.shuffle(pl)
            rec = {"start": T, "status": "surer", "rounds": [make_round(pl, T, 0)], "n": len(pl)}
            kv_set("ruler", None)
            sys_chat("dunya", f"Turnuva başladı: {len(pl)} oyuncu, ilk tur {rec['rounds'][0]['name']}")
        kv_set(key, rec)
    elif rec is None:
        kv_set(key, {"start": T, "status": "iptal", "rounds": []})
        return
    if rec and rec["status"] == "surer":
        changed = False
        while rec["status"] == "surer" and now >= rec["rounds"][-1]["end"]:
            tourn_resolve_round(rec, now)
            changed = True
        if changed:
            kv_set(key, rec)
    q("DELETE FROM tourn_reg WHERE start < ?", (T - 14 * 86400,), commit=True)


def tourn_info(authorization):
    u = auth(authorization)
    now = time.time()
    T, N = tourn_starts(now)
    rec = kv_get(f"tn:{T}")
    regs = q("SELECT u.username, r.user_id FROM tourn_reg r JOIN users u ON u.id = r.user_id WHERE r.start = ? ORDER BY r.ts", (N,))
    out = {"now": now, "next": N, "count": len(regs), "names": [r["username"] for r in regs][:24],
           "joined": any(r["user_id"] == u["id"] for r in regs), "ruler": (kv_get("ruler") or {}).get("n"), "round_sec": T_ROUND, "cur": None}
    if rec and rec["status"] in ("surer", "bitti") and (rec["status"] == "surer" or now - rec["rounds"][-1]["end"] < 6 * 3600):
        out["cur"] = {"start": rec["start"], "status": rec["status"], "champ": rec.get("champ"), "rounds": [
            {"name": r["name"], "start": r["start"], "end": r["end"], "m": [[m["an"], m["bn"], 0 if m["w"] is None else 1 if m["w"] == m["a"] else 2, m.get("s", "")] for m in r["m"]]} for r in rec["rounds"]]}
    return out


def tourn_join(authorization):
    u = auth(authorization)
    now = time.time()
    T, N = tourn_starts(now)
    if not (json.loads(u["meta"] or "{}").get("hp")):
        raise HTTPException(400, "Önce oyuna girip kahramanını kaydetmelisin")
    if int(json.loads(u["meta"] or "{}").get("l", 1)) < 10:
        raise HTTPException(400, "Turnuvaya kayıt için en az 10. seviye gerekir")
    with LOCK:
        n = db.execute("SELECT COUNT(*) n FROM tourn_reg WHERE start = ?", (N,)).fetchone()["n"]
        if n >= T_MAX:
            raise HTTPException(400, "Turnuva dolu")
        db.execute("INSERT OR IGNORE INTO tourn_reg (start, user_id, ts) VALUES (?, ?, ?)", (N, u["id"], now))
        db.commit()
    return tourn_info(authorization)


def tourn_leave(authorization):
    u = auth(authorization)
    T, N = tourn_starts(time.time())
    q("DELETE FROM tourn_reg WHERE start = ? AND user_id = ?", (N, u["id"]), commit=True)
    return tourn_info(authorization)


# ======================= Ejder Yumurtası Avı (5 günlük etkinlik) =======================
# Kasabada her oyuncu için 2 saatte bir yeni ejder yumurtası belirir (en fazla 3 birikir). Toplanan yumurta nadirliğine göre puan verir.
# Puan: sıralama (toplam kazanılan) + Takas Dükkânı (harcanabilir bakiye). Botlar da toplar ve sıralamada yer alır.
# Etkinlik bu sürümün sunucuda ilk açıldığı an başlar (kv "yum_ev"), 5 gün sürer; bitince dükkân da kapanır.
YUM_ID, YUM_GUN, YUM_INT, YUM_CAP = "yumurta1", 5, 2 * 3600, 3
YUM_RAR = [("siradan", "Taş Yumurta", 60, 1), ("nadir", "Zümrüt Yumurta", 28, 3), ("efsane", "Safir Yumurta", 10, 8), ("altin", "Altın Ejder Yumurtası", 2, 20)]
YUM_SHOP = {   # id: (ad, ödül, fiyat (puan), etkinlik boyunca alım sınırı)
    "gt1": ("Güçlendirme Taşı I ×3", {"mats": {"gt1": 3}}, 4, 30),
    "gt2": ("Güçlendirme Taşı II", {"mats": {"gt2": 1}}, 6, 20),
    "gt3": ("Güçlendirme Taşı III", {"mats": {"gt3": 1}}, 22, 6),
    "gt4": ("Güçlendirme Taşı IV", {"mats": {"gt4": 1}}, 80, 2),
    "kp": ("Kanat Parçası ×5", {"mats": {"kp": 5}}, 6, 20),
    "kr": ("Kanat Ruhu (kanat evrim malzemesi)", {"mats": {"kr": 1}}, 120, 1),
    "ptoz": ("Peri Tozu ×20", {"mats": {"ptoz": 20}}, 5, 30),
}
YUM_ODUL = [(1, 1, 1100), (2, 2, 800), (3, 3, 700), (4, 5, 600), (6, 10, 500), (11, 25, 300), (26, 50, 200), (51, 100, 100)]


def yum_ev():
    e = kv_get("yum_ev")
    if not e:
        st = time.time()
        e = {"id": YUM_ID, "start": st, "end": st + YUM_GUN * 86400}
        kv_set("yum_ev", e)
        sys_chat("dunya", "🥚 Ejder Yumurtası Avı başladı! Kasabada saklanan ejder yumurtalarını topla, puanları ödüllere takas et. 5 gün sürecek.")
        bots = set(int(x) for x in (kv_get("bots") or []))
        od = " · ".join(("%d." % a if a == b else "%d–%d." % (a, b)) + " %s elmas" % fnum(g) for a, b, g in YUM_ODUL)
        body = ("Ejder Yumurtası Avı başladı! 5 gün boyunca kasabada her 2 saatte bir yeni bir ejder yumurtası belirir (en fazla 3 birikir). "
                "Yumurtalara dokunup topla: Taş, Zümrüt, Safir ve nadir Altın Ejder Yumurtaları farklı puanlar verir.\n\n"
                "Puanlarını Takas Dükkânı'nda Güçlendirme Taşları, Kanat Parçası, Kanat Ruhu ve Peri Tozu ile değiştirebilirsin. "
                "Topladığın toplam puan sıralamada yerini belirler; harcamak sıralamanı düşürmez. Etkinlik 5 günün sonunda sona erer ve dükkân kapanır; puanlarını bitmeden harca.\n\n"
                "Sıralama ödülleri: " + od + ".\n\nEtkinliğe Kasaba → Şehir → Ejder Yumurtası Avı'ndan ulaşabilirsin. İyi avlar!")
        n = 0
        for r in q("SELECT id FROM users"):
            if r["id"] not in bots:
                send_mail(r["id"], "etkinlik", "🥚 Ejder Yumurtası Avı başladı!", body)
                n += 1
        print("[yumurta] etkinlik başladı, %d oyuncuya duyuru postası gönderildi" % n, flush=True)
    return e


def yum_get(uid, now=None):
    now = now or time.time()
    e = yum_ev()
    st = kv_get("yum:%d" % uid) or {"a": 1, "t": max(e["start"], min(now, e["end"])), "p": 0, "tot": 0, "n": 0, "b": {}}
    if e["start"] <= now:
        lim = min(now, e["end"])
        while st["a"] < YUM_CAP and lim - st["t"] >= YUM_INT:
            st["a"] += 1
            st["t"] += YUM_INT
        if st["a"] >= YUM_CAP:
            st["t"] = lim
    return st


def yum_topla_uid(uid, name=None):
    now = time.time()
    e = yum_ev()
    if not (e["start"] <= now < e["end"]):
        raise HTTPException(400, "Etkinlik şu an açık değil")
    with LOCK:
        st = yum_get(uid, now)
        if st["a"] <= 0:
            raise HTTPException(400, "Şu an toplanacak yumurta yok, bir sonrakini bekle")
        x = random.random() * 100
        for rid, nm, ch, pt in YUM_RAR:
            x -= ch
            if x < 0:
                break
        st["a"] -= 1
        st["p"] += pt
        st["tot"] += pt
        st["n"] += 1
        if name:
            st["nm"] = name
        kv_set("yum:%d" % uid, st)
    return {"r": rid, "name": nm, "pt": pt, "me": st}


def yum_top(limit=100):
    rows = q("SELECT k, v FROM kv WHERE k LIKE 'yum:%'")
    lst = []
    for r in rows:
        try:
            uid = int(r["k"].split(":")[1])
            v = json.loads(r["v"])
            if v.get("tot", 0) > 0:
                lst.append((v["tot"], -v.get("n", 0), uid, v.get("nm")))
        except Exception:
            continue
    lst.sort(reverse=True)
    out = []
    for i, (tot, nn, uid, nm) in enumerate(lst[:limit] if limit else lst):
        if not nm:
            u = q("SELECT username FROM users WHERE id = ?", (uid,), one=True)
            nm = u["username"] if u else "?"
        out.append({"r": i + 1, "uid": uid, "n": nm, "p": tot, "y": -nn})
    return out


def yum_info(authorization):
    u = auth(authorization)
    e = yum_ev()
    now = time.time()
    st = yum_get(u["id"], now)
    top = yum_top(0)
    my = next((t["r"] for t in top if t["uid"] == u["id"]), None)
    nxt = st["t"] + YUM_INT if st["a"] < YUM_CAP and now < e["end"] else None
    return {"now": now, "start": e["start"], "end": e["end"], "shop_end": e["end"], "me": {**st, "next": nxt, "rank": my},
            "top": [{k: t[k] for k in ("r", "n", "p", "y")} for t in top[:100]], "count": len(top),
            "shop": [{"id": k, "n": v[0], "rew": v[1], "price": v[2], "lim": v[3]} for k, v in YUM_SHOP.items()],
            "rar": [{"id": r[0], "n": r[1], "ch": r[2], "pt": r[3]} for r in YUM_RAR], "odul": YUM_ODUL}


def yum_topla(authorization):
    u = auth(authorization)
    return yum_topla_uid(u["id"], u["username"])


def yum_al(c, authorization):
    u = auth(authorization)
    it = YUM_SHOP.get(str(c.id))
    if not it:
        raise HTTPException(404, "Ürün bulunamadı")
    e = yum_ev()
    if time.time() > e["end"]:
        raise HTTPException(400, "Takas dükkânı kapandı")
    with LOCK:
        st = yum_get(u["id"])
        b = st.setdefault("b", {})
        if b.get(c.id, 0) >= it[3]:
            raise HTTPException(400, "Bu ürünün alım sınırına ulaştın")
        if st["p"] < it[2]:
            raise HTTPException(400, "Yetersiz etkinlik puanı")
        st["p"] -= it[2]
        b[c.id] = b.get(c.id, 0) + 1
        kv_set("yum:%d" % u["id"], st)
    grant_add(u["id"], it[1])
    return {"ok": True, "rew": it[1], "me": st}


def yum_tick(now):
    """Botlar yumurta toplar; etkinlik bitince sıralama ödülleri bir kez postayla dağıtılır."""
    e = kv_get("yum_ev")
    if not e:
        return
    if e["start"] <= now < e["end"]:
        last = kv_get("yum_bot_t") or 0
        if now - last >= 600:
            kv_set("yum_bot_t", now)
            try:
                bots = botlar.bot_ids()
            except Exception:
                bots = []
            for bid in bots:
                act = 0.02 + (bid * 2654435761 % 1000) / 1000 * 0.2      # her botun kendi aktiflik düzeyi
                if random.random() < act:
                    for _ in range(YUM_CAP):
                        try:
                            yum_topla_uid(bid)
                        except HTTPException:
                            break
    elif now >= e["end"] and not kv_get("yum_odul"):
        kv_set("yum_odul", {"ts": now})
        bots = set(int(x) for x in (kv_get("bots") or []))
        n = 0
        for t in yum_top(100):
            gem = next((g for a, b, g in YUM_ODUL if a <= t["r"] <= b), 0)
            if gem and t["uid"] not in bots:
                send_mail(t["uid"], "shop", f"🥚 Ejder Yumurtası Avı · {t['r']}. sıra",
                          f"Tebrikler! Ejder Yumurtası Avı'nı {fnum(t['p'])} puanla {t['r']}. sırada bitirdin. Sıralama ödülün ekte. Takas dükkânı 24 saat daha açık.", {"gems": gem})
                n += 1
        sys_chat("dunya", "🥚 Ejder Yumurtası Avı sona erdi! Sıralama ödülleri postayla gönderildi.")
        print("[yumurta] sıralama ödülleri gönderildi: %d oyuncu" % n, flush=True)


def scheduler():
    while True:
        try:
            now = time.time()
            wb_tick()
            q("DELETE FROM wb_reg WHERE gen < ?", (now - 3 * 86400,), commit=True)
            dg_tick()
            market_expire(now)
            orders_expire(now)
            tourn_tick(now)
            war_tick(now)
            kw_tick(now)
            denetim_tick(now)
            arena_hafta_tick(now)
            yum_tick(now)
            live_tick(now)
            kz_tick(now)
            for r in q("SELECT * FROM raids WHERE status = 'kayit' AND end_ts <= ? AND end_ts > ?", (now + LIVE_PRE, now)):
                raid_pre(r)
            for r in q("SELECT * FROM raids WHERE status = 'kayit' AND end_ts <= ?", (now,)):
                raid_run(r)
            q("DELETE FROM reports WHERE ts < ? AND id NOT IN (SELECT rep FROM mail WHERE rep IS NOT NULL) AND NOT (kind = 'arena' AND ts > ?)", (now - 86400, now - 8 * 86400), commit=True)
        except Exception as e:  # noqa
            print("SCHED ERR", repr(e), flush=True)
        time.sleep(2)


# ======================= GM / profil / özel sohbet =======================
GM_OWNER = "umay"
GM_OWNER_LOGINS = ("aykut1994",)     # ana yönetici hesabı GİRİŞ adıyla tanınır (kahraman adıyla asla)
GM_OWNER_LEGACY = ("umay",)          # eski kayıt: bu adlar yalnızca güvenlik geçişinde, bugünden önce açılmış hesaplar için sabitlenir
GM_MAX = 5
db.executescript("""
CREATE TABLE IF NOT EXISTS sanc (user_id INTEGER NOT NULL, kind TEXT NOT NULL, until REAL NOT NULL, by TEXT, ts REAL NOT NULL, PRIMARY KEY (user_id, kind));
CREATE TABLE IF NOT EXISTS dm (id INTEGER PRIMARY KEY AUTOINCREMENT, a INTEGER NOT NULL, b INTEGER NOT NULL, ts REAL NOT NULL, text TEXT NOT NULL, read INTEGER NOT NULL DEFAULT 0);
CREATE INDEX IF NOT EXISTS dm_ab ON dm(a, b, id);
CREATE TABLE IF NOT EXISTS gm_log (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL NOT NULL, by_id INTEGER, by_name TEXT, act TEXT, target TEXT, data TEXT);
""")
FOREVER = 9e12
GUVENLIK_T0 = 1798750800.0   # 2027-01-01 00:00 TSİ


# ---- hesap ve karakter yuvaları ----
BOOT_TS = time.time()
CHAR_MAX = 4
try:
    db.execute("ALTER TABLE users ADD COLUMN acc INTEGER")
    db.commit()
except Exception:
    pass
db.executescript("""
CREATE INDEX IF NOT EXISTS users_acc ON users(acc);
CREATE TABLE IF NOT EXISTS item_gone (user_id INTEGER NOT NULL, item_id TEXT NOT NULL, ts REAL NOT NULL, PRIMARY KEY (user_id, item_id));
""")


def acc_id(u):
    try:
        return int(u["acc"] or u["id"])
    except (IndexError, KeyError):
        r = q("SELECT acc FROM users WHERE id = ?", (u["id"],), one=True)
        return int((r and r["acc"]) or u["id"])


def acc_chars(acc):
    return [r["id"] for r in q("SELECT id FROM users WHERE id = ? OR acc = ? ORDER BY id", (acc, acc))]


def same_owner(a, b):
    """İki karakter aynı hesaba ya da aynı cihaza bağlıysa True."""
    if a == b:
        return True
    ra = q("SELECT id, acc FROM users WHERE id = ?", (a,), one=True)
    rb = q("SELECT id, acc FROM users WHERE id = ?", (b,), one=True)
    if ra and rb and int(ra["acc"] or ra["id"]) == int(rb["acc"] or rb["id"]):
        return True
    return bool(q("SELECT 1 FROM user_net x JOIN user_net y ON x.kind = 'dev' AND y.kind = 'dev' AND x.val = y.val WHERE x.user_id = ? AND y.user_id = ? LIMIT 1", (a, b), one=True))


def chars_of(acc):
    out = []
    for r in q("SELECT u.id, u.username, u.last_seen, s.state FROM users u LEFT JOIN saves s ON s.user_id = u.id WHERE u.id = ? OR u.acc = ? ORDER BY u.id", (acc, acc)):
        try:
            st = json.loads(r["state"]) if r["state"] else {}
        except Exception:
            st = {}
        out.append({"id": r["id"], "n": "" if str(r["username"]).startswith("~") or not st.get("cls") else r["username"],
                    "c": st.get("cls") or "", "l": int(st.get("level") or 1), "seen": r["last_seen"], "ban": bool(sanc_left(r["id"], "ban"))})
    return out


def chars_list(authorization):
    u = auth(authorization)
    return {"chars": chars_of(acc_id(u)), "me": u["id"], "max": CHAR_MAX}


def chars_new(authorization):
    """Aynı hesapta yeni karakter yuvası açar (en çok 4). Yeni karakter ayrı kahramandır; ticaret ve hediye yapamazlar."""
    u = auth(authorization)
    acc = acc_id(u)
    m = q("SELECT * FROM users WHERE id = ?", (acc,), one=True)
    with LOCK:
        if len(acc_chars(acc)) >= CHAR_MAX:
            raise HTTPException(400, f"Bir hesapta en fazla {CHAR_MAX} karakter olabilir")
        for r in q("SELECT id FROM users WHERE id = ? OR acc = ?", (acc, acc)):
            sv = q("SELECT state FROM saves WHERE user_id = ?", (r["id"],), one=True)
            try:
                if not (sv and json.loads(sv["state"]).get("cls")):
                    raise HTTPException(400, "Önce yarım kalan karakterini oluşturmalısın")
            except HTTPException:
                raise
            except Exception:
                pass
        now = time.time()
        cur = db.execute("INSERT INTO users (username, login, pass_hash, salt, created, last_seen, acc) VALUES (?, NULL, ?, ?, ?, ?, ?)",
                         ("~" + secrets.token_hex(6), m["pass_hash"], m["salt"], now, now, acc))
        nid = cur.lastrowid
        db.commit()
    kv_set("lastchar:%d" % acc, nid)
    try:
        net_note(nid)
    except Exception:
        pass
    return {"token": new_session(nid), "username": "", "state": None, "rev": 0, "chars": chars_of(acc)}


def chars_pick(c, authorization):
    u = auth(authorization)
    acc = acc_id(u)
    try:
        tid = int(c.id)
    except (TypeError, ValueError):
        raise HTTPException(400, "Geçersiz karakter")
    if tid not in acc_chars(acc):
        raise HTTPException(403, "Bu karakter senin hesabına ait değil")
    row = q("SELECT * FROM users WHERE id = ?", (tid,), one=True)
    r = login_row(row)
    kv_set("lastchar:%d" % acc, tid)
    r["chars"] = chars_of(acc)
    return r


def gone_strip(uid, st):
    """Sunucunun bu karakterden düştüğü (pazara/siparişe konan) eşyalar eski bir kayıtla geri getirilemez."""
    try:
        ids = set()
        for k in ("bag", "store"):
            for x in st.get(k) or []:
                if isinstance(x, dict):
                    ids.add(str(x.get("id")))
        for x in (st.get("eq") or {}).values():
            if isinstance(x, dict):
                ids.add(str(x.get("id")))
        if not ids:
            return
        gone = {r["item_id"] for r in q("SELECT item_id FROM item_gone WHERE user_id = ?", (uid,))} & ids
        if not gone:
            return
        for k in ("bag", "store"):
            if isinstance(st.get(k), list):
                st[k] = [x for x in st[k] if not (isinstance(x, dict) and str(x.get("id")) in gone)]
        if isinstance(st.get("eq"), dict):
            for sl, x in list(st["eq"].items()):
                if isinstance(x, dict) and str(x.get("id")) in gone:
                    st["eq"][sl] = None
        q("INSERT INTO flags (user_id, ts, what) VALUES (?, ?, ?)", (uid, time.time(), "kopya eşya ayıklandı: %d" % len(gone)), commit=True)
        print("[kopya] kullanıcı %s: %d kopya eşya kayıttan çıkarıldı" % (uid, len(gone)), flush=True)
    except Exception as e:  # noqa
        print("[kopya-hata]", repr(e), flush=True)


# ---- cihaz / bağlantı yasağı ----
import threading as _th
REQ = _th.local()
db.executescript("""
CREATE TABLE IF NOT EXISTS user_net (user_id INTEGER NOT NULL, kind TEXT NOT NULL, val TEXT NOT NULL, ts REAL NOT NULL, PRIMARY KEY (user_id, kind, val));
CREATE TABLE IF NOT EXISTS hwban (kind TEXT NOT NULL, val TEXT NOT NULL, user_id INTEGER, ts REAL NOT NULL, why TEXT, PRIMARY KEY (kind, val));
""")
HWBAN_HEDEF = ("lucky",)   # 2027-01-01 olayı: bu hesap(lar) kalıcı banlı, kullandığı her cihaz ve bağlantı da yasaklanır
_HW_CACHE = {"t": 0, "set": set()}


OTM_IZIN = os.environ.get("OTM_IZIN") == "1"   # yalnızca test ortamı
OTM_SAY = {}


def istemci_red(h):
    """Oyun yalnızca kendi istemcisinden oynanır: otomasyon araçları (Selenium, Puppeteer, Playwright, başsız tarayıcı) ve
    tarayıcı dışı programlar (betik, bot) reddedilir."""
    if OTM_IZIN:
        return None
    dev = (h.get("X-Cihaz") or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{16,64}", dev):
        return "Oyun güncellendi. Lütfen sayfayı yenile."
    otm = (h.get("X-Otm") or "").strip()
    ua = (h.get("User-Agent") or "")
    if otm != "0" or re.search(r"HeadlessChrome|PhantomJS|Selenium|puppeteer|playwright|python-requests|curl/|Wget|okhttp|Go-http|node-fetch|axios", ua, re.I):
        k = REQ.ip or dev
        OTM_SAY[k] = OTM_SAY.get(k, 0) + 1
        if OTM_SAY[k] in (1, 50):
            print("[otomasyon] reddedildi: ip=%s cihaz=%s otm=%r ua=%s" % (REQ.ip, dev[:10], otm[:20], ua[:80]), flush=True)
        return "Otomasyon ya da yardımcı program algılandı. Oyun yalnızca tarayıcıdan, ek program olmadan oynanabilir."
    return None


def req_ip():
    return getattr(REQ, "ip", "") or ""


def req_dev():
    d = getattr(REQ, "dev", "") or ""
    return d if re.fullmatch(r"[A-Za-z0-9_-]{16,64}", d) else ""


def hw_set():
    if time.time() - _HW_CACHE["t"] > 20:
        _HW_CACHE["set"] = {(r["kind"], r["val"]) for r in q("SELECT kind, val FROM hwban")}
        _HW_CACHE["t"] = time.time()
    return _HW_CACHE["set"]


def hw_blocked():
    s_ = hw_set()
    ip, dv = req_ip(), req_dev()
    return bool((ip and ("ip", ip) in s_) or (dv and ("dev", dv) in s_))


def net_note(uid):
    """Oyuncunun kullandığı bağlantı (IP) ve cihaz kimliği kaydedilir (yasak için)."""
    now = time.time()
    for k, v in (("ip", req_ip()), ("dev", req_dev())):
        if v:
            q("INSERT INTO user_net (user_id, kind, val, ts) VALUES (?, ?, ?, ?) ON CONFLICT(user_id, kind, val) DO UPDATE SET ts = excluded.ts", (uid, k, v, now), commit=True)


def hw_ban_user(uid, why="hesap"):
    """Kullanıcının bilinen bütün cihaz ve bağlantılarını kalıcı yasaklar."""
    now, n = time.time(), 0
    for r in q("SELECT kind, val FROM user_net WHERE user_id = ?", (uid,)):
        q("INSERT OR IGNORE INTO hwban (kind, val, user_id, ts, why) VALUES (?, ?, ?, ?, ?)", (r["kind"], r["val"], uid, now, why), commit=True)
        n += 1
    _HW_CACHE["t"] = 0
    return n


def hw_hedef(uid):
    ids = kv_get("hw_hedef_ids") or []
    return int(uid) in {int(x) for x in ids}


def hw_yakala(uid):
    """Yasaklı hedef hesap bir istek gönderdiyse o anki cihaz ve bağlantı da yasaklanır."""
    try:
        net_note(uid)
        hw_ban_user(uid, "hedef")
    except Exception as e:  # noqa
        print("[hwban]", repr(e), flush=True)


def hw_gecis():
    """Tek seferlik: HWBAN_HEDEF hesapları kalıcı banlanır, hedef listesine alınır ve oturumları kapanır."""
    ids = []
    for n in HWBAN_HEDEF:
        for r in q("SELECT id, username, login, created FROM users WHERE username = ? COLLATE NOCASE OR login = ? COLLATE NOCASE", (n, n)):
            ids.append(r["id"])
            if sanc_left(r["id"], "ban") > 86400 * 3650:
                continue
            q("INSERT INTO sanc (user_id, kind, until, by, ts) VALUES (?, 'ban', ?, 'sistem', ?) ON CONFLICT(user_id, kind) DO UPDATE SET until = excluded.until, by = excluded.by, ts = excluded.ts", (r["id"], FOREVER, time.time()), commit=True)
            print("[hwban] hedef hesap: id=%s kahraman=%s giris=%s" % (r["id"], r["username"], r["login"]), flush=True)
    kv_set("hw_hedef_ids", sorted(set((kv_get("hw_hedef_ids") or []) + ids)))
    kv_set("hwban:2027-01-01", {"ts": time.time(), "ids": ids})


def gm_log(u, act, target="", data=None):
    try:
        q("INSERT INTO gm_log (ts, by_id, by_name, act, target, data) VALUES (?, ?, ?, ?, ?, ?)",
          (time.time(), u["id"] if u else None, u["username"] if u else "", act, str(target)[:40], json.dumps(data, ensure_ascii=False)[:2000] if data is not None else None), commit=True)
    except Exception as e:  # noqa
        print("[gm_log]", repr(e), flush=True)


def _owner_ids():
    ids = kv_get("gm_owner_ids")
    if isinstance(ids, list) and ids:
        return {int(x) for x in ids}
    # henüz sabitlenmediyse yalnızca giriş adı eşleşen en eski hesap
    ph = ",".join("?" * len(GM_OWNER_LOGINS))
    r = q(f"SELECT id FROM users WHERE login IN ({ph}) COLLATE NOCASE ORDER BY id LIMIT 1", GM_OWNER_LOGINS, one=True)
    return {r["id"]} if r else set()


def _gm_ids():
    return {int(x) for x in (kv_get("gm_ids") or []) if str(x).lstrip("-").isdigit()}


def _owner_usernames():
    ids = list(_owner_ids())
    if not ids:
        return []
    return [str(r["username"]).lower() for r in q(f"SELECT username FROM users WHERE id IN ({','.join('?' * len(ids))})", ids)]


def gm_names():
    owners = _owner_usernames()
    ids = [i for i in _gm_ids() if i not in _owner_ids()]
    rest = [str(r["username"]).lower() for r in q(f"SELECT username FROM users WHERE id IN ({','.join('?' * len(ids))})", ids)] if ids else []
    return owners + [x for x in rest if x not in owners]


def is_gm(name):
    return str(name or "").lower() in gm_names()


def _row_id(u):
    """Satırda id yoksa (yalnızca ad/meta seçilmiş sorgular) kahraman adından bulunur."""
    try:
        return int(u["id"])
    except (IndexError, KeyError, TypeError):
        try:
            n = u["username"] if not isinstance(u, str) else u
        except (IndexError, KeyError, TypeError):
            return -1
        r = q("SELECT id FROM users WHERE username = ?", (n,), one=True)
        return int(r["id"]) if r else -1


def is_gm_owner_user(u):
    return bool(u) and _row_id(u) in _owner_ids()


def is_gm_user(u):
    if not u:
        return False
    i = _row_id(u)
    return i in _owner_ids() or i in _gm_ids()


def guvenlik_gecisi():
    """Tek seferlik (2027-01-01 GM hesabı olayı): yönetici hesaplarını kimlik numarasıyla sabitler, diğer GM yetkilerini
    sıfırlar, tüm GM oturumlarını kapatır ve bugün GM hesaplarından gönderilen hediyeleri geri alır."""
    key = "guvenlik:2027-01-01-gm"
    if kv_get(key):
        return
    # 1) yöneticiler
    ph = ",".join("?" * len(GM_OWNER_LOGINS))
    own = [r["id"] for r in q(f"SELECT id FROM users WHERE login IN ({ph}) COLLATE NOCASE ORDER BY id LIMIT 1", GM_OWNER_LOGINS)]
    for n in GM_OWNER_LEGACY:
        r = q("SELECT id, created FROM users WHERE (username = ? COLLATE NOCASE OR login = ? COLLATE NOCASE) AND created < ? ORDER BY id LIMIT 1", (n, n, GUVENLIK_T0), one=True)
        if r and r["id"] not in own:
            own.append(r["id"])
    eski_gm = kv_get("gms_eski_yedek") or kv_get("gms") or []
    kv_set("gm_owner_ids", own)
    kv_set("gm_ids", [])
    kv_set("gms_eski_yedek", eski_gm)
    kv_set("gms", [])
    # 2) eski GM adlarına sahip tüm hesapların oturumları kapatılır
    hedef = set(own)
    for n in eski_gm + list(GM_OWNER_LEGACY) + list(GM_OWNER_LOGINS):
        for r in q("SELECT id FROM users WHERE username = ? COLLATE NOCASE OR login = ? COLLATE NOCASE", (str(n), str(n))):
            hedef.add(r["id"])
    for uid in hedef:
        sess_kill(uid)
    rap = {"yoneticiler": [(r["id"], r["username"], r["login"]) for r in q(f"SELECT id, username, login FROM users WHERE id IN ({','.join('?' * len(own)) or 'NULL'})", own)] if own else [],
           "eski_gm": eski_gm, "oturumu_kapanan": len(hedef)}
    # 3) GM hediyelerini geri al
    rap["hediye"] = gm_hediye_geri_al()
    kv_set(key, {"ts": time.time(), **{k: v for k, v in rap.items() if k != "hediye"}, "hediye_ozet": rap["hediye"].get("ozet")})
    kv_set("guvenlik_rapor", rap)
    print("[guvenlik] GM güvenlik geçişi tamam:", json.dumps({k: v for k, v in rap.items() if k != "hediye"}, ensure_ascii=False), flush=True)
    print("[guvenlik] geri alınan hediyeler:", json.dumps(rap["hediye"].get("ozet"), ensure_ascii=False), flush=True)


def _mesru_basliklar():
    out = set()
    try:
        import guncelleme

        def yur(x):
            if isinstance(x, dict):
                t = x.get("title")
                isinstance(t, str) and out.add(t)
                for v in x.values():
                    yur(v)
            elif isinstance(x, (list, tuple)):
                for v in x:
                    yur(v)
        for k in dir(guncelleme):
            if not k.startswith("_"):
                yur(getattr(guncelleme, k))
    except Exception:
        pass
    out.update({"Kostüm iadesi", "Kanat iadesi", "🎁 Noel Hediye Paketin"})
    try:
        out.add(ONARIM_BASLIK)
    except Exception:
        pass
    return out


def gm_hediye_geri_al(t0=GUVENLIK_T0):
    """t0'dan sonra GM panelinden gönderilmiş (kind='guncelleme', resmî güncelleme başlıkları dışındaki) tüm hediye postalarını
    siler. Alınmış olanların elmas/altın/malzemesi oyuncunun sunucudaki kaydından düşülür (en az 0) ve oyuncu yeniden yüklenir."""
    mesru = _mesru_basliklar()
    rows = [r for r in q("SELECT id, user_id, ts, title, rew, claimed FROM mail WHERE kind = 'guncelleme' AND ts >= ? AND rew IS NOT NULL", (t0,))
            if r["title"] not in mesru]
    if not rows:
        return {"ozet": {"posta": 0}}
    gruplar = {}
    for r in rows:
        g = gruplar.setdefault("%s|%s" % (int(r["ts"]), r["title"]), {"ts": r["ts"], "title": r["title"], "n": 0, "alinan": 0, "rew": r["rew"]})
        g["n"] += 1
        g["alinan"] += 1 if r["claimed"] else 0
    dus = {}
    for r in rows:
        if not r["claimed"]:
            continue
        try:
            rew = json.loads(r["rew"])
        except Exception:
            continue
        d = dus.setdefault(r["user_id"], {"gold": 0, "gems": 0, "mats": {}})
        for k in ("gold", "gems"):
            d[k] += int(rew.get(k) or 0)
        for k in ("sus", "toz"):
            if rew.get(k):
                d["mats"][k] = d["mats"].get(k, 0) + int(rew.get(k) or 0)
        for k, v in (rew.get("mats") or {}).items():
            d["mats"][k] = d["mats"].get(k, 0) + int(v or 0)
    duzelen = 0
    with LOCK:
        for uid, d in dus.items():
            sv = db.execute("SELECT state, rev FROM saves WHERE user_id = ?", (uid,)).fetchone()
            g = json.loads((db.execute("SELECT v FROM kv WHERE k = ?", ("grant:%d" % uid,)).fetchone() or ['"{}"'])[0] or '"{}"')
            if isinstance(g, str):
                g = json.loads(g or "{}")
            if not isinstance(g, dict):
                g = {}
            for k in ("gold", "gems"):
                if g.get(k):
                    g[k] = max(0, int(g[k]) - d[k])
            for k, v in d["mats"].items():
                if (g.get("mats") or {}).get(k):
                    g["mats"][k] = max(0, int(g["mats"][k]) - v)
            db.execute("INSERT OR REPLACE INTO kv (k, v) VALUES (?, ?)", ("grant:%d" % uid, json.dumps(json.dumps(g))))
            if not sv:
                continue
            try:
                st = json.loads(sv["state"])
            except Exception:
                continue
            for k in ("gold", "gems"):
                if d[k] and isinstance(st.get(k), (int, float)):
                    st[k] = max(0, int(st[k]) - d[k])
            m = st.get("mats") if isinstance(st.get("mats"), dict) else None
            if m is not None:
                for k, v in d["mats"].items():
                    if isinstance(m.get(k), (int, float)):
                        m[k] = max(0, int(m[k]) - v)
            db.execute("UPDATE saves SET state = ?, rev = ?, updated = ? WHERE user_id = ?", (json.dumps(st, ensure_ascii=False), sv["rev"] + 1, time.time(), uid))
            duzelen += 1
        ids = [r["id"] for r in rows]
        for i in range(0, len(ids), 500):
            ch = ids[i:i + 500]
            db.execute(f"DELETE FROM mail WHERE id IN ({','.join('?' * len(ch))})", ch)
        db.commit()
    for uid in dus:
        sess_kill(uid)
    return {"ozet": {"posta": len(rows), "alinmis": sum(1 for r in rows if r["claimed"]), "kaydi_duzeltilen": duzelen,
                     "gruplar": sorted(({"t": time.strftime("%H:%M:%S", time.gmtime(g["ts"] + 3 * 3600)), "baslik": g["title"][:60], "posta": g["n"], "alinan": g["alinan"], "odul": g["rew"][:160]} for g in gruplar.values()), key=lambda x: x["t"])}}


def sess_kill(uid):
    """Kullanıcının tüm açık oturumlarını kapatır (imzalı oturum anahtarları da geçersiz olur)."""
    m = kv_get("sess_min") or {}
    m[str(int(uid))] = time.time()
    kv_set("sess_min", m)
    for _r in q("SELECT token FROM sessions WHERE user_id = ?", (uid,)) or []:
        q("INSERT OR IGNORE INTO sess_rev (token, ts) VALUES (?, ?)", (_r["token"], time.time()))
    q("DELETE FROM sessions WHERE user_id = ?", (uid,), commit=True)


def sanc_left(uid, kind):
    r = q("SELECT until FROM sanc WHERE user_id = ? AND kind = ?", (uid, kind), one=True)
    if not r:
        return 0
    left = r["until"] - time.time()
    if left <= 0:
        q("DELETE FROM sanc WHERE user_id = ? AND kind = ?", (uid, kind), commit=True)
        return 0
    return left


def dur_text(sec):
    if sec > 86400 * 3650:
        return "süresiz"
    if sec >= 86400:
        return f"{int(sec // 86400)} gün {int(sec % 86400 // 3600)} saat"
    if sec >= 3600:
        return f"{int(sec // 3600)} saat {int(sec % 3600 // 60)} dk"
    return f"{max(1, int(sec // 60))} dk"


def ban_text(left):
    return "Hesabın banlandı" + ("" if left > 86400 * 3650 else ". Kalan süre: " + dur_text(left))


def find_user(name):
    """Oyuncuyu yalnızca KAHRAMAN adıyla bulur (giriş adı hiçbir zaman dışarı sızmaz / aranamaz)."""
    s = str(name or "").strip()
    if not s or s.startswith("~"):
        raise HTTPException(404, "Oyuncu bulunamadı")
    r = q("SELECT * FROM users WHERE username = ? COLLATE NOCASE", (s,), one=True)
    if not r:
        raise HTTPException(404, "Oyuncu bulunamadı")
    return r


def sys_say(text):
    q("INSERT INTO messages (ch, user, kingdom, text, sys, ts) VALUES ('dunya', 'Sistem', NULL, ?, 1, ?)", (text, time.time()), commit=True)


def gm_list(authorization):
    u = auth(authorization)
    if not is_gm_user(u):
        raise HTTPException(403, "GM yetkin yok")
    now = time.time()
    rows = q("SELECT s.kind, s.until, u.username FROM sanc s JOIN users u ON u.id = s.user_id WHERE s.until > ?", (now,))
    return {"gms": gm_names(), "owner": GM_OWNER, "is_owner": is_gm_owner_user(u), "max": GM_MAX,
            "sanc": [{"n": r["username"], "k": r["kind"], "left": r["until"] - now} for r in rows]}


def gm_act(c, authorization):
    u = auth(authorization)
    me = u["username"].lower()
    if not is_gm_user(u):
        raise HTTPException(403, "GM yetkin yok")
    t = find_user(c.user)
    tn = t["username"].lower()
    owner = is_gm_owner_user(u)
    act = c.act
    if tn == me:
        raise HTTPException(400, "Kendine işlem yapamazsın")
    if act in ("mute", "ban") and is_gm_user(t) and not owner:
        raise HTTPException(403, "Başka bir GM'e işlem yapamazsın")
    if is_gm_owner_user(t):
        raise HTTPException(403, "Bu hesaba işlem yapılamaz")
    mins = int(c.mins or 0)
    act in ("promote", "demote") or gm_log(u, act, t["username"], {"mins": mins})
    if act == "mute":
        if not (1 <= mins <= 60 * 24 * 30):
            raise HTTPException(400, "Geçersiz süre")
        q("INSERT INTO sanc (user_id, kind, until, by, ts) VALUES (?, 'mute', ?, ?, ?) ON CONFLICT(user_id, kind) DO UPDATE SET until = excluded.until, by = excluded.by, ts = excluded.ts", (t["id"], time.time() + mins * 60, u["username"], time.time()), commit=True)
        sys_say(f"{t['username']} oyuncusu {dur_text(mins * 60)} susturuldu.")
        return {"ok": True, "msg": f"{t['username']} {dur_text(mins * 60)} susturuldu"}
    if act == "unmute":
        q("DELETE FROM sanc WHERE user_id = ? AND kind = 'mute'", (t["id"],), commit=True)
        return {"ok": True, "msg": f"{t['username']} susturması kaldırıldı"}
    if act == "ban":
        until = FOREVER if mins <= 0 else time.time() + mins * 60
        q("INSERT INTO sanc (user_id, kind, until, by, ts) VALUES (?, 'ban', ?, ?, ?) ON CONFLICT(user_id, kind) DO UPDATE SET until = excluded.until, by = excluded.by, ts = excluded.ts", (t["id"], until, u["username"], time.time()), commit=True)
        for _r in q("SELECT token FROM sessions WHERE user_id = ?", (t["id"],)) or []:
            sess_uid(_r["token"]) and q("INSERT OR IGNORE INTO sess_rev (token, ts) VALUES (?, ?)", (_r["token"], time.time()))
        q("DELETE FROM sessions WHERE user_id = ?", (t["id"],), commit=True)
        for cid in acc_chars(acc_id(t)):   # ban hesabın bütün karakterlerine uygulanır
            if cid != t["id"]:
                q("INSERT INTO sanc (user_id, kind, until, by, ts) VALUES (?, 'ban', ?, ?, ?) ON CONFLICT(user_id, kind) DO UPDATE SET until = excluded.until, by = excluded.by, ts = excluded.ts",
                  (cid, FOREVER if mins <= 0 else time.time() + mins * 60, u["username"], time.time()), commit=True)
                q("DELETE FROM sessions WHERE user_id = ?", (cid,), commit=True)
        if mins <= 0 and owner:   # ana yöneticinin süresiz banı: cihaz ve bağlantı da kalıcı yasaklanır, yeni cihazları da yakalanır
            for cid in acc_chars(acc_id(t)):
                hw_ban_user(cid, "gm:" + u["username"])
            kv_set("hw_hedef_ids", sorted(set((kv_get("hw_hedef_ids") or []) + acc_chars(acc_id(t)))))
        sys_say(f"{t['username']} oyuncusu {'süresiz' if mins <= 0 else dur_text(mins * 60)} banlandı.")
        return {"ok": True, "msg": f"{t['username']} banlandı"}
    if act == "unban":
        q("DELETE FROM sanc WHERE user_id = ? AND kind = 'ban'", (t["id"],), commit=True)
        if owner:
            q("DELETE FROM hwban WHERE user_id = ?", (t["id"],), commit=True)
            kv_set("hw_hedef_ids", [x for x in (kv_get("hw_hedef_ids") or []) if int(x) != t["id"]])
            _HW_CACHE["t"] = 0
        return {"ok": True, "msg": f"{t['username']} banı kaldırıldı"}
    if act == "promote":
        if not owner:
            raise HTTPException(403, "GM yetkisini yalnızca ana yönetici verebilir")
        if is_gm_user(t):
            raise HTTPException(400, "Zaten GM")
        if len(gm_names()) >= GM_MAX:
            raise HTTPException(400, f"En fazla {GM_MAX} GM hesabı olabilir")
        kv_set("gm_ids", [x for x in _gm_ids() if x != t["id"]] + [t["id"]])
        gm_log(u, "promote", t["username"])
        return {"ok": True, "msg": f"{t['username']} artık GM"}
    if act == "demote":
        if not owner:
            raise HTTPException(403, "GM yetkisini yalnızca ana yönetici alabilir")
        kv_set("gm_ids", [x for x in _gm_ids() if x != t["id"]])
        sess_kill(t["id"])
        gm_log(u, "demote", t["username"])
        return {"ok": True, "msg": f"{t['username']} GM yetkisi alındı"}
    raise HTTPException(400, "Geçersiz işlem")


GM_MAT_KEYS = ("toz", "muhur", "gt1", "gt2", "gt3", "gt4", "gt5", "iksir", "onur", "bilet", "yesil", "sifirla", "sus")


def gm_gift(b, authorization):
    """GM ödül / etkinlik eşyası / altın / elmas gönderimi (tek oyuncuya veya kayıtlı tüm oyunculara posta ile)."""
    u = auth(authorization)
    if not is_gm_user(u):
        raise HTTPException(403, "GM yetkin yok")
    all_u = bool(b.get("all")) or str(b.get("user") or "").strip().upper() in ("*", "ALL", "HERKES")
    title = (str(b.get("title") or "").strip() or "GM Hediyesi")[:80]
    body = (str(b.get("body") or "").strip() or "Yönetici tarafından hesabına ödül gönderildi. Ekteki ödülleri \"Ödülü Al\" düğmesiyle alabilirsin.")[:1200]
    rew = {}
    for k, hi in (("gold", 10**9), ("gems", 10**7), ("sus", 10**7), ("exp", 10**9)):
        v = int(b.get(k) or 0)
        if v > 0:
            rew[k] = min(hi, v)
    mats = {}
    for k, v in (b.get("mats") or {}).items():
        if k in GM_MAT_KEYS:
            iv = int(v or 0)
            if iv > 0:
                mats[k] = min(10**6, iv)
    if mats:
        rew["mats"] = mats
    if isinstance(b.get("xitems"), list) and b["xitems"]:
        rew["xitems"] = b["xitems"][:10]
    if not rew:
        raise HTTPException(400, "En az bir ödül miktarı girmelisin")
    owner = is_gm_owner_user(u)
    if not owner:
        # yardımcı GM'ler: tek oyuncuya, sınırlı miktar, günlük tavanlı
        if all_u:
            raise HTTPException(403, "Tüm oyunculara hediyeyi yalnızca ana yönetici gönderebilir")
        lim = {"gold": 500000, "gems": 3000, "sus": 500, "exp": 100000}
        for k, hi in lim.items():
            if rew.get(k, 0) > hi:
                raise HTTPException(400, f"Yardımcı GM en fazla {hi} {k} gönderebilir")
        if any(v > 50 for v in (rew.get("mats") or {}).values()) or rew.get("xitems"):
            raise HTTPException(400, "Yardımcı GM malzemeden en fazla 50 adet gönderebilir, eşya gönderemez")
        gk = "gmgun:%d:%s" % (u["id"], ist_day())
        n = int(kv_get(gk) or 0)
        if n >= 20:
            raise HTTPException(429, "Bugünkü hediye hakkın doldu")
        kv_set(gk, n + 1)
    gm_log(u, "gift", "*" if all_u else b.get("user"), rew)
    rew_json = json.dumps(rew, ensure_ascii=False)
    now = time.time()
    if all_u:
        with LOCK:
            ids = [r["id"] for r in db.execute("SELECT id FROM users")]
            rb = db.execute("SELECT v FROM kv WHERE k = 'bots'").fetchone()
            bset = {int(x) for x in (json.loads(rb[0]) if rb else [])}
            ids = [i for i in ids if i not in bset]
            db.executemany("INSERT INTO mail (user_id, ts, kind, title, body, rew, rep) VALUES (?, ?, 'guncelleme', ?, ?, ?, NULL)",
                           [(uid, now, title, body, rew_json) for uid in ids])
            db.commit()
        return {"ok": True, "sent": len(ids), "msg": f"Tüm kayıtlı oyunculara ({len(ids)} hesap) gönderildi"}
    t = find_user(b.get("user") or "")
    send_mail(t["id"], "guncelleme", title, body, rew)
    return {"ok": True, "sent": 1, "msg": f"{t['username']} hesabına posta gönderildi"}


def profile(name, authorization):
    auth(authorization)
    r = find_user(name)
    m = json.loads(r["meta"] or "{}")
    sv = q("SELECT state FROM saves WHERE user_id = ?", (r["id"],), one=True)
    eq, slp = {}, {}
    if sv:
        try:
            st = json.loads(sv["state"])
            for slot, lv in (st.get("slp") or {}).items():   # yuva güçlendirme seviyeleri (profilde eşyaların +N'i)
                if slot in SLOT_NAME:
                    try:
                        slp[slot] = max(0, min(20, int(lv or 0)))
                    except (TypeError, ValueError):
                        pass
            for slot, it in (st.get("eq") or {}).items():
                if it:
                    try:
                        eq[slot] = clean_item(it)
                    except Exception:
                        pass
        except Exception:
            pass
    return {"n": r["username"], "m": {k: m.get(k) for k in ("c", "kd", "l", "p", "a", "k", "hp", "atk", "def", "crit", "block", "cd", "ls", "sk", "g", "tt", "rk", "fr", "pt", "dg", "pn", "rd", "md", "mc", "hl", "sk3", "wp", "au", "sp", "mt", "kn", "pb", "pr", "mh", "pp", "ps")},
            "eq": eq, "slp": slp, "on": r["last_seen"] > time.time() - ONLINE_SEC, "gm": is_gm(r["username"]), "ruler": (kv_get("ruler") or {}).get("n") == r["username"], "seen": r["last_seen"]}


def dm_unread(uid):
    return q("SELECT COUNT(*) n FROM dm WHERE b = ? AND read = 0", (uid,), one=True)["n"]


def dm_send(c, authorization):
    u = auth(authorization)
    t = find_user(c.to)
    if t["id"] == u["id"]:
        raise HTTPException(400, "Kendine mesaj gönderemezsin")
    ml = sanc_left(u["id"], "mute")
    if ml:
        raise HTTPException(403, "Susturuldun. Kalan süre: " + dur_text(ml))
    text = re.sub(r"[\x00-\x1f\x7f]", " ", str(c.text)).strip()[:300]
    if not text:
        raise HTTPException(400, "Boş mesaj")
    now = time.time()
    if now - LAST_MSG.get((u["id"], "dm"), 0) < 0.7:
        raise HTTPException(429, "Çok hızlı yazıyorsun, biraz bekle")
    LAST_MSG[(u["id"], "dm")] = now
    q("INSERT INTO dm (a, b, ts, text) VALUES (?, ?, ?, ?)", (u["id"], t["id"], now, text), commit=True)
    q("DELETE FROM dm WHERE id < (SELECT MAX(id) - 20000 FROM dm)", commit=True)
    return {"ok": True}


def dm_threads(authorization):
    u = auth(authorization)
    me = u["id"]
    rows = q("SELECT CASE WHEN a = ? THEN b ELSE a END AS o, MAX(id) mid, SUM(CASE WHEN b = ? AND read = 0 THEN 1 ELSE 0 END) un FROM dm WHERE a = ? OR b = ? GROUP BY o ORDER BY mid DESC LIMIT 30", (me, me, me, me))
    out = []
    for r in rows:
        last = q("SELECT text, ts FROM dm WHERE id = ?", (r["mid"],), one=True)
        nm = q("SELECT username FROM users WHERE id = ?", (r["o"],), one=True)
        if nm and last:
            out.append({"n": nm["username"], "text": last["text"][:60], "t": last["ts"], "un": r["un"] or 0})
    return {"list": out}


def dm_get(name, since, authorization):
    u = auth(authorization)
    t = find_user(name)
    me, ot = u["id"], t["id"]
    if since <= 0:
        rows = q("SELECT * FROM (SELECT * FROM dm WHERE (a = ? AND b = ?) OR (a = ? AND b = ?) ORDER BY id DESC LIMIT 60) ORDER BY id", (me, ot, ot, me))
    else:
        rows = q("SELECT * FROM dm WHERE id > ? AND ((a = ? AND b = ?) OR (a = ? AND b = ?)) ORDER BY id LIMIT 100", (since, me, ot, ot, me))
    q("UPDATE dm SET read = 1 WHERE a = ? AND b = ? AND read = 0", (ot, me), commit=True)
    return {"with": t["username"], "msgs": [{"id": r["id"], "me": r["a"] == me, "text": r["text"], "t": r["ts"]} for r in rows]}



# ======================= lonca: bina, bağış, savaş, sıralama =======================
WAR_REG_SEC = int(os.environ.get("WAR_REG_SEC") or 6 * 3600)
WAR_SEC = int(os.environ.get("WAR_SEC") or 6 * 3600)
WAR_COOL = int(os.environ.get("WAR_COOL") or 12 * 3600)
WAR_ATT = 5
WAR_PTS = 15
WAR_MIN = 6          # 5'ten fazla oyuncu
GB_DIV = float(os.environ.get("GB_TIME_DIV") or 1)
DON_OPTS = (10000, 50000, 250000)
DON_CAP = 500000
db.executescript("""
CREATE TABLE IF NOT EXISTS gwreg (guild_id INTEGER PRIMARY KEY, start_ts REAL NOT NULL, end_ts REAL NOT NULL, by TEXT);
CREATE TABLE IF NOT EXISTS gwmem (guild_id INTEGER NOT NULL, user_id INTEGER NOT NULL, ts REAL NOT NULL, PRIMARY KEY (guild_id, user_id));
CREATE TABLE IF NOT EXISTS gwar (id INTEGER PRIMARY KEY AUTOINCREMENT, ga INTEGER NOT NULL, gb INTEGER NOT NULL, start_ts REAL NOT NULL, end_ts REAL NOT NULL, sa INTEGER NOT NULL DEFAULT 0, sb INTEGER NOT NULL DEFAULT 0, status TEXT NOT NULL DEFAULT 'savas', na TEXT, nb TEXT);
CREATE TABLE IF NOT EXISTS gwp (war_id INTEGER NOT NULL, user_id INTEGER NOT NULL, guild_id INTEGER NOT NULL, att INTEGER NOT NULL DEFAULT 0, pts INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (war_id, user_id));
CREATE TABLE IF NOT EXISTS gdon (user_id INTEGER NOT NULL, day TEXT NOT NULL, n INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (user_id, day));
""")
for _c, _d in (("gold", "INTEGER NOT NULL DEFAULT 0"), ("honor", "INTEGER NOT NULL DEFAULT 0"), ("up_b", "TEXT"), ("up_end", "REAL NOT NULL DEFAULT 0"), ("buff", "REAL NOT NULL DEFAULT 0"), ("cool", "REAL NOT NULL DEFAULT 0"), ("em", "TEXT NOT NULL DEFAULT 'kurukafa'")):
    try:
        db.execute(f"ALTER TABLE guilds ADD COLUMN {_c} {_d}")
    except Exception:
        pass
db.commit()
GB_IDS = {"ana", "kisla", "akademi", "demirhane", "hazine"}


def gb_cost(lv):
    return round(40000 * (lv + 1) ** 1.8)


def gb_time(lv):
    return max(5, int(1800 * (lv + 1) ** 1.7 / GB_DIV))


def ist_day(now=None):
    return time.strftime("%Y-%m-%d", time.gmtime((now or time.time()) + 3 * 3600))


def g_tick(gid):
    with LOCK:
        g = db.execute("SELECT * FROM guilds WHERE id = ?", (gid,)).fetchone()
        if g and g["up_b"] and g["up_end"] <= time.time():
            b = json.loads(g["b"] or "{}")
            lv = int(b.get(g["up_b"], 0))
            b[g["up_b"]] = lv + 1
            db.execute("UPDATE guilds SET b = ?, xp = xp + ?, up_b = NULL, up_end = 0 WHERE id = ?", (json.dumps(b), gb_cost(lv) // 50, gid))
            db.commit()
            sys_chat(f"lonca:{gid}", f"{ {'ana': 'Ana Bina', 'kisla': 'Kışla', 'akademi': 'Akademi', 'demirhane': 'Demirhane', 'hazine': 'Hazine'}.get(g['up_b'], g['up_b'])} Lv {lv + 1} oldu.")


def guild_build(c, authorization):
    u = auth(authorization)
    m = need_member(u)
    if m["role"] not in ("baskan", "yetkili"):
        raise HTTPException(403, "Binaları yalnızca başkan veya yetkili yükseltebilir")
    if c.b not in GB_IDS:
        raise HTTPException(400, "Geçersiz bina")
    g_tick(m["guild_id"])
    with LOCK:
        g = db.execute("SELECT * FROM guilds WHERE id = ?", (m["guild_id"],)).fetchone()
        if g["up_b"]:
            raise HTTPException(409, "Zaten bir bina yükseltiliyor")
        b = json.loads(g["b"] or "{}")
        lv = int(b.get(c.b, 0))
        if lv >= 10:
            raise HTTPException(400, "Bina en yüksek seviyede")
        cost = gb_cost(lv)
        if g["gold"] < cost:
            raise HTTPException(400, f"Lonca deposunda yeterli altın yok ({cost:,})".replace(",", "."))
        db.execute("UPDATE guilds SET gold = gold - ?, up_b = ?, up_end = ? WHERE id = ?", (cost, c.b, time.time() + gb_time(lv), g["id"]))
        db.commit()
    return guild_info(authorization)


def guild_donate(c, authorization):
    u = auth(authorization)
    m = need_member(u)
    gold = int(c.gold)
    if gold not in DON_OPTS:
        raise HTTPException(400, "Geçersiz bağış")
    day = ist_day()
    with LOCK:
        r = db.execute("SELECT n FROM gdon WHERE user_id = ? AND day = ?", (u["id"], day)).fetchone()
        used = r["n"] if r else 0
        if used + gold > DON_CAP:
            raise HTTPException(400, f"Günlük bağış sınırı {DON_CAP:,} altın".replace(",", "."))
        take(u["id"], gold=gold)
        db.execute("INSERT INTO gdon (user_id, day, n) VALUES (?, ?, ?) ON CONFLICT(user_id, day) DO UPDATE SET n = n + excluded.n", (u["id"], day, gold))
        db.execute("UPDATE guilds SET gold = gold + ?, xp = xp + ? WHERE id = ?", (gold, gold // 50, m["guild_id"]))
        db.execute("UPDATE gmembers SET contrib = contrib + ? WHERE user_id = ?", (gold // 50, u["id"]))
        db.execute("DELETE FROM gdon WHERE day < ?", (day,))
        db.commit()
    return guild_info(authorization)


def war_of(gid):
    return q("SELECT * FROM gwar WHERE (ga = ? OR gb = ?) AND status = 'savas' ORDER BY id DESC LIMIT 1", (gid, gid), one=True)


WAR_BGS = ("ova", "orman", "dag", "col", "bataklik", "lav", "kale", "gok")


def war_open(gid, o, now, starter=None):
    """İki lonca arasında 6 saatlik savaşı açar; iki loncanın tüm üyeleri otomatik katılır (kayıt yok)."""
    names = {x["id"]: x["name"] for x in db.execute("SELECT id, name FROM guilds WHERE id IN (?, ?)", (gid, o)).fetchall()}
    cur = db.execute("INSERT INTO gwar (ga, gb, start_ts, end_ts, status, na, nb) VALUES (?, ?, ?, ?, 'savas', ?, ?)", (gid, o, now, now + WAR_SEC, names.get(gid), names.get(o)))
    for x in (gid, o):
        db.execute("INSERT OR IGNORE INTO gwp (war_id, user_id, guild_id) SELECT ?, user_id, guild_id FROM gmembers WHERE guild_id = ?", (cur.lastrowid, x))
        db.execute("DELETE FROM gwreg WHERE guild_id = ?", (x,))
        db.execute("DELETE FROM gwmem WHERE guild_id = ?", (x,))
    db.commit()
    hrs = WAR_SEC // 3600 or 1
    for a, b in ((gid, o), (o, gid)):
        who = f"{starter} savaş ilan etti. " if starter and a == gid else ""
        sys_chat(f"lonca:{a}", f"{who}Lonca savaşı başladı. Rakip: {names.get(b)}. Süre {hrs} saat; loncadaki herkes savaşta, herkesin {WAR_ATT} saldırı hakkı var. Puanı yalnızca başarılı saldırılar kazandırır.")
    return names


def war_cands(gid, now):
    """Eşleşebilecek loncalar: savaşta olmayan, bekleme süresi dolmuş, en az WAR_MIN üyeli."""
    out = []
    for g in db.execute("SELECT id, cool FROM guilds WHERE id != ?", (gid,)).fetchall():
        if (g["cool"] or 0) > now or war_of(g["id"]):
            continue
        if db.execute("SELECT COUNT(*) n FROM gmembers WHERE guild_id = ?", (g["id"],)).fetchone()["n"] < WAR_MIN:
            continue
        out.append(g["id"])
    return out


def war_register(authorization):
    """Lonca başkanı veya yetkili savaşa kaydolur: kayıt aşaması yok, rastgele uygun bir loncayla hemen eşleşip 6 saatlik savaş açılır."""
    u = auth(authorization)
    m = need_member(u)
    if m["role"] not in ("baskan", "yetkili"):
        raise HTTPException(403, "Lonca savaşına yalnızca lonca başkanı veya yetkili kaydolabilir")
    gid = m["guild_id"]
    with LOCK:
        g = db.execute("SELECT * FROM guilds WHERE id = ?", (gid,)).fetchone()
        cnt = db.execute("SELECT COUNT(*) n FROM gmembers WHERE guild_id = ?", (gid,)).fetchone()["n"]
        if cnt < WAR_MIN:
            raise HTTPException(400, f"Savaşa katılmak için loncada en az {WAR_MIN} oyuncu olmalı")
        now = time.time()
        if g["cool"] > now:
            raise HTTPException(400, "Yeni savaş için bekleme süresi dolmadı")
        if war_of(gid):
            raise HTTPException(409, "Lonca zaten savaşta")
        cands = war_cands(gid, now)
        if not cands:
            raise HTTPException(400, "Şu an eşleşebilecek bir lonca yok, biraz sonra tekrar dene")
        war_open(gid, random.choice(cands), now, u["username"])
    return guild_info(authorization)


def war_join(authorization):
    """Eski sürümlerle uyum: artık kayıt yok, tüm üyeler otomatik savaştadır."""
    return guild_info(authorization)


def war_attack(authorization):
    u = auth(authorization)
    m = need_member(u)
    if not json.loads(u["meta"] or "{}").get("hp"):
        raise HTTPException(400, "Önce oyuna girip kahramanını kaydetmelisin")
    with LOCK:
        w = war_of(m["guild_id"])
        if not w or w["end_ts"] <= time.time():
            raise HTTPException(400, "Aktif lonca savaşı yok")
        # savaş sırasında loncaya katılan da otomatik savaşçıdır
        db.execute("INSERT OR IGNORE INTO gwp (war_id, user_id, guild_id) VALUES (?, ?, ?)", (w["id"], u["id"], m["guild_id"]))
        me = db.execute("SELECT * FROM gwp WHERE war_id = ? AND user_id = ?", (w["id"], u["id"])).fetchone()
        if me["att"] >= WAR_ATT:
            raise HTTPException(400, "Saldırı hakkın bitti")
        opp = w["gb"] if w["ga"] == m["guild_id"] else w["ga"]
        foes = [f for f in db.execute("SELECT gm.user_id, u.username, u.meta FROM gmembers gm JOIN users u ON u.id = gm.user_id WHERE gm.guild_id = ?", (opp,)).fetchall()
                if json.loads(f["meta"] or "{}").get("hp")]
        if not foes:
            raise HTTPException(400, "Rakip loncada savaşçı yok")
        f = random.choice(foes)
        ma = json.loads(u["meta"] or "{}")
        mb = json.loads(f["meta"] or "{}")
        ma["n"], mb["n"] = u["username"], f["username"]
        res = sim.duel(sim.player_from_meta(ma), sim.player_from_meta(mb), seed=(w["id"], u["id"], me["att"], time.time()))
        pts = WAR_PTS if res["win"] else 0   # yalnızca başarılı SALDIRI puan kazandırır; savunma kazancı puan vermez
        spw = RT_SP_GWAR if res["win"] else 0   # rütbe için savaş puanı (lonca savaşı: orta)
        if spw:
            grant_add(u["id"], {"mats": {"sp": spw}})
        db.execute("UPDATE gwp SET att = att + 1, pts = pts + ? WHERE war_id = ? AND user_id = ?", (pts, w["id"], u["id"]))
        if pts:
            db.execute(f"UPDATE gwar SET {'sa' if w['ga'] == m['guild_id'] else 'sb'} = {'sa' if w['ga'] == m['guild_id'] else 'sb'} + ? WHERE id = ?", (pts, w["id"]))
        db.commit()
    gn = w["nb"] if w["ga"] == m["guild_id"] else w["na"]
    sys_chat(f"lonca:{m['guild_id']}", f"{u['username']}, {f['username']} ({gn}) karşısında " + (f"kazandı: +{pts} puan." if pts else "kaybetti."))
    pub = lambda mm: {k: mm.get(k) for k in ("c", "l", "p", "hp", "atk", "def", "crit", "block", "cd", "ls", "sk", "sk3", "wp", "au", "tt", "rk", "sp", "dg", "pn", "rd", "md", "mc", "hl", "rg", "kr", "cc", "su", "sh", "as", "rs", "pb", "pr", "mh", "pp", "ps", "pt", "kn")}
    return {"ok": True, "win": res["win"], "pts": pts, "sp": spw, "left": WAR_ATT - me["att"] - 1, "t": res["t"], "pa": res["pa"], "pb": res["pb"], "bg": random.choice(WAR_BGS),
            "a": pub(ma), "b": pub(mb),
            "foe": {"n": f["username"], "c": mb.get("c"), "l": mb.get("l", 1), "p": mb.get("p", 0), "g": gn},
            "me": {"n": u["username"], "c": ma.get("c"), "l": ma.get("l", 1), "p": ma.get("p", 0)}}


def war_finish(w):
    now = time.time()
    with LOCK:
        w = db.execute("SELECT * FROM gwar WHERE id = ?", (w["id"],)).fetchone()
        if w["status"] != "savas":
            return
        db.execute("UPDATE gwar SET status = 'bitti' WHERE id = ?", (w["id"],))
        for gid in (w["ga"], w["gb"]):
            db.execute("UPDATE guilds SET cool = ? WHERE id = ?", (now + WAR_COOL, gid))
        win = w["ga"] if w["sa"] > w["sb"] else w["gb"] if w["sb"] > w["sa"] else None
        if win:
            sc = max(w["sa"], w["sb"])
            db.execute("UPDATE guilds SET honor = honor + ?, buff = ? WHERE id = ?", (sc, now + 12 * 3600, win))
        db.commit()
        parts = db.execute("SELECT p.*, u.meta FROM gwp p JOIN users u ON u.id = p.user_id WHERE p.war_id = ?", (w["id"],)).fetchall()
    gn = {r["id"]: r["name"] for r in q("SELECT id, name FROM guilds WHERE id IN (?, ?)", (w["ga"], w["gb"]))}
    for p in parts:
        L = int(json.loads(p["meta"] or "{}").get("l", 1))
        if win and p["guild_id"] == win and not p["att"]:
            opp = w["gb"] if win == w["ga"] else w["ga"]
            send_mail(p["user_id"], "lsavas", "Lonca Savaşı: Zafer", f"{gn.get(win, '')} loncası {gn.get(opp, 'rakip lonca')} loncasını yendi ({max(w['sa'], w['sb'])} - {min(w['sa'], w['sb'])}). Bu savaşta hiç saldırı yapmadığın için ödül alamadın; ödül için en az bir saldırı yapmalısın.")
        elif win and p["guild_id"] == win:
            opp = w["gb"] if win == w["ga"] else w["ga"]
            send_mail(p["user_id"], "lsavas", "Lonca Savaşı: Zafer", f"{gn.get(win, '')} loncası {gn.get(opp, 'rakip lonca')} loncasını yendi ({max(w['sa'], w['sb'])} - {min(w['sa'], w['sb'])}). Senin puanın: {p['pts']}. Ödüllerin ekte. Lonca 12 saat %5 EXP ve altın bonusu kazandı.",
                      {"gold": gold_unit(L) * 200, "exp": exp_unit(L) * 25, "mats": {"sp": RT_SP_GWAR_WIN}})
        else:
            opp = w["gb"] if p["guild_id"] == w["ga"] else w["ga"]
            res = "Beraberlik" if not win else "Yenilgi"
            send_mail(p["user_id"], "lsavas", f"Lonca Savaşı: {res}", f"{gn.get(p['guild_id'], '')} loncası {gn.get(opp, 'rakip lonca')} karşısında {res.lower()} aldı ({w['sa'] if p['guild_id'] == w['ga'] else w['sb']} - {w['sb'] if p['guild_id'] == w['ga'] else w['sa']}). Senin puanın: {p['pts']}.")
    for gid in (w["ga"], w["gb"]):
        sys_chat(f"lonca:{gid}", "Lonca savaşı bitti. " + ("Beraberlik." if not win else ("Zafer kazandık." if win == gid else "Savaşı kaybettik.")))


def war_tick(now):
    for w in q("SELECT * FROM gwar WHERE status = 'savas' AND end_ts <= ?", (now,)):
        war_finish(w)
    # kayıt aşaması kaldırıldı: güncellemeden kalan eski kayıtlar hemen eşleştirilir ya da silinir
    for r in q("SELECT * FROM gwreg ORDER BY end_ts"):
        with LOCK:
            gid = r["guild_id"]
            if not db.execute("SELECT 1 FROM gwreg WHERE guild_id = ?", (gid,)).fetchone():
                continue
            if war_of(gid):
                db.execute("DELETE FROM gwreg WHERE guild_id = ?", (gid,))
                db.commit()
                continue
            cands = war_cands(gid, now)
            if not cands:
                db.execute("DELETE FROM gwreg WHERE guild_id = ?", (gid,))
                db.execute("DELETE FROM gwmem WHERE guild_id = ?", (gid,))
                db.commit()
                sys_chat(f"lonca:{gid}", "Lonca savaşlarında kayıt aşaması kaldırıldı. Eşleşecek lonca bulunamadı; lider savaşı yeniden başlatabilir.")
                continue
            war_open(gid, random.choice(cands), now)


def guild_extra(g, m, u):
    gid = g["id"]
    now = time.time()
    day = ist_day()
    d = q("SELECT n FROM gdon WHERE user_id = ? AND day = ?", (u["id"], day), one=True)
    w = war_of(gid)
    war = {"phase": "yok", "min": WAR_MIN, "cool": g["cool"], "att": WAR_ATT}
    if w:
        mine = w["ga"] == gid
        oid = w["gb"] if mine else w["ga"]
        og = q("SELECT name, tag FROM guilds WHERE id = ?", (oid,), one=True)
        me = q("SELECT * FROM gwp WHERE war_id = ? AND user_id = ?", (w["id"], u["id"]), one=True)
        top = q("SELECT us.username, COALESCE(p.pts, 0) pts, COALESCE(p.att, 0) att FROM gmembers gm JOIN users us ON us.id = gm.user_id LEFT JOIN gwp p ON p.user_id = gm.user_id AND p.war_id = ? WHERE gm.guild_id = ? ORDER BY pts DESC, att DESC", (w["id"], gid))
        war.update({"phase": "savas", "end": w["end_ts"], "s": w["sa"] if mine else w["sb"], "os": w["sb"] if mine else w["sa"],
                    "opp": {"name": og["name"] if og else "?", "tag": og["tag"] if og else "", "n": q("SELECT COUNT(*) n FROM gmembers WHERE guild_id = ?", (oid,), one=True)["n"]},
                    "in": True, "used": me["att"] if me else 0, "pts": me["pts"] if me else 0, "top": [{"n": x["username"], "p": x["pts"], "a": x["att"]} for x in top]})
    last = q("SELECT * FROM gwar WHERE (ga = ? OR gb = ?) AND status = 'bitti' ORDER BY id DESC LIMIT 1", (gid, gid), one=True)
    if last:
        mine = last["ga"] == gid
        s, os_ = (last["sa"], last["sb"]) if mine else (last["sb"], last["sa"])
        war["last"] = {"opp": last["nb"] if mine else last["na"], "s": s, "os": os_, "res": "win" if s > os_ else "lose" if s < os_ else "draw", "end": last["end_ts"]}
    return {"gold": g["gold"], "honor": g["honor"], "up": {"b": g["up_b"], "end": g["up_end"]} if g["up_b"] else None, "buff": g["buff"],
            "costs": {k: [gb_cost(i) for i in range(10)] for k in ("x",)}, "times": [gb_time(i) for i in range(10)], "don": {"used": d["n"] if d else 0, "cap": DON_CAP, "opts": list(DON_OPTS)}}, war


def guild_rank(by):
    rows = q("SELECT * FROM guilds")
    out = []
    for g in rows:
        mem = q("SELECT u.id, u.username, u.login, u.meta FROM gmembers gm JOIN users u ON u.id = gm.user_id WHERE gm.guild_id = ?", (g["id"],))
        pw = sum(int(json.loads(x["meta"] or "{}").get("p", 0) or 0) for x in mem if not is_gm_user(x))
        ws = q("SELECT COALESCE(SUM(CASE WHEN ga = ? THEN sa ELSE sb END), 0) pts, COUNT(*) n, COALESCE(SUM(CASE WHEN status = 'bitti' AND ((ga = ? AND sa > sb) OR (gb = ? AND sb > sa)) THEN 1 ELSE 0 END), 0) w FROM gwar WHERE ga = ? OR gb = ?", (g["id"], g["id"], g["id"], g["id"], g["id"]), one=True)
        out.append({"id": g["id"], "name": g["name"], "tag": g["tag"], "em": g["em"], "lv": g_level(g["xp"]), "xp": g["xp"], "members": len(mem), "power": pw, "honor": g["honor"],
                    "war": int(ws["pts"] or 0), "wars": int(ws["n"] or 0), "wins": int(ws["w"] or 0)})
    key = {"power": lambda x: (-x["power"], -x["honor"]), "level": lambda x: (-x["lv"], -x["xp"]), "honor": lambda x: (-x["honor"], -x["power"]),
           "war": lambda x: (-x["war"], -x["wins"], -x["power"])}.get(by, lambda x: (-x["power"],))
    out.sort(key=key)
    return {"by": by, "list": out[:50]}


_old_guild_info = guild_info


def guild_info(authorization):
    r = _old_guild_info(authorization)
    if not r.get("guild"):
        return r
    u = auth(authorization)
    m = my_member(u["id"])
    g_tick(m["guild_id"])
    g = q("SELECT * FROM guilds WHERE id = ?", (m["guild_id"],), one=True)
    ex, war = guild_extra(g, m, u)
    r["guild"].update({"b": json.loads(g["b"] or "{}"), "lv": g_level(g["xp"]), "xp": g["xp"], "next": g_next(g_level(g["xp"])), **ex})
    r["war"] = war
    r["warreg"] = bool(war["phase"] == "yok")
    return r


# ======================= KRALLIK SAVAŞLARI =======================
db.executescript("""
CREATE TABLE IF NOT EXISTS kw_cand (el INTEGER NOT NULL, kd TEXT NOT NULL, user_id INTEGER NOT NULL, guild TEXT, ts REAL NOT NULL, PRIMARY KEY (el, user_id));
CREATE TABLE IF NOT EXISTS kw_vote (el INTEGER NOT NULL, user_id INTEGER NOT NULL, kd TEXT NOT NULL, cand INTEGER NOT NULL, ts REAL NOT NULL, PRIMARY KEY (el, user_id));
CREATE TABLE IF NOT EXISTS kw_reg (war INTEGER NOT NULL, user_id INTEGER NOT NULL, kd TEXT NOT NULL, castle TEXT NOT NULL, side TEXT NOT NULL, ts REAL NOT NULL, PRIMARY KEY (war, user_id));
""")
db.commit()

KW_CASTLES = {
    "ana": {"n": "Ötüken Ana Kalesi", "b": {"expP": 5, "goldP": 5, "atkP": 5, "defP": 5}},
    "stoneage": {"n": "Stoneage Kalesi", "b": {"expP": 3, "goldP": 3, "atkP": 3}},
    "demirkapi": {"n": "Demirkapı Kalesi", "b": {"expP": 3, "goldP": 3, "defP": 3}},
    "yesilsu": {"n": "Yeşilsu Kalesi", "b": {"expP": 3, "goldP": 3, "hpP": 3}},
}
KD_NAMES = {"lejyon": "Lejyon İmparatorluğu", "ejder": "Ejder Hanedanı"}
KW_REG = int(os.environ.get("KW_REG_SEC") or 6 * 3600)        # kayıt / emir süresi
KW_COOL = int(os.environ.get("KW_COOL_SEC") or 2 * 86400)     # savaş sonrası barış
EL_COUNT = int(os.environ.get("EL_COUNT_SEC") or 600)         # oy sayımı
EL_BOOT = int(os.environ.get("EL_BOOT_SEC") or 86400)         # ilk seçim süresi


def kd_assign(uid):
    """Krallığı olmayan / eski Bozkır oyuncusunu az kalabalık krallığa atar (sonuç saklanır, tekrar sorulunca aynı)."""
    key = "kd_ata:%d" % uid
    k = kv_get(key)
    if k in KINGDOMS:
        return k
    cnt = {kd: 0 for kd in KINGDOMS}
    for r in q("SELECT meta FROM users WHERE meta IS NOT NULL AND id != ?", (uid,)):
        try:
            kd = json.loads(r["meta"] or "{}").get("kd")
        except Exception:
            kd = None
        if kd in cnt:
            cnt[kd] += 1
    k = min(sorted(cnt), key=lambda x: (cnt[x], (uid + len(x)) % 2))
    kv_set(key, k)
    return k


def kd_assign_name(username):
    r = q("SELECT id FROM users WHERE username = ? OR login = ?", (username, username), one=True)
    return kd_assign(r["id"]) if r else "lejyon"


def krallik_ata(authorization):
    u = auth(authorization)
    try:
        kd = json.loads(u["meta"] or "{}").get("kd")
    except Exception:
        kd = None
    return {"kd": kd if kd in KINGDOMS else kd_assign(u["id"])}


def kd_of(meta):
    k = (meta or {}).get("kd")
    return k if k in KINGDOMS else "lejyon"


def kw_state():
    s = kv_get("kw")
    if not s:
        now = time.time()
        s = {"id": 1, "open": now, "reg_end": now + KW_REG, "phase": "kayit", "own": {k: None for k in KW_CASTLES}, "orders": {}, "last": None}
        kv_set("kw", s)
    if any(v not in KINGDOMS and v is not None for v in (s.get("own") or {}).values()):   # Bozkır'ın kaleleri tarafsız olur
        s["own"] = {k: (v if v in KINGDOMS else None) for k, v in (s.get("own") or {}).items()}
        kv_set("kw", s)
    return s


def el_state():
    e = kv_get("el")
    if not e:
        e = {"id": 1, "end": time.time() + EL_BOOT, "phase": "oy"}
        kv_set("el", e)
    return e


def han_of(kd):
    return kv_get("han:" + kd)


def han_names():
    out = {}
    for kd in KINGDOMS:
        h = han_of(kd)
        if h:
            out[kd] = h["n"]
    return out


def next_sunday_20(now):
    base = int((now + IST_OFS) // 86400) * 86400 - IST_OFS
    for d in range(0, 15):
        t = base + d * 86400 + 20 * 3600
        if time.gmtime(t + IST_OFS).tm_wday == 6 and t - now >= 3 * 86400:
            return t
    return now + 7 * 86400


def kd_users(kd):
    out = []
    for r in q("SELECT id, username, meta FROM users"):
        m = json.loads(r["meta"] or "{}")
        if kd_of(m) == kd and int(m.get("hp", 0) or 0) > 10:
            out.append((r["id"], r["username"], m))
    return out


def el_tick(now):
    e = el_state()
    if e["phase"] == "oy" and now >= e["end"]:
        e["phase"] = "sayim"
        kv_set("el", e)
        for kd in KINGDOMS:
            sys_chat("krallik:" + kd, "Han seçimi oylaması sona erdi. Oylar sayılıyor, sonuçlar 10 dakika içinde posta ile duyurulacak.")
    if e["phase"] == "sayim" and now >= e["end"] + EL_COUNT:
        for kd in KINGDOMS:
            cands = q("SELECT c.user_id, c.guild, c.ts, u.username, (SELECT COUNT(*) FROM kw_vote v WHERE v.el = c.el AND v.cand = c.user_id) n FROM kw_cand c JOIN users u ON u.id = c.user_id WHERE c.el = ? AND c.kd = ? ORDER BY n DESC, c.ts", (e["id"], kd))
            tot = sum(c["n"] for c in cands)
            if cands:
                w = cands[0]
                kv_set("han:" + kd, {"uid": w["user_id"], "n": w["username"], "guild": w["guild"], "since": now, "el": e["id"]})
                lines = "\n".join(f"{i + 1}. {c['username']}{' [' + c['guild'] + ']' if c['guild'] else ''}: {c['n']} oy" for i, c in enumerate(cands))
                body = f"{KD_NAMES.get(kd, kd)} Han seçimi tamamlandı. Toplam {tot} oy kullanıldı.\n\nYeni Kutsal Han: {w['username']}\n\nSonuçlar:\n{lines}"
                sys_chat("krallik:" + kd, f"Seçim sonuçlandı. {KD_NAMES.get(kd, kd)} yeni Kutsal Hanı: {w['username']} ({w['n']} oy)")
                title = f"Han Seçimi Sonucu: {w['username']}"
            else:
                kv_set("han:" + kd, None)
                body = f"{KD_NAMES.get(kd, kd)} Han seçiminde aday çıkmadı. Bu dönem krallığın Hanı yok; Han olmadan krallık savaşına katılınamaz. Lonca liderleri bir sonraki seçimde aday olabilir."
                title = "Han Seçimi: Aday çıkmadı"
            for uid, _n, _m in kd_users(kd):
                send_mail(uid, "krallik", title, body)
        q("DELETE FROM kw_cand WHERE el < ?", (e["id"] - 2,), commit=True)
        q("DELETE FROM kw_vote WHERE el < ?", (e["id"] - 2,), commit=True)
        kv_set("el", {"id": e["id"] + 1, "end": next_sunday_20(now), "phase": "oy"})


def kw_garrison(ref, n, f):
    """Tarafsız / savunmasız kale muhafızları: saldıranların ortalamasına göre."""
    if not ref:
        ref = [{"hp": 800, "atk": 60, "def": 20, "crit": 8, "block": 6, "cd": 60, "l": 20, "c": "muhafiz", "p": 1000}]
    avg = lambda k: sum(float(m.get(k, 0) or 0) for m in ref) / len(ref)
    lv = int(avg("l") or 1)
    out = []
    for i in range(n):
        c = ("muhafiz", "akinci", "buyucu", "mistik", "fedai", "ruhban")[i % 6]
        g = 0.8 + 0.1 * (i / max(1, n - 1)) * f
        out.append((None, f"Kale Muhafızı {i + 1}", {"c": c, "l": lv, "hp": round(avg("hp") * g), "atk": round(avg("atk") * g), "def": round(avg("def") * g),
                                                     "crit": round(avg("crit")), "block": round(avg("block")), "cd": round(avg("cd") or 60), "ls": 0, "p": round(avg("p") * g), "sk3": []}))
    return out


KEEP = ("c", "sk", "l", "hp", "atk", "def", "crit", "block", "cd", "ls", "sk3", "wp", "au", "sp", "tt", "rk", "dg", "pn", "rd", "md", "mc", "hl", "pt", "p", "pb", "pr", "mh", "pp", "ps")


def kw_fight(A, B, seed):
    """A, B: [(uid, name, meta)]. Güç sırasına göre (düşükten yükseğe) sıralı düellolar.
    Bir oyuncu ölmeden sıradaki geçmez. Kazanan kalan canıyla devam eder."""
    A = sorted(A, key=lambda x: int(x[2].get("p", 0) or 0))
    B = sorted(B, key=lambda x: int(x[2].get("p", 0) or 0))
    ia = ib = 0
    ca = cb = None
    log = []
    k = 0
    while ia < len(A) and ib < len(B) and k < 400:
        k += 1
        pa, pb = sim.player_from_meta(A[ia][2]), sim.player_from_meta(B[ib][2])
        if ca is not None:
            pa["cur0"] = ca
        if cb is not None:
            pb["cur0"] = cb
        r = sim.duel(pa, pb, seed=(seed, k))
        log.append({"a": A[ia][1], "b": B[ib][1], "w": 0 if r["win"] else 1, "t": r["t"], "ha": r["pa"], "hb": r["pb"]})
        if r["win"]:
            ca, cb = max(1, r["ca"]), None
            ib += 1
        else:
            ca, cb = None, max(1, r["cb"])
            ia += 1
    return ia < len(A), log


def kw_resolve(s, now):
    wid = s["id"]
    regs = q("SELECT r.*, u.username, u.meta FROM kw_reg r JOIN users u ON u.id = r.user_id WHERE r.war = ?", (wid,))
    by = {}
    for r in regs:
        m = json.loads(r["meta"] or "{}")
        if int(m.get("hp", 0) or 0) <= 10:
            continue
        by.setdefault((r["castle"], r["side"], r["kd"]), []).append((r["user_id"], r["username"], m))
    own = dict(s["own"])
    reports = []
    part = {}  # uid -> (kd, castle, side, won)
    for ck, cd in KW_CASTLES.items():
        owner = own.get(ck)
        atk_kds = [kd for kd in KINGDOMS if (ck, "att", kd) in by and kd != owner]
        if not atk_kds:
            for uid, n, m in by.get((ck, "def", owner), []):
                part[uid] = (owner, ck, "def", True, None)
            continue
        atk_kds.sort(key=lambda kd: -len(by[(ck, "att", kd)]))
        holder = owner
        dfn = list(by.get((ck, "def", owner), [])) if owner else []
        for akd in atk_kds:
            att = by[(ck, "att", akd)]
            # kral. en çok 2 kale: ana + 1 yan kale
            if ck != "ana" and any(own.get(x) == akd for x in KW_CASTLES if x not in ("ana", ck)):
                for uid, n, m in att:
                    part[uid] = (akd, ck, "att", False, None)
                continue
            garrison = False
            dside = dfn
            if not dside:
                dside = kw_garrison([x[2] for x in att], max(2, min(8, len(att) // 2 + 1)), 1.0 if holder is None else 0.6)
                garrison = True
            win_a, log = kw_fight(att, dside, (wid, ck, akd))
            meta_map = {x[1]: {k: x[2].get(k) for k in KEEP} for x in att + dside}
            rid = store_report("kw", {"kind": "kw", "castle": ck, "cn": cd["n"], "akd": akd, "dkd": holder, "garrison": garrison,
                                      "win": win_a, "log": log, "m": meta_map, "na": len(att), "nd": len(dside)})
            for uid, n, m in att:
                part[uid] = (akd, ck, "att", win_a, rid)
            for uid, n, m in dfn:
                part[uid] = (holder, ck, "def", not win_a, rid)
            reports.append({"castle": ck, "akd": akd, "dkd": holder, "win": win_a, "rid": rid, "na": len(att), "nd": len(dside)})
            if win_a:
                holder = akd
                dfn = att
        own[ck] = holder
    # ana kale + en çok 1 yan kale kuralını uygula
    for kd in KINGDOMS:
        sides = [c for c in ("stoneage", "demirkapi", "yesilsu") if own.get(c) == kd]
        for extra in sides[1:]:
            own[extra] = s["own"].get(extra) if s["own"].get(extra) != kd else None
    # ödüller
    for uid, (kd, ck, side, won, rid) in part.items():
        m = meta_of(uid) or {}
        L = int(m.get("l", 1) or 1)
        f = 2.0 if won else 1.0
        rew = {"exp": round((600 + L * 90) * f), "gold": max(1, round((800 + L * 120) * f * GOLD_K)), "mats": {"sp": RT_SP_KW_WIN if won else RT_SP_KW}}   # krallık savaşı: en çok savaş puanı
        cn = KW_CASTLES[ck]["n"]
        if side == "att":
            title = f"Krallık Savaşı · {cn}: {'Fethedildi' if won else 'Saldırı püskürtüldü'}"
            body = f"{cn} saldırısına katıldın. " + ("Kale krallığımızın oldu. " if won else "Bu kez kale düşmedi. ") + "Katılım ödüllerin ekte."
        else:
            title = f"Krallık Savaşı · {cn}: {'Savunma başarılı' if won else 'Kale düştü'}"
            body = f"{cn} savunmasına katıldın. " + ("Kaleyi koruduk. " if won else "Kale düşmana geçti. ") + "Katılım ödüllerin ekte."
        if rid is None:
            body = f"{cn} savunmasına kayıt oldun; kaleye saldıran olmadı. Nöbet ödülün ekte."
        send_mail(uid, "krallik", title, body, rew, rid)
    s.update({"own": own, "phase": "baris", "next": now + KW_COOL, "last": {"ts": now, "id": wid, "res": reports}, "orders": {}})
    kv_set("kw", s)
    for r in reports:
        cn = KW_CASTLES[r["castle"]]["n"]
        txt = f"{cn}: {KD_NAMES.get(r['akd'], r['akd'])} " + ("kaleyi fethetti" if r["win"] else "saldırısı püskürtüldü")
        sys_chat("dunya", "Krallık Savaşı · " + txt)
    if not reports:
        sys_chat("dunya", "Krallık savaşları sona erdi: hiçbir kaleye saldırı düzenlenmedi. 2 gün barış.")
    else:
        sys_chat("dunya", "Krallık savaşları sona erdi. 2 gün boyunca hiçbir krallık saldıramaz.")


def kw_tick(now=None):
    now = now or time.time()
    try:
        el_tick(now)
    except Exception as ex:
        print("el_tick", ex)
    s = kw_state()
    if s["phase"] == "kayit" and now >= s["reg_end"]:
        kw_resolve(s, now)
    elif s["phase"] == "baris" and now >= s.get("next", 0):
        s.update({"id": s["id"] + 1, "open": now, "reg_end": now + KW_REG, "phase": "kayit", "orders": {}})
        kv_set("kw", s)
        sys_chat("dunya", "Krallık savaşları başladı. 6 saatlik kayıt süresi içinde Hanlar emirlerini vermeli.")
        q("DELETE FROM kw_reg WHERE war < ?", (s["id"] - 3,), commit=True)


def kw_bonus(kd, own=None):
    own = own or kw_state()["own"]
    b = {}
    for ck, o in own.items():
        if o == kd:
            for k, v in KW_CASTLES[ck]["b"].items():
                b[k] = b.get(k, 0) + v
    return b


def kw_info(authorization):
    u = auth(authorization)
    m = json.loads(u["meta"] or "{}")
    kd = kd_of(m)
    now = time.time()
    s = kw_state()
    e = el_state()
    han = han_of(kd)
    is_han = bool(han and han.get("uid") == u["id"])
    orders = s.get("orders", {}).get(kd, {})
    cnt = {}
    for r in q("SELECT castle, side, COUNT(*) n FROM kw_reg WHERE war = ? AND kd = ? GROUP BY castle, side", (s["id"], kd)):
        cnt[f"{r['castle']}:{r['side']}"] = r["n"]
    mine = q("SELECT castle, side FROM kw_reg WHERE war = ? AND user_id = ?", (s["id"], u["id"]), one=True)
    gm = q("SELECT gm.role, g.name FROM gmembers gm JOIN guilds g ON g.id = gm.guild_id WHERE gm.user_id = ?", (u["id"],), one=True)
    cands = q("SELECT c.user_id, c.guild, u.username, u.meta FROM kw_cand c JOIN users u ON u.id = c.user_id WHERE c.el = ? AND c.kd = ? ORDER BY c.ts", (e["id"], kd))
    voted = q("SELECT cand FROM kw_vote WHERE el = ? AND user_id = ?", (e["id"], u["id"]), one=True)
    vc = q("SELECT COUNT(*) n FROM kw_vote WHERE el = ? AND kd = ?", (e["id"], kd), one=True)["n"]
    return {"now": now, "kd": kd, "castles": {k: {"n": v["n"], "b": v["b"], "own": s["own"].get(k)} for k, v in KW_CASTLES.items()},
            "phase": s["phase"], "war": s["id"], "reg_end": s.get("reg_end"), "next": s.get("next"), "orders": orders, "cnt": cnt,
            "mine": {"castle": mine["castle"], "side": mine["side"]} if mine else None, "last": s.get("last"),
            "han": han and {"n": han["n"], "guild": han.get("guild")}, "isHan": is_han, "hans": han_names(), "bonus": kw_bonus(kd, s["own"]),
            "el": {"id": e["id"], "end": e["end"], "phase": e["phase"], "count_end": e["end"] + EL_COUNT, "voted": bool(voted), "votes": vc,
                   "canRun": bool(gm and gm["role"] == "baskan"), "running": any(c["user_id"] == u["id"] for c in cands),
                   "cands": [{"id": c["user_id"], "n": c["username"], "guild": c["guild"], "l": json.loads(c["meta"] or "{}").get("l", 1), "c": json.loads(c["meta"] or "{}").get("c")} for c in cands]}}


def kw_order(c, authorization):
    u = auth(authorization)
    kd = kd_of(json.loads(u["meta"] or "{}"))
    han = han_of(kd)
    if not han or han.get("uid") != u["id"]:
        raise HTTPException(403, "Emirleri yalnızca krallığın Hanı verebilir")
    s = kw_state()
    if s["phase"] != "kayit":
        raise HTTPException(409, "Şu an kayıt dönemi değil")
    ck, kind = str(getattr(c, "castle", "")), str(getattr(c, "kind", ""))
    if ck not in KW_CASTLES or kind not in ("att", "def", "none"):
        raise HTTPException(400, "Geçersiz emir")
    own = s["own"]
    od = dict(s.get("orders", {}).get(kd, {}))
    if kind == "def" and own.get(ck) != kd:
        raise HTTPException(400, "Yalnızca krallığına ait kaleler için savunma emri verebilirsin")
    if kind == "att":
        if own.get(ck) == kd:
            raise HTTPException(400, "Bu kale zaten krallığının")
        if ck != "ana" and any(own.get(x) == kd for x in ("stoneage", "demirkapi", "yesilsu")):
            raise HTTPException(400, "Bir krallık en çok 2 kaleye sahip olabilir: Ana kale ve bir yan kale")
        if any(v == "att" and k != ck for k, v in od.items()):
            raise HTTPException(400, "Bir savaşta yalnızca bir kaleye saldırı emri verilebilir")
    if kind == "none":
        if q("SELECT 1 FROM kw_reg WHERE war = ? AND kd = ? AND castle = ?", (s["id"], kd, ck), one=True):
            raise HTTPException(409, "Bu emre kayıtlı oyuncular var, geri alınamaz")
        od.pop(ck, None)
    else:
        od[ck] = kind
    s.setdefault("orders", {})[kd] = od
    kv_set("kw", s)
    if kind != "none":
        sys_chat("krallik:" + kd, f"Kutsal Han {u['username']} emretti: {KW_CASTLES[ck]['n']} {'SALDIRI' if kind == 'att' else 'SAVUNMA'}. Krallık savaşı ekranından kayıt olun.")
    return kw_info(authorization)


def kw_join(c, authorization):
    u = auth(authorization)
    m = json.loads(u["meta"] or "{}")
    kd = kd_of(m)
    if int(m.get("hp", 0) or 0) <= 10:
        raise HTTPException(400, "Önce kahramanını oluştur ve oyunu kaydet")
    s = kw_state()
    if s["phase"] != "kayit":
        raise HTTPException(409, "Kayıt dönemi kapalı")
    ck = str(getattr(c, "castle", ""))
    od = s.get("orders", {}).get(kd, {})
    side = od.get(ck)
    if not side:
        raise HTTPException(400, "Bu kale için Han'ın emri yok")
    with LOCK:
        if db.execute("SELECT 1 FROM kw_reg WHERE war = ? AND user_id = ?", (s["id"], u["id"])).fetchone():
            raise HTTPException(409, "Bu savaşa zaten kayıtlısın")
        db.execute("INSERT INTO kw_reg (war, user_id, kd, castle, side, ts) VALUES (?, ?, ?, ?, ?, ?)", (s["id"], u["id"], kd, ck, side, time.time()))
        db.commit()
    return kw_info(authorization)


def el_run(authorization):
    u = auth(authorization)
    kd = kd_of(json.loads(u["meta"] or "{}"))
    e = el_state()
    if e["phase"] != "oy":
        raise HTTPException(409, "Aday kaydı şu an kapalı")
    gm = q("SELECT gm.role, g.name FROM gmembers gm JOIN guilds g ON g.id = gm.guild_id WHERE gm.user_id = ?", (u["id"],), one=True)
    if not gm or gm["role"] != "baskan":
        raise HTTPException(403, "Yalnızca lonca liderleri Han adayı olabilir")
    q("INSERT OR IGNORE INTO kw_cand (el, kd, user_id, guild, ts) VALUES (?, ?, ?, ?, ?)", (e["id"], kd, u["id"], gm["name"], time.time()), commit=True)
    sys_chat("krallik:" + kd, f"{u['username']} ({gm['name']} lideri) Han adaylığını açıkladı.")
    return kw_info(authorization)


def el_vote(c, authorization):
    u = auth(authorization)
    kd = kd_of(json.loads(u["meta"] or "{}"))
    e = el_state()
    if e["phase"] != "oy":
        raise HTTPException(409, "Oylama şu an kapalı")
    cid = int(getattr(c, "id", 0) or 0)
    if not q("SELECT 1 FROM kw_cand WHERE el = ? AND kd = ? AND user_id = ?", (e["id"], kd, cid), one=True):
        raise HTTPException(400, "Geçersiz aday")
    with LOCK:
        if db.execute("SELECT 1 FROM kw_vote WHERE el = ? AND user_id = ?", (e["id"], u["id"])).fetchone():
            raise HTTPException(409, "Bu seçimde oyunu zaten kullandın. Oy geri alınamaz")
        db.execute("INSERT INTO kw_vote (el, user_id, kd, cand, ts) VALUES (?, ?, ?, ?, ?)", (e["id"], u["id"], kd, cid, time.time()))
        db.commit()
    return kw_info(authorization)


HAN_ANN = {}


def han_login_hook(uid, username, meta):
    kd = kd_of(meta)
    h = han_of(kd)
    if not h or h.get("uid") != uid:
        return
    now = time.time()
    if now - HAN_ANN.get(uid, 0) < 1200:
        return
    HAN_ANN[uid] = now
    txt = f"{KD_NAMES.get(kd, kd)} Kutsal Hanı {username} oyuna giriş yaptı"
    kv_set("ann", {"id": int(now * 1000), "text": txt, "ts": now})
    sys_chat("dunya", txt)



# ======================= 30 günlük giriş takvimi =======================
GR_GOLD = [20000, 23000, 27000, 32000, 38000, 44000, 52000, 61000, 71000, 84000,
           98000, 115000, 135000, 160000, 185000, 215000, 255000, 295000, 350000, 410000,
           480000, 560000, 660000, 770000, 900000, 1060000, 1240000, 1460000, 1710000, 2000000]
GR_EXTRA = [
    ("mats", "iksir", 3), ("gems", 50), ("mats", "gt3", 2), ("tas", 3, 1), ("gems", 60),
    ("mats", "gt3", 2), ("mount",), ("gems", 80), ("tas", 3, 1), ("mats", "gt4", 1),
    ("mats", "gt3", 2), ("gems", 100), ("tas", 3, 1), ("mats", "gt4", 1), ("pet",),
    ("gems", 110), ("mats", "gt3", 2), ("tas", 3, 1), ("mats", "gt4", 1), ("gems", 130),
    ("mats", "gt5", 1), ("mats", "gt3", 2), ("mats", "gt4", 1), ("gems", 150), ("tas", 3, 1),
    ("mats", "gt4", 1), ("gems", 160), ("mats", "gt5", 1), ("gems", 160), ("kostum",),
]


def _giris_rec(uid):
    raw = kv_get("giris:%d" % uid)
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except Exception:
            raw = None
    if not isinstance(raw, dict):
        return {"n": 0, "c": 0, "d": ""}
    return {"n": int(raw.get("n") or 0), "c": int(raw.get("c") or 0), "d": str(raw.get("d") or "")}


def _next_ist_midnight(now):
    day_idx = int((now + IST_OFS) // 86400)
    return (day_idx + 1) * 86400 - IST_OFS


def giris_info(authorization):
    u = auth(authorization)
    now = time.time()
    rec = _giris_rec(u["id"])
    can = rec["d"] != ist_day()
    return {"n": rec["n"], "c": rec["c"], "can": can, "now": now, "next": _next_ist_midnight(now)}


def giris_al(authorization):
    u = auth(authorization)
    today = ist_day()
    with LOCK:
        rec = _giris_rec(u["id"])
        if rec["d"] == today:
            raise HTTPException(409, "Bugünün giriş ödülünü zaten aldın")
        cur = q("SELECT rev, state FROM saves WHERE user_id = ?", (u["id"],), one=True)
        if not cur:
            raise HTTPException(404, "Kayıt bulunamadı")
        st = json.loads(cur["state"])
        idx = 0 if rec["n"] >= 30 else rec["n"]
        day_num = idx + 1
        parts = []   # giriş takviminde altın verilmez
        extra = GR_EXTRA[idx]
        if extra[0] == "gems":
            st["gems"] = int(st.get("gems") or 0) + extra[1]
            parts.append({"k": "gems", "v": extra[1]})
        elif extra[0] == "mats":
            mats = st.setdefault("mats", {})
            mats[extra[1]] = int(mats.get(extra[1]) or 0) + extra[2]
            parts.append({"k": "mats", "m": extra[1], "v": extra[2]})
        elif extra[0] == "tas":
            stones = st.setdefault("stones", {})
            ids = []
            for _ in range(extra[2]):
                sid = R.choice(OR_STONES) + str(extra[1])
                stones[sid] = int(stones.get(sid) or 0) + 1
                ids.append(sid)
            parts.append({"k": "tas", "ids": ids})
        elif extra[0] in ("mount", "pet"):
            kind = extra[0]
            pets = st.get("pets") if isinstance(st.get("pets"), dict) else {}
            owned = [x for x in (pets.get("owned") or []) if isinstance(x, str)]
            pool = [p for p in EGG_POOL[kind][4] if p not in owned]
            if pool:
                pid = R.choice(pool)
                owned.append(pid)
                if not pets.get(kind):
                    pets[kind] = pid
                pets["owned"] = owned
                st["pets"] = pets
                parts.append({"k": kind, "id": pid})
            else:
                ref = 800 if kind == "mount" else 400
                st["gems"] = int(st.get("gems") or 0) + ref
                parts.append({"k": kind, "ref": ref})
        elif extra[0] == "kostum":
            cos = st.get("costumes") if isinstance(st.get("costumes"), dict) else {}
            owned = [x for x in (cos.get("owned") or []) if isinstance(x, str)]
            cls = str(st.get("cls") or "muhafiz")
            anka_all = [c + "_anka" for c in KITAP_SINIF]
            my_id = (cls + "_anka") if cls in KITAP_SINIF else "muhafiz_anka"
            if my_id in owned:
                ref = 1000
                st["gems"] = int(st.get("gems") or 0) + ref
                parts.append({"k": "kostum", "ref": ref})
            else:
                for cid in anka_all:
                    if cid not in owned:
                        owned.append(cid)
                cos["owned"] = owned
                cos.setdefault("on", {})
                st["costumes"] = cos
                parts.append({"k": "kostum", "id": my_id})

        new_n = day_num
        new_c = rec["c"] + (1 if new_n >= 30 else 0)
        kv_set("giris:%d" % u["id"], json.dumps({"n": new_n, "c": new_c, "d": today}))
        rev = int(cur["rev"]) + 1
        q("UPDATE saves SET state = ?, rev = ?, updated = ? WHERE user_id = ?",
          (json.dumps(st, ensure_ascii=False, separators=(",", ":")), rev, time.time(), u["id"]), commit=True)
    return {"ok": True, "state": st, "rev": rev, "n": new_n, "c": new_c, "got": {"day": day_num, "parts": parts}}



# ======================= Yeraltı Tüneli =======================
# 100 aşama (10 bölge × 10). Oyuncu ulaştığı son aşamanın bir sonrakine meydan okur; geçtiği en yüksek aşamayı savaşmadan
# tarayarak (farm) Yeraltı Jetonu, az miktar altın ve tecrübe kazanır. Meydan okuma da tarama da dayanıklılık (enerji) ister.
# Jetonlar sunucuda tutulur ve yalnızca Yeraltı Mağazası'nda harcanır. Yaratıklar oyuncunun savaş tarzını taklit eder,
# güçleri ise sabit bir eğri izler (1. aşama yeni oyuncu, 100. aşama en güçlü kahramanlar).
TN_MAX = 100
TN_P0, TN_BOSSK = 1500.0, 1.15
# Zorluk eğrisi: 1. kat ~1.500 güç, 50. kat (boss) ~90.000 güç, 100. kat (boss) ~850.000 güç = oyunun en son aşaması.
TN_MID, TN_TOP = 90000.0 / TN_BOSSK, 850000.0 / TN_BOSSK
TN_G1 = (TN_MID / TN_P0) ** (1.0 / 49)     # 1 → 50. kat
TN_G2 = (TN_TOP / TN_MID) ** (1.0 / 50)    # 50 → 100. kat
TN_EN_MAX, TN_EN_MS = 100, 180000       # istemcideki MAX_ENERGY / ENERGY_MS ile aynı
# (ad, arka plan, [(sprite, ad, savaş tarzı) ×3], boss)
TN_REG = [
    ("Çürümüş Kanalizasyon", "tu_bg1", [("tu_asitsican", "Asit Sıçanı", "fedai"), ("tu_zehirbalcik", "Zehir Balçığı", "mistik"), ("tu_kanalsurungen", "Kanal Sürüngeni", "akinci")], ("tu_b_lagimana", "Lağım Anası", "muhafiz")),
    ("Terk Edilmiş Maden Tüneli", "tu_bg2", [("tu_kristalbocek", "Kristal Böcek", "muhafiz"), ("tu_mutantmadenci", "Mutant Madenci", "binici"), ("tu_magarayarasa", "Mağara Yarasası", "fedai")], ("tu_b_kristaldev", "Kristal Dev", "muhafiz")),
    ("Çürük Kök Tüneli", "tu_bg3", [("tu_sportasiyici", "Spor Taşıyıcı", "mistik"), ("tu_kokucube", "Kök Ucubesi", "muhafiz"), ("tu_sulukkurt", "Sülük Solucanı", "fedai")], ("tu_b_sporkralice", "Spor Kraliçesi", "buyucu")),
    ("Kemik Tüneli", "tu_bg4", [("tu_kemikorumcek", "Kemik Örümceği", "fedai"), ("tu_mutantgul", "Mutant Gul", "akinci"), ("tu_kafataskume", "Kafatası Sürüsü", "ruhban")], ("tu_b_kemikkolos", "Kemik Kolosu", "muhafiz")),
    ("Taşkın Su Kanalı", "tu_bg5", [("tu_bataklikkurbaga", "Bataklık Kurbağası", "mistik"), ("tu_dokunacyilan", "Dokunaçlı Yılanbalığı", "fedai"), ("tu_curuktimsah", "Çürük Timsah", "binici")], ("tu_b_golhidra", "Göl Hidrası", "buyucu")),
    ("Kızıl Damar Tüneli", "tu_bg6", [("tu_kristalkurt", "Kristal Kurt", "akinci"), ("tu_kizilakrep", "Kızıl Akrep", "fedai"), ("tu_kristalbekci", "Kristal Bekçi", "muhafiz")], ("tu_b_kizilgolem", "Kızıl Çekirdek Golemi", "muhafiz")),
    ("Magma Tüneli", "tu_bg7", [("tu_magmasalyangoz", "Magma Salyangozu", "muhafiz"), ("tu_lavtazi", "Lav Tazısı", "akinci"), ("tu_kulucube", "Kül Ucubesi", "buyucu")], ("tu_b_magmabehemot", "Magma Behemotu", "binici")),
    ("Simyacı Tüneli", "tu_bg8", [("tu_simyaucube", "Simya Ucubesi", "mistik"), ("tu_dikislikimera", "Dikişli Kimera", "binici"), ("tu_siseruhu", "Şişe Ruhu", "buyucu")], ("tu_b_kimerasimyaci", "Kimera Simyacı", "ruhban")),
    ("Gölge Tüneli", "tu_bg9", [("tu_bosluksurungen", "Boşluk Sürüngeni", "fedai"), ("tu_gozkume", "Göz Kümesi", "buyucu"), ("tu_golgesolucan", "Gölge Solucanı", "akinci")], ("tu_b_bosluk", "Boşluk Yiyicisi", "ruhban")),
    ("Mutasyon Tüneli", "tu_bg10", [("tu_cokkollu", "Çok Kollu Ucube", "binici"), ("tu_etyigini", "Et Yığını Dev", "muhafiz"), ("tu_mutantejder", "Mutant Ejder Yavrusu", "buyucu")], ("tu_b_mutasyonana", "Mutasyonun Anası", "ruhban")),
]
# Görselleri henüz eklenmemiş olanlar için geçici yaratık ve arka planlar (görsel gelince TN_READY'e eklenir)
TN_READY = {"tu_bg1", "tu_bg2", "tu_bg4", "tu_bg5", "tu_bg6", "tu_bg7", "tu_bg8", "tu_bg10",
            "tu_asitsican", "tu_zehirbalcik", "tu_kanalsurungen", "tu_b_lagimana", "tu_kristalbocek", "tu_mutantmadenci", "tu_magarayarasa", "tu_b_kristaldev",
            "tu_sportasiyici", "tu_kokucube", "tu_sulukkurt", "tu_b_sporkralice", "tu_kemikorumcek", "tu_mutantgul", "tu_kafataskume", "tu_b_kemikkolos",
            "tu_kristalkurt", "tu_kizilakrep", "tu_kristalbekci", "tu_b_kizilgolem", "tu_magmasalyangoz", "tu_lavtazi", "tu_kulucube", "tu_b_magmabehemot",
            "tu_simyaucube", "tu_dikislikimera", "tu_siseruhu", "tu_b_kimerasimyaci"}
TN_PH_BG = ["yr_agiz", "yr_kristal", "yr_ruhkuyu", "yr_mahzen", "bataklik", "yr_kristal", "yr_lav", "yr_ocak", "yr_bosluk", "yr_cekirdek"]
TN_PH_MOB = [["yr_imp", "kertenkele", "yr_akrep", "yr_b_bekci"], ["bocek", "golem", "yr_magaraiblis", "dagdevi"], ["yr_tentakul", "or_agac", "yr_semender", "yr_b_boslukana"],
             ["yr_iskelet", "yr_gul", "yr_hayalet", "yr_b_kemikkral"], ["kertenkele", "hidra", "sahmaran", "or_sahmeran"], ["yr_cehennemit", "akrep", "yr_kemikgolem", "yr_b_lavtitan"],
             ["yr_semender", "cehennemkurdu", "yr_lavruh", "yr_magma"], ["cin", "gulyabani", "yr_hayalet", "erlik"], ["yr_golgesuikast", "yr_goz", "yr_tentakul", "yr_b_boslukana"],
             ["yr_bosluksovalye", "yr_kabus", "akejder", "yr_b_yarikkalbi"]]
# Mağaza: kimlik → (ad, jeton, sınır, dönem 'd' günlük / 'w' haftalık, ödül(L))
TN_SHOP = {
    "exp":   ("Tecrübe Paketi", 30, 10, "d", lambda L: {"exp": exp_unit(L) * 15}),
    "gold":  ("Altın Kesesi", 25, 10, "d", lambda L: {"gold": gold_unit(L) * 120}),
    "gems":  ("Elmas ×100", 600, 8, "e", lambda L: {"gems": 100}),   # etkinlik boyunca toplam 8 kez
    "gt1":   ("Güçlendirme Taşı I", 40, 20, "d", lambda L: {"mats": {"gt1": 1}}),
    "gt2":   ("Güçlendirme Taşı II", 120, 10, "d", lambda L: {"mats": {"gt2": 1}}),
    "gt3":   ("Güçlendirme Taşı III", 350, 5, "d", lambda L: {"mats": {"gt3": 1}}),
    "gt4":   ("Güçlendirme Taşı IV", 1000, 3, "w", lambda L: {"mats": {"gt4": 1}}),
    "gt5":   ("Güçlendirme Taşı V", 3000, 1, "w", lambda L: {"mats": {"gt5": 1}}),
    "mitik": ("Mitik Ekipman Sandığı", 4000, 1, "w", lambda L: {"items": [{"r": 5, "t": tier_of(L), "p": 0}]}),
}
TN_SHOP_ORDER = ["mitik", "gt5", "gt4", "gt3", "gt2", "gt1", "gems", "gold", "exp"]


def tn_cost(n):
    n = max(1, int(n))
    return 1 if n <= 5 else 2 if n <= 15 else 3 if n <= 30 else 4 if n <= 50 else 5 if n <= 75 else 6


def tn_jeton(n):
    return 2 + round(max(1, int(n)) * 0.55)


def tn_ptoz(n):
    """Her kat kazanımında jeton gibi az miktar Peri Tozu (1. kat 2, 50. kat 10, 100. kat 18)."""
    return 2 + max(1, int(n)) // 6


def tn_power(n):
    n = max(1, min(TN_MAX, int(n)))
    base = TN_P0 * TN_G1 ** (n - 1) if n <= 50 else TN_MID * TN_G2 ** (n - 50)
    return base * (TN_BOSSK if n % 10 == 0 else 1.0)


def tn_reg(n):
    return max(0, min(9, (max(1, int(n)) - 1) // 10))


def tn_bg(n):
    r = tn_reg(n)
    k = TN_REG[r][1]
    return "img/bt/%s.webp" % (k if k in TN_READY else TN_PH_BG[r])


def tn_mob(n):
    """Aşamanın yaratığı: (sprite yolu, ad, savaş tarzı)."""
    r = tn_reg(n)
    reg = TN_REG[r]
    if n % 10 == 0:
        k, ad, c = reg[3]
        ph = TN_PH_MOB[r][3]
    else:
        i = (n - 1) % 3
        k, ad, c = reg[2][i]
        ph = TN_PH_MOB[r][i]
    return "img/sp/e_%s.webp" % (k if k in TN_READY else ph), ad, c


def tn_week(t=None):
    y, w, _ = datetime.date.fromisoformat(ist_day(t)).isocalendar()
    return "%d-W%02d" % (y, w)


TN_VER = 2   # artırılırsa tüm oyuncuların tünel ilerlemesi, jetonları ve alım hakları sıfırlanır


def tn_event(now=None):
    """Yeraltı Tüneli etkinliği: Cumartesi 00:00 (TSİ) açılır, 3 gün açık kalır (Pazartesi 23:59'da kapanır).
    Dönüş: (açık mı, etkinlik kimliği, bitiş, sonraki açılış) — zamanlar epoch saniye."""
    now = time.time() if now is None else now
    t = now + 3 * 3600
    day0 = int(t // 86400) * 86400
    wd = datetime.datetime.fromtimestamp(day0, datetime.timezone.utc).weekday()          # Pzt=0 … Cmt=5
    start = day0 - ((wd - 5) % 7) * 86400                             # en son cumartesi 00:00 (TSİ)
    is_open = t < start + 3 * 86400
    if not is_open and TN_ERKEN <= now < start + 7 * 86400 - 3 * 3600 and start + 7 * 86400 - 3 * 3600 - TN_ERKEN < 7 * 86400:   # erken açılış: gelecek hafta sonunun etkinliği
        start += 7 * 86400
        is_open = True
    eid = datetime.datetime.fromtimestamp(start, datetime.timezone.utc).strftime("%Y-%m-%d")
    return is_open, eid, start + 3 * 86400 - 3 * 3600, start + 7 * 86400 - 3 * 3600


def tn_state(uid):
    st = kv_get("tunel:%d" % uid) or {}
    if not isinstance(st, dict):
        st = {}
    # Etkinlik bitince ilerleme ve harcanmamış jetonlar silinir; yeni açılışta herkes 1. kattan başlar.
    if st.get("v") != TN_VER:                 # yönetici sıfırlaması: tüm oyuncular baştan başlar
        st = {"m": 0, "j": 0, "buy": {}, "sp": [], "v": TN_VER}
        kv_set("tunel:%d" % uid, st)
    is_open, eid, _e, _n = tn_event()
    want = eid if is_open else "kapali"
    if st.get("ev") != want:
        if st.get("m") or st.get("j") or st.get("ev"):
            st["m"], st["j"], st["sp"] = 0, 0, []
        st["ev"] = want
        kv_set("tunel:%d" % uid, st)
    st.setdefault("m", 0)
    st.setdefault("j", 0)
    st.setdefault("buy", {})
    st.setdefault("sp", [])
    return st


def tn_energy(uid, st, now):
    """Kayıttaki dayanıklılık (zamanla dolan) − son kayıttan sonra Tünel'de harcanan."""
    r = q("SELECT state, updated FROM saves WHERE user_id = ?", (uid,), one=True)
    if not r:
        return 0
    try:
        s = json.loads(r["state"])
    except Exception:
        return 0
    en = int(s.get("energy") or 0)
    at = float(s.get("energyAt") or 0)
    if en < TN_EN_MAX and at > 0:
        en = min(TN_EN_MAX, en + int(max(0, now * 1000 - at) // TN_EN_MS))
    upd = float(r["updated"] or 0)
    st["sp"] = [x for x in st.get("sp", []) if isinstance(x, list) and len(x) == 2 and x[0] > upd and now - x[0] < 86400]
    return max(0, en - sum(int(x[1]) for x in st["sp"]))


def tn_spend(uid, st, cost, now):
    have = tn_energy(uid, st, now)
    if have < cost:
        raise HTTPException(409, "Yetersiz dayanıklılık (%d gerekli, sende %d)" % (cost, have))
    st["sp"].append([now, int(cost)])
    return have - cost


def tn_shop_pub(st, now):
    d, w = ist_day(now), tn_week(now)
    out = []
    for k in TN_SHOP_ORDER:
        ad, fiyat, lim, per, _f = TN_SHOP[k]
        b = st["buy"].get(k) or ["", 0]
        used = b[1] if b[0] == (d if per == "d" else st.get("ev", "") if per == "e" else w) else 0
        out.append({"id": k, "ad": ad, "j": fiyat, "lim": lim, "per": per, "left": max(0, lim - used)})
    return out


def tn_pub(uid, st, now):
    m = int(st["m"])
    nx = min(TN_MAX, m + 1)
    mob = tn_mob(nx)
    ev = tn_event(now)
    return {"open": ev[0], "end": ev[2], "nextOpen": ev[3] if not ev[0] else ev[3], "m": m, "max": TN_MAX, "j": int(st["j"]), "en": tn_energy(uid, st, now), "enMax": TN_EN_MAX,
            "next": {"n": nx, "cost": tn_cost(nx), "boss": nx % 10 == 0, "reg": TN_REG[tn_reg(nx)][0], "mob": mob[1], "mi": mob[0], "bg": tn_bg(nx),
                     "pw": round(tn_power(nx)), "w": tn_waves(nx), "c": [min(5, 2 + (nx - 1) // 20), min(5, 3 + (nx - 1) // 20)],
                     "fr": nx % 5 == 0, "frTop": 5 if nx > 50 else 4} if m < TN_MAX else None,
            "farm": {"n": m, "cost": tn_cost(m), "j": tn_jeton(m), "reg": TN_REG[tn_reg(m)][0], "bg": tn_bg(m)} if m > 0 else None,
            "regs": [r[0] for r in TN_REG], "shop": tn_shop_pub(st, now), "now": now, "fl": tn_fl()}


def tn_fl_info():
    """Her katın sabit bilgisi (istemcide kat seçimi için): [yaratık adı, görsel, enerji, aşama, [min,max yaratık], jeton, boss]."""
    out = []
    for n in range(1, TN_MAX + 1):
        mob = tn_mob(n)
        # [7] arka plan, [8] satırda gösterilecek iki yaratık görseli (sürü + lider/boss)
        k1 = tn_key(n, (n - 1) % 3)[0]
        k2 = tn_key(n, 3 if n % 10 == 0 else n % 3)[0]
        out.append([mob[1], mob[0], tn_cost(n), tn_waves(n), [min(5, 2 + (n - 1) // 20), min(5, 3 + (n - 1) // 20)], tn_jeton(n), 1 if n % 10 == 0 else 0,
                    tn_bg(n), ["img/sp/e_%s.webp" % k1, "img/sp/e_%s.webp" % k2]])
    return out


def tn_farm_rew(L, n, x, rng):
    rew = {"gold": round(gold_unit(L) * (3 + n * 0.08)) * x, "exp": round(exp_unit(L) * (1 + n * 0.03)) * x}
    mats = {}
    for _ in range(x):
        mats = gt_roll(YR_GT, mats)
    if mats:
        rew["mats"] = mats
    return rew


TN_FL = None


def tn_fl():
    global TN_FL
    if TN_FL is None:
        TN_FL = tn_fl_info()
    return TN_FL


def tn_rec_key():
    return "tunel_rec:%s:v%d" % (tn_event()[1], TN_VER)


def tn_rec_add(n, name, turns):
    """Kat rekorları (etkinlik başına): kaç oyuncu temizledi, en az turda temizleyen."""
    k = tn_rec_key()
    rec = kv_get(k) or {}
    r = rec.get(str(n)) or [0, "", 0]
    r[0] = int(r[0]) + 1
    if turns > 0 and (not r[2] or turns < r[2]):
        r[1], r[2] = name, int(turns)
    rec[str(n)] = r
    kv_set(k, rec)


def tunel(authorization):
    u = auth(authorization)
    now = time.time()
    me = json.loads(u["meta"] or "{}")
    L = max(1, min(80, int(me.get("l") or 1)))
    with LOCK:
        st = tn_state(u["id"])
        out = tn_pub(u["id"], st, now)
        out["rec"] = kv_get(tn_rec_key()) or {}
    out["gu"], out["eu"] = gold_unit(L), exp_unit(L)
    return out


def tn_waves(n):
    """Katın dalga (aşama) sayısı: 1–25. kat 2, 26–50. kat 3, 51–75. kat 4, 76–100. kat 5."""
    return min(5, 2 + (max(1, int(n)) - 1) // 25)


def tn_count(n, rng):
    """Bir dalgadaki yaratık sayısı: 1. katta 2–3, derine indikçe artar, en çok 5."""
    c = min(5, 2 + (max(1, int(n)) - 1) // 20)
    return min(5, c + (1 if rng.random() < 0.5 else 0))


def tn_key(n, i):
    """Yaratık görsel anahtarı (img/sp/e_<anahtar>.webp) ve adı: i=0..2 mutant, 3 boss."""
    r = tn_reg(n)
    reg = TN_REG[r]
    k, ad, _c = reg[3] if i == 3 else reg[2][i]
    return (k if k in TN_READY else TN_PH_MOB[r][i]), ad


TN_K = 1.0   # kalibrasyon: aynı güçteki kahraman ~%50 kazanır (tn_calib ile ayarlandı)
TN_WK = {2: 2.71, 3: 3.53, 4: 4.48, 5: 5.36}   # sim.run ile ölçüldü (×0.85): önerilen güçteki oyuncu ~%70 kazanır


def tn_stages(me, n, seed):
    """Kat: 2–5 dalga, her dalgada 2–5 mutant. Düşmanların toplam gücü katın güç değerine (tn_power) göre ölçeklenir."""
    rng = random.Random("tn:%s" % (seed,))
    pw = float(me.get("p") or 0) or (float(me.get("hp", 0) or 0) * 0.22 + float(me.get("atk", 0) or 0) * 2.4 + float(me.get("def", 0) or 0) * 1.9)
    s = tn_power(n) / max(50.0, pw)
    W = tn_waves(n)
    k = TN_K * TN_WK.get(W, 1.0) * s
    L = int(me.get("l") or 1)
    out = []
    for w in range(W):
        cnt = tn_count(n, rng)
        last = w == W - 1
        boss_floor = last and n % 10 == 0
        lead_i = 3 if boss_floor else rng.randrange(3)
        mob_i = rng.randrange(3)
        lk, ln = tn_key(n, lead_i)
        mk, mname = tn_key(n, mob_i)
        lw = 2.2 if boss_floor else 1.0          # boss dalgasında liderin payı daha büyük
        tot = lw + (cnt - 1)
        hp = float(me.get("hp", 0) or 0) * k / W
        atk = float(me.get("atk", 0) or 0) * k / W
        df = float(me.get("def", 0) or 0) * min(1.0, 0.55 + 0.45 * s)
        lead = {"key": lk, "name": ln, "lv": L, "hp": max(1, round(hp * lw / tot)), "atk": max(1, round(atk * lw / tot)), "def": round(df),
                "crit": 10, "ab": ["ezme", "kukreme"] if boss_floor else []}
        mob = {"key": mk, "name": mname, "hp": max(1, round(hp / tot)), "atk": max(1, round(atk / tot)), "def": round(df * 0.85)}
        out.append({"kind": "boss" if boss_floor else "wave", "boss": lead, "mob": mob if cnt > 1 else None, "total": cnt - 1,
                    "active": cnt - 1, "special_every": 3, "enrage": 20, "rocks": 0})
    return out


def tn_first_rew(L, n):
    """Her 5 katta bir ilk temizleme ödülü: altın, tecrübe ve rastgele seviyede Güçlendirme Taşı (50. kattan sonra V'e kadar)."""
    if n % 5:
        return None
    top = 5 if n > 50 else 4
    t = R.randint(1, top)
    return {"gold": round(gold_unit(L) * (20 + n * 0.8)), "exp": round(exp_unit(L) * (6 + n * 0.25)), "mats": {"gt%d" % t: 1}}


def tunel_savas(b, authorization):
    """Bir sonraki kata meydan okuma (dayanıklılık harcar). Kat 2–5 dalgadan oluşur; tüm dalgalar temizlenince kat açılır.
    Her 5 katta bir ilk temizleme ödülü verilir."""
    u = auth(authorization)
    if not tn_event()[0]:
        raise HTTPException(403, "Yeraltı Tüneli şu an kapalı. Her cumartesi açılır, 3 gün açık kalır.")
    now = time.time()
    me = yr_me(u)
    with LOCK:
        st = tn_state(u["id"])
        m = int(st["m"])
        again = bool((b or {}).get("tekrar"))
        want = int((b or {}).get("n") or 0)
        if want and 1 <= want <= m:
            again, n = True, want            # geçilmiş herhangi bir katı tekrar oyna (farm)
        elif again:
            if m < 1:
                raise HTTPException(409, "Önce 1. katı temizlemelisin")
            n = m
        else:
            if m >= TN_MAX:
                again, n = True, TN_MAX
            else:
                n = m + 1
        tn_spend(u["id"], st, tn_cost(n), now)
        st["sd"] = int(st.get("sd", 0)) + 1
        kv_set("tunel:%d" % u["id"], st)
    seed = (u["id"], n, st["sd"])
    res = sim.run([sim.player_from_meta(me)], tn_stages(me, n, seed), stage_turns=30, seed=repr(seed), rest=0.1)
    win = bool(res.get("win"))
    res.update({"kind": "tn", "title": "Yeraltı Tüneli · %d. kat" % n, "bg": tn_bg(n)})
    rew = None
    with LOCK:
        st = tn_state(u["id"])
        L = max(1, min(80, int(me.get("l") or 1)))
        if win and again and 1 <= n <= int(st["m"]):
            # ulaşılan son katta tekrar savaş: jeton + biraz altın / tecrübe, taş şansı
            jt = tn_jeton(n)
            st["j"] = int(st["j"]) + jt
            rew = tn_farm_rew(L, n, 1, R)
            rew.setdefault("mats", {})["ptoz"] = rew.get("mats", {}).get("ptoz", 0) + tn_ptoz(n)
            grant_add(u["id"], rew)
            rew = dict(rew, tj=jt)
        elif win and not again and int(st["m"]) == n - 1:
            st["m"] = n
            try:
                tn_rec_add(n, u["username"], len(res.get("turns") or []))
            except Exception:
                pass
            jt = tn_jeton(n)
            st["j"] = int(st["j"]) + jt
            rew = tn_farm_rew(L, n, 1, R)             # her kazanımda: jeton + az altın / tecrübe
            fr = tn_first_rew(L, n)                   # her 5 katta bir ilk temizleme ödülü
            if fr:
                rew["gold"] = rew.get("gold", 0) + fr["gold"]
                rew["exp"] = rew.get("exp", 0) + fr["exp"]
                mm = dict(rew.get("mats") or {})
                for k, v in fr["mats"].items():
                    mm[k] = mm.get(k, 0) + v
                rew["mats"] = mm
            rew.setdefault("mats", {})["ptoz"] = rew.get("mats", {}).get("ptoz", 0) + tn_ptoz(n)
            grant_add(u["id"], rew)
            rew = dict(rew, tj=jt)
        kv_set("tunel:%d" % u["id"], st)
        out = tn_pub(u["id"], st, now)
    out.update({"win": win, "rep": res, "n": n, "rew": rew, "cost": tn_cost(n), "again": again})
    with LOCK:
        out["rec"] = kv_get(tn_rec_key()) or {}
    L2 = max(1, min(80, int(me.get("l") or 1)))
    out["gu"], out["eu"] = gold_unit(L2), exp_unit(L2)
    return out


def tunel_tara(b, authorization):
    """Tarama kaldırıldı: oyuncu ulaştığı son katta tekrar savaşır (/api/tunel/savas, tekrar=1)."""
    u = auth(authorization)
    raise HTTPException(410, "Tarama kaldırıldı. Ulaştığın son katta tekrar savaşabilirsin.")
    if not tn_event()[0]:
        raise HTTPException(403, "Yeraltı Tüneli şu an kapalı. Her cumartesi açılır, 3 gün açık kalır.")
    now = time.time()
    x = 5 if int((b or {}).get("x") or 1) >= 5 else 1
    me = json.loads(u["meta"] or "{}")
    L = max(1, min(80, int(me.get("l") or 1)))
    with LOCK:
        st = tn_state(u["id"])
        n = int(st["m"])
        if n < 1:
            raise HTTPException(409, "Önce 1. aşamayı geçmelisin")
        have = tn_energy(u["id"], st, now)
        x = min(x, have // tn_cost(n)) if have >= tn_cost(n) else x
        tn_spend(u["id"], st, tn_cost(n) * x, now)
        jt = tn_jeton(n) * x
        st["j"] = int(st["j"]) + jt
        rew = tn_farm_rew(L, n, x, R)
        grant_add(u["id"], rew)
        kv_set("tunel:%d" % u["id"], st)
        out = tn_pub(u["id"], st, now)
    rew["tj"] = jt
    out.update({"rew": rew, "x": x, "n": n, "cost": tn_cost(n) * x})
    return out


def tunel_al(b, authorization):
    """Yeraltı Mağazası: jetonla ödül satın alma (günlük / haftalık sınırlı)."""
    u = auth(authorization)
    if not tn_event()[0]:
        raise HTTPException(403, "Yeraltı Tüneli şu an kapalı. Her cumartesi açılır, 3 gün açık kalır.")
    now = time.time()
    k = str((b or {}).get("id") or "")
    if k not in TN_SHOP:
        raise HTTPException(404, "Ürün bulunamadı")
    ad, fiyat, lim, per, f = TN_SHOP[k]
    me = json.loads(u["meta"] or "{}")
    L = max(1, min(80, int(me.get("l") or 1)))
    with LOCK:
        st = tn_state(u["id"])
        key = ist_day(now) if per == "d" else st.get("ev", "") if per == "e" else tn_week(now)
        bb = st["buy"].get(k) or ["", 0]
        used = bb[1] if bb[0] == key else 0
        if used >= lim:
            raise HTTPException(409, "Bu ürünün %s sınırına ulaştın" % ("günlük" if per == "d" else "etkinlik" if per == "e" else "haftalık"))
        if int(st["j"]) < fiyat:
            raise HTTPException(409, "Yetersiz Yeraltı Jetonu")
        st["j"] = int(st["j"]) - fiyat
        st["buy"][k] = [key, used + 1]
        rew = f(L)
        grant_add(u["id"], rew)
        kv_set("tunel:%d" % u["id"], st)
        out = tn_pub(u["id"], st, now)
    out.update({"rew": rew, "ad": ad})
    return out


# ======================= Kayıp Atlantis Etkinliği (1 Hafta) =======================
ATL_ID = "atlantis1"
ATL_GUN = 7

def atl_ev():
    d = kv_get("atl_ev")
    now = time.time()
    if not isinstance(d, dict) or d.get("id") != ATL_ID or not d.get("end"):
        d = {"id": ATL_ID, "start": now, "end": now + ATL_GUN * 86400}
        kv_set("atl_ev", d)
    return d

def atl_status():
    d = atl_ev()
    now = time.time()
    return {"id": d["id"], "start": d["start"], "end": d["end"], "now": now, "active": now < float(d["end"])}

ROUTES = {
    ("GET", "/api/admin/incele"): lambda b, a, qs: admin_incele(qs),
    ("GET", "/api/health"): lambda b, a, qs: health(),
    ("GET", "/api/atlantis/status"): lambda b, a, qs: atl_status(),
    ("GET", "/"): lambda b, a, qs: {"ok": True, "mesaj": "Ejderhan sunucusu çalışıyor. Durum: /api/health"},
    ("POST", "/api/register"): lambda b, a, qs: register(Obj(b, username="", password="")),
    ("POST", "/api/login"): lambda b, a, qs: login(Obj(b, username="", password="")),
    ("POST", "/api/sifre"): lambda b, a, qs: sifre_degistir(Obj(b, old="", new=""), a),
    ("GET", "/api/chars"): lambda b, a, qs: chars_list(a),
    ("POST", "/api/chars/new"): lambda b, a, qs: chars_new(a),
    ("POST", "/api/chars/pick"): lambda b, a, qs: chars_pick(Obj(b, id=0), a),
    ("POST", "/api/krallik/ata"): lambda b, a, qs: krallik_ata(a),
    ("GET", "/api/google/basla"): lambda b, a, qs: google_basla(qs),
    ("GET", "/api/google/donus"): lambda b, a, qs: google_donus(qs),
    ("GET", "/api/google/sonuc"): lambda b, a, qs: google_sonuc(qs),
    ("POST", "/api/google/kayit"): lambda b, a, qs: google_kayit(Obj(b, n="", username="")),
    ("POST", "/api/google/bagla"): lambda b, a, qs: google_bagla(Obj(b, n="", k=""), a),
    ("POST", "/api/google/kaldir"): lambda b, a, qs: google_kaldir(a),
    ("GET", "/api/google/durum"): lambda b, a, qs: google_durum(a),
    ("POST", "/api/nick"): lambda b, a, qs: set_nick(Obj(b, nick=""), a),
    ("POST", "/api/isim/al"): lambda b, a, qs: isim_al(b or {}, a),
    ("POST", "/api/isim/degistir"): lambda b, a, qs: isim_degistir(b or {}, a),
    ("POST", "/api/logout"): lambda b, a, qs: logout(a),
    ("GET", "/api/me"): lambda b, a, qs: me(a),
    ("PUT", "/api/save"): lambda b, a, qs: save(Obj(b, state={}, meta={}, rev=0), a),
    ("GET", "/api/chat"): lambda b, a, qs: chat(int((qs.get("since") or ["0"])[0] or 0), a),
    ("POST", "/api/chat"): lambda b, a, qs: chat_post(Obj(b, ch="", text="", sys=False), a),
    ("GET", "/api/players"): lambda b, a, qs: players(a),
    ("GET", "/api/arena"): lambda b, a, qs: arena(a),
    ("GET", "/api/heykel"): lambda b, a, qs: heykel(a),
    ("GET", "/api/kardes"): lambda b, a, qs: kardes_state(a),
    ("GET", "/api/durum"): lambda b, a, qs: durum(a),
    ("GET", "/api/goblin"): lambda b, a, qs: goblin(a),
    ("GET", "/api/tunel"): lambda b, a, qs: tunel(a),
    ("POST", "/api/tunel/savas"): lambda b, a, qs: tunel_savas(b or {}, a),
    ("POST", "/api/tunel/tara"): lambda b, a, qs: tunel_tara(b or {}, a),
    ("POST", "/api/tunel/al"): lambda b, a, qs: tunel_al(b or {}, a),
    ("GET", "/api/yarik"): lambda b, a, qs: yarik(a),
    ("POST", "/api/yarik/basla"): lambda b, a, qs: yarik_basla(b or {}, a),
    ("POST", "/api/yarik/kapi"): lambda b, a, qs: yarik_kapi(b or {}, a),
    ("POST", "/api/yarik/nesne"): lambda b, a, qs: yarik_nesne(b or {}, a),
    ("POST", "/api/yarik/sec"): lambda b, a, qs: yarik_sec(b or {}, a),
    ("POST", "/api/yarik/geri"): lambda b, a, qs: yarik_geri(b or {}, a),
    ("POST", "/api/yarik/ileri"): lambda b, a, qs: yarik_ileri(b or {}, a),
    ("POST", "/api/goblin/al"): lambda b, a, qs: goblin_al(b or {}, a),
    ("GET", "/api/arkadas"): lambda b, a, qs: arkadas_state(a),
    ("POST", "/api/arkadas/ekle"): lambda b, a, qs: arkadas_ekle(b or {}, a),
    ("POST", "/api/arkadas/kabul"): lambda b, a, qs: arkadas_kabul(b or {}, a),
    ("POST", "/api/arkadas/red"): lambda b, a, qs: arkadas_red(b or {}, a),
    ("POST", "/api/arkadas/sil"): lambda b, a, qs: arkadas_sil(b or {}, a),
    ("POST", "/api/arkadas/kalp"): lambda b, a, qs: arkadas_kalp(b or {}, a),
    ("POST", "/api/arkadas/enerji"): lambda b, a, qs: arkadas_enerji(b or {}, a),
    ("POST", "/api/kardes/teklif"): lambda b, a, qs: kardes_teklif(b or {}, a),
    ("POST", "/api/kardes/kabul"): lambda b, a, qs: kardes_kabul(b or {}, a),
    ("POST", "/api/kardes/red"): lambda b, a, qs: kardes_red(b or {}, a),
    ("POST", "/api/kardes/boz"): lambda b, a, qs: kardes_boz(a),
    ("POST", "/api/kardes/ilerle"): lambda b, a, qs: kardes_ilerle(b or {}, a),
    ("GET", "/api/arena/hafta"): lambda b, a, qs: arena_hafta(a),
    ("POST", "/api/arena/saldir"): lambda b, a, qs: arena_saldir(b or {}, a),
    ("GET", "/api/arena/rapor"): lambda b, a, qs: arena_rapor(a),
    ("GET", "/api/arena/rapor1"): lambda b, a, qs: arena_rapor_one(int((qs.get("id") or ["0"])[0] or 0), a),
    ("POST", "/api/arena/sandik"): lambda b, a, qs: arena_sandik(b or {}, a),
    ("GET", "/api/mail"): lambda b, a, qs: mail_list(a),
    ("POST", "/api/mail/read"): lambda b, a, qs: mail_read(Obj(b, id=0), a),
    ("POST", "/api/mail/readall"): lambda b, a, qs: mail_readall(Obj(b, kinds=[]), a),
    ("POST", "/api/mail/claim"): lambda b, a, qs: mail_claim(Obj(b, id=0), a),
    ("GET", "/api/yumurta"): lambda b, a, qs: yum_info(a),
    ("POST", "/api/yumurta/topla"): lambda b, a, qs: yum_topla(a),
    ("POST", "/api/yumurta/al"): lambda b, a, qs: yum_al(Obj(b, id=""), a),
    ("POST", "/api/shop/stamina"): lambda b, a, qs: shop_stamina(a),
    ("POST", "/api/mail/delete"): lambda b, a, qs: mail_delete(Obj(b, id=0), a),
    ("GET", "/api/report"): lambda b, a, qs: report(int((qs.get("id") or ["0"])[0] or 0), a),
    ("GET", "/api/wb"): lambda b, a, qs: wb_info(a),
    ("GET", "/api/live"): lambda b, a, qs: live_get(a),
    ("GET", "/api/kizak"): lambda b, a, qs: kz_info(a),
    ("POST", "/api/kizak/basla"): lambda b, a, qs: kz_basla(a),
    ("POST", "/api/kizak/bitir"): lambda b, a, qs: kz_bitir(b, a),
    ("POST", "/api/noelpk/ac"): lambda b, a, qs: noelpk_ac(a),
    ("POST", "/api/live/done"): lambda b, a, qs: live_done(Obj(b, id=""), a),
    ("POST", "/api/wb/join"): lambda b, a, qs: wb_join(a),
    ("POST", "/api/wb/leave"): lambda b, a, qs: wb_leave(a),
    ("GET", "/api/dg"): lambda b, a, qs: dg_info(a),
    ("POST", "/api/dg/join"): lambda b, a, qs: dg_join(Obj(b, id=""), a),
    ("POST", "/api/dg/leave"): lambda b, a, qs: dg_leave(a),
    ("GET", "/api/guild"): lambda b, a, qs: guild_info(a),
    ("POST", "/api/guild/create"): lambda b, a, qs: guild_create(Obj(b, name="", tag="", em="kurukafa"), a),
    ("POST", "/api/guild/join"): lambda b, a, qs: guild_join(Obj(b, id=0), a),
    ("POST", "/api/guild/leave"): lambda b, a, qs: guild_leave(a),
    ("POST", "/api/guild/role"): lambda b, a, qs: guild_role(Obj(b, user="", role=""), a),
    ("POST", "/api/guild/build"): lambda b, a, qs: guild_build(Obj(b, b=""), a),
    ("POST", "/api/guild/donate"): lambda b, a, qs: guild_donate(Obj(b, gold=0), a),
    ("POST", "/api/raid/start"): lambda b, a, qs: raid_start(Obj(b, tier=0), a),
    ("POST", "/api/raid/join"): lambda b, a, qs: raid_join(a),
    ("POST", "/api/gwar/register"): lambda b, a, qs: war_register(a),
    ("POST", "/api/gwar/join"): lambda b, a, qs: war_join(a),
    ("POST", "/api/gwar/attack"): lambda b, a, qs: war_attack(a),
    ("GET", "/api/guild/rank"): lambda b, a, qs: (auth(a), guild_rank((qs.get("by") or ["power"])[0]))[1],
    ("GET", "/api/market"): lambda b, a, qs: market_list_view((qs.get("cat") or ["tum"])[0], a, (qs.get("slot") or [""])[0]),
    ("POST", "/api/market/quote"): lambda b, a, qs: market_quote(Obj(b, item=None), a),
    ("GET", "/api/orders"): lambda b, a, qs: orders_view(a),
    ("POST", "/api/orders/new"): lambda b, a, qs: order_new(Obj(b, spec=None), a),
    ("POST", "/api/orders/cancel"): lambda b, a, qs: order_cancel(Obj(b, id=0), a),
    ("POST", "/api/orders/offer"): lambda b, a, qs: order_offer(Obj(b, id=0, item=None, price=0), a),
    ("POST", "/api/orders/accept"): lambda b, a, qs: order_accept(Obj(b, id=0), a),
    ("POST", "/api/orders/reject"): lambda b, a, qs: order_reject(Obj(b, id=0), a),
    ("GET", "/api/market/mine"): lambda b, a, qs: market_mine(a),
    ("POST", "/api/market/list"): lambda b, a, qs: market_post(Obj(b, item=None, mat="", n=1, price=0), a),
    ("POST", "/api/market/buy"): lambda b, a, qs: market_buy(Obj(b, id=0), a),
    ("POST", "/api/market/cancel"): lambda b, a, qs: market_cancel(Obj(b, id=0), a),
    ("GET", "/api/tourn"): lambda b, a, qs: tourn_info(a),
    ("GET", "/api/kw"): lambda b, a, qs: kw_info(a),
    ("POST", "/api/kw/order"): lambda b, a, qs: kw_order(Obj(b, castle="", kind=""), a),
    ("POST", "/api/kw/join"): lambda b, a, qs: kw_join(Obj(b, castle=""), a),
    ("POST", "/api/kw/run"): lambda b, a, qs: el_run(a),
    ("POST", "/api/kw/vote"): lambda b, a, qs: el_vote(Obj(b, id=0), a),
    ("POST", "/api/tourn/join"): lambda b, a, qs: tourn_join(a),
    ("POST", "/api/tourn/leave"): lambda b, a, qs: tourn_leave(a),
    ("GET", "/api/town"): lambda b, a, qs: town(qs, a),
    ("GET", "/api/maden"): lambda b, a, qs: maden_info(a),
    ("POST", "/api/maden/kaz"): lambda b, a, qs: maden_kaz(Obj(b, id=0), a),
    ("POST", "/api/maden/iptal"): lambda b, a, qs: maden_iptal(a),
    ("POST", "/api/ruh/duyur"): lambda b, a, qs: ruh_duyur(Obj(b, id=""), a),
    ("GET", "/api/orman"): lambda b, a, qs: orman_state(qs, a),
    ("POST", "/api/orman/kes"): lambda b, a, qs: orman_kes(b or {}, a),
    ("POST", "/api/orman/sandik"): lambda b, a, qs: orman_sandik(b or {}, a),
    ("POST", "/api/orman/ceza"): lambda b, a, qs: orman_ceza_ok(b or {}, a),
    ("POST", "/api/orman/saldir"): lambda b, a, qs: orman_saldir(b or {}, a),
    ("POST", "/api/yetenek/sifirla"): lambda b, a, qs: yetenek_sifirla(a),
    ("POST", "/api/peri/cagir"): lambda b, a, qs: peri_cagir(b, a),
    ("POST", "/api/yumurta/ac"): lambda b, a, qs: yumurta_ac(b, a),
    ("GET", "/api/giris"): lambda b, a, qs: giris_info(a),
    ("POST", "/api/giris/al"): lambda b, a, qs: giris_al(a),
    ("POST", "/api/dostluk"): lambda b, a, qs: dostluk(b or {}, a),
    ("POST", "/api/maden/bitir"): lambda b, a, qs: maden_bitir(Obj(b, id=0), a),
    ("POST", "/api/town/st"): lambda b, a, qs: town_state(b, a),
    ("GET", "/api/profile"): lambda b, a, qs: profile((qs.get("name") or [""])[0], a),
    ("POST", "/api/dm/send"): lambda b, a, qs: dm_send(Obj(b, to="", text=""), a),
    ("GET", "/api/dm/threads"): lambda b, a, qs: dm_threads(a),
    ("GET", "/api/dm"): lambda b, a, qs: dm_get((qs.get("with") or [""])[0], int((qs.get("since") or ["0"])[0] or 0), a),
    ("GET", "/api/gm/list"): lambda b, a, qs: gm_list(a),
    ("POST", "/api/gm/act"): lambda b, a, qs: gm_act(Obj(b, act="", user="", mins=0), a),
    ("POST", "/api/gm/gift"): lambda b, a, qs: gm_gift(b, a),
}


import kervan
ROUTES.update(kervan.routes(globals()))


# ======================= LONCA: ODUN / REÇİNE BAĞIŞI · BİNA ODUN MALİYETİ · LONCA TALENTLERİ =======================
for _c, _d in (("wood", "INTEGER NOT NULL DEFAULT 0"), ("resin", "INTEGER NOT NULL DEFAULT 0"), ("tal", "TEXT NOT NULL DEFAULT '{}'"),
               ("tup_t", "TEXT"), ("tup_end", "REAL NOT NULL DEFAULT 0")):
    try:
        db.execute(f"ALTER TABLE guilds ADD COLUMN {_c} {_d}")
    except Exception:
        pass
db.commit()

# 5 talent · her biri 10 seviye · seviye başına +%1 (maks %10). Aynı anda tek talent yükselir.
# Süre: 12.3 saat × (sv+1)^1.5 → bir talent ~73 gün, tüm ağaç ~1 yıl.
TAL_IDS = ("atk", "def", "hp", "exp", "gold")
TAL_NAMES = {"atk": "Keskin Çelik", "def": "Demir Duvar", "hp": "Yaşam Pınarı", "exp": "Bilgelik", "gold": "Hazine Bilgisi"}
TAL_MAX = 10
TAL_DIV = float(os.environ.get("TAL_TIME_DIV") or 1)


def tal_gold(lv):
    return int(round(500000 * (lv + 1) ** 1.6, -3))


def tal_resin(lv):
    return int(round(3.3 * (lv + 1) ** 1.3))


def tal_time(lv):
    return max(5, int(12.3 * 3600 * (lv + 1) ** 1.5 / TAL_DIV))


def gb_wood(lv):
    return int(round(2500 * (lv + 1) ** 1.6, -2))


def t_tick(gid):
    with LOCK:
        g = db.execute("SELECT id, tal, tup_t, tup_end FROM guilds WHERE id = ?", (gid,)).fetchone()
        if g and g["tup_t"] and g["tup_end"] <= time.time():
            t = json.loads(g["tal"] or "{}")
            lv = int(t.get(g["tup_t"], 0)) + 1
            t[g["tup_t"]] = min(TAL_MAX, lv)
            db.execute("UPDATE guilds SET tal = ?, tup_t = NULL, tup_end = 0 WHERE id = ?", (json.dumps(t), gid))
            db.commit()
            sys_chat(f"lonca:{gid}", f"Lonca Talenti {TAL_NAMES.get(g['tup_t'], g['tup_t'])} Sv. {lv} oldu. Tüm üyeler +%{lv} bonus alıyor.")


def guild_build(c, authorization):
    u = auth(authorization)
    m = need_member(u)
    if m["role"] not in ("baskan", "yetkili"):
        raise HTTPException(403, "Binaları yalnızca başkan veya yetkili yükseltebilir")
    if c.b not in GB_IDS:
        raise HTTPException(400, "Geçersiz bina")
    g_tick(m["guild_id"])
    with LOCK:
        g = db.execute("SELECT * FROM guilds WHERE id = ?", (m["guild_id"],)).fetchone()
        if g["up_b"]:
            raise HTTPException(409, "Zaten bir bina yükseltiliyor")
        b = json.loads(g["b"] or "{}")
        lv = int(b.get(c.b, 0))
        if lv >= 10:
            raise HTTPException(400, "Bina en yüksek seviyede")
        cost, wood = gb_cost(lv), gb_wood(lv)
        if g["gold"] < cost:
            raise HTTPException(400, f"Lonca deposunda yeterli altın yok ({cost:,})".replace(",", "."))
        if g["wood"] < wood:
            raise HTTPException(400, f"Lonca deposunda yeterli odun yok ({wood:,})".replace(",", "."))
        db.execute("UPDATE guilds SET gold = gold - ?, wood = wood - ?, up_b = ?, up_end = ? WHERE id = ?", (cost, wood, c.b, time.time() + gb_time(lv), g["id"]))
        db.commit()
    return guild_info(authorization)


def guild_donate_mat(c, authorization):
    u = auth(authorization)
    m = need_member(u)
    k = str(c.k or "")
    if k not in ("odun", "recine"):
        raise HTTPException(400, "Geçersiz malzeme")
    n = int(c.n or 0)
    if n < 1 or n > 10_000_000:
        raise HTTPException(400, "Geçersiz miktar")
    take(u["id"], mat=k, n=n)
    col = "wood" if k == "odun" else "resin"
    pts = max(1, n // 20) if k == "odun" else n * 50
    with LOCK:
        db.execute(f"UPDATE guilds SET {col} = {col} + ?, xp = xp + ? WHERE id = ?", (n, pts, m["guild_id"]))
        db.execute("UPDATE gmembers SET contrib = contrib + ? WHERE user_id = ?", (pts, u["id"]))
        db.commit()
    return guild_info(authorization)


def guild_talent(c, authorization):
    u = auth(authorization)
    m = need_member(u)
    if m["role"] not in ("baskan", "yetkili"):
        raise HTTPException(403, "Talentleri yalnızca başkan veya yetkili yükseltebilir")
    t_id = str(c.t or "")
    if t_id not in TAL_IDS:
        raise HTTPException(400, "Geçersiz talent")
    t_tick(m["guild_id"])
    with LOCK:
        g = db.execute("SELECT * FROM guilds WHERE id = ?", (m["guild_id"],)).fetchone()
        if g["tup_t"]:
            raise HTTPException(409, "Zaten bir talent yükseltiliyor")
        t = json.loads(g["tal"] or "{}")
        lv = int(t.get(t_id, 0))
        if lv >= TAL_MAX:
            raise HTTPException(400, "Talent en yüksek seviyede")
        gold, resin = tal_gold(lv), tal_resin(lv)
        if g["gold"] < gold:
            raise HTTPException(400, f"Lonca deposunda yeterli altın yok ({gold:,})".replace(",", "."))
        if g["resin"] < resin:
            raise HTTPException(400, f"Lonca deposunda yeterli reçine yok ({resin})")
        db.execute("UPDATE guilds SET gold = gold - ?, resin = resin - ?, tup_t = ?, tup_end = ? WHERE id = ?", (gold, resin, t_id, time.time() + tal_time(lv), g["id"]))
        db.commit()
    return guild_info(authorization)


_tal_old_guild_info = guild_info


def guild_info(authorization):
    r = _tal_old_guild_info(authorization)
    if not r.get("guild"):
        return r
    gid = r["guild"]["id"]
    t_tick(gid)
    g = q("SELECT wood, resin, tal, tup_t, tup_end FROM guilds WHERE id = ?", (gid,), one=True)
    r["guild"].update({"wood": g["wood"], "resin": g["resin"], "tal": json.loads(g["tal"] or "{}"),
                       "tup": {"t": g["tup_t"], "end": g["tup_end"]} if g["tup_t"] else None,
                       "talc": {"gold": [tal_gold(i) for i in range(TAL_MAX)], "resin": [tal_resin(i) for i in range(TAL_MAX)], "time": [tal_time(i) for i in range(TAL_MAX)]},
                       "woodc": [gb_wood(i) for i in range(10)]})
    return r


ROUTES.update({
    ("POST", "/api/guild/donate_mat"): lambda b, a, qs: guild_donate_mat(Obj(b, k="", n=0), a),
    ("POST", "/api/guild/talent"): lambda b, a, qs: guild_talent(Obj(b, t=""), a),
    ("POST", "/api/guild/build"): lambda b, a, qs: guild_build(Obj(b, b=""), a),
    ("GET", "/api/guild"): lambda b, a, qs: guild_info(a),
})





RATE = {}   # (kimlik, yol) -> son istek zamanları; hile programlarının seri istek atmasını engeller
RATE_LIM = {"/api/isim/al": (10, 60), "/api/isim/degistir": (6, 60), "/api/tunel/savas": (30, 60), "/api/tunel/tara": (40, 60), "/api/tunel/al": (40, 60), "/api/giris/al": (10, 60), "/api/peri/cagir": (30, 60), "/api/yumurta/ac": (30, 60), "/api/yarik/kapi": (40, 60), "/api/yarik/nesne": (60, 60), "/api/yarik/sec": (40, 60), "/api/yarik/geri": (30, 60), "/api/yarik/ileri": (30, 60), "/api/goblin/al": (20, 60), "/api/dostluk": (12, 60), "/api/vadi/basla": (30, 60), "/api/vadi/bitir": (12, 60), "/api/meslek/sec": (10, 60), "/api/orman/saldir": (12, 60), "/api/orman/kes": (20, 60), "/api/arena/sandik": (20, 60), "/api/arena/saldir": (12, 60), "/api/kardes/teklif": (10, 60), "/api/kardes/ilerle": (40, 60), "/api/arkadas/ekle": (15, 60), "/api/arkadas/kalp": (60, 60), "/api/save": (150, 60), "/api/login": (20, 60), "/api/register": (8, 600), "/api/google/basla": (20, 60), "/api/google/sonuc": (90, 60), "/api/google/kayit": (8, 600), "/api/google/bagla": (10, 60), "/api/mail/claim": (90, 60), "/api/gwar/attack": (10, 60), "/api/market/buy": (30, 60)}


def rate_hit(who, path):
    lim, win = RATE_LIM.get(path, (240, 60))
    now = time.time()
    with LOCK:
        k = (who[-40:], path if path in RATE_LIM else "*")
        ts = [t for t in RATE.get(k, ()) if now - t < win]
        hit = len(ts) >= lim
        if not hit:
            ts.append(now)
        RATE[k] = ts
        if len(RATE) > 20000:
            for kk in [kk for kk, v in RATE.items() if not v or now - v[-1] > 600]:
                RATE.pop(kk, None)
    return hit


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _send(self, code, obj):
        data = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode()
        gz = len(data) > 800 and "gzip" in (self.headers.get("Accept-Encoding") or "")
        if gz:   # giden trafiği azaltır (Render ücretsiz kota)
            data = gzip.compress(data, 5)
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        if gz:
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Vary", "Accept-Encoding")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type, X-Cihaz, X-Otm, X-Ej-Client")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _raw(self, r):
        data = r.body.encode() if isinstance(r.body, str) else r.body
        self.send_response(r.code)
        self.send_header("Content-Type", r.ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (r.headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def do_OPTIONS(self):
        self._send(204 if False else 200, {})

    def _handle(self, method):
        u = urlparse(self.path)
        path = re.sub(r"^.*?(/api/)", r"\1", u.path)
        fn = ROUTES.get((method, path))
        if not fn:
            return self._send(404, {"detail": "Bulunamadı"})
        REQ.ip = (self.headers.get("X-Forwarded-For") or self.client_address[0] or "").split(",")[0].strip()[:64]
        REQ.dev = (self.headers.get("X-Cihaz") or "").strip()[:64]
        if path.startswith("/api/") and path not in ("/api/health",) and hw_blocked():
            return self._send(403, {"detail": "Bu cihaz ve bağlantı oyundan kalıcı olarak yasaklandı."})
        if path.startswith("/api/") and path != "/api/health" and not path.startswith("/api/google/") and method != "OPTIONS":
            why = istemci_red(self.headers)
            if why:
                return self._send(403, {"detail": why})
        who = self.headers.get("Authorization") or REQ.ip
        if rate_hit(who, path):
            return self._send(429, {"detail": "Çok fazla istek. Biraz yavaşla."})
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n > 8_000_000:
                raise HTTPException(413, "İstek çok büyük")
            body = json.loads(self.rfile.read(n) or b"{}") if n else {}
            if not isinstance(body, dict):
                raise HTTPException(400, "Geçersiz istek")
            res = fn(body, self.headers.get("Authorization"), parse_qs(u.query))
            if isinstance(res, RawResp):
                return self._raw(res)
            self._send(200, res)
        except (BrokenPipeError, ConnectionResetError):   # oyuncu yanıtı beklemeden bağlantıyı kapattı (sayfa kapandı): sorun değil
            return
        except HTTPException as e:
            self._send(e.code, {"detail": e.detail})
        except (ValueError, TypeError, KeyError):
            self._send(400, {"detail": "Geçersiz istek"})
        except Exception as e:  # noqa
            print("ERR", repr(e), flush=True)
            self._send(422, {"detail": "Sunucu hatası"})

    def do_GET(self):
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")

    def do_PUT(self):
        self._handle("PUT")


if __name__ == "__main__":
    sezon_sifirla()
    pazar_arti_sifirla()
    eski_kanat_kaldir()
    duyuru_postala()
    try:
        hw_gecis()
    except Exception:
        import traceback
        print("[hwban] HATA\n" + traceback.format_exc(), flush=True)
    try:
        guvenlik_gecisi()
    except Exception:
        import traceback
        print("[guvenlik] HATA\n" + traceback.format_exc(), flush=True)
    noelpk_onar()
    hediye_onar()
    kostum_iade()
    altin_gecis()
    pazar_eko_sifirla()
    yum_ev()
    se_kostum_gonder()
    kanat_iade()
    meslek_kaldir()
    threading.Thread(target=scheduler, daemon=True).start()
    botlar.start(sys.modules[__name__])

    def _uyanik_tut():
        """Ücretsiz planlar (Render, Back4App) istek gelmezse sunucuyu uyutabilir; uyuyan sunucuda botlar da durur.
        Sunucu kendi genel adresine 10 dakikada bir istek atar, böylece botlar 7/24 oyunda kalır.
        Adres: Render'da RENDER_EXTERNAL_URL kendiliğinden gelir; diğer platformlarda PUBLIC_URL ortam değişkeni."""
        import urllib.request
        url = (os.environ.get("RENDER_EXTERNAL_URL") or os.environ.get("PUBLIC_URL") or "").rstrip("/")
        if not url:
            return
        print("[uyanik] sunucu uyanık tutuluyor: " + url, flush=True)
        while True:
            time.sleep(600)
            try:
                urllib.request.urlopen(url + "/api/health", timeout=30).read(64)
            except Exception as e:
                print("[uyanik] istek başarısız: %s" % e, flush=True)
    threading.Thread(target=_uyanik_tut, daemon=True).start()
    srv = ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT") or 8000)), H)
    srv.daemon_threads = True
    yedek.start(db, LOCK)

    def _kapat(sig, frm):
        print("[veri] Kapanıyor, son yedek alınıyor...", flush=True)
        try:
            with LOCK:
                db.commit()
                db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        except Exception as e:
            print("[veri] checkpoint hatası:", e)
        yedek.backup(db, LOCK)
        os._exit(0)
    signal.signal(signal.SIGTERM, _kapat)
    signal.signal(signal.SIGINT, _kapat)
    print("[veri] Oyuncu verisi klasörü:", DATA_DIR, flush=True)
    print("Ejderhan sunucusu", srv.server_address[1], "portunda", flush=True)
    srv.serve_forever()
