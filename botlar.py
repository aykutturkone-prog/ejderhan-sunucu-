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
BOT_PW = {"Lukas88":["a98c4c77e6df22bb3bdfafc3e617a60e","b177b096276a18b0baecd8e0e96eb90f707bd576d10bcd5b5c6a5c5ddbeba68a"],"FelixBauer":["d97fed46ab8b1ee242021693230691c3","059cf816415c1ca9efb49319d1a2721ae02791a61702b8159c46ea5bfb3d59a3"],"JonasKraus":["d972afb0735943b8caea065464f8d609","2b0d5918a55d75f2339227d6b933c0e76ee337d1c6d246b5c8481f3c05b7291e"],"maxhoffmann":["4e742322e2d330bd16c1f7cd3b800678","1c5398190830226345551cab7b656f5e3fd723bf8155f3f47e45fa6d87f84452"],"LeonSchulz":["56673c6f96580dd9fefc784049fa98ad","91f5a0cc2dcc143b4a1e3a7a8283cd80a0200a723edd083320193472eb5ec04d"],"PaulRichter":["288d589e7f222aa34421aba8c7bd6653","9410fe0d98dce805a8a1fcdce05a33bd0fd2349153cd3414cc9cf4a7d9382c50"],"TimoBeck":["6b16b06e1a97451c0730d3385a7ec871","27ee70391ab9fe639d0048956943e381b914aabbdcc25dc63514b15979e79a8a"],"NinaFischer":["dcea3d41561a1052548cb438307d8bbb","0ece0966ae174e871a3395e2dcf646a68c4b84a0051079aed73d058b453a1be5"],"LenaVogel":["caa7cff8642a1a15586e998e982a4bcc","374bba1b4f5f24f6d250ff9fcac14a673e1e35b13ed0cd4ad21328f941c26be6"],"SvenKoch":["4ba5e77984b98859d5eb71d5e2b43a3d","a2ff18b01affa9fba4fd3032a017db3f67308bccbf94d788c3b4b3f3265f2c99"],"JoaoPedro7":["678560c5513af7c9c406992fa1519a37","e0dfeb8ff3f36dc3b119635b0ecfbf68c17443deaec29332d59ecbb1e1918ab7"],"LucasSilva":["8b5cc73f2aa8d22fa8d8a5de1da1b7f1","ce8592bc928a94440c5e16db364f977be383412ba998f53daa3fb8c34677aa7c"],"MateusCosta":["51bd83be1f2b3e0e6a9c30dfd2a083dd","a17d6d7e00ed53fb531633c57224e8bdc772b852a2637bd4ea6846ea0e2f47dd"],"GabrielRocha":["2b4b5f68b0414308c72235559120a784","f74a2c2f123343f854e423ef270938e770cc47a3acee692d0ef8b5e9084a4d39"],"RafaFerreira":["3131804a00174a943d7740db96bcec51","04ca1fa1e7ddfbe84bc1b7cdd2d73127a0d878d4cbba4e3cc1d308fe4571dd27"],"brunoalves":["7088f3330d39db3002ae241777e1348d","6d2e30895f2af067ad788da89141b0cc8de0a63e2e64d7a7f5a66c1ace60a401"],"AnaSouza":["6189b25462b5402390827f84f182724d","392d2b4502f3d7d451395fd0dac95e59720a668cf3c1206b752853f800d4021c"],"CaioMendes":["9ef4cfacfbd3565d55328a756e02fb2d","97067a5e5c9a469767c11e01bc30255d119dc7b82838b144684e91336f92fc7e"],"TiagoNunes":["45420b3432ca3ee3e7d89245fe579758","490a7641333bbe2e2a4e054cc8598d33e1b0d9184f50a2a241efe69c7cc7a68d"],"PedroLima22":["fbd49d60defd1e93ee67f4472bd15936","3a7ee572c5ba7eca80ef4312f62c67834b8a5b62108c8fa5d4bd9481e1efd714"],"NguyenMinh":["dd1370890d646215593b0c2e3e25d580","9b0f1075667ef249de9880050b0fbcade79f8f68140017961d74d7324330b626"],"TranHuy99":["b7b82eea73d1fef98c88024da35cc787","88d6a467bae5f1f68bcede138d25057bdb4c3a5b2b6cea4f6b73241175b36532"],"LeThanhDat":["023d4b10f4461569a38c9076908169ae","0c6a27c2a59680c8273767f21e7eacd01b0717f4ffedf603489d41af5bf619a9"],"PhamDuc":["68c4b4f91c7e43b38edfa581e0f04d9c","d6f65775eaf9cf7e6cadf591f7120e5ec84b2146ea1a84ebe6ff2f820832b53f"],"HoangLong":["db6711e5724aa6065a0446847b64ff9a","9c4128ed9d8a9b71ebf7fb2ace7f4fd6ae2b6b51e8afef7bd4e5db1972766d51"],"VuQuang":["b2e6e64b83b7e7e4a0c1a3ab0ad7fe96","04ba7d5b1739b69ae62b3aa70f78530094d782889f2c685ceba8ba9cea7461f7"],"DangKhoa":["85007733dbcda941e24f50111fc1c97f","7b5aeb884dcc00e941780c4d626cc7257b531b992df9732c2cdfedc34e7ad7b7"],"BuiTuan":["633e50348fc9b735d31ef7506ea90348","1e9865a9e13e955f920c83e2cf2687c6d726b98311e0928a7456b7e7f30a9880"],"DoHai":["7c70e0af0c347b2bb6f3bfb1056a9509","9142a163177aee2b2b473671469dd1a8188f281fead6eef8a0cca8b38f7ee9ee"],"NgocAnh":["8918cbb6df7ff34060725191ff61ff9a","d0f013c44be38cbf98cc3c6b1d8aea2cb856c71d60e67dc05245af686c525540"],"BudiSantoso":["5ffb590b5b1f90a60b0b5a5806de2ac5","f7dffa057fe2e3bb562686211cb78ea9066951a9a35a94416c0aacbe3f41cbf6"],"AgusPratama":["4dde1413ce54a165dcc123306f6c4e6e","f1e7b4d007668837d34eac3d9d36a0d7840ae29750cc0ab1d31ba1e0865e7f86"],"RizkyFajar":["c79f0f35b2c9607bd2eaf2a900dd6841","519e1d7cd194bbc26619c572b21cce0ad40052a27e518c869ef63b1b79775078"],"DimasAdi":["889f84eeb77eae38d7b8c3f3d82e6a9d","6294258bde2e9f157458716f0fd5495b21aaf620e86c725262e7ccd99d8f2fb5"],"AndiWijaya":["6d681e0e0c9195ec031eb84e51687ae1","c031acd738966e44a43d57517cec36d15208369cd3d66ba8970b74e23ed46bac"],"EkoSaputra":["abc76a141c3b26a05398055dd536fc3a","da8d08b55930e678aa7a4f70830c5c602cd1ac99751ebf72b1384dbcfdd5b907"],"PutriAyu":["d8567bc84bd983c2d141251e87cc1d02","3e86db222fbfe241a7acbc01ecd94098b97d31322ab135a1fbbce4f3b80b278d"],"YogaPutra":["ae90cb42bf48fba40b6ccd5b1d2db446","7d5f3255b1959f7ad1ec251dbc418e78bb623f92ab3c52967c2720b72cee163d"],"FarhanRizal":["96390f77259eb16f46f330e0527904f4","f5dd06e7b68445a5162b87397fe6bb13b01e1a636e734c4584767a462612470e"],"IndahSari":["5cab88c34ec845053bc6503e66b37ca0","d116d4d5e3763cfd8039f1b8a41307400f53b13c0064d85bb7a9f5b1c665a994"],"JhunReyes":["293fb17e250db68ede51c227f888031c","450a03a605c1c477793dfef92196a6a006a7617e9b377583493d88e054004462"],"MarkDelaCruz":["51926589eed00404f3bfaa4d36010470","bf25935129ccb4c467776a6864e0bdccd9bb0732e03dc3f8a249d1d492f29564"],"JomarSantos":["b01d9c704fb7f3d56bfe3b37b8adce41","8aa740adf1be50d62cfad9be33bd4b0fabd9203c23b13a83123701749534459f"],"KevinBautista":["00b970f0e0acc4b98c4100576acc48cc","044a3937b8059396804f5e7b5dbdec9268242f3d9db911056d22b168ebb674e7"],"PaoloGarcia":["ca9417acfdd3b4a8c1f4c1272d4a437c","dfd4749006121eb915850c7c2069625c3ae420ab777f57211c87dce49fb43784"],"JericRamos":["c47d38a06648ad439657febfa1688683","7115655340efac318ed3a4c10cd903d51b4fa71f66ab540b7e45f819d0a7583b"],"AngeloCruz":["1bb6fa4d2612744c60f4183dd7ab7441","befdad847dbc3f58d256a05411623727951d1e76279f8a7147fa96d72be103a0"],"RenzMendoza":["6326c963c0bcc6984e38c5893890acae","54f941b294469e2bbccb51a114f5c1d4a72b46e61a734213949a48be8e7ae807"],"JuanMiguel":["9890d7c9ea2a70f60fd3fdb88e9e0f3a","578d9d1b89109323df4936850cfed0aac33699cf350e271cb03e52c12618f72c"],"KyleAquino":["7d81e7c5e8f0288dad3253d7f201107e","556d2cf8cde5928d4977683bf4b075256515da24875d1b8eabdaac4fd70e0060"],"OliverHayes":["1a16776f64c5cc04d8ed29ab9e020715","89e82d8978f2a62f956e6086ad76f6da719f154c884e57af3f8e2f24b476d78c"],"JackMorgan":["6fb31aeb008988a09c848f6058595d05","c7ee21074a5fee30c5433baf4ca4b8783977ba2a4a5fc461a7aeaf2c17551512"],"HarryCole":["06e238f8dd3bb90dcef090bf93a211b4","dfea9eed1eaaecbd602c5b224eb7316744fdde9e19f2edd02c73f873a814f733"],"EthanBrooks":["2f0e602698dd5d40a767686b4ff3a237","2a15d63b4bbbc364a57fee0635eb4c538870d8435fd5c96ab7052c9789297b84"],"LiamCarter":["75704215f369d1fb19f61ce84551dbb9","93e3a7d1022ec4e97f131634eec4d9bf7e7c206b3b73469e77b770cc33b81292"],"NoahReed":["7a16c6ccc0a69677d625fcf2c0575dc3","eeda3ad3d257ccfa76ee64276e579a1cafcea9a4bb44033b7ce40f7c9ba9c852"],"ChloeBennett":["2ce4ae2a010084752a01d215f3133be2","6483ff4308b6e9ba8e116c62f615bf91ebc134d84abb20460414806326eb7ce5"],"DylanWard":["8f57f38974da96f5290617f8b7aee2d9","69cffd8512969646cddfb9f2d7b63e1e3523f70d2e4b28694ab8b3911adf1df0"],"RyanFoster":["dd27f803964c01c0494bd57d83b3b65b","9fd0374b6901a8a2a84a2484d5048e412e3d195199f6b5d8f0a0ff694f79935d"],"MasonGray":["6b56f2c20ce26ecea8ada6c4d8191f22","8e783b56967cfcd8fadafa25a7d9e66fb9550edae1d517ccba1514aa84abf69a"]}
# Görünen oyuncu adları (MMORPG tarzı, sınıfa uygun). Anahtar: botun iç kimliği (ilk ad) → (nick, dil)
NICK = {"Lukas88":["HealBot","en"],"FelixBauer":["SpiritCaller","en"],"JonasKraus":["Geisterruf","de"],"maxhoffmann":["BestTank","en"],"LeonSchulz":["PocketHealer","en"],"PaulRichter":["Pyro","en"],"TimoBeck":["Shadow","en"],"NinaFischer":["FrostByte","en"],"LenaVogel":["Hawkeye","en"],"SvenKoch":["SilentBlade","en"],"JoaoPedro7":["Heiler","de"],"LucasSilva":["ArrowStorm","en"],"MateusCosta":["Clerico","pt"],"GabrielRocha":["Feuerball","de"],"RafaFerreira":["IronWall","en"],"brunoalves":["Penyembuh","id"],"AnaSouza":["TankDaddy","en"],"CaioMendes":["Sombra77","pt"],"TiagoNunes":["Arqueiro","pt"],"PedroLima22":["Manggagamot","ph"],"NguyenMinh":["NightFang","en"],"TranHuy99":["MagoBR","pt"],"LeThanhDat":["Xama","pt"],"PhamDuc":["Schatten","de"],"HoangLong":["ShieldBro","en"],"VuQuang":["Dukun","id"],"DangKhoa":["Bollwerk","de"],"BuiTuan":["ParedeBR","pt"],"DoHai":["Bogenmeister","de"],"NgocAnh":["Pemanah","id"],"BudiSantoso":["Bayangan","id"],"AgusPratama":["AninoX","ph"],"RizkyFajar":["Penyihir","id"],"DimasAdi":["PanaX","ph"],"AndiWijaya":["Babaylan","ph"],"EkoSaputra":["Mahika","ph"],"PutriAyu":["PhapSu","vi"],"YogaPutra":["Kalasag","ph"],"FarhanRizal":["ManaBurn","en"],"IndahSari":["Blizzard","en"],"JhunReyes":["ThayCung","vi"],"MarkDelaCruz":["ThayThuoc","vi"],"JomarSantos":["Perisai","id"],"KevinBautista":["CungThu","vi"],"PaoloGarcia":["LongShot","en"],"JericRamos":["Lifebloom","en"],"AngeloCruz":["QuickDraw","en"],"RenzMendoza":["BeastLord","en"],"JuanMiguel":["BongDem","vi"],"KyleAquino":["VenomKiss","en"],"OliverHayes":["StoneHeart","en"],"JackMorgan":["HealPlz","en"],"HarryCole":["TotemKing","en"],"EthanBrooks":["Juggernaut","en"],"LiamCarter":["Aegis88","en"],"NoahReed":["IceQueen","en"],"ChloeBennett":["GhostCut","en"],"DylanWard":["Soulbinder","en"],"RyanFoster":["Viper99","en"],"MasonGray":["GreenAura","en"]}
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


def taken(name, uid=None):
    r = S.q("SELECT id FROM users WHERE username = ?", (name,), one=True)
    return bool(r) and r["id"] != uid


def rename(uid, b, new):
    """Botun görünen adını değiştirir; ilanlar, siparişler, kervanlar ve sohbet geçmişi de yeni adı gösterir."""
    old = b["n"]
    if old == new:
        return
    base, k = new, 1
    while taken(new, uid):
        k += 1
        new = f"{base}{k}"[:16]
    with S.LOCK:
        S.db.execute("UPDATE users SET username = ? WHERE id = ?", (new, uid))
        for sql in ("UPDATE messages SET user = ? WHERE user = ?", "UPDATE market SET seller = ? WHERE seller = ?",
                    "UPDATE orders SET buyer = ? WHERE buyer = ?", "UPDATE order_offers SET seller = ? WHERE seller = ?",
                    "UPDATE kervan SET name = ? WHERE name = ?"):
            try:
                S.db.execute(sql, (new, old))
            except Exception:
                pass
        S.db.commit()
    b["n"] = new
    b["dirty"] = True


def start_values(b, rng):
    """Botların başlangıcı: en fazla 15. seviye, başlangıç peti (kurt), bineksiz, az elmas."""
    b.update({"lv": rng.uniform(3, 15.9), "pet": "kurt", "pets": ["kurt"], "mt": "", "gems": rng.randint(20, 160), "plus": {}})


def ensure_bots():
    """Bot hesaplarını ilk açılışta oluşturur; var olanları korur (adlarını MMORPG tarzı nicklere çevirir)."""
    ids = bot_ids()
    rng = random.Random(4242)
    have = set(ids)
    known = {}
    for uid in ids:
        b = bot_get(uid) or {}
        known[b.get("id0") or b.get("n")] = uid
    for name, lang in NAMES[:BOT_N]:
        nick, nlang = NICK.get(name, (name, lang))
        # sıra aynı kalsın diye (sınıf eşlemesi) rastgele değerler her durumda çekilir
        created_off = rng.uniform(3, 40) * 86400
        lv0 = rng.gauss(26, 12)
        b = {"n": nick, "id0": name, "lang": nlang, "c": rng.choice(CLASSES), "kd": rng.choice(["lejyon", "bozkir", "ejder"]), "lv": rng.random(),
             "gear": round(rng.uniform(0.88, 1.18), 3), "chat": round(rng.uniform(0.2, 1.0), 2), "guildy": rng.random() < 0.55,
             "pet": rng.choice(PETS) if rng.random() < 0.7 else "", "mt": rng.choice(MOUNTS) if rng.random() < 0.45 else "",
             "cos": rng.random() < 0.25, "arena": rng.randint(900, 1600), "seed": rng.randint(1, 10**9), "plus": {}}
        if name in known:
            continue
        if taken(name) or taken(nick):
            row = S.q("SELECT id FROM users WHERE username = ? OR username = ?", (name, nick), one=True)
            if row and S.kv_get("bot:%d" % row["id"]):
                have.add(row["id"])
            continue  # isim gerçek bir oyuncuya ait: atla
        salt, ph = BOT_PW.get(name) or (secrets.token_hex(16), None)
        now = time.time()
        created = now - created_off
        with S.LOCK:
            cur = S.db.execute("INSERT INTO users (username, pass_hash, salt, created, last_seen) VALUES (?, ?, ?, ?, ?)",
                               (nick, ph or S.hash_pw(secrets.token_hex(24), salt), salt, created, created))
            S.db.commit()
            uid = cur.lastrowid
        start_values(b, random.Random(b["seed"]))
        bot_put(uid, b)
        have.add(uid)
        refresh_bot(uid, b, now)
    ids = sorted(have)
    S.kv_set("bots", ids)
    lv_mig = not S.kv_get("bot_mig:lv15")
    for uid in ids:
        b = bot_get(uid) or {}
        if not b:
            continue
        key = b.get("id0") or b.get("n", "")
        b["id0"] = key
        # ilk sürümde oluşan botlar: yeni nick + en fazla 15. seviyeden yeniden başlangıç
        if key in NICK and b.get("n") != NICK[key][0] and b.get("n") == key:
            rename(uid, b, NICK[key][0])
            b["lang"] = NICK[key][1]
        if lv_mig:
            start_values(b, random.Random(b["seed"] + 15))
            with S.LOCK:
                st = load_state(uid)
                st.update({"eq": {}, "bag": [], "gold": 0})
                store_state(uid, st, time.time())
            S.q("DELETE FROM market WHERE seller_id = ? AND status = 'aktif'", (uid,), commit=True)
        bot_put(uid, b)
        sp = BOT_PW.get(key)
        if sp:
            S.q("UPDATE users SET salt = ?, pass_hash = ? WHERE id = ? AND pass_hash != ?", (sp[0], sp[1], uid, sp[1]), commit=True)
        if lv_mig or b.get("dirty"):
            refresh_bot(uid, b, time.time())
            bot_put(uid, b)
    if lv_mig:
        S.kv_set("bot_mig:lv15", 1)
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
    for fn in (wb_try, dg_try, guild_try, guild_events_try, tourn_try, market_try, kervan_try, mail_claim, shop_try):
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


def guild_events_try(uid, b, now):
    """Loncadaki bot: açık raide (seviyesi yetiyorsa), lonca savaşı kaydına katılır; savaş sürerken saldırı haklarını kullanır."""
    if random.random() > 0.06:
        return
    m = S.q("SELECT guild_id FROM gmembers WHERE user_id = ?", (uid,), one=True)
    if not m:
        return
    gid, L = m["guild_id"], int(b["lv"])
    r = S.raid_active(gid)
    if r and not S.q("SELECT 1 FROM raid_regs WHERE raid_id = ? AND user_id = ?", (r["id"], uid), one=True):
        rd = S.sim.RAID.get(r["tier"]) or {}
        if L >= rd.get("lv", 1) - 5 and random.random() < 0.5:
            if api(uid, "POST", "/api/raid/join") is not None and random.random() < 0.3:
                STATE["chatq"].append((now + random.uniform(10, 40), uid, f"lonca:{gid}", random.choice(["joined raid", "im in", "in", "count me in"])))
    if S.q("SELECT 1 FROM gwreg WHERE guild_id = ?", (gid,), one=True) and not S.q("SELECT 1 FROM gwmem WHERE guild_id = ? AND user_id = ?", (gid, uid), one=True):
        if random.random() < 0.5:
            api(uid, "POST", "/api/gwar/join")
    w = S.war_of(gid)
    if w and w["end_ts"] > now:
        me = S.q("SELECT att FROM gwp WHERE war_id = ? AND user_id = ?", (w["id"], uid), one=True)
        if me and me["att"] < S.WAR_ATT and random.random() < 0.35:
            api(uid, "POST", "/api/gwar/attack")


def tourn_try(uid, b, now):
    """Seviyesi 10 ve üstü olan bot ara sıra turnuvaya kayıt olur (turnuvanın yarısından fazlasını botlar doldurmaz)."""
    if int(b["lv"]) < 10 or random.random() > 0.01:
        return
    T, N = S.tourn_starts(now)
    if b.get("tn") == N:
        return
    regs = [r["user_id"] for r in S.q("SELECT user_id FROM tourn_reg WHERE start = ?", (N,))]
    ids = set(bot_ids())
    if uid in regs or len(regs) >= S.T_MAX * 0.8 or sum(1 for x in regs if x in ids) >= max(2, S.T_MAX // 2):
        b["tn"] = N
        return
    if random.random() < 0.5:
        api(uid, "POST", "/api/tourn/join")
    b["tn"] = N


# Elmasla alınan yoldaş ve binekler (oyundaki fiyatlar). Her sınıf kendine uygun olanı hedefler.
PET_COST = {"kurt": 0, "rengeyigi": 0, "buz": 120, "tazi": 260, "guvercin": 300, "akrep": 380, "golem": 420, "anka": 450, "sahmaran": 500}
MOUNT_COST = {"domuz": 150, "ejder": 600, "aslan": 700, "kaplan": 800, "unicorn": 900, "kutupayisi": 950, "alfakurt": 1000, "griffon": 1200}
PET_FOR = {"muhafiz": "golem", "akinci": "akrep", "fedai": "akrep", "buyucu": "sahmaran", "mistik": "sahmaran", "ruhban": "golem"}
MOUNT_FOR = {"muhafiz": "kutupayisi", "akinci": "alfakurt", "fedai": "alfakurt", "buyucu": "griffon", "mistik": "griffon", "ruhban": "griffon"}


def shop_try(uid, b, now):
    """Günlük giriş elması; elmas biriktikçe önce sınıfına uygun yoldaşı, sonra bineği alır."""
    day = S.ist_day()
    if b.get("gday") != day:
        b["gday"] = day
        b["gems"] = int(b.get("gems", 0)) + random.randint(10, 40)
    if random.random() > 0.03:
        return
    g = int(b.get("gems", 0))
    want_pet, want_mt = PET_FOR[b["c"]], MOUNT_FOR[b["c"]]
    pets = b.setdefault("pets", [b.get("pet") or "kurt"])
    if want_pet not in pets and g >= PET_COST[want_pet]:
        b["gems"] = g - PET_COST[want_pet]
        pets.append(want_pet)
        b["pet"] = want_pet
        b["dirty"] = True
        return
    if b.get("mt") != want_mt and g >= MOUNT_COST[want_mt] and want_pet in pets:
        b["gems"] = g - MOUNT_COST[want_mt]
        b["mt"] = want_mt
        b["dirty"] = True
        if random.random() < 0.4:
            queue_solo(uid, b, random.choice(["finally got my mount", "new mount yay", "saved gems for weeks for this mount lol"]), now + random.uniform(10, 60))
        return
    if not b.get("mt") and want_pet in pets and g >= MOUNT_COST["domuz"] and random.random() < 0.15:
        b["gems"] = g - MOUNT_COST["domuz"]
        b["mt"] = "domuz"
        b["dirty"] = True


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
            b["gems"] = int(b.get("gems", 0)) + int(rew.get("gems", 0) or 0)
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
