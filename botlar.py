"""Ejderhan · yapay oyuncular (botlar)

60 bot gerçek bir oyuncu gibi davranır: günün belli saatlerinde çevrimiçi olur (kasabada görünür), maceraya çıkıp
seviye atlar, ekipman kuşanır, dünya bossuna ve seviyesine uygun grup zindanlarına katılır, bazıları loncalara girer,
ara sıra dünya sohbetinde birbirleriyle kısa ve doğal konuşmalar yapar.

Botlar sunucuda normal hesap olarak durur (rastgele şifre, kimse giriş yapamaz). Bot durumu kv tablosunda "bot:<id>"
anahtarıyla tutulur. Oyuncu kayıtlarına dokunulmaz. BOT_SAYI=0 ortam değişkeni ile tamamen kapatılabilir.
"""
import json
import math
import os
import random
import secrets
import threading
import time
import traceback

S = None            # sunucu modülü (server.py) — start() ile verilir
BOT_N = int(os.environ.get("BOT_SAYI") or 60)
TICK = int(os.environ.get("BOT_TICK") or 10)   # saniye
TEST_ON = os.environ.get("BOT_TEST") == "1"     # test: tüm botlar çevrimiçi, sohbet sık

# ---------- isimler (Almanca, Portekizce, Vietnamca, Endonezce, Filipince, İngilizce) ----------
NAMES = [
    ("Lukas88", "de"), ("FelixBauer", "de"), ("JonasKraus", "de"), ("maxhoffmann", "de"), ("LeonSchulz", "de"),
    ("PaulRichter", "de"), ("TimoBeck", "de"), ("NinaFischer", "de"), ("LenaVogel", "de"), ("SvenKoch", "de"),
    ("JoaoPedro7", "pt"), ("LucasSilva", "pt"), ("MateusCosta", "pt"), ("GabrielRocha", "pt"), ("RafaFerreira", "pt"),
    ("brunoalves", "pt"), ("AnaSouza", "pt"), ("CaioMendes", "pt"), ("TiagoNunes", "pt"), ("PedroLima22", "pt"),
    ("NguyenMinh", "vi"), ("TranHuy99", "vi"), ("LeThanhDat", "vi"), ("PhamDuc", "vi"), ("HoangLong", "vi"),
    ("VuQuang", "vi"), ("DangKhoa", "vi"), ("BuiTuan", "vi"), ("DoHai", "vi"), ("NgocAnh", "vi"),
    ("BudiSantoso", "id"), ("AgusPratama", "id"), ("RizkyFajar", "id"), ("DimasAdi", "id"), ("AndiWijaya", "id"),
    ("EkoSaputra", "id"), ("PutriAyu", "id"), ("YogaPutra", "id"), ("FarhanRizal", "id"), ("IndahSari", "id"),
    ("JhunReyes", "ph"), ("MarkDelaCruz", "ph"), ("JomarSantos", "ph"), ("KevinBautista", "ph"), ("PaoloGarcia", "ph"),
    ("JericRamos", "ph"), ("AngeloCruz", "ph"), ("RenzMendoza", "ph"), ("JuanMiguel", "ph"), ("KyleAquino", "ph"),
    ("OliverHayes", "en"), ("JackMorgan", "en"), ("HarryCole", "en"), ("EthanBrooks", "en"), ("LiamCarter", "en"),
    ("NoahReed", "en"), ("ChloeBennett", "en"), ("DylanWard", "en"), ("RyanFoster", "en"), ("MasonGray", "en"),
]
# Bot hesaplarının şifreleri (yalnızca tuz + özet; düz şifreler ayrı bir listede sahibinde)
BOT_PW = {"Lukas88":["64a878a585c30ce93079a1a2e916fd18","ac4fec82f18520be1e94ca510f2348b9398d99a66cae60f3c57b6c39d60e7356"],"FelixBauer":["82e123da4e0589085e7e8752cffa252c","79af7e4e84d36dee37472d84b9a5df10808d0e69b18114e9d2343e920bc54634"],"JonasKraus":["419b99d9c6e76444bad943dd8ba34b00","f0bb790bcf1e6d4b7952ddf287f568f2ecaabe32a44ae6e64f28c805db7c6b1c"],"maxhoffmann":["2ec8b7bddc39eb6b43806e3840d632b2","4592ebed4115b9cf6a577992b2efd772ba3d85dc7d3a10ebbcc2684961a6844e"],"LeonSchulz":["3e0ce87d56c9aecf5883fd72d2bb50e4","0c731e2e4176b02acffee4e3abcd794f38d5e0b83d139f0e6d78fa74bcea301b"],"PaulRichter":["703dbbd1db2206c317eac1e02de3c440","eeac9ead22e3c7005ed17f7699470c1d50fd45f6bc1576ff4e660578ff889611"],"TimoBeck":["0b482f1f14d300de038df19a9ba10588","22fb0a138100fd4aca98ac2d1aeb8436c14c86439df6eb7f4b4a0f16cce93bc2"],"NinaFischer":["7ba6ac2898b15ab0c7ce6db49c9180ca","1de8fb8e0daad5d8a6b82ccebf5d7e4ec516a2da5e6b909b3541a4a9858fef9c"],"LenaVogel":["90b57fb8f89b1ac96d0136542107f5b7","6e23003d70287887f6b803ea0907bc6f96ac9110a3b8c6afe5007dcf8130afcb"],"SvenKoch":["c233538d796726a9da8ea8c0bdcba16d","6e83b8e51b8b06e29999da447f14a58bfbfc0eed3f9769a200ed3b0121ff47d0"],"JoaoPedro7":["5cf1e41d3d0867e292489fcf661e7795","f384cba3ff221f71efd11ca757cacb004e555756b80d45db3321e086fc53278d"],"LucasSilva":["d57f54fab1692130aa8533655be1bd97","6c7ef424262a53c1756b6abbd98e32f7ce4934f7e445160008c48233b4bd9b61"],"MateusCosta":["afd9eb87eb7411f289f20d49cc191050","4f7a3d040a95530dbc6f475700930bc9a01a653f2c473e85c47a4fb3b99062f1"],"GabrielRocha":["5e8d93f2891cdc4fe96fd721c5eb14de","4924dff14bdb422d3bd2802cdffd139a425359472f6e77fcaa47ded95b4c48e4"],"RafaFerreira":["765ac67281b1dd4bc02f7e4f86a1d5d1","1061e00791ba79f489eec286cd9bd82a846b62c8814627ea0584b98e4390e1b5"],"brunoalves":["3459601f29680359f463e0d294962303","64599828106e8ef42dd2e458891e67ce1a98befae2c4093b901f7384eed6d0d2"],"AnaSouza":["12854044b8251d5c1d9b6effadb1ede7","16739d7dabb7b16934f67cbd5f1f592ae263a43013dd092075fdee0eca74c62d"],"CaioMendes":["070a9de7ee65e6c29fa288f73d587dc3","ca7239392625fa6f960a16ca23dbbe0d6b1e9ddc928a97fb1408494c21fa72b3"],"TiagoNunes":["684e68ca0ec3908c9c73c277bbbb160c","dc424cd36fd2d08b9e5b79b7fc098cf1afb290cb27a7412d59c126f511cf3a96"],"PedroLima22":["0b83e6fd89fd399456b4a37cc73023c0","f2fa4804e8956f37ca714a1bf11752c6d0e4e10c81b5021f28be4967ac745333"],"NguyenMinh":["72e87f8ac1dcc089227160f0594767f2","57142b7a3ed389c3f0228992d997b94b822eb0f48c34196373b547895aa6e369"],"TranHuy99":["d9202e5c8402be29e2c1ed82f7369212","c5ef65cb445d67f5c03a03b60b91addc67d3ee91181197b15f6e35a65213fb23"],"LeThanhDat":["8b26c8faceb57986b8f967ede59f12b7","8cac347d978fe0ca8ce07724f0dd6f30b295e241a68afa48569131df6f579322"],"PhamDuc":["3faf2d29a907c43b4e98d2832eacdd97","ced7c03808722fade2801ee9d496040d449eb9a92cf23eda8715c1bdaeefb23a"],"HoangLong":["6d52b8baab42d6c0bf27251fe6008f5f","db0afdf77803a777afef59f8320aa2d95932ba8a02c94d1090bc4664b471f5c8"],"VuQuang":["9ba6d34a42e24a913c65de1a1687d67c","2509ef6abc2c9a08b4b4fc8ae6325ef462e079a9a27fcdb7d2022f3d7c712821"],"DangKhoa":["f2effa2b5bd7bbfc530fcdfb6255099e","cba5c61b64be84f4afa61aaa14b88ecc745a572833f7f2f35cc8ffc4776eaf31"],"BuiTuan":["e4d3f790d8b4b83d801a4170666fe920","54f5f7290abe15021f40260820351d5d287fa28b0780c1abe9659847e986b05e"],"DoHai":["c161c369cec9911dfd93eab431c72a5d","2bf9e06e6472aed45a9a0f482a176950676379860a7bd2adc039cb833e3a7665"],"NgocAnh":["e0f357171530c1078d1ec0508c145444","2e7cc94ed8a2c1775ded614604bff951237f14e3c57f5ceac008d65ccf7098e9"],"BudiSantoso":["be77a406f7035aea3215eec8900d9f25","3456443b28b1699a11f97b51d18c50d831cb3f888b176acba48fe885af6a18b9"],"AgusPratama":["ce95692c5a38f3a4940002c7391cc177","93c4bcf98af14de08c8f44d6817fba6849dcb19c740a030c1e47127824cefeaf"],"RizkyFajar":["13ddd822d6ecde81e9b8faafcb411e0a","9545be5159f75b9e7f3b53ba443973e0eea34f55a60a4e0425eb1834b8ff8633"],"DimasAdi":["e1a9ecf51027e32a23925177af0256f8","3747804a26dacb183393c58eeb9000232dd5cc62131c56c4ca978adc0daf3857"],"AndiWijaya":["19d48f39e5cafe318ecccef2ddb8de1a","bf89c94393885bbd75ddf0fd0fe6b472f22c2ba0e04785193dd457f8e0640d76"],"EkoSaputra":["33597c503ea63313690f1a9c9deeb9cb","ae3fb76ec36bc0502381bed8e74c5294ee4b9a83c4fc82a0b9a463f6f4468f84"],"PutriAyu":["9e0e2081b9e8f118acae2dd1a94200e4","ab5913283ebfe5bdafbb55ee4c9fa8bc274441b3658183c04ce555c20e54c17f"],"YogaPutra":["7002a921ec66c30f457963bd38d61410","b8b08a9d12577d87b2910cc6e73d7fa144fc28165af11658fd3bd169ac818648"],"FarhanRizal":["583e8816a00a8a9b7a8220a2e653b9cc","99219a02aa3dbcd32ed4d3b3cd305610fc304b4c31d61dda2c6d53efa5ae00f1"],"IndahSari":["c881ef68be440d50edc65c088ab5df85","170a743a50078e955f9591dde1b79b0c610d2681065650bcd7026cba4e70cf54"],"JhunReyes":["a610219a07ed2df0964862c365fdcd67","d5e81af47a1ae47ca506fe1fef987c11132106d50953972732e9bb00a068ccc3"],"MarkDelaCruz":["96e849cb66812055b4fa782154b4f10e","21a556cd2a81bbb6dbba41af461e849a0b990c27c815bdecebd0ad98b23c0576"],"JomarSantos":["cb9427252f8865d59ca69d80d21b4538","395c806fe2abba9481539baca746e60c14390d49d88e75b00d98feeebc5355d4"],"KevinBautista":["555873892a63ea0b9224202866623776","14bd903882cb8181e5354e1aa413516b5dfbb61099c9dced41e6a0762b12d0e0"],"PaoloGarcia":["337483fb9cfdfcc5b00b05fdde5780a7","bb7a50bf5ddda9f94a10490e41fb0f6660d424d07dcd37bb3d90256744698cc8"],"JericRamos":["2bbc530b79d51465d987e60da8c50210","82cc722f612994e81ff83eee2bc498bf3ac422a8f767df72ac6d5db113d41ae2"],"AngeloCruz":["897ae10d76b0eca9a72f2e9d4b2a09df","36bd9f8d8933eee90155ac7178709cf514d18dd40ae4104529deb0ff06ea3de7"],"RenzMendoza":["14c13d5e2c05be973f5de64f7e6ad997","8685295ff466142cba8aa99003d0f4bb0a908052c081601f4420617d56101342"],"JuanMiguel":["763d4a76e63ff33539baab590a4ae6d9","44f7895c63baf2c116f10965723fbe100abf171df2dbfc856090805d37d1a298"],"KyleAquino":["50deec5731772c319df28ae6800a2f1a","3c02857533fc3359ee398fe6c10372aeb915e97c7afda41381f72f2c4604f04b"],"OliverHayes":["7ab0f38b6348e4192ac05021d2fc0464","f12b62d7c370a8cf0ca8701a72be5958f773d8c460dbfb75107986fbd58fddc6"],"JackMorgan":["6d44f90826564d972fafcacbf3e386a3","ab3ec131fd3c2b027e14d14b06d19ca66f20754ee22cadddafd4fc7292054041"],"HarryCole":["c9d28a9b8bbfcce1a40dafa94257d085","4d5c12698e2eb5559dca4c448254e6a4d8cbcd72d8a9e72e12dd08e05cec3cbe"],"EthanBrooks":["c29d3f865df1079856ef8e9e71e26757","d7cc9630b01ae53443593a52ccf7ee7b41410ce7d31225c1e841ab09e943931e"],"LiamCarter":["18afc18c973a700771726bcfc32bbb60","fa0dc6634114dc2e714815f629ae2064c1f0405ca2b0fea5d6d5ea34a71dd555"],"NoahReed":["db96a72d3fde5ceddb22c6ea26aab757","fbbe20cddbb9834a37d6d68962f825f0a53928a2f690e73274e738ae51079409"],"ChloeBennett":["a15fe17e593e322cc69d5c9bcd3d956d","3131aad5651bff96aba1b173b12e3cb354a60a59266f24d397e1bb967241ed78"],"DylanWard":["91a4f4b64a796541a5b76a5510973880","a758c3c2e32fadad556354766adf655a112897b8f09c6267cf72317978a83d0e"],"RyanFoster":["285410207567f0aae43ad48c88c3cbe4","26db76ce7a7e34c5c33e22db9d3cd0764923b9e37ed2bc4879215c7506d42f48"],"MasonGray":["2841f7eca892a980ff8498ed06302155","c1669e42999ab29d17c1304f6b43f3709857a827f4f0e27404becc4f76f8133b"]}
CLASSES = ["muhafiz", "akinci", "buyucu", "mistik", "fedai", "ruhban"]
CLS_EN = {"muhafiz": "muhafiz", "akinci": "akinci", "buyucu": "buyucu", "mistik": "mistik", "fedai": "fedai", "ruhban": "ruhban"}
WEAPON = {"muhafiz": "kilic", "akinci": "yay", "buyucu": "asa", "mistik": "asa", "fedai": "hancer", "ruhban": "asa"}
PETS = ["kurt", "buz", "tazi", "rengeyigi", "anka", "guvercin", "akrep", "golem", "sahmaran"]
MOUNTS = ["domuz", "ejder", "aslan", "unicorn", "kaplan", "alfakurt", "kutupayisi", "griffon"]
SETS_BY_TIER = {1: ["bozkurt", "boru"], 2: ["ayaz", "akdogan"], 3: ["kul", "alaz"], 4: ["serap", "turan"], 5: ["sahmeran", "sigin"],
                6: ["erlik", "kizilhan"], 7: ["ejder", "ulker"], 8: ["tengri", "umay", "kayra", "tunga"]}
SLOTS = ["kask", "zirh", "eldiven", "cizme", "kolye", "kupe", "bilezik", "yuzuk", "silah", "kalkan"]

GREET = {
    "de": ["hallo", "moin", "servus", "hi zusammen", "hey"], "pt": ["olá", "oi gente", "eae", "oi", "salve"],
    "vi": ["chào", "hi ae", "chào mọi người", "hello", "hi"], "id": ["halo", "hai semua", "halo gan", "hi", "pagi"],
    "ph": ["kumusta", "musta mga idol", "hello po", "hi guys", "yo"], "en": ["hi", "hey all", "yo", "hello", "sup"],
}
BYE = ["gtg, bye", "ok i'm out, gn", "brb", "afk dinner", "cya", "gn all", "time to sleep, bye"]
OK = ["ok", "okk", "nice", "ah ok", "true", "yeah", "lol", "thx", "ty", "ahh got it", "good to know"]

# Sohbet senaryoları: A ve B sırayla konuşur. Yer tutucular: {gA} {gB} {lvA} {lvB} {clsA} {clsB} {dg} {boss} {okA} {okB}
# Cevaplar oyunun gerçek kurallarına uygundur.
DIALOGS = [
    [("A", "{gA}"), ("B", "{gB}")],
    [("A", "{gA}"), ("B", "{gB}"), ("A", "what lvl are u"), ("B", "{lvB}, u?"), ("A", "{lvA}")],
    [("A", "anyone for {dg}?"), ("B", "me, joining queue"), ("A", "ok im in")],
    [("A", "how do u get guclendirme stones"), ("B", "mobs drop them, bosses drop more. sikke market sells I to III too"), ("A", "{okA}")],
    [("A", "is world boss up?"), ("B", "check boss tab, u can register till the last 5 min"), ("A", "{okA}")],
    [("A", "what does 8 piece set do"), ("B", "every set gives its own passive. bozkurt is +5% dmg every 2 turns"), ("A", "nice")],
    [("A", "how do i get the aura"), ("B", "all gear has to be +5 or more. color goes by your lowest piece"), ("A", "oof thats a lot of stones"), ("B", "lol yeah")],
    [("A", "why cant i sell stones in pazar"), ("B", "only potions can be sold there now"), ("A", "{okA}")],
    [("A", "how many dungeons per day"), ("B", "3"), ("A", "ty")],
    [("A", "{clsA} or {clsB}, which is better for pvp"), ("B", "depends on gear tbh"), ("A", "{okA}")],
    [("A", "gg wb"), ("B", "gg")],
    [("A", "my weapon finally glows lol"), ("B", "nice, +5?"), ("A", "+{wpA}"), ("B", "gz")],
    [("A", "lf guild"), ("B", "check lonca list, some have free slots")],
    [("A", "lag?"), ("B", "fine for me"), ("A", "{okA}")],
    [("A", "{gA}"), ("B", "{gB}"), ("A", "anyone doing {dg} later?"), ("B", "maybe after wb")],
    [("A", "is the order thing in pazar worth it"), ("B", "yeah if u need a set piece, ppl put the item and u approve"), ("A", "{okA}")],
    [("A", "how long does an order stay open"), ("B", "3 days")],
    [("A", "what do i do with toz"), ("B", "efsun at demirci")],
    [("A", "can i use higher lvl gear"), ("B", "no, u need the item level")],
    [("A", "kervan raid worth it?"), ("B", "u get 30% of the cargo if u win"), ("A", "{okA}")],
    [("A", "how do i get more arena tickets"), ("B", "1 every 30 min, max 5")],
    [("A", "finally {lvA}"), ("B", "gz"), ("A", "ty")],
    [("A", "{boss} hits so hard"), ("B", "bring a muhafiz lol"), ("A", "true")],
    [("A", "ruhban pets show in dungeon now"), ("B", "yeah saw it, looks cool")],
    [("A", "good morning"), ("B", "morning")],
    [("A", "gn guys"), ("B", "gn")],
    [("A", "{gA} anyone online"), ("B", "{gB}"), ("A", "ah finally ppl lol")],
    [("A", "which set is best for {clsA}"), ("B", "bozkurt early, kul is nice at 30"), ("A", "{okA}")],
    [("A", "where do koruma parsomen come from"), ("B", "onur shop and boss drops"), ("A", "ty")],
    [("A", "lost my +7 to +6 again"), ("B", "use koruma parsomen next time"), ("A", "yeah forgot")],
    [("A", "my mount is so slow lol"), ("B", "it's just looks, same speed for everyone")],
    [("A", "{gA}"), ("B", "{gB}"), ("A", "{clsB} right?"), ("B", "yep")],
]
SOLO = ["lf {dg}", "wb soon?", "anyone selling {setname} pieces?", "{dg} anyone?", "gz to whoever got mitik lol", "this boss tho", "lag",
        "back", "who wants to dungeon", "any guild recruiting?", "finally lvl {lvA}"]
# gerçek oyuncunun selamına cevap (ara sıra)
GREET_RE = None

STATE = {"chatq": [], "next_chat": 0, "last_reply": 0}


# ---------- yardımcılar ----------
def ist_now():
    return time.gmtime(time.time() + 3 * 3600)


def bot_get(uid):
    return S.kv_get("bot:%d" % uid)


def bot_put(uid, b):
    S.kv_set("bot:%d" % uid, b)


def bot_ids():
    r = S.kv_get("bots") or []
    return [int(x) for x in r]


def ensure_bots():
    """Bot hesaplarını ilk açılışta oluşturur (var olanlara dokunmaz)."""
    ids = bot_ids()
    rng = random.Random(4242)
    have = set(ids)
    for name, lang in NAMES[:BOT_N]:
        row = S.q("SELECT id FROM users WHERE username = ?", (name,), one=True)
        if row:
            if row["id"] in have or S.kv_get("bot:%d" % row["id"]):
                have.add(row["id"])
            continue  # isim gerçek bir oyuncuya ait: atla
        salt, ph = BOT_PW.get(name) or (secrets.token_hex(16), None)
        now = time.time()
        # hesap biraz eski görünsün
        created = now - rng.uniform(3, 40) * 86400
        with S.LOCK:
            cur = S.db.execute("INSERT INTO users (username, pass_hash, salt, created, last_seen) VALUES (?, ?, ?, ?, ?)",
                               (name, ph or S.hash_pw(secrets.token_hex(24), salt), salt, created, created))
            S.db.commit()
            uid = cur.lastrowid
        lv = int(min(62, max(6, rng.gauss(26, 12))))
        b = {"n": name, "lang": lang, "c": rng.choice(CLASSES), "kd": rng.choice(["lejyon", "bozkir", "ejder"]), "lv": lv + rng.random(),
             "gear": round(rng.uniform(0.88, 1.18), 3), "chat": round(rng.uniform(0.2, 1.0), 2), "guildy": rng.random() < 0.55,
             "pet": rng.choice(PETS) if rng.random() < 0.7 else "", "mt": rng.choice(MOUNTS) if rng.random() < 0.45 else "",
             "cos": rng.random() < 0.25, "arena": rng.randint(900, 1600), "seed": rng.randint(1, 10**9), "plus": {}}
        bot_put(uid, b)
        have.add(uid)
        refresh_bot(uid, b, now)
    ids = sorted(have)
    S.kv_set("bots", ids)
    for uid in ids:
        b = bot_get(uid) or {}
        sp = BOT_PW.get(b.get("n", ""))
        if sp:
            S.q("UPDATE users SET salt = ?, pass_hash = ? WHERE id = ? AND pass_hash != ?", (sp[0], sp[1], uid, sp[1]), commit=True)
    return ids


def sessions_today(uid, b):
    """Botun bugünkü çevrimiçi aralıkları (İstanbul saatine göre, dakika). Saatler ve süreler her gün rastgele."""
    day = S.ist_day()
    rng = random.Random(f"{b['seed']}:{day}")
    out = []
    n = rng.choice([0, 1, 1, 2, 2, 2, 3, 3, 4]) if rng.random() < 0.92 else 0
    for _ in range(n):
        st = rng.randint(0, 24 * 60 - 1)
        out.append((st, st + rng.randint(15, 180)))
    return out


def is_online(uid, b, now):
    if TEST_ON:
        return True
    t = time.gmtime(now + 3 * 3600)
    m = t.tm_hour * 60 + t.tm_min
    return any(a <= m < e or a <= m + 1440 < e for a, e in sessions_today(uid, b))


def tier_of(L):
    return max(0, min(8, int(L) // 10))


TOK = {}


def api(uid, method, path, body=None, qs=None):
    """Bot, gerçek oyuncularla aynı sunucu uç noktalarını kullanır (tüm oyun kuralları geçerli). Hata olursa None."""
    fn = S.ROUTES.get((method, path))
    if not fn:
        return None
    if uid not in TOK:
        TOK[uid] = S.new_session(uid)
    try:
        return fn(body or {}, "Bearer " + TOK[uid], qs or {})
    except S.HTTPException:
        return None
    except Exception:
        traceback.print_exc()
        return None


def score(it):
    return (it.get("tier", 0) * 10 + it.get("rar", 0)) if it else -1


def can_use(b, it):
    L = int(b["lv"])
    if [1, 10, 20, 30, 40, 50, 60, 70, 80][max(0, min(8, it.get("tier", 0)))] > L:
        return False
    if it["slot"] == "kalkan" and b["c"] != "muhafiz":
        return False
    if it["slot"] == "silah" and it.get("w", "kilic") != WEAPON[b["c"]]:
        return False
    return True


def new_item(b, rng, slot=None, tier=None, rar=None):
    L = int(b["lv"])
    slot = slot or rng.choice([s for s in SLOTS if s != "kalkan" or b["c"] == "muhafiz" or rng.random() < 0.3])
    t = tier_of(L) if tier is None else tier
    if rar is None:
        rar = rng.choices(range(6), [30, 34, 24, 9, 2.6, 0.4])[0]
    it = {"id": "b%x" % rng.randint(1, 16**9), "slot": slot, "tier": t, "rar": rar, "plus": 0, "efs": [], "sockets": 2 if rar >= 2 else 1, "stones": []}
    sets = SETS_BY_TIER.get(t, [])
    if sets:
        it["set"] = rng.choice(sets)
    if slot == "silah":
        it["w"] = WEAPON[b["c"]] if rng.random() < 0.8 else rng.choice(["kilic", "yay", "asa", "hancer"])
    return it


def make_eq(b, rng):
    L = int(b["lv"])
    t = tier_of(L)
    eq = {}
    for s in SLOTS:
        if s == "kalkan" and b["c"] != "muhafiz":
            continue
        it = new_item(b, rng, s, t if rng.random() < 0.75 else max(0, t - 1), min(5, max(0, int(rng.gauss(1.8 + b["gear"] - 1, 0.9)))))
        if s == "silah":
            it["w"] = WEAPON[b["c"]]
        eq[s] = it
    return eq


EFS = [("atkP", 2, 8), ("hpP", 2, 9), ("defP", 2, 9), ("crit", 1, 4), ("critD", 4, 15), ("block", 1, 3), ("ls", 1, 3), ("expP", 2, 8), ("goldP", 3, 10)]


def load_state(uid):
    r = S.q("SELECT state FROM saves WHERE user_id = ?", (uid,), one=True)
    try:
        return json.loads(r["state"]) if r else {}
    except Exception:
        return {}


def store_state(uid, st, now):
    S.q("INSERT INTO saves (user_id, state, rev, updated) VALUES (?, ?, 1, ?) ON CONFLICT(user_id) DO UPDATE SET state = excluded.state, updated = excluded.updated",
        (uid, json.dumps(st, ensure_ascii=False, separators=(",", ":")), now), commit=True)


def refresh_bot(uid, b, now, st=None):
    """Ekipmana, güçlendirme ve seviyeye göre istatistikleri (meta) yeniler; kayıt yoksa ekipman oluşturur."""
    L = int(b["lv"])
    rng = random.Random(f"{b['seed']}:{L}")
    with S.LOCK:
        st = st if st is not None else load_state(uid)
        if not st.get("eq"):
            st.update({"name": b["n"], "eq": make_eq(b, rng), "bag": [], "gold": 2000 + L * 400, "mats": {"iksir": rng.randint(5, 40)}})
        st.update({"name": b["n"], "level": L, "cls": b["c"], "kingdom": b["kd"]})
        eq = st["eq"]
        avg = sum(score(it) for it in eq.values()) / max(1, len(eq))
        q_ = 1 + (avg - tier_of(L) * 10 - 2) * 0.03          # ekipman kalitesi
        pl = b.setdefault("plus", {})
        pavg = sum(pl.get(s, 0) for s in eq) / max(1, len(eq))
        pm = 1 + 0.18 * pavg + 0.008 * pavg * pavg             # güçlendirme çarpanı (oyundaki gibi)
        efs = {}
        for it in eq.values():
            for e in it.get("efs") or []:
                efs[e["k"]] = efs.get(e["k"], 0) + e["v"]
        r = S.sim.ref_hero(L)
        g = b["gear"] * q_ * (1 + (pm - 1) * 0.35)
        cls = b["c"]
        hp = r["hp"] * g * (1.25 if cls == "muhafiz" else 0.9 if cls in ("buyucu", "fedai") else 1.0) * (1 + efs.get("hpP", 0) / 100)
        atk = r["atk"] * g * (1.15 if cls in ("buyucu", "fedai", "akinci") else 0.9 if cls == "muhafiz" else 1.0) * (1 + efs.get("atkP", 0) / 100)
        df = r["def"] * g * (1.3 if cls == "muhafiz" else 0.9) * (1 + efs.get("defP", 0) / 100)
        crit = round(8 + L * 0.25 + (6 if cls in ("fedai", "akinci") else 0) + efs.get("crit", 0))
        block = round(4 + (10 if cls == "muhafiz" else 2) + L * 0.1 + efs.get("block", 0))
        cd = 60 + round(L * 0.6) + efs.get("critD", 0)
        ls = round(L * 0.06) + efs.get("ls", 0)
        wp = pl.get("silah", 0) if pl.get("silah", 0) >= 5 else 0
        low = min((pl.get(s, 0) for s in eq), default=0)
        au = low if low >= 5 and len(eq) >= (10 if cls == "muhafiz" else 9) else 0
        power = hp * 0.22 + atk * 2.4 + df * 1.9 + crit * 14 + block * 10 + (cd - 60) * 1.5 + ls * 20
        sets = {}
        for it in eq.values():
            if it.get("set"):
                sets[it["set"]] = sets.get(it["set"], 0) + 1
        sp = next((k for k, n in sets.items() if n >= 8), "")
        sk = f"{cls}_{rng.choice(['1', '2', '3'])}" if b.get("cos") and cls != "ruhban" else ""
        pt = f"{b['pet']}{1 + min(2, L // 25)}" if b.get("pet") else ""
        meta = {"c": cls, "kd": b["kd"], "l": L, "p": round(power), "a": b["arena"] + L * 4, "k": max(1, int(L * 0.8)),
                "hp": round(hp), "atk": round(atk), "def": round(df), "crit": crit, "block": block, "cd": cd, "ls": ls,
                "sk": sk, "pt": pt, "mt": b.get("mt", ""), "wp": wp, "au": au, "g": b.get("gtag", ""), "sp": sp}
        m = S.clean_meta(meta, b["n"])
        store_state(uid, st, now)
        S.q("UPDATE users SET meta = ? WHERE id = ?", (json.dumps(m), uid), commit=True)
    b["metaL"] = L
    b["dirty"] = False


def give(b, st, it):
    """Yeni eşya: daha iyiyse kuşanır (eskisi çantaya), değilse çantaya koyar."""
    if can_use(b, it) and score(it) > score(st["eq"].get(it["slot"])):
        old = st["eq"].get(it["slot"])
        st["eq"][it["slot"]] = it
        if old:
            st["bag"].append(old)
        b["dirty"] = True
    else:
        st["bag"].append(it)
    st["bag"] = st["bag"][-24:]


# ---------- davranışlar ----------
def act_online(uid, b, now, online_ids):
    rng = random.Random()
    S.q("UPDATE users SET last_seen = ? WHERE id = ?", (now, uid), commit=True)
    # macera: enerji harcar, seviye ilerler, ganimet ve altın düşer
    L = b["lv"]
    adv = rng.random() < 0.7
    if adv and L < 80:
        b["lv"] = min(80.0, L + TICK / (60.0 * 60 * (1 + int(L) * 0.32)) * rng.uniform(0.6, 1.4))
    with S.LOCK:
        st = load_state(uid)
        if not st.get("eq"):
            refresh_bot(uid, b, now)
            st = load_state(uid)
        if adv:
            st["gold"] = int(st.get("gold", 0)) + int(rng.uniform(5, 15) * (1 + int(L) * 0.5))
            if rng.random() < 0.03:
                give(b, st, new_item(b, rng, tier=tier_of(b["lv"]) if rng.random() < 0.85 else max(0, tier_of(b["lv"]) - 1)))
            if rng.random() < 0.02:
                st.setdefault("mats", {})["iksir"] = st.get("mats", {}).get("iksir", 0) + rng.randint(1, 3)
        # güçlendirme (Demirci): taş biriktirip yuvaları basar; +5 üstünde başarısızlıkta bir seviye düşer
        pl = b.setdefault("plus", {})
        if rng.random() < 0.012 and st["eq"]:
            s = min(st["eq"], key=lambda k: pl.get(k, 0)) if rng.random() < 0.6 else rng.choice(list(st["eq"]))
            lv = pl.get(s, 0)
            if lv < 10:
                ok = rng.random() < [0.95, 0.9, 0.8, 0.7, 0.6, 0.45, 0.32, 0.22, 0.13, 0.06][lv]
                if ok:
                    pl[s] = lv + 1
                elif lv >= 5 and rng.random() < 0.7:
                    pl[s] = lv - 1
                b["dirty"] = True
        # efsun
        if rng.random() < 0.006 and st["eq"]:
            it = rng.choice(list(st["eq"].values()))
            cap = 5 if it.get("rar") == 5 else 4
            k, lo, hi = rng.choice(EFS)
            efs = [e for e in (it.get("efs") or []) if e["k"] != k]
            if len(efs) < cap:
                efs.append({"k": k, "v": rng.randint(lo, hi)})
                it["efs"] = efs
                b["dirty"] = True
        store_state(uid, st, now)
    if int(b["lv"]) != b.get("metaL") or b.get("dirty"):
        lvup = int(b["lv"]) != b.get("metaL")
        refresh_bot(uid, b, now)
        if lvup and int(b["lv"]) % 10 == 0 and rng.random() < 0.5:
            queue_solo(uid, b, "finally lvl {lvA}", now + rng.uniform(20, 120))
    # kasabada savaşta/meşgul görünme
    r = rng.random()
    with S.LOCK:
        if r < 0.25:
            S.TOWN_BZ[uid] = (1, now)
        elif r < 0.32:
            S.TOWN_BZ[uid] = (2, now)
    for fn in (wb_try, dg_try, guild_try, market_try, kervan_try, mail_claim):
        try:
            fn(uid, b, now)
        except Exception:
            traceback.print_exc()


def wb_try(uid, b, now):
    c = S.wb_cycle()
    if S.wb_state(c, now) != "kayit" or b.get("wb") == c["gen"]:
        return
    left = c["close"] - now
    if left < 1800 and random.random() < (0.08 if left > 600 else 0.35):
        if api(uid, "POST", "/api/wb/join") is not None:
            b["wb"] = c["gen"]


def dg_try(uid, b, now, force=False):
    if not force and random.random() > 0.05:
        return
    if S.dg_used(uid) >= S.DG_LIMIT or S.q("SELECT 1 FROM dg_queue WHERE user_id = ?", (uid,), one=True):
        return
    L = int(b["lv"])
    ok = [d for d in S.sim.DUNGEONS if L - 20 <= d["lv"] <= L]
    if not ok:
        return
    ids = set(bot_ids())
    waiting = {}
    for r in S.q("SELECT dg, user_id FROM dg_queue"):
        waiting.setdefault(r["dg"], []).append(r["user_id"])
    real = [d for d in ok if any(x not in ids for x in waiting.get(d["id"], []))]
    if real:
        d = random.choice(real)          # gerçek oyuncunun beklediği sıraya katılır
    elif force or random.random() < 0.15:
        d = max(ok, key=lambda x: x["lv"]) if random.random() < 0.7 else random.choice(ok)
    else:
        return
    api(uid, "POST", "/api/dg/join", {"id": d["id"]})


def guild_try(uid, b, now):
    if not b.get("guildy") or random.random() > 0.004:
        return
    if S.q("SELECT 1 FROM gmembers WHERE user_id = ?", (uid,), one=True):
        return
    gs = S.q("SELECT g.id, g.tag, COUNT(m.user_id) n FROM guilds g LEFT JOIN gmembers m ON m.guild_id = g.id GROUP BY g.id")
    ids = bot_ids()
    nb = {r["guild_id"]: r["n"] for r in S.q(f"SELECT guild_id, COUNT(*) n FROM gmembers WHERE user_id IN ({','.join('?' * len(ids))}) GROUP BY guild_id", tuple(ids))} if ids else {}
    gs = [g for g in gs if 1 <= g["n"] < S.G_MAX - 2 and nb.get(g["id"], 0) < 8]   # bir loncada en fazla 8 bot
    if not gs:
        return
    g = random.choice(gs)
    if api(uid, "POST", "/api/guild/join", {"id": g["id"]}) is None:
        return
    b["gtag"] = g["tag"]
    b["dirty"] = True
    if random.random() < 0.6:
        STATE["chatq"].append((now + random.uniform(15, 60), uid, f"lonca:{g['id']}", random.choice(["hi guys", "hello", "thx", "hey all", "hi :)"])))


def fair_price(it):
    return round((40 + [1, 10, 20, 30, 40, 50, 60, 70, 80][it["tier"]] * 25) * [0.75, 1.0, 1.5, 2.0, 2.5, 3.0][it["rar"]])


def market_try(uid, b, now):
    rng = random.Random()
    # satış: çantadaki fazlalıkları ya da iksiri pazara koyar
    if rng.random() < 0.002:
        mine = api(uid, "GET", "/api/market/mine") or {}
        if len(mine.get("list") or []) < 2:
            st = load_state(uid)
            bag = st.get("bag") or []
            if bag and rng.random() < 0.8:
                it = rng.choice(bag)
                api(uid, "POST", "/api/market/list", {"item": it, "price": int(fair_price(it) * rng.uniform(2.2, 4.5))})
            elif (st.get("mats") or {}).get("iksir", 0) >= 5:
                n = rng.randint(3, min(15, st["mats"]["iksir"]))
                api(uid, "POST", "/api/market/list", {"mat": "iksir", "n": n, "price": n * rng.randint(40, 90)})
    # alış: ihtiyacı olan, seviyesine uygun ve kuşandığından iyi bir eşyayı altını yetiyorsa alır
    if rng.random() < 0.006:
        d = api(uid, "GET", "/api/market", qs={"cat": ["tum"]}) or {}
        st = load_state(uid)
        gold = int(st.get("gold", 0))
        best = None
        for l in d.get("list") or []:
            it = l.get("item")
            if not it or l.get("mine") or not can_use(b, it):
                continue
            gain = score(it) - score(st["eq"].get(it["slot"]))
            if gain <= 0 or l["price"] > gold * 0.6 or l["price"] > fair_price(it) * 6:
                continue
            if not best or gain > best[0]:
                best = (gain, l)
        if best:
            api(uid, "POST", "/api/market/buy", {"id": best[1]["id"]})


def kervan_try(uid, b, now):
    rng = random.Random()
    if rng.random() < 0.003:
        v = api(uid, "GET", "/api/kervan") or {}
        if not v.get("mine") and v.get("hak", 0) > 0:
            if api(uid, "POST", "/api/kervan/teklif") is not None:
                api(uid, "POST", "/api/kervan/yola")
        elif v.get("mine") and v["mine"].get("st") == "teklif":
            api(uid, "POST", "/api/kervan/yola")
    if rng.random() < 0.0012:
        v = api(uid, "GET", "/api/kervan") or {}
        if v.get("yagma", 0) > 0:
            c = [k for k in v.get("yol") or [] if not k["me"] and not k["soyuldu"] and not k["denedin"] and now - k["start"] < 1500]
            if c:
                api(uid, "POST", "/api/kervan/yagma", {"id": rng.choice(c)["id"]})


def mail_claim(uid, b, now):
    """Botun postasını açar: altın, malzeme ve eşyalar kayda geçer (gerçek oyuncunun ödül alması gibi)."""
    if random.random() > 0.1:
        return
    rows = S.q("SELECT id, rew FROM mail WHERE user_id = ?", (uid,))
    if not rows:
        return
    rng = random.Random()
    with S.LOCK:
        st = load_state(uid)
        for r in rows:
            try:
                rew = json.loads(r["rew"]) if r["rew"] else {}
            except Exception:
                rew = {}
            st["gold"] = int(st.get("gold", 0)) + int(rew.get("gold", 0) or 0)
            for k, n in (rew.get("mats") or {}).items():
                st.setdefault("mats", {})[k] = st["mats"].get(k, 0) + int(n)
            for it in rew.get("xitems") or []:
                give(b, st, it)
            for spec in rew.get("items") or []:
                give(b, st, new_item(b, rng, tier=int(spec.get("t", tier_of(b["lv"]))), rar=int(spec.get("r", 2))))
        store_state(uid, st, now)
        S.q(f"DELETE FROM mail WHERE user_id = ? AND id <= ?", (uid, max(r["id"] for r in rows)), commit=True)


# ---------- sohbet ----------
def fill(t, a, bb, rng):
    dg = [d for d in S.sim.DUNGEONS if d["lv"] <= int(a["lv"])]
    boss = S.sim.WBS[rng.randrange(len(S.sim.WBS))]["name"]
    tset = SETS_BY_TIER.get(tier_of(a["lv"]), ["bozkurt"])
    names = {"bozkurt": "bozkurt", "boru": "boru", "ayaz": "ayaz", "akdogan": "akdogan", "kul": "kul", "alaz": "alaz", "serap": "serap", "turan": "turan",
             "sahmeran": "sahmeran", "sigin": "sigin", "erlik": "erlik", "kizilhan": "kizilhan", "ejder": "ejder", "ulker": "ulker", "tengri": "tengri",
             "umay": "umay", "kayra": "kayra", "tunga": "tunga"}
    return t.format(gA=rng.choice(GREET[a["lang"]]), gB=rng.choice(GREET[bb["lang"]]) if bb else "", lvA=int(a["lv"]), lvB=int(bb["lv"]) if bb else 0,
                    clsA=CLS_EN[a["c"]], clsB=CLS_EN[bb["c"]] if bb else "", dg=(rng.choice(dg)["name"] if dg else "Haydut İni"), boss=boss,
                    okA=rng.choice(OK), okB=rng.choice(OK), wpA=max(5, int(a["lv"]) // 9), setname=names[rng.choice(tset)])


def queue_solo(uid, b, t, at):
    rng = random.Random()
    STATE["chatq"].append((at, uid, "dunya", fill(t, b, None, rng)))


def chat_plan(now, online):
    """Ara sıra iki çevrimiçi bot arasında kısa bir konuşma planlar (gece daha seyrek)."""
    if now < STATE["next_chat"] or len(online) < 2:
        return
    h = ist_now().tm_hour
    night = h < 9
    STATE["next_chat"] = now + (random.uniform(20, 40) if TEST_ON else random.uniform(25, 60) * 60 * (2.5 if night else 1))
    rng = random.Random()
    pool = [(uid, b) for uid, b in online if rng.random() < b.get("chat", 0.5)]
    if len(pool) < 2:
        return
    (ua, a), (ub, bb) = rng.sample(pool, 2)
    if rng.random() < 0.2:
        queue_solo(ua, a, rng.choice(SOLO), now + rng.uniform(5, 40))
        return
    d = rng.choice(DIALOGS)
    t = now + rng.uniform(5, 30)
    for who, line in d:
        uid, bt = (ua, a) if who == "A" else (ub, bb)
        txt = fill(line, a if who == "A" else bb, bb if who == "A" else a, rng)
        STATE["chatq"].append((t, uid, "dunya", txt))
        t += (rng.uniform(2, 5) if TEST_ON else rng.uniform(12, 70) + len(txt) * 0.6)
    # "anyone for dungeon" konuşmasında gerçekten sıraya girmeyi dene
    if "{dg}" in json.dumps(d):
        for uid, bt in ((ua, a), (ub, bb)):
            bt["dgwant"] = now


def chat_flush(now, botmap):
    keep = []
    for item in STATE["chatq"]:
        at, uid, ch, txt = item
        if at > now:
            keep.append(item)
            continue
        b = botmap.get(uid)
        if not b:
            continue
        if ch == "dunya" and not S.q("SELECT 1 FROM users WHERE id = ? AND last_seen > ?", (uid, now - 90), one=True):
            continue  # çevrimdışı olduysa konuşmaz
        S.q("INSERT INTO messages (ch, user, kingdom, text, sys, ts) VALUES (?, ?, ?, ?, 0, ?)", (ch, b["n"], b["kd"], txt[:200], now), commit=True)
    STATE["chatq"] = keep


def on_player_chat(u, ch, text):
    """Gerçek bir oyuncu dünya sohbetinde selam verirse bazen bir bot selamla karşılık verir."""
    try:
        if ch != "dunya" or S is None:
            return
        t = text.strip().lower()
        if len(t) > 24 or not any(t.startswith(w) for w in ("selam", "slm", "merhaba", "hello", "hi", "hey", "sa", "selamün", "hallo", "hola", "yo")):
            return
        now = time.time()
        if now - STATE["last_reply"] < 300 or random.random() > 0.45:
            return
        ids = bot_ids()
        if u["id"] in ids:
            return
        on = [(i, bot_get(i)) for i in ids]
        on = [(i, b) for i, b in on if b and is_online(i, b, now)]
        if not on:
            return
        uid, b = random.choice(on)
        STATE["last_reply"] = now
        rng = random.Random()
        reply = rng.choice(["hi", "hey", "hello", "selam", "yo", "hi " + u["username"], "hey " + u["username"]] + GREET[b["lang"]][:2])
        STATE["chatq"].append((now + rng.uniform(8, 35), uid, "dunya", reply))
    except Exception:
        traceback.print_exc()


# ---------- ana döngü ----------
def loop():
    ids0 = ensure_bots()
    if ids0:
        S.q(f"DELETE FROM sessions WHERE user_id IN ({','.join('?' * len(ids0))})", tuple(ids0), commit=True)
    last_mail_clean = 0
    while True:
        try:
            now = time.time()
            ids = bot_ids()
            botmap, online = {}, []
            for uid in ids:
                b = bot_get(uid)
                if not b:
                    continue
                botmap[uid] = b
                if BOT_N > 0 and is_online(uid, b, now):
                    online.append((uid, b))
            for uid, b in online:
                act_online(uid, b, now, online)
                if b.get("metaL") == -1:
                    refresh_bot(uid, b, now)
                if b.get("dgwant") and now - b["dgwant"] < 600 and random.random() < 0.3:
                    b.pop("dgwant", None)
                    dg_try(uid, b, now, force=True)
                bot_put(uid, b)
            chat_plan(now, online)
            chat_flush(now, botmap)
            if now - last_mail_clean > 6 * 3600:   # çevrimdışı botların biriken eski postaları
                last_mail_clean = now
                if ids:
                    S.q(f"DELETE FROM mail WHERE ts < ? AND user_id IN ({','.join('?' * len(ids))})", (now - 2 * 86400, *ids), commit=True)
        except Exception:
            traceback.print_exc()
        time.sleep(TICK)


def start(server_module):
    global S
    S = server_module
    if BOT_N <= 0:
        print("[bot] kapalı (BOT_SAYI=0)", flush=True)
        return
    threading.Thread(target=loop, daemon=True).start()
    print(f"[bot] {BOT_N} yapay oyuncu etkin", flush=True)
