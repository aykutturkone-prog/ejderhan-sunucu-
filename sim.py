"""Ejderhan — sunucu taraflı grup savaşı motoru (dünya bossu, grup zindanı, lonca raidi) ve düello.

Çıktı, istemcinin savaş kaydını adım adım oynatabileceği kompakt bir JSON'dur.
"""
import json
import math
import random

ABIL_NAME = {"kaya": "Kaya Fırlatma", "cagir": "Yardımcı Çağırma", "nefes": "Ateş Nefesi", "ezme": "Ezici Darbe", "sarsinti": "Yer Sarsıntısı", "zehir": "Zehir Bulutu"}

# ---------------- yetenek verisi (tek kaynak; istemci için skills.js üretilir) ----------------
SK_MAX = 10
SK_ACT = 4   # aktif yetenek yuvası
SK_PAS = 1   # pasif (güçlendirme) yuvası: yalnızca "bs" işaretli yetenekler
SKILLS = [
    {"id": "kutsal_kalkan", "cls": "muhafiz", "name": "Kutsal Kalkan", "lv": 1, "cd": 5, "color": "#ffd27a", "fx": "holyshield", "shield": {"p": 0.24, "t": 4}},
    {"id": "yikici_darbe", "cls": "muhafiz", "name": "Yıkıcı Darbe", "lv": 8, "cd": 4, "color": "#ffb24a", "fx": "crush", "mul": 1.95, "stun": 1},
    {"id": "demir_duvar", "cls": "muhafiz", "name": "Demir Duvar", "lv": 12, "cd": 5, "color": "#b8c4cf", "fx": "ironwall", "dr": {"p": 0.24, "t": 3}},
    {"id": "kasirga", "cls": "muhafiz", "name": "Kasırga Kılıcı", "lv": 20, "cd": 4, "color": "#ffe08a", "fx": "whirl", "mul": 1.15, "hits": 2, "aoe": 1},
    {"id": "lider_kalkani", "cls": "muhafiz", "name": "Lider Kalkanı", "lv": 24, "cd": 6, "color": "#8fd8ff", "fx": "teamshield", "shield": {"p": 0.21, "t": 3, "all": 1}},
    {"id": "misilleme", "cls": "muhafiz", "name": "Misilleme", "lv": 28, "cd": 5, "color": "#ff8a5a", "fx": "counter", "dr": {"p": 0.12, "t": 3}, "thorns": {"p": 0.22, "t": 3}, "heal": {"p": 0.05}},
    {"id": "titan_darbesi", "cls": "muhafiz", "name": "Titan Darbesi", "lv": 36, "cd": 5, "color": "#ffcf6b", "fx": "titan", "mul": 2.85, "ign": 0.35},
    {"id": "kudretli_muhafiz", "cls": "muhafiz", "name": "Kudretli Muhafız", "lv": 40, "cd": 8, "color": "#fff0a0", "fx": "bastion", "dr": {"p": 0.25, "t": 3, "all": 1}, "heal": {"p": 0.06, "all": 1}},
    {"id": "ok_yagmuru", "cls": "akinci", "name": "Ok Yağmuru", "lv": 1, "cd": 3, "color": "#7cc0ff", "fx": "arrowrain", "mul": 0.84, "hits": 3},
    {"id": "keskin_ok", "cls": "akinci", "name": "Keskin Ok", "lv": 8, "cd": 4, "color": "#e8f4ff", "fx": "sharparrow", "mul": 2.3, "ign": 0.2, "crit": 15},
    {"id": "anka_vurusu", "cls": "akinci", "name": "Anka Ruhu", "lv": 12, "cd": 5, "color": "#ff7a2a", "fx": "flamearrow", "mul": 1.95, "splash": 0.4, "sdot": 1, "dot": {"k": 0.24, "t": 3, "kind": "burn"}},
    {"id": "zehir_ok", "cls": "akinci", "name": "Zehir Ok", "lv": 20, "cd": 4, "color": "#86ff4a", "fx": "poisonarrow", "mul": 1.55, "dot": {"k": 0.32, "t": 3, "kind": "poison"}},
    {"id": "seri_atis", "cls": "akinci", "name": "Seri Atış", "lv": 24, "cd": 4, "color": "#ffe9a8", "fx": "volley", "mul": 0.68, "hits": 5},
    {"id": "kartal_gozu", "cls": "akinci", "name": "Kartal Gözü", "lv": 28, "cd": 6, "color": "#ffd24a", "fx": "eagle", "buff": {"atk": 0.16, "crit": 16, "t": 4}},
    {"id": "delici_ok", "cls": "akinci", "name": "Delici Ok", "lv": 36, "cd": 5, "color": "#9fd0ff", "fx": "pierce", "mul": 3.15, "ign": 0.5, "brk": 1},
    {"id": "gok_firtinasi", "cls": "akinci", "name": "Gök Fırtınası", "lv": 40, "cd": 7, "color": "#b9d8ff", "fx": "skystorm", "mul": 1.0, "hits": 4, "aoe": 1},
    {"id": "ates_topu", "cls": "buyucu", "name": "Ateş Topu", "lv": 1, "cd": 3, "color": "#ff6a2a", "fx": "fireball", "mul": 2.5, "ign": 0.262},
    {"id": "buz_yagmuru", "cls": "buyucu", "name": "Buz Yağmuru", "lv": 8, "cd": 5, "color": "#8fd8ff", "fx": "icerain", "mul": 0.74, "hits": 3, "aoe": 1, "stun": 1},
    {"id": "yildirim", "cls": "buyucu", "name": "Zincir Yıldırım", "lv": 12, "cd": 4, "color": "#cfe2ff", "fx": "chain", "mul": 1.85, "ign": 0.24, "aoe": 1},
    {"id": "meteor", "cls": "buyucu", "name": "Meteor", "lv": 20, "cd": 5, "color": "#ff5a1a", "fx": "meteor", "mul": 2.65, "ign": 0.188, "splash": 0.5, "dot": {"k": 0.17, "t": 3, "kind": "burn"}},
    {"id": "alev_halkasi", "cls": "buyucu", "name": "Alev Halkası", "lv": 24, "cd": 5, "color": "#ff9a3a", "fx": "firering", "mul": 0.78, "aoe": 1, "dot": {"k": 0.22, "t": 4, "kind": "burn"}},
    {"id": "buyu_kalkani", "cls": "buyucu", "name": "Büyü Kalkanı", "lv": 28, "cd": 6, "color": "#b89cff", "fx": "manashield", "shield": {"p": 0.24, "t": 3}, "buff": {"atk": 0.16, "t": 4}},
    {"id": "zaman_durdur", "cls": "buyucu", "name": "Zaman Durdur", "lv": 36, "cd": 6, "color": "#d8c4ff", "fx": "timestop", "mul": 1.65, "stun": 2},
    {"id": "kiyamet", "cls": "buyucu", "name": "Kıyamet", "lv": 40, "cd": 8, "color": "#ff3a6a", "fx": "doom", "mul": 3.45, "ign": 0.285, "splash": 0.4, "drp": 1.0, "hb": {"p": 0.6, "t": 3}},
    {"id": "ruh_sifasi", "cls": "mistik", "name": "Kutsal Şifa", "lv": 1, "cd": 4, "color": "#ffe9a0", "fx": "spiritheal", "mul": 1.4, "heal": {"p": 0.14}},
    {"id": "sifa_ruzgari", "cls": "mistik", "name": "Işık Rüzgârı", "lv": 8, "cd": 5, "color": "#fff2b8", "fx": "healwind", "heal": {"p": 0.14, "all": 1}},
    {"id": "ruh_oku", "cls": "mistik", "name": "Işık Oku", "lv": 12, "cd": 3, "color": "#ffd24a", "fx": "spiritbolt", "mul": 2.05, "ign": 0.15, "ls": 0.15},
    {"id": "atalar_gucu", "cls": "mistik", "name": "Kutsama", "lv": 20, "cd": 6, "color": "#ffd27a", "fx": "ancestors", "buff": {"atk": 0.18, "crit": 10, "t": 4, "all": 1}},
    {"id": "simsek_totemi", "cls": "mistik", "name": "Işık Savaşçısı", "lv": 24, "cd": 6, "color": "#ffe27a", "fx": "mnsummon", "mn": {"k": "isik", "n": "Işık Savaşçısı", "slot": "isik", "hp": 0, "mag": 5.0, "atk": 0, "tf": 0.38, "dt": 0.9, "t": 3}},
    {"id": "lanet_bulutu", "cls": "mistik", "name": "Kutsal Ateş", "lv": 28, "cd": 5, "color": "#ffb347", "fx": "curse", "mul": 0.72, "aoe": 1, "dot": {"k": 0.3, "t": 4, "kind": "burn"}},
    {"id": "koruyucu_ruh", "cls": "mistik", "name": "Koruyucu Melek", "lv": 36, "cd": 7, "color": "#fff0b0", "fx": "guardspirit", "shield": {"p": 0.13, "t": 3, "all": 1}, "heal": {"p": 0.06, "all": 1}},
    {"id": "ruh_firtinasi", "cls": "mistik", "name": "Işık Fırtınası", "lv": 40, "cd": 8, "color": "#ffd860", "fx": "spiritstorm", "mul": 2.5, "ign": 0.15, "aoe": 1, "heal": {"p": 0.09, "all": 1}},
    {"id": "golge", "cls": "fedai", "name": "Gölge", "lv": 1, "cd": 5, "color": "#a58cff", "fx": "shadow", "stealth": {"t": 1, "b": 0.01}},
    {"id": "hancer_sapla", "cls": "fedai", "name": "Hançer Sapla", "lv": 8, "cd": 4, "color": "#dcd6ff", "fx": "backstab", "mul": 0.84, "hits": 3, "crit": 10},
    {"id": "zehirli_bicak", "cls": "fedai", "name": "Zehirli Bıçaklar", "lv": 12, "cd": 4, "color": "#7dff5a", "fx": "poisonblade", "mul": 0.68, "hits": 2, "dot": {"k": 0.34, "t": 3, "kind": "poison"}},
    {"id": "duman_bombasi", "cls": "fedai", "name": "Duman Bombası", "lv": 20, "cd": 6, "color": "#b8b0d0", "fx": "smoke", "mul": 0.65, "aoe": 1, "stun": 1},
    {"id": "kan_kesigi", "cls": "fedai", "name": "Kan Kesiği", "lv": 24, "cd": 5, "color": "#ff3a4a", "fx": "bleedcut", "mul": 1.95, "dot": {"k": 0.32, "t": 3, "kind": "bleed"}},
    {"id": "olum_isareti", "cls": "fedai", "name": "Ölüm İşareti", "lv": 28, "cd": 6, "color": "#ff5a7a", "fx": "deathmark", "buff": {"atk": 0.22, "crit": 20, "t": 4}},
    {"id": "golge_dansi", "cls": "fedai", "name": "Gölge Dansı", "lv": 36, "cd": 7, "color": "#9a7cff", "fx": "shadowdance", "mul": 0.88, "hits": 4, "aoe": 1},
    {"id": "suikast", "cls": "fedai", "name": "Suikast", "lv": 40, "cd": 7, "color": "#ff2a3a", "fx": "assassinate", "mul": 3.4, "ign": 0.3, "crit": 12},
    {"id": "olum_oku", "cls": "ruhban", "name": "Ölüm Oku", "lv": 8, "cd": 3, "color": "#7dffb0", "fx": "deathbolt", "mul": 1.65, "ign": 0.2, "wk": {"p": 0.12, "t": 2}},
    {"id": "kemik_golem", "cls": "ruhban", "name": "Kemik Golem", "lv": 1, "cd": 5, "color": "#bff5e0", "fx": "mnsummon", "excl": "bk", "mn": {"k": "ayi", "n": "Kemik Golem", "slot": "bk", "hp": 0.72, "atk": 0.31, "tf": 0.34, "dt": 0.85}},
    {"id": "olum_sovalyesi", "cls": "ruhban", "name": "Ölüm Şövalyesi", "lv": 24, "cd": 5, "color": "#7fe8ff", "fx": "mnsummon", "excl": "bk", "mn": {"k": "kaplan", "n": "Ölüm Şövalyesi", "slot": "bk", "hp": 0.36, "atk": 0.48, "tf": 0.12, "dt": 1.5}},
    {"id": "kemik_zirh", "cls": "ruhban", "name": "Kemik Zırh", "lv": 12, "cd": 7, "color": "#d8f0e0", "fx": "bonearmor", "shield": {"p": 0.12, "t": 3, "all": 1}, "heal": {"p": 0.05, "all": 1}},
    {"id": "les_devi", "cls": "ruhban", "name": "Leş Devi", "lv": 20, "cd": 7, "color": "#8affd8", "fx": "mnsummon", "mn": {"k": "tepegoz", "n": "Leş Devi", "slot": "ruh", "hp": 0.45, "atk": 0.26, "tf": 0.18, "dt": 1.0, "t": 6}},
    {"id": "lich", "cls": "ruhban", "name": "Lich", "lv": 28, "cd": 7, "color": "#7fe8ff", "fx": "mnsummon", "mn": {"k": "erlik", "n": "Lich", "slot": "ruh", "hp": 0.36, "atk": 0.45, "tf": 0.12, "dt": 1.2, "t": 6}},
    {"id": "ruh_emme", "cls": "ruhban", "name": "Ruh Emme", "lv": 36, "cd": 6, "color": "#6affc0", "fx": "souldrain", "mul": 1.45, "ign": 0.2, "ls": 0.25, "hb": {"p": 0.5, "t": 2}},
    {"id": "kurt_surusu", "cls": "ruhban", "name": "Kurt Sürüsü", "lv": 40, "cd": 7, "color": "#8affd8", "fx": "wolfpack", "mul": 0.26, "hits": 8, "aoe": 1},
    {"id": "ejder_ruhu", "cls": "binici", "name": "Ejder Ruhu", "lv": 1, "cd": 99, "color": "#ff3a2a", "fx": "dragonspirit", "mul": 1.2, "spirit": {"atk": 0.15, "cd": 15, "ls": 6, "hh": 0.012}},
    {"id": "gok_darbesi", "cls": "binici", "name": "Gök Darbesi", "lv": 8, "cd": 4, "color": "#ffb24a", "fx": "skyleap", "mul": 1.65, "stun": 1},
    {"id": "intikam", "cls": "binici", "name": "İntikam", "lv": 12, "cd": 6, "color": "#ff2a4a", "fx": "vengeance", "mul": 1.45, "sac": 0.08, "buff": {"atk": 0.55, "crit": 15, "t": 3}},
    {"id": "kanli_yarma", "cls": "binici", "name": "Kanlı Yarma", "lv": 20, "cd": 4, "color": "#ff3a3a", "fx": "bleedcut", "mul": 1.35, "dot": {"k": 0.14, "t": 3, "kind": "bleed"}},
    {"id": "donen_kilic", "cls": "binici", "name": "Kızıl Kasırga", "lv": 24, "cd": 4, "color": "#ff3a2a", "fx": "redstorm", "mul": 0.84, "hits": 3, "aoe": 1},
    {"id": "ejder_nefesi", "cls": "binici", "name": "Ejder Nefesi", "lv": 28, "cd": 5, "color": "#ff6a1a", "fx": "dragonbreath", "mul": 1.35, "aoe": 1, "dot": {"k": 0.24, "t": 3, "kind": "burn"}},
    {"id": "yer_sarsan", "cls": "binici", "name": "Ejder Mızrağı", "lv": 36, "cd": 5, "color": "#ff3a2a", "fx": "dragonspear", "mul": 2.65, "ign": 0.35},
    {"id": "imha", "cls": "binici", "name": "İmha", "lv": 40, "cd": 8, "color": "#ff1a1a", "fx": "annihilate", "mul": 1.75, "ign": 0.25, "exe": 0.1},
    {"id": "kalkan_hucumu", "cls": "muhafiz", "name": "Kalkan Hücumu", "lv": 44, "cd": 5, "color": "#ffd27a", "fx": "sx", "mul": 2.43, "stun": 1, "sx": ["kalkan_hucumu", "hit", 0, 1.05, 6, None]},
    {"id": "goksel_kilic", "cls": "muhafiz", "name": "Göksel Kılıç", "lv": 52, "cd": 5, "color": "#fff0a0", "fx": "sx", "mul": 2.835, "ign": 0.3, "sx": ["goksel_kilic", "drop", 0, 1.3, 6, 0.9]},
    {"id": "deprem_darbesi", "cls": "muhafiz", "name": "Dikenli Sur", "lv": 56, "cd": 7, "color": "#c8a060", "fx": "sx", "sx": ["deprem_darbesi", "self", 0, 1.45, 6, 0.9, 0, None, None], "shield": {"p": 0.4, "t": 3, "cap": 0.45}, "thorns": {"p": 0.12, "t": 3}},   # eski Deprem Darbesi: kimlik aynı · yerden dikenli toprak sur yükselir, hasarı emer ve kırılınca yok olur
    {"id": "kan_yemini", "cls": "muhafiz", "name": "Kan Yemini", "lv": 60, "cd": 5, "color": "#ff4a4a", "fx": "sx", "mul": 2.857, "ls": 0.3, "sx": ["kan_yemini", "hit", 0, 1.15, 6, None]},
    {"id": "adalet_cekici", "cls": "muhafiz", "name": "Adalet Çekici", "lv": 68, "cd": 6, "color": "#ffe08a", "fx": "sx", "mul": 2.981, "brk": 1, "vu": {"p": 0.12, "t": 3}, "sx": ["adalet_cekici", "drop", 0, 1.35, 6, 0.68]},
    {"id": "isik_patlamasi", "cls": "muhafiz", "name": "Işık Patlaması", "lv": 72, "cd": 7, "color": "#fff6c8", "fx": "sx", "mul": 0.678, "hits": 3, "aoe": 1, "heal": {"p": 0.06}, "sx": ["isik_patlamasi", "aoe", 0, 1.2, 6, None]},
    {"id": "muhafiz_hukmu", "cls": "muhafiz", "name": "Muhafızın Hükmü", "lv": 76, "cd": 7, "color": "#ffcf6b", "fx": "sx", "mul": 3.24, "ign": 0.5, "stun": 1, "sx": ["muhafiz_hukmu", "drop", 0, 1.45, 6, 0.8]},
    {"id": "savas_narasi", "cls": "muhafiz", "name": "Savaş Narası", "lv": 16, "cd": 7, "color": "#ffb24a", "fx": "sx", "bs": 1, "buff": {"atk": 0.1, "crit": 6, "t": 4}, "sx": ["savas_narasi", "self", 0, 1.3, 1, 0.92, 1]},
    {"id": "tas_deri", "cls": "muhafiz", "name": "Taş Deri", "lv": 32, "cd": 7, "color": "#c8b89a", "fx": "sx", "bs": 1, "dr": {"p": 0.18, "t": 3}, "sx": ["tas_deri", "self", 0, 1.3, 1, 0.88]},
    {"id": "kutsal_hale", "cls": "muhafiz", "name": "Kutsal Hale", "lv": 48, "cd": 7, "color": "#ffe9a8", "fx": "sx", "bs": 1, "shield": {"p": 0.18, "t": 3}, "sx": ["kutsal_hale", "self", 0, 1.35, 1, 0.86]},
    {"id": "dikenli_zirh", "cls": "muhafiz", "name": "Dikenli Zırh", "lv": 64, "cd": 7, "color": "#d0a070", "fx": "sx", "bs": 1, "thorns": {"p": 0.14, "t": 3}, "dr": {"p": 0.06, "t": 3}, "sx": ["dikenli_zirh", "self", 0, 1.3, 1, 0.84]},
    {"id": "sovalye_yemini", "cls": "muhafiz", "name": "Şövalye Yemini", "lv": 80, "cd": 6, "color": "#fff0a0", "fx": "sx", "bs": 1, "heal": {"p": 0.12}, "sx": ["sovalye_yemini", "self", 0, 1.25, 1, 0.86]},
    {"id": "firtina_oku", "cls": "akinci", "name": "Fırtına Oku", "lv": 44, "cd": 5, "color": "#9fd8ff", "fx": "sx", "mul": 3.0, "crit": 15, "sx": ["firtina_oku", "proj", 0, 1.15, 1, None, 0, "pop", "firtina_oku_ok"]},
    {"id": "kanli_ok", "cls": "akinci", "name": "Kanlı Ok", "lv": 52, "cd": 5, "color": "#ff3a4a", "fx": "sx", "mul": 2.331, "dot": {"k": 0.26, "t": 3, "kind": "bleed"}, "ls": 0.2, "sx": ["kanli_ok", "proj", 0, 1.15, 1, None, 0, "pop", "kanli_ok_ok"]},
    {"id": "ok_kasirgasi", "cls": "akinci", "name": "Yıldız Oku", "lv": 56, "cd": 6, "color": "#d0f0ff", "fx": "sx", "mul": 0.577, "hits": 4, "aoe": 1, "sx": ["ok_kasirgasi", "aoe", 0, 1.45, 1, 0.93, 0, "rise", None]},
    {"id": "ruh_avcisi", "cls": "akinci", "name": "Ruh Avcısı", "lv": 60, "cd": 6, "color": "#a0ffe0", "fx": "sx", "mul": 3.45, "ign": 0.4, "exe": 0.12, "sx": ["ruh_avcisi", "proj", 0, 1.3, 1, None, 0, "pop", "ruh_avcisi_ok"]},
    {"id": "zehir_bulutu", "cls": "akinci", "name": "Zehir Bulutu", "lv": 68, "cd": 6, "color": "#86ff4a", "fx": "sx", "mul": 1.033, "hits": 2, "aoe": 1, "dot": {"k": 0.2, "t": 3, "kind": "poison"}, "sx": ["zehir_bulutu", "aoe", 0, 1.45, 1, 0.86, 0, "rise", None]},
    {"id": "goktasi_oku", "cls": "akinci", "name": "Göktaşı Oku", "lv": 72, "cd": 6, "color": "#ff8a3a", "fx": "sx", "mul": 2.66, "splash": 0.5, "dot": {"k": 0.22, "t": 3, "kind": "burn"}, "sx": ["goktasi_oku", "drop", 0, 1.5, 1, 0.86, 0, "fall", None]},
    {"id": "bin_ok", "cls": "akinci", "name": "Bin Ok", "lv": 76, "cd": 7, "color": "#ffe9a8", "fx": "binok", "mul": 0.4, "hits": 7, "crit": 10, "aoe": 1},
    {"id": "avci_odagi", "cls": "akinci", "name": "Avcı Odağı", "lv": 16, "cd": 7, "color": "#ffd24a", "fx": "sx", "bs": 1, "buff": {"atk": 0.1, "crit": 10, "t": 4}, "sx": ["avci_odagi", "self", 0, 1.3, 1, 0.9, 1, "breath", None]},
    {"id": "ruzgar_adimi", "cls": "akinci", "name": "Rüzgâr Adımı", "lv": 32, "cd": 7, "color": "#c8f0ff", "fx": "sx", "bs": 1, "dr": {"p": 0.16, "t": 3}, "sx": ["ruzgar_adimi", "self", 0, 1.3, 1, 0.88, 0, "breath", None]},
    {"id": "doga_kalkani", "cls": "akinci", "name": "Doğa Kalkanı", "lv": 48, "cd": 7, "color": "#8aff9a", "fx": "sx", "bs": 1, "shield": {"p": 0.16, "t": 3}, "sx": ["doga_kalkani", "self", 0, 1.3, 1, 0.88, 0, "breath", None]},
    {"id": "dikenli_sarmasik", "cls": "akinci", "name": "Dikenli Sarmaşık", "lv": 64, "cd": 7, "color": "#7acf5a", "fx": "sx", "bs": 1, "thorns": {"p": 0.12, "t": 3}, "dr": {"p": 0.06, "t": 3}, "sx": ["dikenli_sarmasik", "self", 0, 1.25, 1, 0.6, 0, "breath", None]},
    {"id": "orman_sifasi", "cls": "akinci", "name": "Orman Şifası", "lv": 80, "cd": 6, "color": "#9affb0", "fx": "sx", "bs": 1, "heal": {"p": 0.12}, "sx": ["orman_sifasi", "self", 0, 1.25, 1, 0.86, 0, "breath", None]},
    {"id": "kristal_mizrak", "cls": "buyucu", "name": "Kristal Mızrak", "lv": 44, "cd": 5, "color": "#8fe0ff", "fx": "sx", "mul": 2.7, "ign": 0.225, "stun": 1, "sx": ["kristal_mizrak", "proj", 0, 1.25, 1, 0.8, 0, "pop", "kristal_mizrak_ok"]},
    {"id": "alev_seli", "cls": "buyucu", "name": "Alev Seli", "lv": 52, "cd": 6, "color": "#ff6a2a", "fx": "sx", "mul": 0.904, "hits": 2, "aoe": 1, "dot": {"k": 0.22, "t": 3, "kind": "burn"}, "sx": ["alev_seli", "aoe", 0, 1.6, 1, 0.76, 0, "rise", None]},
    {"id": "yildirim_firtinasi", "cls": "buyucu", "name": "Tipi", "lv": 56, "cd": 6, "color": "#cfefff", "fx": "sx", "mul": 1.1, "hits": 2, "aoe": 1, "stun": 1, "sx": ["yildirim_firtinasi", "aoe", 0, 1.6, 6, 0.95, 0, None, None]},   # eski Yıldırım Fırtınası: kimlik aynı kaldı (kitapla alınan seviyeler korunur)
    {"id": "ruh_yakan", "cls": "buyucu", "name": "Ruh Yakan", "lv": 60, "cd": 5, "color": "#c890ff", "fx": "sx", "mul": 3.174, "ls": 0.25, "sx": ["ruh_yakan", "proj", 0, 1.2, 1, None, 0, "pop", "ruh_yakan_ok"]},
    {"id": "kara_delik", "cls": "buyucu", "name": "Kara Delik", "lv": 68, "cd": 7, "color": "#8a4aff", "fx": "sx", "mul": 1.159, "hits": 2, "aoe": 1, "vu": {"p": 0.15, "t": 3}, "sx": ["kara_delik", "aoe", 0, 1.35, 1, None, 0, "spin", None]},
    {"id": "ejder_atesi", "cls": "buyucu", "name": "Ejder Ateşi", "lv": 72, "cd": 6, "color": "#4aa8ff", "fx": "sx", "mul": 1.8, "aoe": 1, "dot": {"k": 0.28, "t": 3, "kind": "burn"}, "sx": ["ejder_atesi", "proj", 0, 1.4, 1, None, 0, "pop", "ejder_atesi_ok"]},
    {"id": "kiyamet_meteoru", "cls": "buyucu", "name": "Kıyamet Meteoru", "lv": 76, "cd": 8, "color": "#ff3a2a", "fx": "sx", "mul": 1.26, "hits": 2, "aoe": 1, "stun": 1, "sx": ["kiyamet_meteoru", "drop", 0, 1.6, 1, 0.84, 0, "fall", None]},
    {"id": "buyu_odagi", "cls": "buyucu", "name": "Büyü Odağı", "lv": 16, "cd": 7, "color": "#c890ff", "fx": "sx", "bs": 1, "buff": {"atk": 0.12, "crit": 6, "t": 4}, "sx": ["buyu_odagi", "self", 0, 1.3, 1, 0.9, 1, "breath", None]},
    {"id": "buz_zirhi", "cls": "buyucu", "name": "Buz Zırhı", "lv": 32, "cd": 7, "color": "#9fe4ff", "fx": "sx", "bs": 1, "dr": {"p": 0.18, "t": 3}, "sx": ["buz_zirhi", "self", 0, 1.3, 1, 0.88, 0, "breath", None]},
    {"id": "mana_kalkani", "cls": "buyucu", "name": "Mana Kalkanı", "lv": 48, "cd": 7, "color": "#8fb8ff", "fx": "sx", "bs": 1, "shield": {"p": 0.18, "t": 3}, "sx": ["mana_kalkani", "self", 0, 1.25, 1, 0.88, 0, "breath", None]},
    {"id": "alev_halesi", "cls": "buyucu", "name": "Alev Halesi", "lv": 64, "cd": 7, "color": "#ff7a3a", "fx": "sx", "bs": 1, "thorns": {"p": 0.14, "t": 3}, "dr": {"p": 0.06, "t": 3}, "sx": ["alev_halesi", "self", 0, 1.25, 1, 0.6, 0, "breath", None]},
    {"id": "zaman_bukulmesi", "cls": "buyucu", "name": "Zaman Bükülmesi", "lv": 80, "cd": 6, "color": "#d8c8ff", "fx": "sx", "bs": 1, "heal": {"p": 0.12}, "sx": ["zaman_bukulmesi", "self", 0, 1.25, 1, 0.9, 0, "breath", None]},
    {"id": "isik_mizragi", "cls": "mistik", "name": "Işık Mızrağı", "lv": 44, "cd": 5, "color": "#fff3b0", "fx": "sx", "mul": 1.989, "heal": {"p": 0.08}, "sx": ["isik_mizragi", "proj", 0, 1.25, 1, None, 0, "pop", "isik_mizragi_ok"]},
    {"id": "kutsal_ates", "cls": "mistik", "name": "Arındırıcı Alev", "lv": 52, "cd": 5, "color": "#ffb84a", "fx": "sx", "mul": 2.015, "dot": {"k": 0.24, "t": 3, "kind": "burn"}, "hb": {"p": 0.3, "t": 3}, "sx": ["kutsal_ates", "aoe", 0, 1.4, 1, 0.9, 0, "rise", None]},
    {"id": "arinma_dalgasi", "cls": "mistik", "name": "Arınma Dalgası", "lv": 56, "cd": 6, "color": "#a0fff0", "fx": "sx", "mul": 0.766, "hits": 2, "aoe": 1, "heal": {"p": 0.07, "all": 1}, "sx": ["arinma_dalgasi", "aoe", 0, 1.6, 1, 0.78, 0, "rise", None]},
    {"id": "ruh_bagi", "cls": "mistik", "name": "Ruh Bağı", "lv": 60, "cd": 5, "color": "#9affc8", "fx": "sx", "mul": 2.476, "ls": 0.35, "sx": ["ruh_bagi", "proj", 0, 1.3, 1, None, 0, "pop", "ruh_bagi_ok"]},
    {"id": "goksel_yargi", "cls": "mistik", "name": "Göksel Yargı", "lv": 68, "cd": 6, "color": "#ffe08a", "fx": "sx", "mul": 2.527, "ign": 0.4, "stun": 1, "sx": ["goksel_yargi", "drop", 0, 1.6, 1, 0.9, 0, "rain", None]},
    {"id": "safak_patlamasi", "cls": "mistik", "name": "Şafak Patlaması", "lv": 72, "cd": 7, "color": "#ffd27a", "fx": "sx", "mul": 0.588, "hits": 3, "aoe": 1, "heal": {"p": 0.08, "all": 1}, "sx": ["safak_patlamasi", "aoe", 0, 1.5, 1, 0.78, 0, "rise", None]},
    {"id": "melek_gazabi", "cls": "mistik", "name": "Melek Gazabı", "lv": 76, "cd": 7, "color": "#fff6c8", "fx": "sx", "mul": 2.87, "vu": {"p": 0.12, "t": 3}, "sx": ["melek_gazabi", "drop", 0, 1.7, 1, 0.9, 0, "rain", None]},
    {"id": "kutsama", "cls": "mistik", "name": "Kutsal Lütuf", "lv": 16, "cd": 7, "color": "#ffe08a", "fx": "sx", "bs": 1, "buff": {"atk": 0.1, "crit": 6, "t": 4, "all": 1}, "sx": ["kutsama", "self", 0, 1.3, 1, 0.92, 1, "breath", None]},
    {"id": "isik_pecesi", "cls": "mistik", "name": "Işık Peçesi", "lv": 32, "cd": 7, "color": "#fff3c8", "fx": "sx", "bs": 1, "dr": {"p": 0.18, "t": 3, "all": 1}, "sx": ["isik_pecesi", "self", 0, 1.3, 1, 0.88, 0, "breath", None]},
    {"id": "melek_kanadi", "cls": "mistik", "name": "Melek Kanadı", "lv": 48, "cd": 7, "color": "#fff6e0", "fx": "sx", "bs": 1, "shield": {"p": 0.18, "t": 3, "all": 1}, "sx": ["melek_kanadi", "self", 0, 1.45, 1, 0.88, 1, "breath", None]},
    {"id": "kutsal_diken", "cls": "mistik", "name": "Kutsal Diken", "lv": 64, "cd": 7, "color": "#ffd27a", "fx": "sx", "bs": 1, "thorns": {"p": 0.12, "t": 3}, "dr": {"p": 0.06, "t": 3}, "sx": ["kutsal_diken", "self", 0, 1.25, 1, 0.6, 0, "breath", None]},
    {"id": "yeniden_dogus", "cls": "mistik", "name": "Yeniden Doğuş", "lv": 80, "cd": 6, "color": "#a0fff0", "fx": "sx", "bs": 1, "heal": {"p": 0.14, "all": 1}, "sx": ["yeniden_dogus", "self", 0, 1.4, 1, 0.92, 1, "breath", None]},
    {"id": "golge_pencesi", "cls": "fedai", "name": "Kanlı Düşüş", "lv": 44, "cd": 6, "color": "#ff3a4a", "fx": "sx", "mul": 0.6, "hits": 3, "crit": 12, "aoe": 1, "sx": ["golge_pencesi", "hit", 0, 1.25, 1, None, 0, "pop", None]},
    {"id": "kan_dansi", "cls": "fedai", "name": "Kan Dansı", "lv": 52, "cd": 5, "color": "#ff3a4a", "fx": "sx", "mul": 2.331, "dot": {"k": 0.26, "t": 3, "kind": "bleed"}, "ls": 0.25, "sx": ["kan_dansi", "hit", 0, 1.35, 1, None, 0, "spin", None]},
    {"id": "zehir_yagmuru", "cls": "fedai", "name": "Gölge Klonu", "lv": 56, "cd": 8, "color": "#b48cff", "fx": "mnsummon", "mn": {"k": "klon", "n": "Gölge Klonu", "slot": "klon", "hp": 0.5, "atk": 0.45, "tf": 1.0, "dt": 1.0, "t": 99, "cl": 1}},   # eski Zehir Yağmuru: kimlik aynı (kitap seviyeleri korunur) · yerine kopyasını bırakıp düşmanın arkasına geçer
    {"id": "bogaz_kesen", "cls": "fedai", "name": "Boğaz Kesen", "lv": 60, "cd": 6, "color": "#ff5a5a", "fx": "sx", "mul": 3.45, "exe": 0.15, "sx": ["bogaz_kesen", "hit", 0, 1.3, 1, None, 0, "pop", None]},
    {"id": "golge_firtinasi", "cls": "fedai", "name": "Gölge Fırtınası", "lv": 68, "cd": 7, "color": "#9a5cff", "fx": "sx", "mul": 0.504, "hits": 5, "aoe": 1, "sx": ["golge_firtinasi", "aoe", 0, 1.5, 1, 0.9, 0, "rise", None]},
    {"id": "olumcul_hancer", "cls": "fedai", "name": "Ölümcül Hançer", "lv": 72, "cd": 6, "color": "#e0d0ff", "fx": "sx", "mul": 3.8, "crit": 25, "ign": 0.3, "sx": ["olumcul_hancer", "proj", 0, 1.25, 1, None, 0, "pop", "olumcul_hancer_ok"]},
    {"id": "karanlik_infaz", "cls": "fedai", "name": "Karanlık İnfaz", "lv": 76, "cd": 7, "color": "#6a2aff", "fx": "sx", "mul": 4.0, "ign": 0.5, "exe": 0.18, "sx": ["karanlik_infaz", "drop", 0, 1.6, 1, 0.88, 0, "rain", None]},
    {"id": "kan_hirsi", "cls": "fedai", "name": "Kan Hırsı", "lv": 16, "cd": 7, "color": "#ff3a4a", "fx": "sx", "bs": 1, "buff": {"atk": 0.12, "crit": 10, "t": 4}, "sx": ["kan_hirsi", "self", 0, 1.3, 1, 0.92, 1, "breath", None]},
    {"id": "duman_perdesi", "cls": "fedai", "name": "Duman Perdesi", "lv": 32, "cd": 7, "color": "#a8a0b8", "fx": "sx", "bs": 1, "dr": {"p": 0.18, "t": 3}, "sx": ["duman_perdesi", "self", 0, 1.3, 1, 0.86, 0, "breath", None]},
    {"id": "golge_zirhi", "cls": "fedai", "name": "Gölge Zırhı", "lv": 48, "cd": 7, "color": "#9a5cff", "fx": "sx", "bs": 1, "shield": {"p": 0.16, "t": 3}, "sx": ["golge_zirhi", "self", 0, 1.3, 1, 0.86, 0, "breath", None]},
    {"id": "zehirli_diken", "cls": "fedai", "name": "Zehirli Diken", "lv": 64, "cd": 7, "color": "#86ff4a", "fx": "sx", "bs": 1, "thorns": {"p": 0.14, "t": 3}, "dr": {"p": 0.06, "t": 3}, "sx": ["zehirli_diken", "self", 0, 1.25, 1, 0.6, 0, "breath", None]},
    {"id": "karanlik_yenilenme", "cls": "fedai", "name": "Karanlık Yenilenme", "lv": 80, "cd": 6, "color": "#c890ff", "fx": "sx", "bs": 1, "heal": {"p": 0.12}, "sx": ["karanlik_yenilenme", "self", 0, 1.3, 1, 0.9, 0, "breath", None]},
    {"id": "ruh_zinciri", "cls": "ruhban", "name": "Ruh Zinciri", "lv": 44, "cd": 5, "color": "#7dffb0", "fx": "sx", "mul": 1.711, "wk": {"p": 0.14, "t": 3}, "sx": ["ruh_zinciri", "proj", 0, 1.25, 1, None, 0, "pop", "ruh_zinciri_ok"]},
    {"id": "veba_bulutu", "cls": "ruhban", "name": "Veba Bulutu", "lv": 52, "cd": 6, "color": "#9aff6a", "fx": "sx", "mul": 0.561, "hits": 2, "aoe": 1, "dot": {"k": 0.18, "t": 3, "kind": "poison"}, "hb": {"p": 0.3, "t": 2}, "sx": ["veba_bulutu", "aoe", 0, 1.5, 1, 0.86, 0, "rise", None]},
    {"id": "kemik_mizrak", "cls": "ruhban", "name": "İblis Paktı", "lv": 56, "cd": 8, "color": "#ff4a3a", "fx": "pakt", "buff": {"atk": 0.3, "t": 4}, "dr": {"p": 0.2, "t": 4}, "heal": {"p": 0.12}, "pakt": {"p": 0.35, "t": 4}},   # eski Kemik Mızrak: kimlik aynı · iblise dönüşür, kendisi ve yaratıkları güçlenir
    {"id": "can_hasadi", "cls": "ruhban", "name": "Can Hasadı", "lv": 60, "cd": 6, "color": "#6affc0", "fx": "sx", "mul": 1.3, "ls": 0.2, "aoe": 1, "sx": ["can_hasadi", "hit", 0, 1.35, 1, None, 0, "pop", None]},
    {"id": "lanet_cemberi", "cls": "ruhban", "name": "Lanet Çemberi", "lv": 68, "cd": 7, "color": "#8aff9a", "fx": "sx", "mul": 0.719, "hits": 2, "aoe": 1, "wk": {"p": 0.12, "t": 3}, "vu": {"p": 0.1, "t": 3}, "sx": ["lanet_cemberi", "aoe", 0, 1.3, 6, None, 0, None, None]},
    {"id": "olum_dalgasi", "cls": "ruhban", "name": "Ölüm Dalgası", "lv": 72, "cd": 7, "color": "#5affa0", "fx": "sx", "mul": 0.825, "hits": 2, "aoe": 1, "sx": ["olum_dalgasi", "aoe", 0, 1.6, 1, 0.84, 0, "rise", None]},
    {"id": "ruh_kiyameti", "cls": "ruhban", "name": "Ruh Kıyameti", "lv": 76, "cd": 7, "color": "#3aff8a", "fx": "sx", "mul": 1.835, "dot": {"k": 0.24, "t": 3, "kind": "poison"}, "ls": 0.2, "sx": ["ruh_kiyameti", "aoe", 0, 1.55, 1, 0.88, 0, "rise", None]},
    {"id": "karanlik_pakt", "cls": "ruhban", "name": "Karanlık Pakt", "lv": 16, "cd": 7, "color": "#7dffb0", "fx": "sx", "bs": 1, "buff": {"atk": 0.12, "crit": 6, "t": 4}, "sx": ["karanlik_pakt", "self", 0, 1.3, 1, 0.92, 1, "breath", None]},
    {"id": "kemik_kafes", "cls": "ruhban", "name": "Kemik Kafes", "lv": 32, "cd": 7, "color": "#e8e0c8", "fx": "sx", "bs": 1, "dr": {"p": 0.18, "t": 3}, "sx": ["kemik_kafes", "self", 0, 1.3, 1, 0.88, 0, "breath", None]},
    {"id": "ruh_kalkani", "cls": "ruhban", "name": "Ruh Kalkanı", "lv": 48, "cd": 7, "color": "#6affc0", "fx": "sx", "bs": 1, "shield": {"p": 0.18, "t": 3}, "sx": ["ruh_kalkani", "self", 0, 1.3, 1, 0.86, 0, "breath", None]},
    {"id": "kemik_dikenleri", "cls": "ruhban", "name": "Kemik Dikenleri", "lv": 64, "cd": 7, "color": "#d8d0b0", "fx": "sx", "bs": 1, "thorns": {"p": 0.14, "t": 3}, "dr": {"p": 0.06, "t": 3}, "sx": ["kemik_dikenleri", "self", 0, 1.25, 1, 0.6, 0, "breath", None]},
    {"id": "olumsuzluk", "cls": "ruhban", "name": "Ölümsüzlük", "lv": 80, "cd": 6, "color": "#3aff8a", "fx": "sx", "bs": 1, "heal": {"p": 0.12}, "sx": ["olumsuzluk", "self", 0, 1.3, 1, 0.88, 0, "breath", None]},
    {"id": "ejder_pencesi", "cls": "binici", "name": "Ejder Pençesi", "lv": 44, "cd": 5, "color": "#ff6a3a", "fx": "sx", "mul": 1.08, "hits": 2, "crit": 10, "sx": ["ejder_pencesi", "hit", 0, 1.3, 1, None, 0, "pop", None]},
    {"id": "alev_kanadi", "cls": "binici", "name": "Alev Kanadı", "lv": 52, "cd": 6, "color": "#ff7a2a", "fx": "sx", "mul": 0.651, "hits": 2, "aoe": 1, "dot": {"k": 0.18, "t": 3, "kind": "burn"}, "sx": ["alev_kanadi", "aoe", 0, 1.5, 1, 0.82, 0, "rise", None]},
    {"id": "gok_gurultusu", "cls": "binici", "name": "Gök Gürültüsü", "lv": 56, "cd": 6, "color": "#b9d8ff", "fx": "sx", "mul": 2.138, "stun": 1, "sx": ["gok_gurultusu", "drop", 0, 1.55, 1, 0.88, 0, "rain", None]},
    {"id": "kan_ejderi", "cls": "binici", "name": "Kan Ejderi", "lv": 60, "cd": 5, "color": "#ff2a3a", "fx": "sx", "mul": 2.285, "ls": 0.3, "sx": ["kan_ejderi", "hit", 0, 1.4, 1, None, 0, "pop", None]},
    {"id": "ejder_kasirgasi", "cls": "binici", "name": "Ejder Kasırgası", "lv": 68, "cd": 7, "color": "#ff9a5a", "fx": "sx", "mul": 0.363, "hits": 5, "aoe": 1, "sx": ["ejder_kasirgasi", "aoe", 0, 1.55, 1, 0.9, 0, "rise", None]},
    {"id": "lav_yarigi", "cls": "binici", "name": "Lav Yarığı", "lv": 72, "cd": 6, "color": "#ff5a1a", "fx": "sx", "mul": 1.915, "splash": 0.5, "dot": {"k": 0.22, "t": 3, "kind": "burn"}, "sx": ["lav_yarigi", "aoe", 0, 1.6, 1, 0.66, 0, "rise", None]},
    {"id": "kadim_ejder", "cls": "binici", "name": "Kadim Ejder", "lv": 76, "cd": 8, "color": "#ff3a1a", "fx": "sx", "mul": 2.88, "ign": 0.4, "sx": ["kadim_ejder", "drop", 0, 1.7, 1, 0.9, 0, "rain", None]},
    {"id": "ejder_ofkesi", "cls": "binici", "name": "Ejder Öfkesi", "lv": 16, "cd": 7, "color": "#ff5a2a", "fx": "sx", "bs": 1, "buff": {"atk": 0.12, "crit": 8, "t": 4}, "sx": ["ejder_ofkesi", "self", 0, 1.3, 1, 0.92, 1, "breath", None]},
    {"id": "pul_zirh", "cls": "binici", "name": "Pul Zırh", "lv": 32, "cd": 7, "color": "#d8a060", "fx": "sx", "bs": 1, "dr": {"p": 0.18, "t": 3}, "sx": ["pul_zirh", "self", 0, 1.3, 1, 0.86, 0, "breath", None]},
    {"id": "ejder_kalkani", "cls": "binici", "name": "Ejder Kalkanı", "lv": 48, "cd": 7, "color": "#ff9a5a", "fx": "sx", "bs": 1, "shield": {"p": 0.18, "t": 3}, "sx": ["ejder_kalkani", "self", 0, 1.3, 1, 0.86, 0, "breath", None]},
    {"id": "alevli_pullar", "cls": "binici", "name": "Alevli Pullar", "lv": 64, "cd": 7, "color": "#ff6a2a", "fx": "sx", "bs": 1, "thorns": {"p": 0.14, "t": 3}, "dr": {"p": 0.06, "t": 3}, "sx": ["alevli_pullar", "self", 0, 1.25, 1, 0.6, 0, "breath", None]},
    {"id": "ejder_kani", "cls": "binici", "name": "Ejder Kanı", "lv": 80, "cd": 6, "color": "#ff3a3a", "fx": "sx", "bs": 1, "heal": {"p": 0.12}, "sx": ["ejder_kani", "self", 0, 1.3, 1, 0.9, 0, "breath", None]},
]
SK = {s["id"]: s for s in SKILLS}
SK_PREF = {"ruhban": ["kemik_golem", "olum_oku", "kemik_zirh", "les_devi", "olum_sovalyesi", "lich", "ruh_emme", "kurt_surusu", "ruh_zinciri", "veba_bulutu", "kemik_mizrak", "can_hasadi", "lanet_cemberi", "olum_dalgasi", "ruh_kiyameti", "karanlik_pakt", "kemik_kafes", "ruh_kalkani", "kemik_dikenleri", "olumsuzluk"], "muhafiz": ["kutsal_kalkan", "yikici_darbe", "kasirga", "titan_darbesi", "demir_duvar", "misilleme", "lider_kalkani", "kudretli_muhafiz", "kalkan_hucumu", "goksel_kilic", "deprem_darbesi", "kan_yemini", "adalet_cekici", "isik_patlamasi", "muhafiz_hukmu", "savas_narasi", "tas_deri", "kutsal_hale", "dikenli_zirh", "sovalye_yemini"], "akinci": ["ok_yagmuru", "keskin_ok", "anka_vurusu", "zehir_ok", "seri_atis", "delici_ok", "kartal_gozu", "gok_firtinasi", "firtina_oku", "kanli_ok", "ok_kasirgasi", "ruh_avcisi", "zehir_bulutu", "goktasi_oku", "bin_ok", "avci_odagi", "ruzgar_adimi", "doga_kalkani", "dikenli_sarmasik", "orman_sifasi"], "buyucu": ["ates_topu", "yildirim", "meteor", "buz_yagmuru", "alev_halkasi", "zaman_durdur", "kiyamet", "buyu_kalkani", "kristal_mizrak", "alev_seli", "yildirim_firtinasi", "ruh_yakan", "kara_delik", "ejder_atesi", "kiyamet_meteoru", "buyu_odagi", "buz_zirhi", "mana_kalkani", "alev_halesi", "zaman_bukulmesi"], "mistik": ["ruh_sifasi", "ruh_oku", "simsek_totemi", "lanet_bulutu", "atalar_gucu", "koruyucu_ruh", "sifa_ruzgari", "ruh_firtinasi", "isik_mizragi", "kutsal_ates", "arinma_dalgasi", "ruh_bagi", "goksel_yargi", "safak_patlamasi", "melek_gazabi", "kutsama", "isik_pecesi", "melek_kanadi", "kutsal_diken", "yeniden_dogus"], "fedai": ["hancer_sapla", "golge", "zehirli_bicak", "kan_kesigi", "suikast", "golge_dansi", "olum_isareti", "duman_bombasi", "golge_pencesi", "kan_dansi", "zehir_yagmuru", "bogaz_kesen", "golge_firtinasi", "olumcul_hancer", "karanlik_infaz", "kan_hirsi", "duman_perdesi", "golge_zirhi", "zehirli_diken", "karanlik_yenilenme"], "binici": ["ejder_ruhu", "gok_darbesi", "intikam", "imha", "ejder_nefesi", "yer_sarsan", "kanli_yarma", "donen_kilic", "ejder_pencesi", "alev_kanadi", "gok_gurultusu", "kan_ejderi", "ejder_kasirgasi", "lav_yarigi", "kadim_ejder", "ejder_ofkesi", "pul_zirh", "ejder_kalkani", "alevli_pullar", "ejder_kani"]}



# PvP sınıf dengesi (düello: arena, lonca savaşı): [hasar çarpanı, alınan hasar çarpanı] · istemcideki CLS_BAL ile aynı olmalı
CLS_BAL = {"muhafiz": [1.053, 0.95], "akinci": [1.097, 0.911], "buyucu": [0.963, 1.039], "mistik": [0.935, 1.069], "ruhban": [0.999, 1.001], "fedai": [0.982, 1.018], "binici": [0.98, 1.021]}
# Seviyeye göre ek denge çarpanı (eşit ekipman gücünde her seviye kademesinde sınıflar eşit kazansın): [seviye, k] · hasar ×k, alınan hasar ÷k
CLS_BAL_LV = {"muhafiz": [[5, 0.973], [6, 0.982], [7, 0.984], [8, 0.948], [9, 0.941], [10, 0.939], [11, 0.935], [12, 1.077], [13, 1.082], [14, 1.076], [15, 1.079], [16, 1.091], [17, 1.085], [18, 1.083], [19, 1.092], [20, 1.037], [21, 1.03], [22, 1.034], [23, 1.031], [24, 1.04], [25, 1.034], [26, 1.04], [27, 1.037], [28, 1.087], [29, 1.08], [30, 1.119], [31, 1.112], [32, 1.02], [33, 1.02], [34, 1.016], [35, 1.02], [36, 0.962], [37, 0.96], [38, 0.962], [39, 0.956], [40, 0.979], [41, 0.98], [42, 0.983], [43, 0.98], [44, 0.976], [45, 0.974], [46, 0.984], [47, 0.981], [48, 0.894], [49, 0.892], [50, 0.909], [51, 0.9], [52, 0.977], [53, 0.992], [54, 0.987], [55, 0.988], [56, 1.036], [57, 1.035], [58, 1.041], [59, 1.036], [60, 0.99], [61, 0.999], [62, 0.999], [63, 0.998], [64, 0.969], [65, 0.975], [66, 0.98], [67, 0.985], [68, 0.988], [69, 0.989], [70, 1.054], [71, 1.056], [72, 1.074], [73, 1.077], [74, 1.079], [75, 1.075], [76, 1.118], [77, 1.138], [78, 1.134], [79, 1.13], [80, 1.075]], "akinci": [[5, 0.829], [6, 0.819], [7, 0.812], [8, 0.85], [9, 0.85], [10, 0.843], [11, 0.844], [12, 0.856], [13, 0.848], [14, 0.854], [15, 0.854], [16, 0.858], [17, 0.86], [18, 0.858], [19, 0.852], [20, 0.886], [21, 0.888], [22, 0.888], [23, 0.893], [24, 0.825], [25, 0.826], [26, 0.822], [27, 0.828], [28, 0.866], [29, 0.877], [30, 0.874], [31, 0.869], [32, 0.951], [33, 0.95], [34, 0.948], [35, 0.949], [36, 0.849], [37, 0.855], [38, 0.856], [39, 0.863], [40, 0.856], [41, 0.857], [42, 0.863], [43, 0.862], [44, 0.901], [45, 0.892], [46, 0.901], [47, 0.892], [48, 0.879], [49, 0.881], [50, 0.865], [51, 0.854], [52, 0.883], [53, 0.879], [54, 0.88], [55, 0.877], [56, 0.89], [57, 0.887], [58, 0.883], [59, 0.885], [60, 0.885], [61, 0.873], [62, 0.882], [63, 0.883], [64, 0.837], [65, 0.833], [66, 0.833], [67, 0.83], [68, 0.972], [69, 0.966], [70, 0.912], [71, 0.904], [72, 0.883], [73, 0.886], [74, 0.889], [75, 0.885], [76, 0.83], [77, 0.843], [78, 0.846], [79, 0.83], [80, 0.848]], "buyucu": [[5, 0.994], [6, 0.983], [7, 0.978], [8, 0.999], [9, 1.003], [10, 0.994], [11, 0.994], [12, 1.031], [13, 1.027], [14, 1.033], [15, 1.029], [16, 1.036], [17, 1.037], [18, 1.021], [19, 1.032], [20, 1.063], [21, 1.059], [22, 1.048], [23, 1.06], [24, 1.021], [25, 1.032], [26, 1.02], [27, 1.019], [28, 1.075], [29, 1.073], [30, 1.062], [31, 1.066], [32, 1.07], [33, 1.063], [34, 1.065], [35, 1.07], [36, 1.094], [37, 1.096], [38, 1.085], [39, 1.089], [40, 1.054], [41, 1.061], [42, 1.077], [43, 1.078], [44, 0.813], [45, 0.81], [46, 0.801], [47, 0.812], [48, 1.0], [49, 0.992], [50, 0.952], [51, 0.946], [52, 0.903], [53, 0.894], [54, 0.887], [55, 0.891], [56, 0.859], [57, 0.857], [58, 0.865], [59, 0.864], [60, 0.884], [61, 0.882], [62, 0.872], [63, 0.879], [64, 1.013], [65, 1.036], [66, 1.012], [67, 1.013], [68, 0.853], [69, 0.856], [70, 0.948], [71, 0.955], [72, 0.958], [73, 0.961], [74, 0.946], [75, 0.957], [76, 1.067], [77, 1.06], [78, 1.06], [79, 1.07], [80, 0.987]], "mistik": [[5, 1.046], [6, 1.047], [7, 1.047], [8, 1.256], [9, 1.252], [10, 1.244], [11, 1.245], [12, 1.165], [13, 1.165], [14, 1.158], [15, 1.168], [16, 1.179], [17, 1.179], [18, 1.168], [19, 1.167], [20, 1.228], [21, 1.231], [22, 1.233], [23, 1.235], [24, 1.282], [25, 1.277], [26, 1.289], [27, 1.285], [28, 1.219], [29, 1.214], [30, 1.204], [31, 1.22], [32, 1.199], [33, 1.201], [34, 1.201], [35, 1.211], [36, 1.217], [37, 1.214], [38, 1.22], [39, 1.218], [40, 1.196], [41, 1.192], [42, 1.199], [43, 1.2], [44, 1.206], [45, 1.196], [46, 1.209], [47, 1.213], [48, 1.096], [49, 1.112], [50, 0.963], [51, 0.98], [52, 1.098], [53, 1.095], [54, 1.099], [55, 1.096], [56, 1.112], [57, 1.12], [58, 1.119], [59, 1.105], [60, 1.116], [61, 1.124], [62, 1.12], [63, 1.111], [64, 1.053], [65, 1.054], [66, 1.059], [67, 1.053], [68, 1.117], [69, 1.133], [70, 0.991], [71, 0.989], [72, 1.07], [73, 1.071], [74, 1.064], [75, 1.057], [76, 1.076], [77, 1.082], [78, 1.077], [79, 1.081], [80, 1.021]], "ruhban": [[5, 1.083], [6, 1.09], [7, 1.093], [8, 1.045], [9, 1.047], [10, 1.029], [11, 1.032], [12, 1.067], [13, 1.068], [14, 1.073], [15, 1.071], [16, 1.065], [17, 1.066], [18, 1.064], [19, 1.072], [20, 0.971], [21, 0.972], [22, 0.973], [23, 0.965], [24, 1.076], [25, 1.072], [26, 1.082], [27, 1.074], [28, 0.902], [29, 0.901], [30, 0.917], [31, 0.917], [32, 0.88], [33, 0.884], [34, 0.884], [35, 0.884], [36, 0.969], [37, 0.97], [38, 0.965], [39, 0.963], [40, 1.013], [41, 1.022], [42, 1.01], [43, 1.018], [44, 1.092], [45, 1.103], [46, 1.094], [47, 1.09], [48, 1.201], [49, 1.198], [50, 1.298], [51, 1.291], [52, 1.085], [53, 1.095], [54, 1.097], [55, 1.098], [56, 1.057], [57, 1.055], [58, 1.05], [59, 1.056], [60, 1.066], [61, 1.072], [62, 1.057], [63, 1.066], [64, 1.048], [65, 1.053], [66, 1.043], [67, 1.045], [68, 0.971], [69, 0.964], [70, 0.954], [71, 0.954], [72, 1.118], [73, 1.115], [74, 1.124], [75, 1.127], [76, 1.002], [77, 0.983], [78, 0.977], [79, 0.976], [80, 1.087]], "fedai": [[5, 1.117], [6, 1.123], [7, 1.126], [8, 1.014], [9, 1.018], [10, 1.039], [11, 1.043], [12, 0.946], [13, 0.958], [14, 0.958], [15, 0.952], [16, 0.946], [17, 0.942], [18, 0.968], [19, 0.947], [20, 0.994], [21, 0.999], [22, 0.996], [23, 0.995], [24, 0.932], [25, 0.931], [26, 0.921], [27, 0.932], [28, 0.973], [29, 0.976], [30, 0.937], [31, 0.935], [32, 1.026], [33, 1.03], [34, 1.033], [35, 1.021], [36, 0.993], [37, 1.0], [38, 1.007], [39, 1.003], [40, 0.984], [41, 0.997], [42, 0.98], [43, 0.974], [44, 1.002], [45, 1.013], [46, 1.013], [47, 1.005], [48, 0.935], [49, 0.939], [50, 1.01], [51, 1.019], [52, 1.013], [53, 1.005], [54, 1.011], [55, 1.016], [56, 1.0], [57, 1.0], [58, 1.005], [59, 1.0], [60, 0.982], [61, 0.982], [62, 1.001], [63, 0.989], [64, 1.023], [65, 0.991], [66, 1.015], [67, 1.004], [68, 1.089], [69, 1.088], [70, 1.115], [71, 1.116], [72, 0.933], [73, 0.93], [74, 0.936], [75, 0.938], [76, 0.908], [77, 0.905], [78, 0.906], [79, 0.922], [80, 0.865]], "binici": [[5, 0.985], [6, 0.986], [7, 0.994], [8, 0.935], [9, 0.935], [10, 0.955], [11, 0.951], [12, 0.895], [13, 0.89], [14, 0.885], [15, 0.886], [16, 0.868], [17, 0.873], [18, 0.875], [19, 0.879], [20, 0.864], [21, 0.864], [22, 0.869], [23, 0.864], [24, 0.888], [25, 0.89], [26, 0.893], [27, 0.888], [28, 0.924], [29, 0.922], [30, 0.929], [31, 0.929], [32, 0.891], [33, 0.888], [34, 0.888], [35, 0.883], [36, 0.956], [37, 0.945], [38, 0.945], [39, 0.947], [40, 0.951], [41, 0.924], [42, 0.923], [43, 0.922], [44, 1.06], [45, 1.062], [46, 1.052], [47, 1.06], [48, 1.035], [49, 1.025], [50, 1.059], [51, 1.065], [52, 1.064], [53, 1.066], [54, 1.066], [55, 1.059], [56, 1.074], [57, 1.074], [58, 1.065], [59, 1.082], [60, 1.105], [61, 1.099], [62, 1.099], [63, 1.102], [64, 1.078], [65, 1.082], [66, 1.079], [67, 1.093], [68, 1.034], [69, 1.03], [70, 1.041], [71, 1.043], [72, 0.987], [73, 0.982], [74, 0.985], [75, 0.982], [76, 1.031], [77, 1.021], [78, 1.032], [79, 1.025], [80, 1.159]]}


def cls_bal(c, L):
    b = CLS_BAL.get(c)
    if not b:
        return None
    T = CLS_BAL_LV.get(c)
    k = 1.0
    if T:
        L = max(T[0][0], min(T[-1][0], L or 1))
        for (l0, k0), (l1, k1) in zip(T, T[1:]):
            if l0 <= L <= l1:
                k = k0 + (k1 - k0) * (L - l0) / (l1 - l0)
                break
    return b[0] * k, b[1] / k

MN_LV = 0.035  # yaratık saldırısının yetenek seviyesiyle artışı
RUH_LS = 3  # Ruh Bağı: Ruhban yaratıklarının verdiği hasarın %3'ü kadar iyileşir
RUH_ASA = 0.6  # Ruhban'ın her tur attığı ruh topu (büyü hasarının oranı)


def sk_pot(lv):
    return 1 + 0.08 * (lv - 1)


def _sk_val(d):
    dot = d["dot"]["k"] * d["dot"]["t"] * 0.55 if "dot" in d else 0
    dot += d["summon"]["mul"] * d["summon"]["t"] if "summon" in d else 0
    dot += d["mn"]["atk"] * 4 if "mn" in d else 0
    return ((d.get("mul") or 0) * d.get("hits", 1) + dot + (d.get("ign") or 0) * 0.25) / max(1, d["cd"])


def _excl_ok(ids, d):
    """Aynı 'excl' grubundan yalnızca bir yetenek kuşanılabilir (Ayı / Kaplan)."""
    ex = d.get("excl")
    return not ex or not any(SK[i].get("excl") == ex for i in ids)


def default_loadout(c, level):
    """Varsayılan: denge taramasındaki en verimli dizilim (SK_BEST); açılmayanlar düşer, boşlar eski kurala göre dolar."""
    lv = max(1, min(SK_MAX, 1 + int(level) // 6))
    ent = None
    for k in sorted((SK_BEST.get(c) or {}), key=int):
        if int(k) <= int(level):
            ent = SK_BEST[c][k]
    base_a, base_p = _def_act(c, level), _def_pas(c, level)
    if not ent:
        return base_a + base_p
    act = [x for x in ent[0] if x in SK and SK[x]["lv"] <= level and not SK[x].get("bs")]
    pas = [x for x in ent[1] if x in SK and SK[x]["lv"] <= level and SK[x].get("bs")]
    for x, _ in base_a:
        if len(act) < SK_ACT and x not in act and _excl_ok(act, SK[x]):
            act.append(x)
    for x, _ in base_p:
        if len(pas) < SK_PAS and x not in pas:
            pas.append(x)
    return [(x, lv) for x in act[:SK_ACT]] + [(x, lv) for x in pas[:SK_PAS]]


# Denge taramasında bulunan en verimli dizilimler (seviye: [aktifler, pasifler]); varsayılan dizilim ve botlar bunu kullanır
SK_BEST = {"muhafiz": {"24": [["lider_kalkani", "kasirga", "yikici_darbe", "kutsal_kalkan"], ["savas_narasi"]], "28": [["kasirga", "demir_duvar", "yikici_darbe", "kutsal_kalkan"], ["savas_narasi"]], "32": [["kasirga", "yikici_darbe", "misilleme", "lider_kalkani"], ["savas_narasi"]], "36": [["titan_darbesi", "kasirga", "yikici_darbe", "kutsal_kalkan"], ["tas_deri"]], "40": [["titan_darbesi", "lider_kalkani", "kasirga", "yikici_darbe"], ["tas_deri"]], "44": [["kalkan_hucumu", "titan_darbesi", "kasirga", "kutsal_kalkan"], ["tas_deri"]], "48": [["kalkan_hucumu", "titan_darbesi", "lider_kalkani", "kasirga"], ["kutsal_hale"]], "52": [["goksel_kilic", "kalkan_hucumu", "titan_darbesi", "yikici_darbe"], ["kutsal_hale"]], "56": [["goksel_kilic", "kalkan_hucumu", "lider_kalkani", "yikici_darbe"], ["kutsal_hale"]], "60": [["kan_yemini", "goksel_kilic", "kalkan_hucumu", "titan_darbesi"], ["kutsal_hale"]], "64": [["kalkan_hucumu", "titan_darbesi", "lider_kalkani", "kasirga"], ["kutsal_hale"]], "68": [["goksel_kilic", "kalkan_hucumu", "titan_darbesi", "yikici_darbe"], ["kutsal_hale"]], "72": [["kan_yemini", "goksel_kilic", "kalkan_hucumu", "titan_darbesi"], ["kutsal_hale"]], "76": [["muhafiz_hukmu", "deprem_darbesi", "kalkan_hucumu", "yikici_darbe"], ["kutsal_hale"]], "80": [["muhafiz_hukmu", "kalkan_hucumu", "titan_darbesi", "lider_kalkani"], ["savas_narasi"]]}, "akinci": {"24": [["seri_atis", "zehir_ok", "anka_vurusu", "keskin_ok"], ["avci_odagi"]], "28": [["seri_atis", "zehir_ok", "anka_vurusu", "keskin_ok"], ["avci_odagi"]], "32": [["seri_atis", "ok_yagmuru", "kartal_gozu", "keskin_ok"], ["avci_odagi"]], "36": [["delici_ok", "seri_atis", "zehir_ok", "keskin_ok"], ["avci_odagi"]], "40": [["delici_ok", "zehir_ok", "anka_vurusu", "keskin_ok"], ["ruzgar_adimi"]], "44": [["delici_ok", "seri_atis", "zehir_ok", "anka_vurusu"], ["ruzgar_adimi"]], "48": [["delici_ok", "kartal_gozu", "seri_atis", "zehir_ok"], ["doga_kalkani"]], "52": [["kanli_ok", "delici_ok", "seri_atis", "zehir_ok"], ["doga_kalkani"]], "56": [["seri_atis", "zehir_ok", "anka_vurusu", "keskin_ok"], ["doga_kalkani"]], "60": [["kanli_ok", "firtina_oku", "delici_ok", "zehir_ok"], ["doga_kalkani"]], "64": [["kanli_ok", "delici_ok", "zehir_ok", "anka_vurusu"], ["doga_kalkani"]], "68": [["ruh_avcisi", "kanli_ok", "firtina_oku", "delici_ok"], ["doga_kalkani"]], "72": [["kanli_ok", "firtina_oku", "gok_firtinasi", "zehir_ok"], ["dikenli_sarmasik"]], "76": [["kanli_ok", "seri_atis", "zehir_ok", "anka_vurusu"], ["doga_kalkani"]], "80": [["kanli_ok", "delici_ok", "zehir_ok", "anka_vurusu"], ["dikenli_sarmasik"]]}, "buyucu": {"24": [["meteor", "yildirim", "buz_yagmuru", "ates_topu"], ["buyu_odagi"]], "28": [["meteor", "yildirim", "buz_yagmuru", "ates_topu"], ["buyu_odagi"]], "32": [["ates_topu", "meteor", "buyu_kalkani", "yildirim"], ["buz_zirhi"]], "36": [["zaman_durdur", "alev_halkasi", "meteor", "buz_yagmuru"], ["buz_zirhi"]], "40": [["kiyamet", "zaman_durdur", "meteor", "buz_yagmuru"], ["buz_zirhi"]], "44": [["kristal_mizrak", "zaman_durdur", "meteor", "buz_yagmuru"], ["buz_zirhi"]], "48": [["kristal_mizrak", "zaman_durdur", "alev_halkasi", "meteor"], ["buyu_odagi"]], "52": [["kristal_mizrak", "zaman_durdur", "meteor", "buz_yagmuru"], ["mana_kalkani"]], "56": [["kristal_mizrak", "zaman_durdur", "meteor", "buz_yagmuru"], ["mana_kalkani"]], "60": [["kristal_mizrak", "kiyamet", "zaman_durdur", "meteor"], ["mana_kalkani"]], "64": [["kristal_mizrak", "zaman_durdur", "alev_halkasi", "meteor"], ["buyu_odagi"]], "68": [["kristal_mizrak", "zaman_durdur", "meteor", "buz_yagmuru"], ["mana_kalkani"]], "72": [["kristal_mizrak", "zaman_durdur", "buyu_kalkani", "meteor"], ["mana_kalkani"]], "76": [["kristal_mizrak", "zaman_durdur", "meteor", "buz_yagmuru"], ["buz_zirhi"]], "80": [["kristal_mizrak", "zaman_durdur", "buyu_kalkani", "meteor"], ["zaman_bukulmesi"]]}, "mistik": {"24": [["simsek_totemi", "ruh_oku", "sifa_ruzgari", "ruh_sifasi"], ["kutsama"]], "28": [["lanet_bulutu", "ruh_oku", "sifa_ruzgari", "ruh_sifasi"], ["kutsama"]], "32": [["ruh_oku", "ruh_sifasi", "simsek_totemi", "atalar_gucu"], ["kutsama"]], "36": [["lanet_bulutu", "simsek_totemi", "ruh_oku", "sifa_ruzgari"], ["isik_pecesi"]], "40": [["ruh_firtinasi", "lanet_bulutu", "simsek_totemi", "ruh_oku"], ["isik_pecesi"]], "44": [["isik_mizragi", "koruyucu_ruh", "ruh_oku", "ruh_sifasi"], ["isik_pecesi"]], "48": [["isik_mizragi", "ruh_firtinasi", "lanet_bulutu", "simsek_totemi"], ["melek_kanadi"]], "52": [["kutsal_ates", "ruh_firtinasi", "lanet_bulutu", "ruh_sifasi"], ["melek_kanadi"]], "56": [["kutsal_ates", "isik_mizragi", "ruh_firtinasi", "lanet_bulutu"], ["melek_kanadi"]], "60": [["ruh_bagi", "kutsal_ates", "sifa_ruzgari", "ruh_sifasi"], ["melek_kanadi"]], "64": [["kutsal_ates", "isik_mizragi", "ruh_firtinasi", "koruyucu_ruh"], ["melek_kanadi"]], "68": [["kutsal_ates", "isik_mizragi", "koruyucu_ruh", "ruh_sifasi"], ["melek_kanadi"]], "72": [["kutsal_ates", "lanet_bulutu", "sifa_ruzgari", "ruh_sifasi"], ["kutsal_diken"]], "76": [["goksel_yargi", "isik_mizragi", "lanet_bulutu", "ruh_sifasi"], ["melek_kanadi"]], "80": [["goksel_yargi", "kutsal_ates", "ruh_firtinasi", "lanet_bulutu"], ["melek_kanadi"]]}, "ruhban": {"24": [["les_devi", "kemik_zirh", "olum_oku", "kemik_golem"], ["karanlik_pakt"]], "28": [["lich", "les_devi", "olum_oku", "kemik_golem"], ["karanlik_pakt"]], "32": [["kemik_golem", "lich", "olum_oku", "les_devi"], ["karanlik_pakt"]], "36": [["lich", "olum_sovalyesi", "les_devi", "olum_oku"], ["kemik_kafes"]], "40": [["ruh_emme", "lich", "olum_oku", "kemik_golem"], ["karanlik_pakt"]], "44": [["ruh_zinciri", "les_devi", "olum_oku", "kemik_golem"], ["kemik_kafes"]], "48": [["ruh_zinciri", "kurt_surusu", "ruh_emme", "lich"], ["ruh_kalkani"]], "52": [["veba_bulutu", "lich", "olum_oku", "kemik_golem"], ["ruh_kalkani"]], "56": [["kemik_mizrak", "veba_bulutu", "lich", "kemik_golem"], ["ruh_kalkani"]], "60": [["kemik_mizrak", "veba_bulutu", "olum_oku", "kemik_golem"], ["ruh_kalkani"]], "64": [["kemik_mizrak", "veba_bulutu", "lich", "les_devi"], ["ruh_kalkani"]], "68": [["kemik_mizrak", "veba_bulutu", "lich", "kemik_golem"], ["ruh_kalkani"]], "72": [["kemik_mizrak", "veba_bulutu", "lich", "olum_sovalyesi"], ["ruh_kalkani"]], "76": [["ruh_kiyameti", "kemik_mizrak", "lich", "kemik_golem"], ["ruh_kalkani"]], "80": [["ruh_kiyameti", "kemik_mizrak", "veba_bulutu", "lich"], ["olumsuzluk"]]}, "fedai": {"24": [["golge", "kan_kesigi", "zehirli_bicak", "hancer_sapla"], ["kan_hirsi"]], "28": [["kan_kesigi", "duman_bombasi", "zehirli_bicak", "hancer_sapla"], ["kan_hirsi"]], "32": [["hancer_sapla", "kan_kesigi", "olum_isareti", "golge"], ["kan_hirsi"]], "36": [["kan_kesigi", "duman_bombasi", "zehirli_bicak", "hancer_sapla"], ["duman_perdesi"]], "40": [["golge", "suikast", "zehirli_bicak", "hancer_sapla"], ["duman_perdesi"]], "44": [["golge_pencesi", "suikast", "kan_kesigi", "zehirli_bicak"], ["duman_perdesi"]], "48": [["golge", "suikast", "golge_dansi", "kan_kesigi"], ["golge_zirhi"]], "52": [["kan_dansi", "suikast", "duman_bombasi", "zehirli_bicak"], ["golge_zirhi"]], "56": [["golge_pencesi", "suikast", "kan_kesigi", "zehirli_bicak"], ["golge_zirhi"]], "60": [["kan_dansi", "suikast", "kan_kesigi", "duman_bombasi"], ["golge_zirhi"]], "64": [["golge", "kan_dansi", "suikast", "duman_bombasi"], ["kan_hirsi"]], "68": [["golge", "bogaz_kesen", "golge_pencesi", "zehirli_bicak"], ["golge_zirhi"]], "72": [["kan_dansi", "suikast", "golge_dansi", "zehirli_bicak"], ["golge_zirhi"]], "76": [["golge", "karanlik_infaz", "olumcul_hancer", "kan_dansi"], ["golge_zirhi"]], "80": [["golge", "karanlik_infaz", "olumcul_hancer", "kan_dansi"], ["golge_zirhi"]]}, "binici": {"24": [["donen_kilic", "kanli_yarma", "intikam", "ejder_ruhu"], ["ejder_ofkesi"]], "28": [["donen_kilic", "intikam", "gok_darbesi", "ejder_ruhu"], ["ejder_ofkesi"]], "32": [["ejder_ruhu", "gok_darbesi", "ejder_nefesi", "kanli_yarma"], ["pul_zirh"]], "36": [["yer_sarsan", "ejder_nefesi", "gok_darbesi", "ejder_ruhu"], ["pul_zirh"]], "40": [["yer_sarsan", "ejder_nefesi", "donen_kilic", "ejder_ruhu"], ["pul_zirh"]], "44": [["imha", "yer_sarsan", "ejder_nefesi", "ejder_ruhu"], ["pul_zirh"]], "48": [["ejder_pencesi", "yer_sarsan", "ejder_nefesi", "intikam"], ["ejder_kalkani"]], "52": [["ejder_pencesi", "yer_sarsan", "ejder_nefesi", "ejder_ruhu"], ["ejder_kalkani"]], "56": [["ejder_pencesi", "yer_sarsan", "ejder_nefesi", "ejder_ruhu"], ["ejder_kalkani"]], "60": [["imha", "yer_sarsan", "ejder_nefesi", "ejder_ruhu"], ["ejder_kalkani"]], "64": [["kan_ejderi", "gok_gurultusu", "yer_sarsan", "ejder_nefesi"], ["ejder_kalkani"]], "68": [["yer_sarsan", "ejder_nefesi", "donen_kilic", "ejder_ruhu"], ["ejder_ofkesi"]], "72": [["yer_sarsan", "ejder_nefesi", "kanli_yarma", "ejder_ruhu"], ["alevli_pullar"]], "76": [["lav_yarigi", "yer_sarsan", "ejder_nefesi", "ejder_ruhu"], ["ejder_kalkani"]], "80": [["kadim_ejder", "lav_yarigi", "gok_gurultusu", "yer_sarsan"], ["ejder_kalkani"]]}}


def _def_pas(c, level):
    lv = max(1, min(SK_MAX, 1 + int(level) // 6))
    ps = sorted([d for d in SKILLS if d["cls"] == c and d.get("bs") and d["lv"] <= level], key=lambda d: -d["lv"])
    return [(d["id"], lv) for d in ps[:SK_PAS]]


def _def_act(c, level):
    cand = [SK[sid] for sid in SK_PREF.get(c, []) if SK[sid]["lv"] <= level and not SK[sid].get("bs")]
    lv = max(1, min(SK_MAX, 1 + int(level) // 6))
    out = []

    def add(d):
        if d and not d.get("bs") and len(out) < SK_ACT and d["id"] not in [o[0] for o in out] and _excl_ok([o[0] for o in out], d):
            out.append((d["id"], lv))

    if c == "binici":
        # Önce Ejder Ruhu (savaş başında içine girer), sonra en ağır hasar yetenekleri
        for sid in ("ejder_ruhu", "kadim_ejder", "lav_yarigi", "ejder_kasirgasi", "kan_ejderi", "gok_gurultusu", "alev_kanadi", "ejder_pencesi",
                    "gok_darbesi", "yer_sarsan", "imha", "ejder_nefesi", "kanli_yarma", "donen_kilic", "intikam"):
            if SK[sid]["lv"] <= level:
                add(SK[sid])
        return out
    if c == "ruhban":
        # Önce bir ön saf yaratığı (5. seviyeye kadar kaplan, sonra ayı), sonra en güçlü ruhlar, en son destek.
        for sid in ("kemik_golem", "lich", "kurt_surusu", "ruh_kiyameti", "olum_dalgasi", "lanet_cemberi", "can_hasadi", "kemik_mizrak", "veba_bulutu", "ruh_zinciri",
                    "olum_oku", "les_devi", "ruh_emme", "olum_sovalyesi", "kemik_zirh"):
            if SK[sid]["lv"] <= level:
                add(SK[sid])
        return out

    for d in sorted([x for x in cand if x.get("mul")], key=_sk_val, reverse=True)[:SK_ACT - 2]:
        add(d)
    for d in sorted([x for x in cand if not x.get("mul")], key=lambda x: -x["lv"]):
        add(d)
    for d in sorted(cand, key=_sk_val, reverse=True):
        add(d)
    return out


def norm_loadout(p):
    out = []
    for it in (p.get("skl") or []):
        try:
            sid, lv = it[0], int(it[1])
        except Exception:
            continue
        d = SK.get(sid)
        if not d or d["cls"] != p["c"] or d["lv"] > p["l"] or sid in [o[0] for o in out] or not _excl_ok([o[0] for o in out], d):
            continue
        n_b = sum(1 for o in out if SK[o[0]].get("bs"))
        if (d.get("bs") and n_b >= SK_PAS) or (not d.get("bs") and len(out) - n_b >= SK_ACT):
            continue
        out.append((sid, max(1, min(SK_MAX, lv))))
    return pin_first(out or default_loadout(p["c"], p["l"]))


PIN_FIRST = ("golge",)   # kuşanılmışsa her zaman 1. yuvada (Suikastçı: Gölge)


def pin_first(lst):
    lst = list(lst)
    for k in range(len(lst)):
        if lst[k][0] in PIN_FIRST:
            lst.insert(0, lst.pop(k))
            break
    return lst


def start_cds(skl):
    """Yetenekler bekleme ile başlar (ilk iki tur yetenek yok; tüm çağırma yetenekleri ve ejder ruhu yuva sırasından bağımsız 1. turda hazır)."""
    out, prev = [], 0
    for sid, _ in skl:
        d = SK[sid]
        if "mn" in d or "spirit" in d:
            out.append(0)
            continue
        if d.get("bs"):
            out.append(1)
            continue
        s = 2 + (1 if d["cd"] >= 6 else 0)
        s = max(s, prev)
        out.append(s)
        prev = s
    return out


def enemy_base(L):
    q = L * L if L <= 40 else 1600 + (L - 40) * 80
    return {"hp": 80 + L * 38 + q * 1.6, "atk": 10 + L * 6 + q * 0.12, "def": 4 + L * 2.4}


# Ejder Binici öfke barı: kaybettiği canla öfke dolar (canının ~%62'si = dolu bar); dolunca FRZ_T tur Savaş Çılgınlığı
RG_K = 1.6
FRZ_T = 2
FRZ_DMG = 0.35
FRZ_CRIT = 25


def _rage(u):
    return 1 + FRZ_DMG if u.get("frzOn") else 1


def _frz_c(u):
    return FRZ_CRIT if u.get("frzOn") else 0


def rage_tick(u):
    """Ejder Binici: sırasının başında, son sırasından beri kaybettiği cana göre öfke kazanır; bar dolunca çılgınlık başlar."""
    if u.get("c") != "binici":
        return False
    last = u.get("rgHp", u["hp"])
    u["rg"] = min(100.0, u.get("rg", 0) + max(0, last - u["cur"]) / max(1, u["hp"]) * RG_K * 100)
    u["rgHp"] = u["cur"]
    if u.get("frz", 0) > 0:
        u["frz"] -= 1
        u["frzOn"] = 1
        return False
    u["frzOn"] = 0
    if u["rg"] >= 100:
        u["rg"] = 0
        u["frzOn"] = 1
        u["frz"] = FRZ_T - 1
        return True
    return False


def _exe(e):
    """İmha damgası: damgalı hedef belirli can yüzdesinin altına inince anında ölür (bosslar etkilenmez)."""
    if e.get("exm") and 0 < e["cur"] <= e["hp"] * e["exm"]:
        e["cur"] = 0
        return True
    return False


def _hh(u):
    """Ejder Ruhu içindeyken her vuruş canın bir kısmını yeniler."""
    if u.get("hh") and u["cur"] > 0:
        u["cur"] = min(u["hp"], u["cur"] + round(u["hp"] * u["hh"]))


def _wk(u):
    """Zayıflatma laneti altındaki birimin hasar çarpanı."""
    return 1 - u.get("wk", 0) if u.get("wkT", 0) > 0 else 1


def _deb(e, d, pp, act):
    """Ölü Çağırıcı lanetleri: zayıflatma (wk) ve kırılganlık (vu)."""
    if d.get("wk"):
        e["wk"] = min(0.4, max(e.get("wk", 0) if e.get("wkT", 0) > 0 else 0, d["wk"]["p"] * pp))
        e["wkT"] = d["wk"]["t"]
        act.setdefault("wk", []).append(e["id"])
    if d.get("vu"):
        e["vu"] = min(0.4, max(e.get("vu", 0) if e.get("vuT", 0) > 0 else 0, d["vu"]["p"] * pp))
        e["vuT"] = d["vu"]["t"]
        act.setdefault("vu", []).append(e["id"])


def _hit(rng, atk, df, ignore=False):
    return atk * rng.uniform(0.84, 1.16) * (1 if ignore else 200 / (200 + max(0, df)))


def _pen(u, df):
    """Zırh delme: hedef savunmasının bir kısmını yok sayar (en çok %40)."""
    return df * (1 - min(40, u.get("pen", 0) or 0) / 100)


def _dodge(rng, e):
    """Sıyrılma: saldırıdan tamamen kaçınma (en çok %25)."""
    return rng.random() * 100 < min(25, e.get("dodge", 0) or 0)


# ---------------- Ejder Mühürleri ----------------
# Bir yeteneğe bir Ejder Mührü (kademe I–III) takılır. Mühür her yetenekte o yeteneğe özgü farklı bir etki verir
# (mh_kind ile belirlenir: hasar, sıçrama, kanama, sersemletme, kalkan, şifa, süre uzatma, çağrı gücü...).
# İstemcideki muhur.js ile birebir aynıdır. meta "mh": {yetenek_id: kademe}
MH_V = {
    "kud": (0.12, 0.20, 0.30),   # yetenek hasarı +%
    "ech": (20, 30, 45),         # sıçrama: % şansla bir vuruş daha
    "kan": (0.14, 0.20, 0.28),   # 3 tur kanama
    "alev": (0.14, 0.20, 0.28),  # 3 tur yanma
    "dotp": (0.30, 0.50, 0.80),  # yeteneğin kendi zehir/yanma/kanaması +%
    "ser": (15, 25, 35),         # % şansla 1 tur sersemletme
    "vam": (0.08, 0.12, 0.18),   # can çalma
    "kes": (10, 16, 25),         # kritik şansı
    "del": (0.15, 0.25, 0.35),   # savunma yok sayma
    "hiz": (1, 1, 2),            # bekleme süresi -tur (en az 2)
    "kal": (0.20, 0.35, 0.50),   # kalkan +%
    "sif": (0.20, 0.35, 0.50),   # iyileştirme +%
    "uzat": (1, 1, 2),           # etki süresi +tur (II ve III ayrıca etkiyi güçlendirir)
    "cag": (0.15, 0.25, 0.40),   # çağrılanların gücü +%
    "yuk": (2, 3, 5),            # yetenek seviyesi +
}
MH_POOL = ("kud", "ech", "kan", "alev", "ser", "vam", "kes", "del", "hiz")
MH_MAXLV = SK_MAX + 5
MH_DUR = ("dr", "buff", "thorns", "pakt", "wk", "vu", "hb", "shield")


def mh_kind(d):
    """Mührün bu yetenekte vereceği etki türü (her yetenek için sabit)."""
    if d.get("mn") or d.get("summon"):
        return "cag"
    if d.get("spirit") or d.get("stealth"):
        return "yuk"
    if not d.get("mul"):
        if d.get("heal"):
            return "sif"
        if d.get("shield"):
            return "kal"
        return "uzat" if any(d.get(k) for k in MH_DUR) else "yuk"
    if d.get("dot"):
        return "dotp"
    if d.get("hits", 1) > 1:
        return "ech"
    k = MH_POOL[sum(ord(c) for c in d["id"]) % len(MH_POOL)]
    if k == "ser" and d.get("stun"):
        k = "kud"
    if k == "del" and (d.get("ign") or 0) >= 0.3:
        k = "kes"
    return k


def mh_patch(d, tier):
    k = mh_kind(d)
    v = MH_V[k][tier - 1]
    n = json.loads(json.dumps(d))
    n["mh"] = tier
    if k == "kud":
        n["mul"] = round(n["mul"] * (1 + v), 4)
    elif k == "ech":
        n["ech"] = v
    elif k in ("kan", "alev"):
        n["dot"] = {"k": v, "t": 3, "kind": "bleed" if k == "kan" else "burn"}
        n["mhd"] = 1
    elif k == "dotp":
        n["dot"]["k"] = round(n["dot"]["k"] * (1 + v), 4)
    elif k == "ser":
        n["stc"] = v
    elif k == "vam":
        n["ls"] = round((n.get("ls") or 0) + v, 4)
    elif k == "kes":
        n["crit"] = (n.get("crit") or 0) + v
    elif k == "del":
        n["ign"] = round(min(0.45, (n.get("ign") or 0) + v), 4)
    elif k == "hiz":
        n["cd"] = max(2, n["cd"] - v)
    elif k == "kal":
        n["shield"]["p"] = round(n["shield"]["p"] * (1 + v), 4)
        n["shield"]["cap"] = round((n["shield"].get("cap") or 0.30) * (1 + v / 2), 4)
    elif k == "sif":
        n["heal"]["p"] = round(n["heal"]["p"] * (1 + v), 4)
    elif k == "uzat":
        for f in MH_DUR:
            if isinstance(n.get(f), dict):
                if "t" in n[f]:
                    n[f]["t"] += v
                if tier >= 2 and "p" in n[f]:
                    n[f]["p"] = round(n[f]["p"] * (1.10 if tier == 2 else 1.18), 4)
    elif k == "cag":
        if n.get("mn"):
            for f in ("atk", "hp", "mag"):
                if n["mn"].get(f):
                    n["mn"][f] = round(n["mn"][f] * (1 + v), 4)
        if n.get("summon"):
            n["summon"]["mul"] = round(n["summon"]["mul"] * (1 + v), 4)
    return n


def mh_tier(x):
    try:
        t = int(x)
    except Exception:
        return 0
    return t if 1 <= t <= 3 else 0


def mh_apply(skl, mh):
    """Kuşanılan yeteneklere takılı mühürleri uygular: mühürlü yetenek 'id~kademe' anahtarıyla SK'ye eklenir."""
    if not isinstance(mh, dict) or not mh:
        return skl
    out = []
    for sid, lv in skl:
        t = mh_tier(mh.get(sid))
        if t and sid in SK:
            nid = "%s~%d" % (sid, t)
            if nid not in SK:
                SK[nid] = mh_patch(SK[sid], t)
            if mh_kind(SK[sid]) == "yuk":
                lv = min(MH_MAXLV, lv + MH_V["yuk"][t - 1])
            out.append((nid, lv))
        else:
            out.append((sid, lv))
    return out


def new_unit(p):
    u = {**p}
    u.update(cur=u["hp"], sh=0, shT=0, dr=0.0, drT=0, bfA=0.0, bfC=0.0, bfT=0, th=0.0, thT=0, hb=0.0, hbT=0, stun=0, sumT=0, sumM=0.0,
             dots=[], cds=[0, 0, 0], dealt=0, tank=0, healed=0, alive=True, hid=0, sure=0, mn=[], noatk=(u.get("c") == "ruhban"))
    if p.get("cur0") is not None:
        u["cur"] = max(1, min(u["hp"], int(p["cur0"])))
    u["skl"] = mh_apply(norm_loadout(u), p.get("mh"))
    # Yetenekler bekleme ile başlar: ilk iki turda hiçbir yetenek kullanılamaz.
    u["cds"] = start_cds(u["skl"])
    return u


def decay(u, rng=None):
    for tk, vals in (("shT", ("sh",)), ("drT", ("dr",)), ("bfT", ("bfA", "bfC")), ("thT", ("th",)), ("hbT", ("hb",)), ("tshT", ("tsh",)), ("wkT", ("wk",)), ("vuT", ("vu",)), ("pkT", ("pkM",))):
        if u.get(tk, 0) > 0:
            u[tk] -= 1
            if u[tk] <= 0:
                for v in vals:
                    u[v] = 0
    u["cds"] = [max(0, c - 1) for c in u["cds"]]
    # Bekleme Azaltma ve Saldırı Hızı oyundan kaldırıldı (tur tabanlı)
    if u.get("regen") and u["cur"] > 0:
        u["cur"] = min(u["hp"], u["cur"] + round(u["hp"] * u["regen"] / 100))


def _sponge(e, d):
    """Çağrılan yaratıklar (Ruhban) gelen hasarın bir kısmını üstlenir; kalan hasar sahibine gider."""
    mn = e.get("mn")
    if not mn or d <= 0:
        return d
    live = [m for m in mn if m["cur"] > 0]
    if not live:
        return d
    cl = [m for m in live if m.get("cl")]
    if cl:  # Gölge Klonu: sahibi düşmanın arkasında gizli; gelen tüm hasarı klon alır
        cl[0]["cur"] = max(0, cl[0]["cur"] - d)
        e["mn"] = [m for m in mn if m["cur"] > 0]
        return 0
    tot = sum(m["tf"] for m in live)
    red = d * min(0.5, tot)
    arm = (1 - min(100, e.get("sumH", 0) or 0) / 250) * (1 - (e.get("pkM", 0) or 0) * 0.5)  # İblis Paktı: yaratıklar daha az hasar alır
    for m in live:
        m["cur"] = max(0, m["cur"] - red * m["tf"] / tot * m["dt"] * arm)
    e["mn"] = [m for m in mn if m["cur"] > 0]
    return d - red


def _absorb(e, d, drp=0):
    """Savunmadaki azaltma + kalkan. (hasar, emilen) döner."""
    d = d * (1 - e.get("dr", 0) * (1 - min(1, drp or 0)))
    if e.get("red"):
        d *= 1 - min(25, e["red"]) / 100
    if e.get("tsh", 0) > 0 and d > 0:
        return 0, d
    d = d * e.get("cdt", 1)
    if e.get("vuT", 0) > 0:
        d *= 1 + e.get("vu", 0)  # Kırılganlık laneti: daha fazla hasar alır
    d = _sponge(e, d)
    ab = 0
    if e.get("sh", 0) > 0 and d > 0:
        ab = min(e["sh"], d)
        e["sh"] -= ab
        d -= ab
    return d, ab


def _has_dot(e, kind):
    return any(x["kind"] == kind and x["left"] > 1 for x in e["dots"])


DOT_DEF = 0.5   # zamanla hasar (zehir/kanama/yanma) hedefin savunmasının %50'si kadar etkisiyle azalır


def dot_mit(e, dmg):
    """Zamanla hasar eskiden savunmayı tamamen yok sayıyordu (yüksek seviyede vuruşlardan ~5 kat verimli). Artık
    savunma yumuşatılmış oranda etki eder: düşük savunmalı yaratıklarda fark azdır, oyuncular arasında denge sağlanır."""
    df = max(0.0, float(e.get("def", 0) or 0))
    return max(1, int(round(dmg * 200.0 / (200.0 + df * DOT_DEF))))


def _add_dot(e, dmg, t, kind, raw=False):
    if not raw:
        dmg = dot_mit(e, dmg)
    for x in e["dots"]:
        if x["kind"] == kind:
            x["d"], x["left"] = max(x["d"], dmg), t
            return
    e["dots"].append({"d": dmg, "left": t, "kind": kind})


def has_clone(u):
    return any(m.get("cl") and m["cur"] > 0 for m in u.get("mn", ()))


def _self_dmg(u, d):
    """Sahibine doğrudan gelen hasar (zamanla hasar, diken yansıması). Gölge Klonu sahadayken Suikastçı düşmanların
    arkasında gizlidir: bu hasarı da klon üstlenir. Sahibine geçen hasarı döner."""
    d = max(0, int(round(d or 0)))
    if d and has_clone(u):
        c = next(m for m in u["mn"] if m.get("cl") and m["cur"] > 0)
        c["cur"] = max(0, c["cur"] - d)
        u["mn"] = [m for m in u["mn"] if m["cur"] > 0]
        return 0
    u["cur"] = max(0, u["cur"] - d)
    return d


def choose_skill(u, allies, enemies, tgt):
    """Sıralı slotlar; bekleme süresi bitmiş ve koşulu uygun ilk yetenek (slot, tanım, seviye)."""
    if has_clone(u):  # Gölge Klonu sahadayken Suikastçı yetenek kullanamaz, düşmanın arkasından temel saldırı yapar
        return None
    for i, (sid, lv) in enumerate(u["skl"]):
        if u["cds"][i] > 0:
            continue
        d = SK[sid]
        if d.get("bs"):  # pasifler auto_buff ile, tur harcamadan
            continue
        if u.get("hid", 0) > 0 and "mul" not in d:  # gölgedeyken yalnızca saldırır
            continue
        al = [a for a in allies if a["cur"] > 0]
        if "mn" in d:  # çağırma: aynı yuvada / aynı türden canlı yaratık varken yeniden çağrılmaz
            M = d["mn"]
            if any(m["cur"] > 0 and ((M["slot"] == "bk" and m["slot"] == "bk") or m["k"] == M["k"]) for m in u.get("mn", ())):
                continue
            return i, d, lv
        if "mul" not in d:  # saf destek
            ok = False
            if "spirit" in d:
                ok = not u.get("ejr")
            if "stealth" in d:
                ok = u.get("hid", 0) <= 0 and not u.get("sure")
            if "heal" in d:
                if d["heal"].get("all"):
                    low = [a for a in al if a["cur"] / a["hp"] < 0.8]
                    ok = len(low) >= 2 or any(a["cur"] / a["hp"] < 0.55 for a in al)
                else:
                    ok = u["cur"] / u["hp"] < 0.7
            if "shield" in d:
                ok = ok or any(a["shT"] == 0 for a in (al if d["shield"].get("all") else [u]))
            if "dr" in d:
                ok = ok or any(a["drT"] == 0 for a in (al if d["dr"].get("all") else [u]))
            if "buff" in d:
                ok = ok or any(a["bfT"] == 0 for a in (al if d["buff"].get("all") else [u]))
            if not ok:
                continue
        else:
            if "dot" in d and not d.get("mhd") and not d.get("aoe") and tgt is not None and _has_dot(tgt, d["dot"]["kind"]):
                continue
            if "stun" in d and not d.get("aoe") and tgt is not None and (tgt["stun"] > 0 or tgt.get("stun_im", 0) > 0):
                continue
        return i, d, lv
    return None


def auto_buff(u, allies):
    """Pasif (güçlendirme) yuvası: bekleme süresi bitmiş ve gerekli olan ilk pasif; tur harcamaz, turda en fazla bir tane."""
    if has_clone(u):
        return None
    al = [a for a in allies if a["cur"] > 0]
    for i, (sid, lv) in enumerate(u["skl"]):
        d = SK[sid]
        if not d.get("bs") or u["cds"][i] > 0:
            continue
        ok = False
        if "heal" in d:
            ok = (any(a["cur"] / a["hp"] < 0.7 for a in al) if d["heal"].get("all") else u["cur"] / u["hp"] < 0.7)
        if "shield" in d:
            ok = ok or any(a["shT"] == 0 for a in (al if d["shield"].get("all") else [u]))
        if "dr" in d and "thorns" not in d:
            ok = ok or any(a["drT"] == 0 for a in (al if d["dr"].get("all") else [u]))
        if "thorns" in d:
            ok = ok or u.get("thT", 0) == 0
        if "buff" in d:
            ok = ok or any(a["bfT"] == 0 for a in (al if d["buff"].get("all") else [u]))
        if ok:
            return i, d, lv
    return None


def choose_all_summons(u):
    """Ölü Çağırıcı için bekleme süresi bitmiş ve sahada canlı olmayan tüm çağırma yeteneklerini döner."""
    if u.get("c") != "ruhban" or u.get("hid", 0) > 0:
        return []
    out, used_bk, used_k = [], False, set()
    for i, (sid, lv) in enumerate(u["skl"]):
        if u["cds"][i] > 0:
            continue
        d = SK[sid]
        if "mn" not in d:
            continue
        M = d["mn"]
        if M["slot"] == "bk" and (used_bk or any(m["cur"] > 0 and m["slot"] == "bk" for m in u.get("mn", ()))):
            continue
        if M["k"] in used_k or any(m["cur"] > 0 and m["k"] == M["k"] for m in u.get("mn", ())):
            continue
        if M["slot"] == "bk":
            used_bk = True
        used_k.add(M["k"])
        out.append((i, d, lv))
    return out


MAGIC_CLS = ("buyucu", "mistik", "ruhban")


def cast(rng, u, d, lv, allies, enemies, tgt, stun_cap=True):
    """Yetenek uygular. Dönen sözlük istemci animasyonu için kayıttır."""
    pot = sk_pot(lv)
    pp = 1 + 0.02 * (lv - 1)
    is_mag = u.get("c") in MAGIC_CLS
    atk = _wk(u) * u["atk"] * (1 + u["bfA"]) * _rage(u)
    crit_ch = u["crit"] + u["bfC"] + _frz_c(u) + d.get("crit", 0) + (min(30, u.get("mcrit", 0) or 0) if is_mag else 0)
    sure = bool(u.get("sure")) and "mul" in d
    sure_b = float(u.get("sureB", 0) or 0) if sure else 0.0
    if sure:
        crit_ch = 1000
        u["sure"] = 0
        u["sureB"] = 0.0
    hp_ = (1 + min(50, u.get("healP", 0) or 0) / 100) * (1 + u.get("hamp", 0))
    act = {"sid": d["id"], "sl": lv}
    if "stealth" in d:
        u["hid"] = d["stealth"]["t"]
        u["sure"] = 1
        u["sureB"] = d["stealth"].get("b", 0.01) * max(0, lv - 1)
        act["hid"] = 1
    al = [a for a in allies if a["cur"] > 0]
    tot_all = 0
    if "spirit" in d and not u.get("ejr"):
        sp_ = d["spirit"]
        u["ejr"] = 1
        u["atk"] *= 1 + sp_["atk"] * pp
        u["cd"] = u.get("cd", 0) + sp_["cd"] * pp
        u["ls"] = (u.get("ls", 0) or 0) + sp_["ls"] * pp
        u["hh"] = sp_["hh"] * pp
        act["ejr"] = 1
    if "sac" in d:
        loss = round(u["cur"] * d["sac"])
        u["cur"] = max(1, u["cur"] - loss)
        act["sac"] = loss
    if "mul" in d:
        targets = [e for e in enemies if e["cur"] > 0] if d.get("aoe") else [tgt]
        prim = tgt
        ae = []
        hits_main = []
        for e in targets:
            frac = 1.0
            sub = []
            if e.get("dodge") and _dodge(rng, e):
                part = [[0, 2]]
                if e is prim:
                    hits_main = part
                    act["thp"] = e["cur"]
                else:
                    ae.append([e["id"], 0, e["cur"]])
                continue
            for _ in range(d.get("hits", 1) + (1 if d.get("ech") and e is prim and rng.random() * 100 < d["ech"] else 0)):
                x = _hit(rng, atk * d["mul"] * pot * frac, _pen(u, e["def"]) * (1 - d.get("ign", 0)), d.get("ign", 0) >= 1)
                k = 0
                if rng.random() * 100 < crit_ch - (e.get("critRes", 0) or 0):
                    x *= (1 + u["cd"] / 100) * (1 + sure_b)
                    k = 1
                sub.append((x, k))
            dm = sum(x for x, _ in sub)
            dm, ab = _absorb(e, dm, d.get("drp", 0))
            dm = round(dm)
            e["cur"] = max(0, e["cur"] - dm)
            if d.get("exe") and e is prim and not e.get("boss") and e["cur"] > 0:
                e["exm"] = d["exe"]
                act["exm"] = e["id"]
            if _exe(e):
                act.setdefault("exe", []).append(e["id"])
            tot_all += dm
            part = [[round(x * (1 - e.get("dr", 0) * (1 - min(1, d.get("drp", 0))))), k] for x, k in sub]
            if e is prim:
                hits_main = part
                act["thp"] = e["cur"]
            else:
                ae.append([e["id"], dm, e["cur"]])
            if d.get("brk") and e["cur"] > 0:
                e["sh"] = 0
                e["shT"] = 0
            if (d.get("wk") or d.get("vu")) and e["cur"] > 0:
                _deb(e, d, pp, act)
            if d.get("hb") and e["cur"] > 0:
                e["hb"] = d["hb"]["p"]
                e["hbT"] = d["hb"]["t"]
                act["hb"] = e["id"]
            if d.get("dot") and e["cur"] > 0:
                _add_dot(e, max(1, round(atk * d["dot"]["k"] * pot)), d["dot"]["t"], d["dot"]["kind"])
                act.setdefault("dk", d["dot"]["kind"])
            st_ = d.get("stun") or (1 if d.get("stc") and rng.random() * 100 < d["stc"] else 0)
            if st_ and e["cur"] > 0:
                if e.get("stun_im", 0) <= 0 and not rng.random() * 100 < (e.get("ccres", 0) or 0):
                    e["stun"] = max(e["stun"], st_)
                    if e.get("boss"):
                        e["stun_im"] = st_ + 3
                    act.setdefault("st", []).append(e["id"])
        if d.get("splash") and not d.get("aoe"):
            for e in enemies:
                if e is prim or e["cur"] <= 0:
                    continue
                x = round(_hit(rng, atk * d["mul"] * pot * d["splash"], _pen(u, e["def"]) * (1 - d.get("ign", 0)), d.get("ign", 0) >= 1))
                x, _ = _absorb(e, x, d.get("drp", 0))
                x = round(x)
                e["cur"] = max(0, e["cur"] - x)
                tot_all += x
                ae.append([e["id"], x, e["cur"]])
                if d.get("sdot") and d.get("dot") and e["cur"] > 0:  # Anka Ruhu: patlama tüm düşmanları yakar
                    _add_dot(e, max(1, round(atk * d["dot"]["k"] * pot)), d["dot"]["t"], d["dot"]["kind"])
        act["h"] = hits_main
        act["tg"] = prim["id"]
        if ae:
            act["ae"] = ae
    if "heal" in d:
        h = d["heal"]
        hl = []
        def _heal_amt(a):
            # Büyü sınıflarında iyileştirme Büyü Hasarı (u["atk"]) ile de güçlenir
            mag_b = (u["atk"] * h["p"] * 0.55 * pp * hp_) if is_mag else 0
            raw = a["hp"] * h["p"] * pp * hp_ + mag_b
            return round(min(raw, a["hp"] * 0.28) * (1 - a.get("hb", 0)))
        if h.get("all"):
            for a in al:
                amt = _heal_amt(a)
                u["healed"] = u.get("healed", 0) + max(0, min(amt, a["hp"] - a["cur"]))
                a["cur"] = min(a["hp"], a["cur"] + amt)
                hl.append([a["i"], amt, a["cur"]])
        else:
            a = min(al, key=lambda x: x["cur"] / x["hp"]) if "mul" in d else u
            amt = _heal_amt(a)
            u["healed"] = u.get("healed", 0) + max(0, min(amt, a["hp"] - a["cur"]))
            a["cur"] = min(a["hp"], a["cur"] + amt)
            hl.append([a["i"], amt, a["cur"]])
        act["hl"] = hl
    if "shield" in d:
        s = d["shield"]
        sh = []
        for a in (al if s.get("all") else [u]):
            amt = round(min(a["hp"] * s["p"] * pp, a["hp"] * s.get("cap", 0.30)))
            a["sh"] = amt
            a["shT"] = s["t"]
            sh.append([a["i"], amt])
        act["sh"] = sh
    if "pakt" in d:  # İblis Paktı: yaratıklar iyileşir, birkaç tur daha çok vurur ve daha az hasar alır; kahraman iblis görünümüne geçer
        k_ = d["pakt"]
        u["pkM"], u["pkT"] = k_["p"] * pp, k_["t"]
        for m in u.get("mn", ()):
            if m["cur"] > 0:
                m["cur"] = min(m["hp"], m["cur"] + m["hp"] * k_["p"])
        act["pk"] = 1
    if "dr" in d:
        s = d["dr"]
        for a in (al if s.get("all") else [u]):
            a["dr"] = min(0.32, s["p"] * pp)
            a["drT"] = s["t"]
        act["dr"] = [a["i"] for a in (al if s.get("all") else [u])]
    if "thorns" in d:
        u["th"] = min(0.15, d["thorns"]["p"] * pp)
        u["thT"] = d["thorns"]["t"]
        act["th"] = 1
    if "buff" in d:
        b = d["buff"]
        for a in (al if b.get("all") else [u]):
            a["bfA"] = b.get("atk", 0) * pp
            a["bfC"] = b.get("crit", 0) * pp
            a["bfT"] = b["t"]
        act["bf"] = [a["i"] for a in (al if b.get("all") else [u])]
    if "mn" in d:
        M = d["mn"]
        pw = 1 + 0.08 * (lv - 1)
        mg = 1 + max(0.0, float(u.get("mdmg", 0) or 0)) / 200.0  # Işık Savaşçısı: sınırsız Büyü Hasarı ile güçlenir
        m = {"id": u.setdefault("_mid", 0) + 1, "k": M["k"], "n": M["n"], "slot": M["slot"], "tf": M["tf"], "dt": M["dt"] / mg if M.get("mag") else M["dt"],
             "hp": max(1, round((u["hp"] * M["hp"] * pw) if M.get("cl") else (u["atk"] * M["mag"] * pw) if M.get("mag") else ((u["hp"] * M["hp"] * 0.55 + u["atk"] * M["hp"] * 1.35) * pw * (1 + min(100, u.get("sumH", 0) or 0) / 100)))),
             "atk": u["atk"] * M["atk"] * (1 + MN_LV * (lv - 1)) * (1 + min(100, u.get("sumP", 0) or 0) / 100), "t": M.get("t", 99), "fresh": 1, "cl": M.get("cl", 0)}
        u["_mid"] = m["id"]
        m["cur"] = m["hp"]
        if m["cl"]:
            u["dots"] = []
        keep = []
        for o in u["mn"]:
            if o["cur"] <= 0 or o["k"] == m["k"] or (m["slot"] == "bk" and o["slot"] == "bk"):
                continue
            keep.append(o)
        spirits = [o for o in keep if o["slot"] == "ruh"]
        while m["slot"] == "ruh" and len(spirits) >= 2:  # en fazla iki ruh; en eskisi gider
            keep.remove(spirits.pop(0))
        keep.append(m)
        u["mn"] = keep
        act["mn"] = m["k"]
        act["sum"] = 12
    if "summon" in d:
        u["sumT"] = d["summon"]["t"]
        u["sumM"] = d["summon"]["mul"] * pot
        act["sum"] = d["summon"]["t"]
    ls = min(max(0.25, d.get("ls", 0)), u.get("ls", 0) / 100 + d.get("ls", 0))
    if ls and tot_all:
        u["cur"] = min(u["hp"], u["cur"] + round(tot_all * ls))
    if tot_all:
        _hh(u)
    u["dealt"] += tot_all
    act["php"] = u["cur"]
    return act, tot_all


def basic(rng, u, e):
    if e.get("dodge") and _dodge(rng, e):
        return [0, 2]
    # Ruhban her tur Büyü Hasarı ile düşmana bir ruh topu atar (yaratıkları sahadayken de)
    atk = _wk(u) * u["atk"] * (1 + u["bfA"]) * (RUH_ASA if u.get("noatk") else 1) * _rage(u)
    d, k = 0, 0
    for _ in range(1):  # tur tabanlı: saldırı hızı yok, tek vuruş
        x = _hit(rng, atk, _pen(u, e["def"]))
        if u.get("sure") or rng.random() * 100 < u["crit"] + u["bfC"] + _frz_c(u) - (e.get("critRes", 0) or 0):
            sb = float(u.get("sureB", 0) or 0) if u.get("sure") else 0.0
            x *= (1 + u["cd"] / 100) * (1 + sb)
            k = 1
            u["sure"] = 0
            u["sureB"] = 0.0
        if rng.random() * 100 < e.get("block", 0):
            x *= 0.3
        d += x
    d, ab = _absorb(e, d)
    d = round(d)
    e["cur"] = max(0, e["cur"] - d)
    _exe(e)
    u["dealt"] += d
    if u.get("ls"):
        lh = round(d * u["ls"] / 100)
        u["healed"] = u.get("healed", 0) + max(0, min(lh, u["hp"] - u["cur"]))
        u["cur"] = min(u["hp"], u["cur"] + lh)
    if d:
        _hh(u)
    return [d, k]


def take(rng, q, d, can_block=True):
    """Oyuncunun aldığı hasar. [hasar, blok, emilen] döner ve cur'u günceller."""
    bl = 0
    if _dodge(rng, q):
        return 0, 2, 0
    if can_block and rng.random() * 100 < q["block"]:
        d, bl = d * 0.3, 1
    d, ab = _absorb(q, d)
    d = round(d)
    q["cur"] = max(0, q["cur"] - d)
    return d, bl, round(ab)


# ---- Ekipman seti pasifleri (8 parça) · istemcideki SKE.setTick ile aynı kurallar ----
SET_PAS = {
    "bozkurt": {"ev": 4, "dur": 2, "dmg": 0.1}, "boru": {"ev": 4, "sh": 0.05}, "ayaz": {"ev": 3, "dur": 2, "dr": 0.15},
    "akdogan": {"ev": 3, "dur": 2, "crit": 15}, "kul": {"ev": 3, "dot": 0.11, "dur": 2}, "alaz": {"low": 0.5, "dmg": 0.12},
    "serap": {"ev": 6}, "turan": {"ev": 5}, "sahmeran": {"ev": 3, "heal": 0.04}, "sigin": {"th": 0.08},
    "erlik": {"exe": 0.35, "dmg": 0.2}, "kizilhan": {"low": 0.5, "ls": 10}, "ejder": {"low": 0.3, "sh": 0.12, "dur": 3}, "ulker": {"ev": 3, "heal": 0.03, "base": 0.02},
    "tengri": {"ev": 3, "dur": 2, "dmg": 0.08, "dr": 0.08}, "umay": {"ev": 4, "heal": 0.03}, "kayra": {"ev": 3, "hb": 0.5, "dur": 2, "dmg": 0.08}, "tunga": {"ev": 5, "ch": 90},
    # Lv80 yeni setler (takım etkili olanlar müttefiklere de uygulanır)
    "lotus": {"ev": 4, "dur": 2, "heal": 0.023}, "ejderruh": {"ev": 5, "dur": 3, "dmg": 0.09, "ls": 7},
    "titan": {"ev": 6}, "simsek": {"ev": 3, "mul": 0.85, "ign": 0.3}, "ayana": {"ev": 3, "amp": 0.24, "heal": 0.035},
    "golge": {"ev": 4, "dur": 2, "crit": 26, "cd": 42}, "kartal": {"ev": 3, "mul": 0.65, "ign": 0, "dot": 0.032, "dur": 2},
    "demirdag": {"ev": 4, "dur": 2, "dr": 0.33, "grp": 0.6}, "yanardag": {"ev": 4, "mul": 0.75, "ign": 0.3, "dot": 0.035, "dur": 2}, "kut": {"ev": 4, "dur": 2, "atk": 0.3, "grp": 0.6},
}


def set_tick(u, t, e, rng=None, allies=None):
    """Birimin kendi turunda (decay sonrası) set pasifini işler. Tetiklenirse True döner."""
    sid = u.get("sp") or ""
    P = SET_PAS.get(sid)
    if not P or u["cur"] <= 0:
        return False
    s = u.get("_sps")
    if s is None:
        s = u["_sps"] = {"atk": u["atk"], "crit": u["crit"], "cd": u.get("cd", 50), "ls": u.get("ls", 0) or 0, "bt": 0, "ct": 0, "used": 0}
    dmg, on = 0.0, False
    al = [a for a in (allies or [u]) if a.get("alive", True) and a["cur"] > 0]
    me_i = next((i for i, a in enumerate(al) if a is u), 0)
    later = lambda a: 0 if a is u else 1  # müttefik etkileri: kendi turunda bir kez azalacağı için +1 tur
    tlater = lambda a: 2 if next((i for i, x in enumerate(al) if x is a), 0) > me_i else 1
    ev = bool(P.get("ev")) and t % P["ev"] == 0
    if sid == "bozkurt":
        if ev and s["bt"] <= 0:  # etkiyken yeniden tetiklenmez (süre üst üste binmez)
            s["bt"], on = P["dur"], True
        if s["bt"] > 0:
            dmg += P["dmg"]
            s["bt"] -= 1
    elif sid == "boru":
        if ev:
            u["sh"], u["shT"], on = max(u.get("sh", 0), round(u["hp"] * P["sh"])), max(u.get("shT", 0), 2), True
    elif sid == "ayaz":
        if ev:
            u["dr"], u["drT"], on = max(u.get("dr", 0), P["dr"]), max(u.get("drT", 0), P["dur"]), True
    elif sid == "akdogan":
        if ev:
            s["ct"], on = P["dur"], True
        on_now = s["ct"] > 0
        if on_now != bool(s.get("crOn")):
            u["crit"] = u["crit"] + (P["crit"] if on_now else -P["crit"])
            s["crOn"] = on_now
        if s["ct"] > 0:
            s["ct"] -= 1
    elif sid == "kul":
        if ev and e is not None and e["cur"] > 0:
            _add_dot(e, max(1, round(s["atk"] * P["dot"])), P["dur"], "kor")
            on = True
    elif sid == "alaz":
        if u["cur"] < u["hp"] * P["low"]:
            dmg += P["dmg"]
    elif sid == "serap":
        if ev:
            u["hid"], on = 1, True
    elif sid == "turan":
        if ev:
            u["sure"], on = 1, True
    elif sid == "sahmeran":
        if ev:
            h = min(u["hp"] - u["cur"], round(u["hp"] * P["heal"]))
            u["cur"] += h
            u["healed"] = u.get("healed", 0) + h
            on = True
    elif sid == "sigin":
        u["th"], u["thT"] = max(u.get("th", 0), P["th"]), max(u.get("thT", 0), 2)
    elif sid == "erlik":
        if e is not None and 0 < e["cur"] < e["hp"] * P["exe"]:
            dmg += P["dmg"]
    elif sid == "kizilhan":
        on_now = u["cur"] < u["hp"] * P["low"]
        if on_now != bool(s.get("lsOn")):
            u["ls"] = (u.get("ls", 0) or 0) + (P["ls"] if on_now else -P["ls"])
            s["lsOn"] = on_now
    elif sid == "ejder":
        if not s["used"] and u["cur"] < u["hp"] * P["low"]:
            s["used"] = 1
            u["sh"], u["shT"], on = max(u.get("sh", 0), round(u["hp"] * P["sh"])), max(u.get("shT", 0), P["dur"]), True
    elif sid == "ulker":
        if ev:
            n = len(u["dots"]) + (1 if u.get("stun", 0) > 0 else 0)
            u["dots"], u["stun"] = [], 0
            h = min(u["hp"] - u["cur"], round(u["hp"] * (P["base"] + P["heal"] * n)))
            if h > 0:
                u["cur"] += h
                u["healed"] = u.get("healed", 0) + h
            on = True
    elif sid == "tengri":
        if ev:
            s["bt"], on = P["dur"], True
            u["dr"], u["drT"] = max(u.get("dr", 0), P["dr"]), max(u.get("drT", 0), P["dur"])
        if s["bt"] > 0:
            dmg += P["dmg"]
            s["bt"] -= 1
    elif sid == "umay":
        if ev:
            for a in (allies or [u]):
                if a.get("alive", True) and a["cur"] > 0:
                    h = min(a["hp"] - a["cur"], round(a["hp"] * P["heal"]))
                    a["cur"] += h
                    u["healed"] = u.get("healed", 0) + h
            on = True
    elif sid == "kayra":
        if ev and e is not None and e["cur"] > 0:
            e["sh"], e["shT"] = 0, 0
            e["hb"], e["hbT"] = max(e.get("hb", 0), P["hb"]), max(e.get("hbT", 0), P["dur"])
            s["bt"], on = P["dur"], True
        if s["bt"] > 0:
            dmg += P["dmg"]
            s["bt"] -= 1
    elif sid == "tunga":
        if ev and e is not None and e["cur"] > 0:
            r = rng.random() * 100 if rng else 100
            if e.get("boss"):
                if e.get("stun_im", 0) <= 0 and r >= 100 - P["ch"]:
                    e["stun"], e["stun_im"], on = max(e.get("stun", 0), 1), 4, True
            elif r >= (e.get("ccres", 0) or 0) + (100 - P["ch"]):
                e["stun"], on = max(e.get("stun", 0), 1), True
    elif sid == "lotus":
        if ev:
            s["lt"], on = P["dur"], True
        if s.get("lt", 0) > 0:
            s["lt"] -= 1
            amp = (1 + min(50, u.get("healP", 0) or 0) / 100) * (1 + u.get("hamp", 0))
            for a in al:
                h = round(a["hp"] * P["heal"] * amp * (1 - a.get("hb", 0)))
                h = max(0, min(h, a["hp"] - a["cur"]))
                a["cur"] += h
                u["healed"] = u.get("healed", 0) + h
            on = True
    elif sid == "ejderruh":
        if ev and s["bt"] <= 0:
            s["bt"], on = P["dur"], True
        on_now = s["bt"] > 0
        if on_now != bool(s.get("lsOn")):  # can çalma farkı eklenir/çıkarılır (Ejder Ruhu gibi diğer kaynaklar korunur)
            u["ls"] = (u.get("ls", 0) or 0) + (P["ls"] if on_now else -P["ls"])
            s["lsOn"] = on_now
        if on_now:
            dmg += P["dmg"]
            s["bt"] -= 1
    elif sid == "titan":
        if ev:
            for a in al:
                a["tsh"], a["tshT"] = 1, max(a.get("tshT", 0), tlater(a))
            on = True
    elif sid in ("simsek", "yanardag", "kartal"):
        if ev and e is not None and e["cur"] > 0:
            x = _hit(rng or random, s["atk"] * P["mul"], _pen(u, e.get("def", 0)) * (1 - P["ign"]))
            x = round(_absorb(e, x)[0])
            e["cur"] = max(0, e["cur"] - x)
            u["dealt"] = u.get("dealt", 0) + x
            u["_sd"] = x
            if "dot" in P:
                _add_dot(e, max(1, round(s["atk"] * P["dot"])), P["dur"], "bleed" if sid == "kartal" else "burn")
            on = True
    elif sid == "ayana":
        u["hamp"] = P["amp"]
        if ev:
            low = min(al, key=lambda a: a["cur"] / max(1, a["hp"]))
            h = round(low["hp"] * P["heal"] * (1 - low.get("hb", 0)))
            h = max(0, min(h, low["hp"] - low["cur"]))
            low["cur"] += h
            u["healed"] = u.get("healed", 0) + h
            on = True
    elif sid == "golge":
        if ev:
            s["ct"], on = P["dur"], True
        on_now = s["ct"] > 0
        if on_now != bool(s.get("crOn")):
            u["crit"] = u["crit"] + (P["crit"] if on_now else -P["crit"])
            s["crOn"] = on_now
        if on_now != bool(s.get("cdOn")):
            u["cd"] = u.get("cd", 50) + (P["cd"] if on_now else -P["cd"])
            s["cdOn"] = on_now
        if s["ct"] > 0:
            s["ct"] -= 1
    elif sid == "demirdag":
        if ev:
            for a in al:
                a["dr"], a["drT"] = max(a.get("dr", 0), P["dr"] * (P.get("grp", 1) if len(al) > 1 else 1)), max(a.get("drT", 0), P["dur"] + later(a))
            on = True
    elif sid == "kut":
        if ev:
            for a in al:
                a["bfA"], a["bfT"] = max(a.get("bfA", 0), P["atk"] * (P.get("grp", 1) if len(al) > 1 else 1)), max(a.get("bfT", 0), P["dur"] + later(a))
            on = True
    # set hasar artışı çarpan olarak uygulanır; başka kaynaklı saldırı değişimleri (Ejder Ruhu vb.) korunur
    u["atk"] = u["atk"] / s.get("m", 1.0) * (1 + dmg)
    s["m"] = 1 + dmg
    u["spD"] = 1 + dmg
    return on


# ---------------- Petler (PvP: iki oyuncunun peti de savaşır; istemcideki petAct ile aynı kurallar) ----------------
PET_SK = {"rengeyigi": "heal", "panda": "shield", "penguen": "shield", "maymun": "bleed", "leopar": "bleed", "kirkurt": "bleed", "grifon": "bleed",
          "bozayi": "shield", "koc": "shield", "yaban": "bleed", "tuncejder": "burn", "ateskurt": "burn", "buzejder": "shield", "gecepars": "poison",
          "ateskusu": "heal", "deve": "heal", "kartal": "bleed", "kizilpanda": "heal", "baykus": "bleed", "vasak": "bleed", "tosbaga": "shield"}
PET_DOTS = ("bleed", "poison", "burn")


def pet_val(sk, L):
    pw = 1 + (L - 1) * 0.03
    return {"bleed": {"bite": 0.2 * pw, "dot": 0.06 * pw, "turns": 3}, "shield": {"pct": 0.06 + 0.0025 * (L - 1), "turns": 3},
            "poison": {"bite": 0.1 * pw, "dot": 0.05 * pw, "turns": 4}, "heal": {"pct": 0.05 + 0.0025 * (L - 1)},
            "burn": {"bite": 0.12 * pw, "dot": 0.07 * pw, "turns": 3}}[sk]


def pet_of(pb):
    if not isinstance(pb, list) or len(pb) < 2 or pb[0] not in PET_SK:
        return None
    return {"sk": PET_SK[pb[0]], "l": max(1, min(30, int(pb[1] or 1)))}


def pet_act(rng, A, B, t):
    """A'nın peti B'ye: her 4 turun 2.sinde becerisi (zehir/yanma/kanama, kalkan ya da iyileştirme), diğer turlarda ısırık."""
    pt = A.get("pet")
    if not pt or A["cur"] <= 0 or B["cur"] <= 0:
        return
    hitf = lambda atk, df: atk * rng.uniform(0.9, 1.1) * (200 / (200 + df))
    pd = B.get("pdot")
    if pd and pd["left"] > 0:
        B["cur"] = max(0, B["cur"] - round(A["atk"] * pd["k"]))
        pd["left"] -= 1
        if pd["left"] <= 0:
            B["pdot"] = None
        if B["cur"] <= 0:
            return
    sk, L = pt["sk"], pt["l"]
    pp, ps = 1 + float(A.get("petP", 0) or 0) / 100, 1 + float(A.get("petS", 0) or 0) / 100
    if (A.get("hid", 0) > 0 or B.get("hid", 0) > 0) and not (t % 4 == 2 and sk not in PET_DOTS):
        return
    if t % 4 == 2:
        v = pet_val(sk, L)
        if sk in PET_DOTS:
            B["cur"] = max(0, B["cur"] - round(hitf(A["atk"] * v["bite"] * pp, B["def"] if sk == "bleed" else 0)))
            B["pdot"] = {"k": v["dot"] * pp, "left": v["turns"]}
        elif sk == "shield":
            A["sh"], A["shT"] = round(A["hp"] * v["pct"] * ps), v["turns"]
        else:
            A["cur"] = min(A["hp"], A["cur"] + round(A["hp"] * v["pct"] * ps))
    else:
        B["cur"] = max(0, B["cur"] - round(hitf(A["atk"] * (0.1 + 0.004 * (L - 1)) * pp, B["def"])))


# Periler (istemcideki peri.js ile aynı): k, m (toplam çarpan), x (vuruş), h (% iyileştirme), s (% kalkan), st (% sersemletme), dot
PERI = {
    "ciy": {"k": "heal", "h": 8}, "orman": {"k": "dmg", "m": 0.8, "st": 15}, "bozkir": {"k": "dmg", "m": 1.0},
    "diken": {"k": "dot", "m": 0.6, "dot": ("bleed", 0.08, 3)}, "demir": {"k": "dmg", "m": 0.8, "s": 5},
    "kalkan": {"k": "shield", "s": 12}, "gul": {"k": "dmg", "m": 0.9, "h": 5}, "balta": {"k": "dmg", "m": 1.4, "x": 2}, "kum": {"k": "dmg", "m": 1.0, "st": 20},
    "yel": {"k": "dmg", "m": 1.5, "x": 3}, "ayaz": {"k": "dmg", "m": 1.2, "st": 35}, "kristal": {"k": "pierce", "m": 1.4}, "kam": {"k": "drain", "m": 1.3},
    "kor": {"k": "dot", "m": 1.6, "dot": ("burn", 0.12, 3)}, "firtina": {"k": "dmg", "m": 2.4, "x": 4}, "su": {"k": "dmg", "m": 1.6, "h": 10},
    "simsek": {"k": "dmg", "m": 2.6, "st": 50}, "yildiz": {"k": "dmg", "m": 3.6, "x": 6},
    "gun": {"k": "pierce", "m": 3.2, "s": 15}, "alkim": {"k": "dmg", "m": 2.4, "h": 25, "s": 15},
}


def peri_of(pr):
    if not isinstance(pr, list) or len(pr) < 2 or pr[0] not in PERI:
        return None
    p, L = PERI[pr[0]], max(1, min(50, int(pr[1] or 1)))
    fm, fh = 1 + (L - 1) * 0.015, 1 + (L - 1) * 0.01
    return {"k": p["k"], "m": p.get("m", 0) * fm, "x": p.get("x", 1), "h": p.get("h", 0) * fh, "s": p.get("s", 0) * fh,
            "st": min(75, p["st"] + (L - 1) * 0.4) if p.get("st") else 0, "dot": (p["dot"][0], p["dot"][1] * fm, p["dot"][2]) if p.get("dot") else None}


def peri_act(rng, A, B, t):
    """A'nın perisi: 2. turda gelir, yeteneğini kullanır, kaybolur; 3 tur bekler (2, 6, 10... turlar)."""
    v = A.get("peri")
    if not v or t < 2 or (t - 2) % 4 or A["cur"] <= 0 or B["cur"] <= 0:
        return
    dealt = 0
    if v["m"]:
        for _ in range(v["x"]):
            c = rng.random() * 100 < (A.get("crit") or 0)
            d = round(A["atk"] * v["m"] / v["x"] * ((A.get("critD") or 150) / 100 if c else 1) * rng.uniform(0.9, 1.1) * (200 / (200 + (B["def"] * 0.5 if v["k"] == "pierce" else B["def"]))))   # delici: savunmanın yarısını yok sayar (oyuncu yetenekleriyle aynı)
            if B.get("sh", 0) > 0:
                ab = min(B["sh"], d)
                B["sh"] -= ab
                d -= ab
            B["cur"] = max(0, B["cur"] - d)
            dealt += d
    if v["dot"] and B["cur"] > 0:
        B["dots"].append({"d": dot_mit(B, round(A["atk"] * v["dot"][1])), "left": v["dot"][2], "kind": v["dot"][0]})
    if v["k"] == "drain" and dealt:
        A["cur"] = min(A["hp"], A["cur"] + round(dealt * 0.5))
    if v["h"]:
        A["cur"] = min(A["hp"], A["cur"] + round(A["hp"] * v["h"] / 100))
    if v["s"]:
        A["sh"], A["shT"] = max(A.get("sh", 0), round(A["hp"] * v["s"] / 100)), max(A.get("shT", 0), 2)
    if v["st"] and B["cur"] > 0 and rng.random() * 100 < v["st"]:
        B["stun"] = max(B.get("stun", 0), 1)


def duel(a, b, seed=None, max_turns=30, pre=None):
    """İki oyuncu arasında 1v1 düello. a kazanırsa win=True.
    pre(X, Y): savaş başlamadan birimleri değiştirmek için (Yarık: kalan can, lanetler, kutsamalar)."""
    rng = random.Random(repr(seed))
    X = new_unit(a)
    Y = new_unit(b)
    for U, src in ((X, a), (Y, b)):   # petler ve periler (iki taraf da)
        U["pet"] = pet_of(src.get("pb"))
        U["peri"] = peri_of(src.get("pr"))
    for U in (X, Y):  # PvP sınıf dengesi
        cb = cls_bal(U.get("c"), U.get("l", 80))
        if cb:
            U["atk"] *= cb[0]
            U["cdt"] = cb[1]
    X["i"], Y["i"] = 0, 1
    X["id"], Y["id"] = "q", "q"
    if pre:
        pre(X, Y)
    order = [X, Y] if rng.random() < 0.5 else [Y, X]
    t = 0
    for t in range(1, max_turns + 1):
        for P, Q in (order[0], order[1]), (order[1], order[0]):
            if P["cur"] <= 0 or Q["cur"] <= 0:
                continue
            for dt in list(P["dots"]):
                _self_dmg(P, dt["d"])
                dt["left"] -= 1
            P["dots"] = [x for x in P["dots"] if x["left"] > 0]
            _exe(P)
            if P["cur"] <= 0:
                continue
            rage_tick(P)
            decay(P, rng)
            set_tick(P, t, Q, rng)
            if P["stun"] > 0:
                P["stun"] -= 1
                continue
            if Q.get("hid", 0) > 0 and P.get("hid", 0) <= 0:
                # Rakip gölgede: göremez, saldıramaz; gizlilik rakip saldırana kadar sürer.
                continue
            ab = auto_buff(P, [P])
            if ab:
                P["cds"][ab[0]] = ab[1]["cd"]
                cast(rng, P, ab[1], ab[2], [P], [Q], Q)
            ch = choose_skill(P, [P], [Q], Q)
            sums = choose_all_summons(P)
            P["hid"] = 0  # gölgedeki kahraman saldırınca görünür olur
            before = Q["cur"]
            fresh = False
            if sums and (t == 1 or (ch and "mn" in ch[1])):
                for si_, sd_, slv_ in sums:
                    P["cds"][si_] = sd_["cd"]
                    cast(rng, P, sd_, slv_, [P], [Q], Q)
            elif ch:
                i, d, lv = ch
                P["cds"][i] = d["cd"]
                cast(rng, P, d, lv, [P], [Q], Q)
                fresh = "summon" in d
            else:
                basic(rng, P, Q)
            if (P["sumT"] > 0 and not fresh or P["mn"]) and Q["cur"] > 0:
                summon_hit(rng, P, Q, spirit=not fresh)
                if P["sumT"] > 0 and not fresh:
                    P["sumT"] -= 1
            lost = before - Q["cur"]
            if lost > 0 and Q["thT"] > 0 and Q["th"] > 0:
                _self_dmg(P, round(lost * Q["th"]))
            pet_act(rng, P, Q, t)
            peri_act(rng, P, Q, t)
        if X["cur"] <= 0 or Y["cur"] <= 0:
            break
    fa, fb = X["cur"] / X["hp"], Y["cur"] / Y["hp"]
    if X["cur"] <= 0 and Y["cur"] <= 0:
        win = rng.random() < 0.5
    elif Y["cur"] <= 0:
        win = True
    elif X["cur"] <= 0:
        win = False
    else:
        win = fa > fb or (fa == fb and rng.random() < 0.5)
    return {"win": win, "t": t, "pa": round(fa * 100), "pb": round(fb * 100), "ca": X["cur"], "cb": Y["cur"]}


BOSS_AB = ("kaya", "cagir", "nefes", "zehir", "sarsinti", "ezme", "ates", "buz", "yildirim", "meteor", "kan", "lanet", "kukreme", "kalkan")


def run(players, stages, *, stage_turns=26, seed=None, rest=0.12):
    """Aşamalı savaş.
    players: [{n,c,sk,l,hp,atk,def,crit,block,cd,ls,skl}]
    stages: [{kind:'wave'|'boss', boss:{key,name,lv,hp,atk,def,crit,ab}, mob:{key,name,hp,atk,def}|None,
              total:int, active:int, special_every:int, enrage:int|None, rocks:int, summon_n:int}]
    Aşama içinde: en fazla `active` yaratık sahada; ölenlerin yerine havuzdan yenisi gelir.
    Aşama; mini boss/boss ve tüm yaratıklar ölünce biter. Kahramanlar canlarını korur, aşama arasında az iyileşir."""
    rng = random.Random(seed)
    P = []
    for idx, p in enumerate(players):
        u = new_unit(p)
        u["i"] = idx
        P.append(u)
    mid = [0]
    turns = []
    win = False
    t = 0
    alive_all = lambda: [i for i, p in enumerate(P) if p["alive"]]
    # Gölgedeki (gizlenmiş) kahramanlar düşmanlarca hedef alınamaz.
    alive = lambda: [i for i in alive_all() if P[i].get("hid", 0) <= 0]
    st_out = []
    for si, st in enumerate(stages):
        bo, mo = st["boss"], st.get("mob")
        st_out.append({"n": si + 1, "kind": st.get("kind", "boss"), "total": st.get("total", 0),
                       "boss": {"key": bo["key"], "name": bo["name"], "lv": bo["lv"], "hp": bo["hp"], "ab": bo.get("ab", [])},
                       "mob": {"key": mo["key"], "name": mo["name"], "hp": mo["hp"]} if mo else None})
    reached = 0
    B = None
    for si, st in enumerate(stages):
        reached = si
        bo, mo = st["boss"], st.get("mob")
        B = {**bo, "cur": bo["hp"], "id": "b", "stun": 0, "stun_im": 0, "dots": [], "boss": 1, "sh": 0, "shT": 0, "dr": 0}
        M = []
        pool = [st.get("total", 0)]
        active = st.get("active", 4)
        se = st.get("special_every", 3)
        enrage = st.get("enrage")
        st_t = 0

        def spawn(nmax):
            sp = []
            while pool[0] > 0 and len([m for m in M if m["cur"] > 0]) < nmax:
                pool[0] -= 1
                mid[0] += 1
                mm = {"id": mid[0], "hp": mo["hp"], "cur": mo["hp"], "atk": mo["atk"], "def": mo["def"], "stun": 0, "dots": [], "crit": 8, "sh": 0, "dr": 0}
                M.append(mm)
                sp.append([mm["id"], mm["hp"]])
            return sp

        cleared = False
        while st_t < stage_turns:
            st_t += 1
            t += 1
            acts = []
            if st_t == 1:
                acts.append({"a": "st", "s": si})
            if mo and pool[0] > 0:
                sp = spawn(active)
                if sp:
                    acts.append({"a": "w", "sp": sp})
            # --- düşmanlarda zamanla hasar ---
            for e in [B] + [m for m in M if m["cur"] > 0]:
                if e["dots"] and e["cur"] > 0:
                    tick = sum(x["d"] for x in e["dots"])
                    kind = e["dots"][-1]["kind"]
                    e["cur"] = max(0, e["cur"] - tick)
                    for x in e["dots"]:
                        x["left"] -= 1
                    e["dots"] = [x for x in e["dots"] if x["left"] > 0]
                    _exe(e)
                    acts.append({"a": "d", "tg": e["id"], "d": tick, "thp": e["cur"], "k": kind})
            done = lambda: B["cur"] <= 0 and pool[0] <= 0 and not [m for m in M if m["cur"] > 0]
            if not done():
                # --- kahramanlar ---
                for i, p in enumerate(P):
                    if not p["alive"] or done():
                        continue
                    if p["dots"]:
                        tick = sum(x["d"] for x in p["dots"])
                        kind = p["dots"][-1]["kind"]
                        tick = _self_dmg(p, tick)
                        for x in p["dots"]:
                            x["left"] -= 1
                        p["dots"] = [x for x in p["dots"] if x["left"] > 0]
                        acts.append({"a": "pd", "i": i, "d": tick, "php": p["cur"], "k": kind})
                        if p["cur"] <= 0:
                            p["alive"] = False
                            p["sumT"] = 0
                            p["mn"] = []
                            continue
                    if rage_tick(p):
                        acts.append({"a": "frz", "i": i})
                    decay(p, rng)
                    _foe = B if B["cur"] > 0 else next((m for m in M if m["cur"] > 0), None)
                    if set_tick(p, t, _foe, rng, [q for q in P if q["alive"]]):
                        acts.append({"a": "sp", "i": i, "n": p["sp"], "php": p["cur"], "hps": [q["cur"] for q in P], "d": p.pop("_sd", 0),
                                     "tg": (_foe or {}).get("id"), "thp": (_foe or {}).get("cur")})
                    if p["stun"] > 0:
                        p["stun"] -= 1
                        acts.append({"a": "ps", "i": i})
                        continue
                    live_m = [m for m in M if m["cur"] > 0]
                    if B["cur"] <= 0 and not live_m:
                        break
                    if B["cur"] <= 0:
                        tgt = rng.choice(live_m)
                    else:
                        tgt = rng.choice(live_m) if live_m and rng.random() < 0.7 else B
                    enemies = ([B] if B["cur"] > 0 else []) + live_m
                    allies = [q for q in P if q["alive"]]
                    ab = auto_buff(p, allies)
                    if ab:
                        p["cds"][ab[0]] = ab[1]["cd"]
                        a_b, _ = cast(rng, p, ab[1], ab[2], allies, enemies, tgt)
                        a_b.update({"a": "p", "i": i, "sk": 1, "bs": 1, "h": [], "tg": tgt["id"], "thp": tgt["cur"], "php": p["cur"]})
                        acts.append(a_b)
                    ch = choose_skill(p, allies, enemies, tgt)
                    sums = choose_all_summons(p)
                    if p.get("hid", 0) > 0:
                        p["hid"] = 0  # gölgedeki kahraman saldırınca görünür olur
                        p["_unhid"] = 1
                    fresh = False
                    if sums and (t == 1 or (ch and "mn" in ch[1])):
                        k0, d0, lv0 = sums[0]
                        p["cds"][k0] = d0["cd"]
                        a, tot = cast(rng, p, d0, lv0, allies, enemies, tgt)
                        for si_, sd_, slv_ in sums[1:]:
                            p["cds"][si_] = sd_["cd"]
                            cast(rng, p, sd_, slv_, allies, enemies, tgt)
                        if len(sums) > 1:
                            a["mns"] = [sd_["mn"]["k"] for _, sd_, _ in sums]
                        a.update({"a": "p", "i": i, "sk": 1})
                        if "h" not in a:
                            a["h"] = []
                            a["tg"] = tgt["id"]
                            a["thp"] = tgt["cur"]
                    elif ch:
                        k_, d, lv = ch
                        p["cds"][k_] = d["cd"]
                        a, tot = cast(rng, p, d, lv, allies, enemies, tgt)
                        a.update({"a": "p", "i": i, "sk": 1})
                        fresh = "summon" in d
                        if "h" not in a:
                            a["h"] = []
                            a["tg"] = tgt["id"]
                            a["thp"] = tgt["cur"]
                    else:
                        h = basic(rng, p, tgt)
                        a = {"a": "p", "i": i, "tg": tgt["id"], "h": [h], "thp": tgt["cur"], "php": p["cur"]}
                    if (p.get("sumT", 0) > 0 and not fresh) or p.get("mn"):
                        cand = [e for e in enemies if e["cur"] > 0]
                        if cand:
                            st_ = tgt if tgt["cur"] > 0 else rng.choice(cand)
                            a["sm"] = summon_hit(rng, p, st_, spirit=not fresh)
                        if p.get("sumT", 0) > 0 and not fresh:
                            p["sumT"] -= 1
                    if p.pop("_unhid", 0):
                        a["uh"] = 1
                    if p["c"] in ("ruhban", "fedai"):  # izlemede çağrılan yaratıklar ve Gölge Klonu görünsün: [tür, can, azami can]
                        a["ml"] = [[m["k"], round(m["cur"]), round(m["hp"])] for m in p.get("mn", ()) if m["cur"] > 0]
                    acts.append(a)
            if done():
                turns.append({"t": t, "s": si, "ml": 0, "acts": acts})
                cleared = True
                break
            mult = 1.0
            if enrage and st_t > enrage:
                mult = 1 + 0.25 * (st_t - enrage)
            rfl = []

            def strike(j, atk_mul, src, ign_guard=False):
                q = P[j]
                if src.get("_dt") != t:
                    src["_dt"] = t
                    for tk, v in (("wkT", "wk"), ("vuT", "vu")):
                        if src.get(tk, 0) > 0:
                            src[tk] -= 1
                            if src[tk] <= 0:
                                src[v] = 0
                d = _hit(rng, src["atk"] * atk_mul * mult * _wk(src), q["def"])
                if rng.random() * 100 < src.get("crit", 8):
                    d *= 1.5
                q["tank"] = q.get("tank", 0) + d
                d, bl, ab = take(rng, q, d, can_block=not ign_guard)
                if q["cur"] <= 0:
                    q["alive"] = False
                    q["sumT"] = 0
                    q["mn"] = []
                if q["thT"] > 0 and q["th"] > 0 and d > 0:
                    rf = round((d + ab) * q["th"])
                    src["cur"] = max(0, src["cur"] - rf)
                    rfl.append([src["id"], rf, src["cur"]])
                return [j, d, bl, q["cur"], ab]

            def pick_tank(al):
                for role, prob in (("muhafiz", 0.65), ("binici", 0.58), ("mistik", 0.50)):
                    front = [j for j in al if P[j]["c"] == role]
                    if front:
                        return rng.choice(front) if rng.random() < prob else rng.choice(al)
                return rng.choice(al)

            # --- yaratıklar ---
            for m in M:
                if m["cur"] <= 0 or not alive():
                    continue
                if m["stun"] > 0:
                    m["stun"] -= 1
                    acts.append({"a": "m", "id": m["id"], "st": 1})
                    continue
                acts.append({"a": "m", "id": m["id"], "x": strike(pick_tank(alive()) if rng.random() < 0.5 else rng.choice(alive()), 1.0, m)})
            # --- boss / mini boss ---
            al = alive()
            B["stun_im"] = max(0, B["stun_im"] - 1)
            if B["shT"] > 0:
                B["shT"] -= 1
                if B["shT"] <= 0:
                    B["sh"] = 0
            if al and B["cur"] > 0:
                act = {"a": "b"}
                if B["stun"] > 0:
                    B["stun"] -= 1
                    act["k"] = "stun"
                    act["x"] = []
                else:
                    if enrage and st_t == enrage + 1:
                        act["en"] = 1
                    ab = B.get("ab") or []
                    if st_t % se == 0 and ab:
                        k = ab[(st_t // se - 1) % len(ab)]
                        live_n = len([m for m in M if m["cur"] > 0])
                        if k == "cagir" and (not mo or live_n >= st.get("summon_n", 2)):
                            k = "ates"
                        if k == "kalkan" and B["sh"] > 0:
                            k = "buz"
                        act["k"] = k
                        x = []
                        if k == "kaya":
                            x = [strike(j, 1.45, B) for j in rng.sample(al, min(len(al), st.get("rocks", 2)))]
                        elif k == "cagir":
                            pool[0] += st.get("summon_n", 2) - live_n
                            act["sp"] = spawn(st.get("summon_n", 2))
                        elif k == "nefes":
                            x = [strike(j, 0.8, B) for j in al]
                            for j in al:
                                if P[j]["alive"]:
                                    _add_dot(P[j], max(1, round(B["atk"] * 0.12 * mult)), 2, "burn", raw=True)
                        elif k == "zehir":
                            x = [strike(j, 0.6, B) for j in al]
                            for j in al:
                                if P[j]["alive"]:
                                    _add_dot(P[j], max(1, round(B["atk"] * 0.14 * mult)), 3, "poison", raw=True)
                        elif k == "sarsinti":
                            x = [strike(j, 0.6, B, True) for j in al]
                        elif k == "ezme":
                            x = [strike(max(al, key=lambda z: P[z]["dealt"]), 2.6, B)]
                        elif k == "ates":
                            j = rng.choice(al)
                            x = [strike(j, 2.0, B)]
                            if P[j]["alive"]:
                                _add_dot(P[j], max(1, round(B["atk"] * 0.25 * mult)), 3, "burn", raw=True)
                        elif k == "buz":
                            tg = rng.sample(al, min(len(al), 2 if len(al) >= 3 else 1))
                            x = [strike(j, 1.25, B) for j in tg]
                            fz = []
                            for j in tg:
                                if P[j]["alive"]:
                                    P[j]["stun"] = max(P[j]["stun"], 1)
                                    fz.append(j)
                            act["fz"] = fz
                        elif k == "yildirim":
                            tg = rng.sample(al, min(len(al), 4))
                            x = [strike(j, 1.15 - 0.12 * n_, B) for n_, j in enumerate(tg)]
                        elif k == "meteor":
                            x = [strike(j, 1.0, B, True) for j in al]
                        elif k == "kan":
                            j = max(al, key=lambda z: P[z]["cur"] / P[z]["hp"])
                            x = [strike(j, 1.7, B)]
                            hl = round(x[0][1] * 0.6)
                            B["cur"] = min(B["hp"], B["cur"] + hl)
                            act["bh"] = [hl, B["cur"]]
                        elif k == "lanet":
                            x = [strike(j, 0.3, B, True) for j in al]
                            for j in al:
                                if P[j]["alive"]:
                                    _add_dot(P[j], max(1, round(B["atk"] * 0.2 * mult)), 4, "curse", raw=True)
                        elif k == "kukreme":
                            for j in al:
                                P[j]["sh"] = P[j]["shT"] = 0
                                P[j]["dr"] = P[j]["drT"] = 0
                            x = [strike(j, 0.55, B) for j in al]
                        elif k == "kalkan":
                            B["sh"] = round(B["hp"] * 0.08)
                            B["shT"] = 3
                            act["bs"] = B["sh"]
                        act["x"] = x
                    else:
                        act["k"] = "hit"
                        act["x"] = [strike(pick_tank(al), 1.0, B)]
                if rfl:
                    act["rf"] = rfl
                acts.append(act)
            elif rfl:
                acts.append({"a": "b", "k": "hit", "x": [], "rf": rfl})
            M = [m for m in M if m["cur"] > 0]
            ml = pool[0] + len(M)
            turns.append({"t": t, "s": si, "ml": ml, "acts": acts})
            if done():
                cleared = True
                break
            if not alive_all():
                break
        if not cleared:
            break
        if si == len(stages) - 1:
            win = True
            break
        # --- aşama arası dinlenme ---
        hl = []
        for p in P:
            if p["alive"]:
                amt = round(p["hp"] * rest)
                p["cur"] = min(p["hp"], p["cur"] + amt)
                p["dots"] = []
                hl.append([p["i"], amt, p["cur"]])
        turns[-1]["acts"].append({"a": "r", "hl": hl})
    out_p = [{"n": p["n"], "c": p["c"], "sk": p.get("sk", ""), "kn": p.get("kn", ""), "wp": int(p.get("wp", 0) or 0), "au": int(p.get("au", 0) or 0), "l": p["l"], "hp": p["hp"], "dealt": p["dealt"], "tank": round(p.get("tank", 0)), "heal": round(p.get("healed", 0)), "alive": p["alive"], "skl": [[a, b] for a, b in p["skl"]], "tt": p.get("tt", ""), "pt": p.get("pt", "")} for p in P]
    # Toplam katkı = hasar + savunma (karşılanan hasar) + iyileştirme; kt = tüm katkının yüzde kaçı bu oyuncunun
    tot_k = sum(x["dealt"] + x["tank"] + x["heal"] for x in out_p) or 1
    for x in out_p:
        x["kt"] = round(100 * (x["dealt"] + x["tank"] + x["heal"]) / tot_k, 1)
    last = stages[-1]
    fb = last["boss"]
    return {
        "players": out_p,
        "stages": st_out,
        "reached": reached + 1,
        "boss": {"key": fb["key"], "name": fb["name"], "lv": fb["lv"], "hp": fb["hp"], "end": B["cur"] if reached == len(stages) - 1 else fb["hp"]},
        "minion": {"key": last["mob"]["key"], "name": last["mob"]["name"], "hp": last["mob"]["hp"]} if last.get("mob") else None,
        "turns": turns,
        "win": win,
        "nt": t,
    }


def summon_hit(rng, u, e, spirit=True):
    """Işık Savaşçısı + çağrılan yaratıkların darbesi: [hedef, toplam hasar, kalan can]."""
    tot = 0
    if spirit and u.get("sumT", 0) > 0:
        x = _hit(rng, u["atk"] * (1 + u["bfA"]) * u.get("sumM", 0) * (1 + (u.get("sumP", 0) or 0) / 100), e["def"] * 0.8)
        if rng.random() * 100 < u["crit"]:
            x *= 1 + u["cd"] / 100
        x, _ = _absorb(e, x)
        tot += round(x)
        e["cur"] = max(0, e["cur"] - round(x))
    mt = 0
    for m in list(u.get("mn", ())):
        if m["cur"] <= 0 or e["cur"] <= 0:
            continue
        if m["atk"] <= 0:  # Işık Savaşçısı saldırmaz, yalnızca hasar üstlenir
            if m["t"] < 99:
                m["t"] -= 1
            continue
        for _ in range(1):  # tur tabanlı: her yaratık turda bir kez vurur
            x = _hit(rng, m["atk"] * (1 + u["bfA"]) * (1 + (u.get("pkM", 0) or 0)) * u.get("spD", 1), _pen(u, e["def"]) * 0.85)
            if rng.random() * 100 < u["crit"] + u["bfC"] - (e.get("critRes", 0) or 0):
                x *= 1 + u["cd"] / 100
            x, _ = _absorb(e, x)
            x = round(x)
            e["cur"] = max(0, e["cur"] - x)
            tot += x
            mt += x
        if m["slot"] == "ruh" or m["t"] < 99:
            m["t"] -= 1
    ls = (u.get("ls") or 0) + (RUH_LS if u.get("noatk") else 0)
    if mt and ls and u["cur"] > 0:  # Ruh Bağı + can çalma: yaratık hasarının bir kısmı sahibine can olarak döner
        lh = round(mt * ls / 100)
        u["healed"] = u.get("healed", 0) + max(0, min(lh, u["hp"] - u["cur"]))
        u["cur"] = min(u["hp"], u["cur"] + lh)
    u["mn"] = [m for m in u.get("mn", ()) if m["cur"] > 0 and m["t"] > 0]
    u["dealt"] += tot
    return [e["id"], tot, e["cur"]]


def player_from_meta(m):
    out = {"n": m.get("n", "?"), "c": m.get("c", "muhafiz"), "sk": m.get("sk", ""), "l": int(m.get("l", 1)),
           "hp": max(50, int(m.get("hp", 100))), "atk": max(5, int(m.get("atk", 10))), "def": int(m.get("def", 0)),
           "crit": min(60, float(m.get("crit", 5))), "block": min(50, float(m.get("block", 3))),
           "dodge": min(25, float(m.get("dg", 0) or 0)), "pen": min(40, float(m.get("pn", 0) or 0)), "red": min(25, float(m.get("rd", 0) or 0)),
           "mdmg": max(0.0, float(m.get("md", 0) or 0)), "pdmg": max(0.0, float(m.get("pd", 0) or 0)), "mcrit": min(30, float(m.get("mc", 0) or 0)), "healP": min(50, float(m.get("hl", 0) or 0)), "aspd": 0, "regen": min(3, float(m.get("rg", 0) or 0)),
           "cdr": 0, "critRes": min(30, float(m.get("kr", 0) or 0)), "ccres": 0, "sumP": 0, "sumH": 0,   # Sersemletme Direnci ve Ruh (Çağrı Gücü/Canı) kaldırıldı
          
           "cd": int(m.get("cd", 60) or 60), "ls": int(m.get("ls", 0) or 0), "tt": m.get("tt", ""), "kn": m.get("kn", ""), "wp": int(m.get("wp", 0) or 0), "au": int(m.get("au", 0) or 0), "pt": m.get("pt", ""),
           "sp": m.get("sp", "") if m.get("sp", "") in SET_PAS else "",
           "pb": m.get("pb") if isinstance(m.get("pb"), list) else None, "petP": min(60.0, float(m.get("pp", 0) or 0)), "petS": min(60.0, float(m.get("ps", 0) or 0))}
    if m.get("sk3"):
        out["skl"] = m["sk3"]
    if isinstance(m.get("mh"), dict):
        out["mh"] = m["mh"]
    return out


# ---------------- içerik tanımları ----------------
MOB_NAME = {"haydut": "Yol Haydudu", "domuz": "Yaban Domuzu", "kurt": "Boz Kurt", "tazi": "Kara Tazı", "orumcek": "Gölge Örümcek",
            "buzkurdu": "Buz Kurdu", "kartal": "Dağ Kartalı", "golem": "Taş Golem", "sovalye": "Lanetli Şövalye", "iblis": "Kızıl İblis",
            "akrep": "Kum Akrebi", "mumya": "Mumya Muhafız", "kertenkele": "Kertenkele Savaşçı", "bocek": "Zehir Böceği",
            "cehennemkurdu": "Cehennem Kurdu", "gokmuhafiz": "Gök Muhafızı", "ork": "Ork Akıncısı", "trol": "Orman Trolü", "kurtadam": "Kurtadam"}
MINI_NAME = {"ork": "Ork Savaş Beyi", "kurtadam": "Kurtadam Reisi", "trol": "Yaşlı Trol", "gulyabani": "Gulyabani", "golem": "Kadim Golem",
             "dagdevi": "Dağ Devi", "sovalye": "Ölüm Şövalyesi", "iblis": "İblis Komutanı", "mumya": "Mumya Rahip", "cin": "Çöl Cini",
             "lavelem": "Lav Elementali", "cehennemkurdu": "Cehennem Alfası", "akrep": "Dev Akrep", "kertenkele": "Kertenkele Şefi",
             "bocek": "Böcek Kraliçesi", "kartal": "Fırtına Kartalı", "gokmuhafiz": "Gök Komutanı", "tepegoz": "Genç Tepegöz",
             "albasti": "Cadı Çırağı", "karabas": "Haydut Yüzbaşısı", "hidra": "Hidra Yavrusu", "orumcek": "Örümcek Ana", "buzkurdu": "Ayaz Alfası"}
MINI_AB = ["ates", "buz", "kaya", "yildirim", "zehir", "kukreme", "kan", "lanet", "sarsinti", "kalkan", "meteor"]

DUNGEONS = [
    {"id": "dg10", "k": 1.0, "lv": 10, "name": "Haydut İni", "zone": "ova", "boss": "karabas", "bname": "Haydut Reisi Karabaş", "min": "haydut", "mname": "Yol Haydudu",
     "mobs": ["haydut", "domuz", "kurt", "haydut"], "minis": ["ork", "kurtadam", "trol", "gulyabani"], "ab": ["ates", "cagir", "buz", "kaya", "ezme", "kukreme"]},
    {"id": "dg20", "k": 1.0, "lv": 20, "name": "Cadı Ormanı", "zone": "orman", "boss": "albasti", "bname": "Cadı Albastı", "min": "orumcek", "mname": "Gölge Örümcek",
     "mobs": ["orumcek", "kurt", "tazi", "orumcek"], "minis": ["gulyabani", "trol", "kurtadam", "orumcek"], "ab": ["lanet", "buz", "cagir", "ates", "zehir", "kan"]},
    {"id": "dg30", "k": 1.0, "lv": 30, "name": "Buz Mağarası", "zone": "dag", "boss": "akejder", "bname": "Ak Ejder", "min": "buzkurdu", "mname": "Buz Kurdu",
     "mobs": ["buzkurdu", "kartal", "golem", "buzkurdu"], "minis": ["buzkurdu", "golem", "dagdevi", "kartal"], "ab": ["buz", "nefes", "cagir", "yildirim", "ezme", "kalkan"]},
    {"id": "dg40", "k": 1.0, "lv": 40, "name": "Kül Kalesi Zindanı", "zone": "kale", "boss": "kizilcan", "bname": "Ateş Lordu Kızılcan", "min": "sovalye", "mname": "Lanetli Şövalye",
     "mobs": ["sovalye", "iblis", "haydut", "sovalye"], "minis": ["sovalye", "iblis", "golem", "lavelem"], "ab": ["ates", "meteor", "cagir", "buz", "nefes", "kukreme"]},
    {"id": "dg50", "k": 1.0, "lv": 50, "name": "Şahmaran Tapınağı", "zone": "col", "boss": "sahmaran", "bname": "Yılanlar Kraliçesi Şahmaran", "min": "akrep", "mname": "Kum Akrebi",
     "mobs": ["akrep", "mumya", "kertenkele", "akrep"], "minis": ["akrep", "mumya", "cin", "kertenkele"], "ab": ["zehir", "buz", "cagir", "kan", "ates", "lanet"]},
    {"id": "dg60", "k": 1.0, "lv": 60, "name": "Hidra Bataklığı", "zone": "bataklik", "boss": "hidra", "bname": "Yedi Başlı Hidra", "min": "kertenkele", "mname": "Kertenkele Savaşçı",
     "mobs": ["kertenkele", "bocek", "orumcek", "kertenkele"], "minis": ["kertenkele", "bocek", "trol", "hidra"], "ab": ["zehir", "ates", "cagir", "buz", "kaya", "kan", "meteor"]},
    {"id": "dg70", "k": 1.0, "lv": 70, "name": "Erlik'in Tahtı", "zone": "lav", "boss": "erlik", "bname": "Yeraltı Hükümdarı Erlik Han", "min": "iblis", "mname": "Kızıl İblis",
     "mobs": ["iblis", "cehennemkurdu", "sovalye", "iblis"], "minis": ["iblis", "cehennemkurdu", "lavelem", "sovalye"], "ab": ["lanet", "ates", "cagir", "meteor", "buz", "sarsinti", "kan"]},
    {"id": "dg80", "k": 1.0, "lv": 80, "name": "Gök Tapınağı", "zone": "gok", "boss": "aybars", "bname": "Kadim Gök Ejderi Aybars", "min": "gokmuhafiz", "mname": "Gök Muhafızı",
     "mobs": ["gokmuhafiz", "kartal", "golem", "gokmuhafiz"], "minis": ["gokmuhafiz", "kartal", "dagdevi", "cin"], "ab": ["yildirim", "buz", "cagir", "meteor", "ates", "nefes", "kukreme", "ezme"]},
]
DG = {d["id"]: d for d in DUNGEONS}

RAIDS = [
    {"tier": 1, "k": 1.0, "glv": 1, "lv": 20, "name": "Tepegöz", "boss": "tepegoz", "min": "trol", "mname": "Orman Trolü", "zone": "orman",
     "mobs": ["trol", "kurt", "orumcek", "kurtadam", "tazi"], "minis": ["trol", "kurtadam", "gulyabani", "ork", "orumcek", "golem", "albasti", "karabas", "tepegoz"],
     "ab": ["kaya", "buz", "cagir", "ates", "sarsinti", "kukreme", "ezme"]},
    {"tier": 2, "k": 1.0, "glv": 3, "lv": 40, "name": "Dağ Devi Hükümdarı", "boss": "dagdevi", "min": "golem", "mname": "Taş Golem", "zone": "dag",
     "mobs": ["golem", "buzkurdu", "kartal", "ork", "kurtadam"], "minis": ["golem", "buzkurdu", "kartal", "trol", "ork", "kurtadam", "dagdevi", "sovalye", "gulyabani"],
     "ab": ["kaya", "sarsinti", "buz", "cagir", "ates", "kalkan", "ezme"]},
    {"tier": 3, "k": 1.0, "glv": 5, "lv": 50, "name": "Lav Titanı", "boss": "lavelem", "min": "cehennemkurdu", "mname": "Cehennem Kurdu", "zone": "lav",
     "mobs": ["cehennemkurdu", "iblis", "sovalye", "golem", "iblis"], "minis": ["cehennemkurdu", "iblis", "sovalye", "golem", "lavelem", "trol", "ork", "kurtadam", "dagdevi"],
     "ab": ["meteor", "ates", "cagir", "buz", "nefes", "kaya", "ezme"]},
    {"tier": 4, "k": 1.0, "glv": 7, "lv": 60, "name": "Çöl Cinleri Sultanı", "boss": "cin", "min": "mumya", "mname": "Mumya Muhafız", "zone": "col",
     "mobs": ["mumya", "akrep", "kertenkele", "bocek", "akrep"], "minis": ["mumya", "akrep", "kertenkele", "bocek", "cin", "golem", "sovalye", "iblis", "lavelem"],
     "ab": ["lanet", "buz", "cagir", "zehir", "ates", "kan", "yildirim", "ezme"]},
    {"tier": 5, "k": 1.0, "glv": 9, "lv": 80, "name": "Kara Hidra Ana", "boss": "hidra", "min": "bocek", "mname": "Zehir Böceği", "zone": "bataklik",
     "mobs": ["bocek", "kertenkele", "orumcek", "gokmuhafiz", "iblis"], "minis": ["bocek", "kertenkele", "orumcek", "gokmuhafiz", "iblis", "cehennemkurdu", "cin", "lavelem", "hidra"],
     "ab": ["zehir", "ates", "cagir", "buz", "meteor", "kan", "lanet", "kukreme", "ezme"]},
]
RAID = {r["tier"]: r for r in RAIDS}

WBS = [
    {"key": "wb", "name": "Kızıl Taç Kralı", "min": "iblis", "mname": "Taç Muhafızı", "ab": ["ates", "kaya", "cagir", "buz", "kan", "meteor", "ezme"], "bg": "wb"},
    {"key": "wb_buz", "name": "Buz Ejderi Ayazhan", "min": "buzkurdu", "mname": "Ayaz Kurdu", "ab": ["buz", "nefes", "cagir", "yildirim", "buz", "kalkan", "sarsinti"], "bg": "dag"},
    {"key": "wb_kurt", "name": "Kurt Han Börühan", "min": "kurtadam", "mname": "Börü Akıncısı", "ab": ["kukreme", "cagir", "ates", "buz", "kan", "ezme", "sarsinti"], "bg": "orman"},
    {"key": "wb_kartal", "name": "Fırtına Kartalı Tuğrul", "min": "kartal", "mname": "Fırtına Yavrusu", "ab": ["yildirim", "cagir", "buz", "ates", "meteor", "kaya"], "bg": "gok"},
    {"key": "wb_alaz", "name": "Lav Devi Alaz", "min": "cehennemkurdu", "mname": "Kor Tazısı", "ab": ["meteor", "ates", "cagir", "buz", "lanet", "sarsinti", "nefes"], "bg": "lav"},
]
WBK = {b["key"]: b for b in WBS}
WB = WBS[0]

# Zorluk ayarları (oyuncu gücü testleriyle ayarlandı — Grup Zindanı zorluğu ~%47.5 artırıldı: +%25 Can, +%18 Saldırı)
# Düşman gücü, o seviyedeki iyi ekipmanlı bir kahramanın ortalama değerlerine (ref) göre hesaplanır;
# böylece zorluk seviye ile orantılı artar. hp: kahraman saldırısının katı, atk: kahraman canının yüzdesi.
DG_TUNE = {"mob_hp": 4.5, "mob_atk": 0.057, "mini_hp": 37.5, "mini_atk": 0.106, "boss_hp": 94.0, "boss_atk": 0.130}
RAID_TUNE = {"mob_hp": 4.8, "mob_atk": 0.074, "mini_hp": 62.0, "mini_atk": 0.15, "boss_hp": 240.0, "boss_atk": 0.19}

# Grup zindanı dizilim sırası (önden arkaya): Tank -> Berserker -> Şifacı -> DPS
DG_ROLE_RANK = {"muhafiz": 0, "binici": 1, "mistik": 2, "akinci": 3, "buyucu": 3, "fedai": 3, "ruhban": 3}


def dg_role_rank(cls):
    return DG_ROLE_RANK.get(cls, 3)


def ref_hero(L):
    return {"hp": 520 + 172 * L, "atk": 95 + 27.5 * L, "def": 55 + 12.5 * L}


def _foe(L, hp_k, atk_k):
    r = ref_hero(L)
    lv = 0.88 + 0.006 * min(L, 20)
    hp_k, atk_k = hp_k * lv, atk_k * lv
    return {"hp": round(r["atk"] * hp_k), "atk": round(r["hp"] * atk_k * (200 + r["def"]) / 200), "def": round(4 + L * 2.4)}


def _mk_stages(c, L, nst, rng, T, active, mobs_tot=(10, 20)):
    out = []
    for s in range(1, nst):
        g = 1 + 0.05 * (s - 1)  # her aşama biraz daha zor
        mk = c["mobs"][(s - 1) % len(c["mobs"])]
        nk = c["minis"][(s - 1) % len(c["minis"])]
        f = _foe(L, T["mob_hp"] * g, T["mob_atk"] * g)
        mob = {"key": mk, "name": MOB_NAME.get(mk, mk), **f}
        abs_ = rng.sample(MINI_AB, 3)
        if "ates" not in abs_ and "buz" not in abs_:
            abs_[0] = rng.choice(["ates", "buz"])
        f = _foe(L, T["mini_hp"] * g, T["mini_atk"] * g)
        mini = {"key": nk, "name": MINI_NAME.get(nk, MOB_NAME.get(nk, nk)), "lv": L, **f, "def": round(f["def"] * 1.15), "crit": 10, "ab": abs_}
        out.append({"kind": "wave", "boss": mini, "mob": mob, "total": rng.randint(*mobs_tot), "active": active, "special_every": 3, "enrage": 16, "rocks": 2})
    f = _foe(L, T["mob_hp"] * 1.2, T["mob_atk"] * 1.1)
    mob = {"key": c["min"], "name": c["mname"], **f}
    f = _foe(L, T["boss_hp"], T["boss_atk"])
    boss = {"key": c["boss"], "name": c.get("bname", c["name"]), "lv": L, **f, "def": round(f["def"] * 1.3), "crit": 12, "ab": c["ab"]}
    out.append({"kind": "boss", "boss": boss, "mob": mob, "total": 0, "active": active, "summon_n": 2 if active <= 4 else 4, "special_every": 2, "enrage": 18, "rocks": 3})
    return out


def dungeon_fight(d, players, seed=None):
    rng = random.Random(repr(seed) + "st" if seed is not None else None)
    stages = _mk_stages(d, d["lv"], 5, rng, DG_TUNE, 4)
    return run(players, stages, stage_turns=26, seed=seed, rest=0.15)


def raid_fight(r, players, seed=None):
    rng = random.Random(repr(seed) + "st" if seed is not None else None)
    stages = _mk_stages(r, r["lv"], 10, rng, RAID_TUNE, 6)
    for st in stages:
        st["rocks"] = 4
    return run(players, stages, stage_turns=28, seed=seed, rest=0.12)


def wb_fight(players, gen, seed=None, wb=None):
    WB = wb or WBS[0]
    n = len(players)
    L = min(85, round(0.4 * sum(p["l"] for p in players) / n + 0.6 * max(p["l"] for p in players)) + 4)
    eb = enemy_base(L)
    # Dünya bossu pratikte yenilmez (can x100): tüm kahramanlar düşene kadar savaş sürer.
    hp = round((sum(p["atk"] for p in players) * 60 + eb["hp"] * 20) * 100)
    # Verdiği hasar katılan kahramanların gücüne ve sayısına göre artar.
    avg_hp = sum(p["hp"] for p in players) / n
    avg_def = sum(p["def"] for p in players) / n
    atk = max(eb["atk"] * 1.9, avg_hp * 0.16 * (200 + avg_def) / 200) * (1 + 0.05 * (n - 1))
    boss = {"key": WB["key"], "name": WB["name"], "lv": L, "hp": hp, "atk": round(atk), "def": round(eb["def"] * 1.2), "crit": 10, "ab": WB["ab"]}
    mb = enemy_base(max(1, L - 4))
    minion = {"key": WB["min"], "name": WB["mname"], "hp": round(max(mb["hp"] * 1.2, avg_hp * 0.6)), "atk": round(atk * 0.35), "def": round(mb["def"])}
    st = {"kind": "boss", "boss": boss, "mob": minion, "total": 0, "active": min(6, 2 + n // 6), "summon_n": min(6, 2 + n // 6),
          "special_every": 2, "enrage": 14, "rocks": min(6, max(2, n // 2 + 1))}
    return run(players, [st], stage_turns=60, seed=seed)
