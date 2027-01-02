#!/usr/bin/env python3
"""
Ejderhan: Üç Krallık — Sunucu Güvenlik Duvarı, Anti-Dupe, Hesap Koruması
ve 1 Hesap = 4 Karakter + Hesap-İçi Ticaret Engeli Modülü.
"""
import hmac
import json
import os
import re
import secrets
import time
from urllib.parse import urlparse

MAX_CHARS_PER_ACCOUNT = 4

# İzin verilen resmi istemci origin desenleri (wildcard '*' ASLA kullanılmaz!)
_DEFAULT_ORIGINS = [
    "https://ejderhan.pages.dev",
    "https://aykutturkone-prog.github.io",
]
_EXTRA_ORIGINS = [
    x.strip().rstrip("/")
    for x in (os.environ.get("ALLOWED_ORIGINS") or "").split(",")
    if x.strip()
]
_ALLOWED_ORIGIN_RES = [
    re.compile(r"^https://([a-z0-9-]+\.)?ejderhan\.pages\.dev$", re.I),
    re.compile(r"^https://aykutturkone-prog\.github\.io$", re.I),
    re.compile(r"^https://([a-z0-9-]+\.)?itch\.(io|zone)$", re.I),
    re.compile(r"^https://([a-z0-9-]+\.)?hwcdn\.net$", re.I),
    re.compile(r"^(https?|capacitor)://(localhost|127\.0\.0\.1)(:\d+)?$", re.I),
]

# Bilinen harici otomasyon / betik / headless bot User-Agent imzaları
_BOT_UA_RE = re.compile(
    r"(curl/|wget/|python-requests|python-urllib|aiohttp|httpx|go-http-client|"
    r"postmanruntime|insomnia|httpie|scrapy|headlesschrome|playwright|selenium|"
    r"phantomjs|puppeteer|node-fetch|undici|axios/|libwww-perl|java/|okhttp|"
    r"mechanize|phantom|slimerjs|zombie\.js)",
    re.I,
)

# Yaygın zayıf şifre listesi
_WEAK_PASSWORDS = {
    "12345678", "123456789", "1234567890", "password", "password1", "qwerty12",
    "qwerty123", "ejderhan", "ejderhan1", "ejderhan123", "00000000", "11111111",
    "abcdefgh", "asdfghjk", "zxcvbnmm", "admin123", "12341234", "87654321",
}

# IP başına otomatik güvenlik duvarı geçici engel sayacı
_STRIKES = {}  # ip -> [timestamps]
_TEMP_BAN = {}  # ip -> until_ts

# Kardeşlik görev ilerleme oran kilidi
_KARDES_LAST = {}  # uid -> last_ts


def init_security_schema(db, lock):
    """Mevcut veritabanını bozmadan 4 karakter, anti-dupe ve güvenlik tablolarını hazırlar."""
    with lock:
        cols = {r["name"] for r in db.execute("PRAGMA table_info(users)").fetchall()}
        if "account_id" not in cols:
            db.execute("ALTER TABLE users ADD COLUMN account_id INTEGER")
        if "slot" not in cols:
            db.execute("ALTER TABLE users ADD COLUMN slot INTEGER NOT NULL DEFAULT 1")
        if "has_pw" not in cols:
            db.execute("ALTER TABLE users ADD COLUMN has_pw INTEGER NOT NULL DEFAULT 1")
        db.execute("UPDATE users SET account_id = id WHERE account_id IS NULL OR account_id = 0")
        db.executescript("""
            CREATE INDEX IF NOT EXISTS idx_users_account ON users(account_id);
            CREATE TABLE IF NOT EXISTS consumed_items (
                item_id TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                reason TEXT NOT NULL DEFAULT 'take',
                ts REAL NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_consumed_ts ON consumed_items(ts);
            CREATE TABLE IF NOT EXISTS sec_audit (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts REAL NOT NULL,
                ip TEXT,
                uid INTEGER,
                kind TEXT NOT NULL,
                detail TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_sec_audit_ts ON sec_audit(ts);
        """)
        db.commit()


def is_origin_allowed(origin: str) -> bool:
    if not origin:
        return False
    o = origin.strip().rstrip("/")
    if o in _DEFAULT_ORIGINS or o in _EXTRA_ORIGINS:
        return True
    return any(rx.match(o) for rx in _ALLOWED_ORIGIN_RES)


def cors_origin_for(handler) -> str | None:
    origin = (handler.headers.get("Origin") or "").strip().rstrip("/")
    if origin and is_origin_allowed(origin):
        return origin
    return None


def real_client_ip(handler) -> str:
    """Render/Cloudflare arkasında sahte X-Forwarded-For başlıklarıyla IP taklidini engeller."""
    cf_ip = (handler.headers.get("CF-Connecting-IP") or "").strip()
    if cf_ip:
        return cf_ip[:64]
    xff = (handler.headers.get("X-Forwarded-For") or "").strip()
    if xff:
        parts = [p.strip() for p in xff.split(",") if p.strip()]
        # Proxy gerçek istemci IP'sini sağa ekler; özel ağ olmayan en sağdaki IP alınır
        for ip in reversed(parts):
            if not (ip.startswith("10.") or ip.startswith("192.168.") or ip.startswith("172.16.") or ip == "127.0.0.1"):
                return ip[:64]
        return parts[-1][:64]
    return (handler.client_address[0] or "")[:64]


def record_strike(ip: str, reason: str = "", weight: int = 1):
    if not ip:
        return
    now = time.time()
    arr = [t for t in _STRIKES.get(ip, []) if now - t < 300]
    arr.extend([now] * max(1, weight))
    _STRIKES[ip] = arr
    if len(arr) >= 25:
        _TEMP_BAN[ip] = now + 900  # 15 dk geçici engel
        _STRIKES.pop(ip, None)
    if len(_STRIKES) > 10000:
        for k in list(_STRIKES.keys()):
            if not _STRIKES[k] or now - _STRIKES[k][-1] > 300:
                _STRIKES.pop(k, None)


def is_temp_banned(ip: str) -> float:
    if not ip:
        return 0.0
    until = _TEMP_BAN.get(ip, 0.0)
    now = time.time()
    if until > now:
        return until - now
    if until:
        _TEMP_BAN.pop(ip, None)
    return 0.0


def firewall_check(handler, method: str, path: str, ip: str):
    """
    Harici program, otomasyon, yetkisiz Origin ve bot isteklerini sunucu girişinde keser.
    Dönüş: None (izinli) veya (http_code, error_message)
    """
    # Sağlık kontrolü ve Google OAuth tarayıcı yönlendirmeleri muaf
    if path in ("/", "/api/health", "/api/google/basla", "/api/google/donus"):
        return None

    rem = is_temp_banned(ip)
    if rem > 0:
        return (429, f"Güvenlik duvarı: çok fazla şüpheli istek. {int(rem // 60) + 1} dakika sonra tekrar dene.")

    # 1. User-Agent & harici otomasyon / bot engeli
    ua = (handler.headers.get("User-Agent") or "").strip()
    if not ua or len(ua) < 8 or _BOT_UA_RE.search(ua):
        record_strike(ip, "bot_ua", 3)
        return (403, "Harici program ve otomasyon bağlantıları güvenlik duvarı tarafından engellendi.")

    # 2. İstemci otomasyon / webdriver tespiti başlığı
    if (handler.headers.get("X-Ej-Bot") or "").strip() == "1" or (handler.headers.get("X-Otm") or "").strip() == "1":
        record_strike(ip, "webdriver", 5)
        return (403, "Otomasyon tarayıcısı veya ek hile programı tespit edildi.")

    # 3. Origin doğrulaması (varsa mutlaka resmi oyun alan adlarından olmalı!)
    origin = (handler.headers.get("Origin") or "").strip()
    if origin and not is_origin_allowed(origin):
        record_strike(ip, "bad_origin", 4)
        return (403, "Yetkisiz harici kaynak bağlantısı engellendi.")

    # 4. Durum değiştiren (POST/PUT/DELETE) isteklerde resmi oyun istemci veya cihaz kimliği zorunluluğu
    if method in ("POST", "PUT", "DELETE") and path.startswith("/api/"):
        client_tag = (handler.headers.get("X-Ej-Client") or "").strip()
        dev_tag = (handler.headers.get("X-Cihaz") or "").strip()
        otm_tag = (handler.headers.get("X-Otm") or "").strip()
        valid_dev = bool(re.match(r"^[A-Za-z0-9_-]{12,64}$", dev_tag))
        official_web = bool(origin and is_origin_allowed(origin) and otm_tag == "0")
        if client_tag != "web-v2" and not valid_dev and not official_web:
            record_strike(ip, "missing_client_hdr", 2)
            return (403, "Güncel olmayan veya harici istemci engellendi. Oyunu yenileyip tekrar dene.")

    return None


def validate_strong_password(pw: str, username: str = "") -> str | None:
    if not isinstance(pw, str) or not (8 <= len(pw) <= 64):
        return "Şifre en az 8, en fazla 64 karakter olmalı"
    low = pw.casefold()
    if username and low == username.strip().casefold():
        return "Şifre kullanıcı adınla aynı olamaz"
    if low in _WEAK_PASSWORDS or len(set(pw)) <= 2:
        return "Bu şifre çok zayıf. Harf ve rakam içeren daha güçlü bir şifre seç."
    return None


# ==================== ANTI-DUPE & KAYIT BÜTÜNLÜĞÜ ====================

def mark_item_consumed(db, item_id: str, uid: int, reason: str = "take"):
    """Sunucudan düşülen her eşya ID'sini kalıcı olarak işaretler (kopyalanamaz)."""
    if not item_id:
        return
    now = time.time()
    db.execute(
        "INSERT OR REPLACE INTO consumed_items (item_id, user_id, reason, ts) VALUES (?, ?, ?, ?)",
        (str(item_id), int(uid), str(reason)[:24], now),
    )


def mint_fresh_item_id(it: dict) -> dict:
    """Pazar alımı / iptali / iadesinde meşru eşyaya taze benzersiz ID verir (tombstone ile çakışmaz)."""
    if not isinstance(it, dict):
        return it
    cp = dict(it)
    cp["id"] = "i" + secrets.token_hex(6)
    return cp


def check_no_dupe_items(db, uid: int, old_state: dict | None, new_state: dict) -> str | None:
    """
    1) Aynı eşya ID'sinin çanta/kuşanan/depo içinde birden fazla kez görünmesini (kopyalama) engeller.
    2) Daha önce pazara/siparişe/sunucuya verilmiş (consumed_items) bir eşya ID'sinin geri yüklenmesini engeller.
    3) Demirci +10 yuva yükseltmelerinin taş harcamadan artmasını engeller.
    """
    seen_ids = set()
    all_items = []
    for src in (new_state.get("bag") or [], (new_state.get("eq") or {}).values(), new_state.get("store") or []):
        for it in src:
            if isinstance(it, dict):
                iid = str(it.get("id") or "").strip()
                if iid:
                    if iid in seen_ids:
                        return "eşya kopyalama tespiti (yinelenen ID)"
                    seen_ids.add(iid)
                    all_items.append(iid)

    if all_items:
        # 200'lük parçalar hâlinde consumed_items kontrolü
        for i in range(0, len(all_items), 200):
            chunk = all_items[i:i + 200]
            ph = ",".join("?" * len(chunk))
            row = db.execute(
                f"SELECT item_id FROM consumed_items WHERE item_id IN ({ph}) LIMIT 1",
                tuple(chunk),
            ).fetchone()
            if row:
                return "eşya kopyalama tespiti (harcanmış eşya geri yüklendi)"

    # Demirci + yükseltme denetimi: taş harcamadan + artışı engellenir
    if isinstance(old_state, dict):
        oslp = old_state.get("slp") or {}
        nslp = new_state.get("slp") or {}
        plus_gain = 0
        for k, v in nslp.items():
            ov = int(oslp.get(k) or 0)
            nv = int(v or 0)
            if nv > ov:
                if nv - ov > 3:
                    return "tek kayıtta aşırı yükseltme artışı"
                plus_gain += (nv - ov)
        if plus_gain > 0:
            om = old_state.get("mats") or {}
            nm = new_state.get("mats") or {}
            gt_old = sum(int(om.get(f"gt{i}") or 0) for i in range(1, 6))
            gt_new = sum(int(nm.get(f"gt{i}") or 0) for i in range(1, 6))
            # Yükseltme taşı harcanmadan (veya eşdeğer taş dönüşümü olmadan) + artışı reddedilir
            if gt_new >= gt_old:
                return "taş harcamadan ekipman yükseltme"

    return None


def kardes_rate_ok(uid: int) -> bool:
    """Kardeşlik görev bildiriminin saniyede onlarca kez spamlanmasını engeller."""
    now = time.time()
    prev = _KARDES_LAST.get(uid, 0.0)
    if now - prev < 5.5:
        return False
    _KARDES_LAST[uid] = now
    return True


# ==================== 3 KATMANLI HESAP-İÇİ TİCARET ENGELİ ====================

def account_id_of(db, uid: int) -> int:
    r = db.execute("SELECT id, account_id FROM users WHERE id = ?", (int(uid),)).fetchone()
    if not r:
        return int(uid)
    return int(r["account_id"] or r["id"])


def same_owner_block(db, bot_ids: set, uid_a: int, uid_b: int) -> str | None:
    """
    İki karakter arasında ticaret / pazar alımı / sipariş teklifi / kan kardeşliği yapılıp yapılamayacağını denetler.
    1) Aynı karakter (uid_a == uid_b) -> ENGEL
    2) Aynı hesap (account_id aynı -> 4 karakterden herhangi ikisi) -> ENGEL
    3) Aynı Google hesabına bağlılık -> ENGEL
    4) Aynı donanım/cihaz kimliği (dev) veya son 14 günde aynı IP (botlar hariç) -> ENGEL
    """
    ua, ub = int(uid_a), int(uid_b)
    if ua == ub:
        return "Kendi karakterinle işlem yapamazsın."

    acc_a = account_id_of(db, ua)
    acc_b = account_id_of(db, ub)
    if acc_a == acc_b:
        return "Aynı hesaptaki karakterler arasında pazar veya ticaret kesinlikle yasaktır."

    # Botlarla yapılan normal pazar alışverişleri engellenmez
    if ua in bot_ids or ub in bot_ids:
        return None

    # Aynı Google hesabına bağlılık kontrolü
    ga = db.execute("SELECT sub FROM google_link WHERE user_id IN (?, ?)", (ua, acc_a)).fetchone()
    gb = db.execute("SELECT sub FROM google_link WHERE user_id IN (?, ?)", (ub, acc_b)).fetchone()
    if ga and gb and ga["sub"] == gb["sub"]:
        return "Aynı Google hesabına bağlı karakterler arasında ticaret yapılamaz."

    # Aynı cihaz kimliği (dev) kontrolü
    devs_a = {r["val"] for r in db.execute("SELECT val FROM user_net WHERE user_id IN (?, ?) AND kind = 'dev'", (ua, acc_a)).fetchall()}
    devs_b = {r["val"] for r in db.execute("SELECT val FROM user_net WHERE user_id IN (?, ?) AND kind = 'dev'", (ub, acc_b)).fetchall()}
    if devs_a and devs_b and (devs_a & devs_b):
        return "Aynı cihazdan girilen hesaplar arasında pazar ticareti yapılamaz."

    # Son 14 gün içinde aynı IP paylaşımı kontrolü
    cutoff = time.time() - 14 * 86400
    ips_a = {r["val"] for r in db.execute("SELECT val FROM user_net WHERE user_id IN (?, ?) AND kind = 'ip' AND ts > ?", (ua, acc_a, cutoff)).fetchall()}
    ips_b = {r["val"] for r in db.execute("SELECT val FROM user_net WHERE user_id IN (?, ?) AND kind = 'ip' AND ts > ?", (ub, acc_b, cutoff)).fetchall()}
    if ips_a and ips_b and (ips_a & ips_b):
        return "Aynı internet bağlantısını kullanan hesaplar arasında pazar ticareti yapılamaz."

    return None


# ==================== 1 HESAP = 4 KARAKTER SİSTEMİ ====================

def list_account_chars(db, account_id: int, active_uid: int) -> list:
    rows = db.execute(
        "SELECT id, username, slot, meta, created FROM users WHERE account_id = ? ORDER BY slot ASC, id ASC",
        (int(account_id),),
    ).fetchall()
    out = []
    for r in rows:
        try:
            m = json.loads(r["meta"] or "{}")
        except Exception:
            m = {}
        sv = db.execute("SELECT 1 FROM saves WHERE user_id = ?", (r["id"],)).fetchone()
        out.append({
            "id": int(r["id"]),
            "slot": int(r["slot"] or 1),
            "username": r["username"],
            "cls": m.get("c") or "",
            "level": int(m.get("l") or 1),
            "kingdom": m.get("kd") or "",
            "power": int(m.get("p") or 0),
            "ready": bool(sv and m.get("c")),
            "active": int(r["id"]) == int(active_uid),
        })
    return out


def root_account_row(db, account_id: int):
    row = db.execute("SELECT * FROM users WHERE id = ?", (int(account_id),)).fetchone()
    if row:
        return row
    return db.execute("SELECT * FROM users WHERE account_id = ? ORDER BY slot ASC, id ASC LIMIT 1", (int(account_id),)).fetchone()


def sync_account_password(db, account_id: int, pass_hash: str, salt: str):
    """Şifre değiştiğinde aynı hesaptaki 4 karakterin tüm kimlik kaydını günceller."""
    db.execute(
        "UPDATE users SET pass_hash = ?, salt = ?, has_pw = 1 WHERE account_id = ?",
        (pass_hash, salt, int(account_id)),
    )


def kill_account_sessions(srv, account_id: int):
    """Hesaptaki tüm karakterlerin (en fazla 4) oturumlarını anında sonlandırır."""
    rows = srv.q("SELECT id FROM users WHERE account_id = ?", (int(account_id),))
    for r in rows:
        srv.sess_kill(r["id"])
