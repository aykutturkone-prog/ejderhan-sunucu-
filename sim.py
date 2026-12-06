"""Ejderhan — sunucu taraflı grup savaşı motoru (dünya bossu, grup zindanı, lonca raidi).

Çıktı, istemcinin savaş kaydını adım adım oynatabileceği kompakt bir JSON'dur.
"""
import math
import random

SKILL = {"muhafiz": "Kalkan Darbesi", "akinci": "Ok Yağmuru", "buyucu": "Ateş Topu", "mistik": "Ruh Şifası"}
ABIL_NAME = {"kaya": "Kaya Fırlatma", "cagir": "Yardımcı Çağırma", "nefes": "Ateş Nefesi", "ezme": "Ezici Darbe", "sarsinti": "Yer Sarsıntısı", "zehir": "Zehir Bulutu"}


def enemy_base(L):
    q = L * L if L <= 40 else 1600 + (L - 40) * 80
    return {"hp": 80 + L * 38 + q * 1.6, "atk": 10 + L * 6 + q * 0.12, "def": 4 + L * 2.4}


def _hit(rng, atk, df, ignore=False):
    return atk * rng.uniform(0.9, 1.1) * (1 if ignore else 200 / (200 + max(0, df)))


def run(players, boss, *, max_turns=40, enrage=None, special_every=3, rocks=3, summon_n=2, minion=None, seed=None):
    """players: [{n,c,sk,l,hp,atk,def,crit,block,cd,ls}]  boss: {key,name,lv,hp,atk,def,crit,ab:[...]}"""
    rng = random.Random(seed)
    P = []
    for p in players:
        P.append({**p, "cur": p["hp"], "guard": False, "dealt": 0, "alive": True})
    B = {**boss, "cur": boss["hp"]}
    M = []  # yardımcılar
    mid = [0]
    turns = []
    win = False
    t = 0
    alive = lambda: [i for i, p in enumerate(P) if p["alive"]]
    for t in range(1, max_turns + 1):
        acts = []
        # --- oyuncular ---
        for i, p in enumerate(P):
            if not p["alive"] or B["cur"] <= 0:
                continue
            live_m = [m for m in M if m["cur"] > 0]
            tgt = rng.choice(live_m) if live_m and rng.random() < 0.65 else None
            tdef = tgt["def"] if tgt else B["def"]
            skill = (t + i) % 3 == 0
            hits = []
            heal = None
            c = p["c"]
            crit = lambda d: (d * (1 + p["cd"] / 100), 1) if rng.random() * 100 < p["crit"] else (d, 0)
            if skill and c == "akinci":
                for _ in range(3):
                    d, k = crit(_hit(rng, p["atk"] * 0.75, tdef))
                    hits.append([round(d), k])
            elif skill and c == "buyucu":
                d, k = crit(_hit(rng, p["atk"] * 2.3, 0, True))
                hits.append([round(d), k])
            elif skill and c == "muhafiz":
                hits.append([round(_hit(rng, p["atk"] * 1.7, tdef)), 0])
                p["guard"] = True
            elif skill and c == "mistik":
                hits.append([round(_hit(rng, p["atk"] * 1.3, tdef)), 0])
                al = alive()
                j = min(al, key=lambda x: P[x]["cur"] / P[x]["hp"])
                amt = round(p["hp"] * 0.2)
                P[j]["cur"] = min(P[j]["hp"], P[j]["cur"] + amt)
                heal = [j, amt, P[j]["cur"]]
            else:
                d, k = crit(_hit(rng, p["atk"], tdef))
                hits.append([round(d), k])
            tot = sum(h[0] for h in hits)
            p["dealt"] += tot
            if p.get("ls"):
                p["cur"] = min(p["hp"], p["cur"] + round(tot * p["ls"] / 100))
            if tgt:
                tgt["cur"] = max(0, tgt["cur"] - tot)
                thp = tgt["cur"]
            else:
                B["cur"] = max(0, B["cur"] - tot)
                thp = B["cur"]
            a = {"a": "p", "i": i, "tg": tgt["id"] if tgt else "b", "h": hits, "thp": thp, "php": p["cur"]}
            if skill:
                a["sk"] = 1
            if heal:
                a["hl"] = heal
            acts.append(a)
        if B["cur"] <= 0:
            win = True
            turns.append({"t": t, "acts": acts})
            break
        mult = 1.0
        if enrage and t > enrage:
            mult = 1 + 0.22 * (t - enrage)

        def strike(j, atk_mul, ign_guard=False):
            q = P[j]
            d = _hit(rng, B["atk"] * atk_mul * mult, q["def"])
            if rng.random() * 100 < B.get("crit", 8):
                d *= 1.5
            bl = 0
            if q["guard"] and not ign_guard:
                d, bl, q["guard"] = 0, 2, False
            elif rng.random() * 100 < q["block"]:
                d, bl = d * 0.3, 1
            d = round(d)
            q["cur"] = max(0, q["cur"] - d)
            if q["cur"] <= 0:
                q["alive"] = False
            return [j, d, bl, q["cur"]]

        # --- yardımcılar ---
        for m in M:
            if m["cur"] <= 0 or not alive():
                continue
            j = rng.choice(alive())
            q = P[j]
            d = _hit(rng, m["atk"] * mult, q["def"])
            bl = 0
            if rng.random() * 100 < q["block"]:
                d, bl = d * 0.3, 1
            d = round(d)
            q["cur"] = max(0, q["cur"] - d)
            if q["cur"] <= 0:
                q["alive"] = False
            acts.append({"a": "m", "id": m["id"], "x": [j, d, bl, q["cur"]]})
        # --- boss ---
        al = alive()
        if al:
            act = {"a": "b"}
            if enrage and t == enrage + 1:
                act["en"] = 1
            if t % special_every == 0 and B.get("ab"):
                k = B["ab"][(t // special_every - 1) % len(B["ab"])]
                if k == "cagir" and len([m for m in M if m["cur"] > 0]) >= summon_n:
                    k = "kaya"
                act["k"] = k
                if k == "kaya":
                    tg = rng.sample(al, min(len(al), rocks))
                    act["x"] = [strike(j, 1.45) for j in tg]
                elif k == "cagir":
                    sp = []
                    for _ in range(summon_n - len([m for m in M if m["cur"] > 0])):
                        mid[0] += 1
                        mm = {"id": mid[0], "hp": minion["hp"], "cur": minion["hp"], "atk": minion["atk"], "def": minion["def"]}
                        M.append(mm)
                        sp.append([mm["id"], mm["hp"]])
                    act["sp"] = sp
                    act["x"] = []
                elif k in ("nefes", "zehir"):
                    act["x"] = [strike(j, 0.8) for j in al]
                elif k == "sarsinti":
                    act["x"] = [strike(j, 0.6, True) for j in al]
                elif k == "ezme":
                    j = max(al, key=lambda x: P[x]["dealt"])
                    act["x"] = [strike(j, 2.6)]
            else:
                tanks = [j for j in al if P[j]["c"] == "muhafiz"]
                j = rng.choice(tanks) if tanks and rng.random() < 0.55 else rng.choice(al)
                act["k"] = "hit"
                act["x"] = [strike(j, 1.0)]
            acts.append(act)
        # ölen yardımcıları temizle (id'ler kayıtta kalır)
        M = [m for m in M if m["cur"] > 0]
        turns.append({"t": t, "acts": acts})
        if not alive():
            break
    out_p = [{"n": p["n"], "c": p["c"], "sk": p.get("sk", ""), "l": p["l"], "hp": p["hp"], "dealt": p["dealt"], "alive": p["alive"]} for p in P]
    return {
        "players": out_p,
        "boss": {"key": B["key"], "name": B["name"], "lv": B["lv"], "hp": B["hp"], "end": B["cur"]},
        "minion": {"key": minion["key"], "name": minion["name"], "hp": minion["hp"]} if minion else None,
        "turns": turns,
        "win": win,
        "nt": t,
    }


def player_from_meta(m):
    return {"n": m.get("n", "?"), "c": m.get("c", "muhafiz"), "sk": m.get("sk", ""), "l": int(m.get("l", 1)),
            "hp": max(50, int(m.get("hp", 100))), "atk": max(5, int(m.get("atk", 10))), "def": int(m.get("def", 0)),
            "crit": min(60, float(m.get("crit", 5))), "block": min(50, float(m.get("block", 3))),
            "cd": int(m.get("cd", 60) or 60), "ls": int(m.get("ls", 0) or 0)}


# ---------------- içerik tanımları ----------------
DUNGEONS = [
    {"id": "dg10", "k": 1.149, "lv": 10, "name": "Haydut İni", "zone": "ova", "boss": "karabas", "bname": "Haydut Reisi Karabaş", "min": "haydut", "mname": "Yol Haydudu", "ab": ["cagir", "kaya", "ezme"]},
    {"id": "dg20", "k": 0.977, "lv": 20, "name": "Cadı Ormanı", "zone": "orman", "boss": "albasti", "bname": "Cadı Albastı", "min": "orumcek", "mname": "Gölge Örümcek", "ab": ["cagir", "zehir", "kaya"]},
    {"id": "dg30", "k": 0.829, "lv": 30, "name": "Buz Mağarası", "zone": "dag", "boss": "akejder", "bname": "Ak Ejder", "min": "buzkurdu", "mname": "Buz Kurdu", "ab": ["nefes", "cagir", "ezme"]},
    {"id": "dg40", "k": 0.741, "lv": 40, "name": "Kül Kalesi Zindanı", "zone": "kale", "boss": "kizilcan", "bname": "Ateş Lordu Kızılcan", "min": "sovalye", "mname": "Lanetli Şövalye", "ab": ["nefes", "cagir", "kaya"]},
    {"id": "dg50", "k": 0.622, "lv": 50, "name": "Şahmaran Tapınağı", "zone": "col", "boss": "sahmaran", "bname": "Yılanlar Kraliçesi Şahmaran", "min": "akrep", "mname": "Kum Akrebi", "ab": ["zehir", "cagir", "ezme"]},
    {"id": "dg60", "k": 0.622, "lv": 60, "name": "Hidra Bataklığı", "zone": "bataklik", "boss": "hidra", "bname": "Yedi Başlı Hidra", "min": "kertenkele", "mname": "Kertenkele Savaşçı", "ab": ["zehir", "kaya", "cagir"]},
    {"id": "dg70", "k": 0.604, "lv": 70, "name": "Erlik'in Tahtı", "zone": "lav", "boss": "erlik", "bname": "Yeraltı Hükümdarı Erlik Han", "min": "iblis", "mname": "Kızıl İblis", "ab": ["nefes", "cagir", "sarsinti"]},
    {"id": "dg80", "k": 0.555, "lv": 80, "name": "Gök Tapınağı", "zone": "gok", "boss": "aybars", "bname": "Kadim Gök Ejderi Aybars", "min": "gokmuhafiz", "mname": "Gök Muhafızı", "ab": ["sarsinti", "cagir", "nefes", "ezme"]},
]
DG = {d["id"]: d for d in DUNGEONS}

RAIDS = [
    {"tier": 1, "k": 0.973, "glv": 1, "lv": 20, "name": "Tepegöz", "boss": "tepegoz", "min": "trol", "mname": "Orman Trolü", "zone": "orman", "ab": ["kaya", "cagir", "sarsinti"]},
    {"tier": 2, "k": 0.71, "glv": 3, "lv": 40, "name": "Dağ Devi Hükümdarı", "boss": "dagdevi", "min": "golem", "mname": "Taş Golem", "zone": "dag", "ab": ["kaya", "sarsinti", "cagir", "ezme"]},
    {"tier": 3, "k": 0.562, "glv": 5, "lv": 50, "name": "Lav Titanı", "boss": "lavelem", "min": "cehennemkurdu", "mname": "Cehennem Kurdu", "zone": "lav", "ab": ["nefes", "cagir", "kaya", "ezme"]},
    {"tier": 4, "k": 0.453, "glv": 7, "lv": 60, "name": "Çöl Cinleri Sultanı", "boss": "cin", "min": "mumya", "mname": "Mumya Muhafız", "zone": "col", "ab": ["zehir", "cagir", "sarsinti", "ezme"]},
    {"tier": 5, "k": 0.467, "glv": 9, "lv": 80, "name": "Kara Hidra Ana", "boss": "hidra", "min": "bocek", "mname": "Zehir Böceği", "zone": "bataklik", "ab": ["zehir", "cagir", "kaya", "nefes", "ezme"]},
]
RAID = {r["tier"]: r for r in RAIDS}

WBS = [
    {"key": "wb", "name": "Kızıl Taç Kralı", "min": "iblis", "mname": "Taç Muhafızı", "ab": ["kaya", "cagir", "nefes", "ezme"], "bg": "wb"},
    {"key": "wb_buz", "name": "Buz Ejderi Ayazhan", "min": "buzkurdu", "mname": "Ayaz Kurdu", "ab": ["nefes", "kaya", "cagir", "sarsinti"], "bg": "dag"},
    {"key": "wb_kurt", "name": "Kurt Han Börühan", "min": "kurtadam", "mname": "Börü Akıncısı", "ab": ["cagir", "ezme", "sarsinti", "zehir"], "bg": "orman"},
    {"key": "wb_kartal", "name": "Fırtına Kartalı Tuğrul", "min": "kartal", "mname": "Fırtına Yavrusu", "ab": ["nefes", "cagir", "kaya", "ezme"], "bg": "gok"},
    {"key": "wb_alaz", "name": "Lav Devi Alaz", "min": "cehennemkurdu", "mname": "Kor Tazısı", "ab": ["kaya", "sarsinti", "nefes", "cagir"], "bg": "lav"},
]
WBK = {b["key"]: b for b in WBS}
WB = WBS[0]


def dungeon_fight(d, players, seed=None):
    L = d["lv"]
    k = d.get("k", 1.0)
    eb = enemy_base(L)
    mb = enemy_base(max(1, L - 2))
    boss = {"key": d["boss"], "name": d["bname"], "lv": L, "hp": round(eb["hp"] * 9.0 * k), "atk": round(eb["atk"] * 1.7 * k), "def": round(eb["def"] * 1.2), "crit": 10, "ab": d["ab"]}
    minion = {"key": d["min"], "name": d["mname"], "hp": round(mb["hp"] * 1.1), "atk": round(mb["atk"] * 0.7), "def": round(mb["def"])}
    return run(players, boss, max_turns=40, enrage=26, special_every=3, rocks=2, summon_n=2, minion=minion, seed=seed)


def raid_fight(r, players, seed=None):
    L = r["lv"]
    n = len(players)
    k = r.get("k", 1.0)
    eb = enemy_base(L)
    mb = enemy_base(max(1, L - 3))
    boss = {"key": r["boss"], "name": r["name"], "lv": L, "hp": round(eb["hp"] * 4.2 * (n + 1.5) * k), "atk": round(eb["atk"] * 2.0 * k), "def": round(eb["def"] * 1.3), "crit": 12, "ab": r["ab"]}
    minion = {"key": r["min"], "name": r["mname"], "hp": round(mb["hp"] * 1.4), "atk": round(mb["atk"] * 0.8), "def": round(mb["def"])}
    return run(players, boss, max_turns=50, enrage=32, special_every=3, rocks=min(5, max(2, n // 2)), summon_n=min(4, 1 + n // 3), minion=minion, seed=seed)


def wb_fight(players, gen, seed=None, wb=None):
    WB = wb or WBS[0]
    n = len(players)
    L = min(85, round(0.4 * sum(p["l"] for p in players) / n + 0.6 * max(p["l"] for p in players)) + 4)
    eb = enemy_base(L)
    # Dünya bossu pratikte yenilmez: tüm kahramanlar düşene kadar savaş sürer.
    hp = round(sum(p["atk"] for p in players) * 60 + eb["hp"] * 20)
    boss = {"key": WB["key"], "name": WB["name"], "lv": L, "hp": hp, "atk": round(eb["atk"] * 1.9), "def": round(eb["def"] * 1.2), "crit": 10, "ab": WB["ab"]}
    mb = enemy_base(max(1, L - 4))
    minion = {"key": WB["min"], "name": WB["mname"], "hp": round(mb["hp"] * 1.2), "atk": round(mb["atk"] * 0.8), "def": round(mb["def"])}
    return run(players, boss, max_turns=60, enrage=14, special_every=3, rocks=min(6, max(2, n // 2 + 1)), summon_n=min(4, 2 + n // 8), minion=minion, seed=seed)


def duel(a, b, seed=None, max_turns=30):
    """İki oyuncu arasında 1v1 düello. a kazanırsa win=True."""
    rng = random.Random(repr(seed))
    X = {**a, "cur": a["hp"], "guard": False}
    Y = {**b, "cur": b["hp"], "guard": False}
    order = [X, Y] if rng.random() < 0.5 else [Y, X]
    t = 0
    for t in range(1, max_turns + 1):
        for P, Q in (order[0], order[1]), (order[1], order[0]):
            if P["cur"] <= 0 or Q["cur"] <= 0:
                continue
            skill = t % 3 == 0
            c = P["c"]
            mul, n, ign = 1.0, 1, False
            if skill:
                mul, n, ign = {"akinci": (0.75, 3, False), "buyucu": (2.3, 1, True), "muhafiz": (1.7, 1, False), "mistik": (1.3, 1, False)}.get(c, (1.0, 1, False))
            tot = 0
            for _ in range(n):
                d = _hit(rng, P["atk"] * mul, Q["def"], ign)
                if rng.random() * 100 < P["crit"]:
                    d *= 1 + P["cd"] / 100
                tot += d
            if skill and c == "muhafiz":
                P["guard"] = True
            if Q["guard"] and not ign:
                tot, Q["guard"] = 0, False
            elif rng.random() * 100 < Q["block"]:
                tot *= 0.3
            tot = round(tot)
            Q["cur"] = max(0, Q["cur"] - tot)
            if P.get("ls"):
                P["cur"] = min(P["hp"], P["cur"] + round(tot * P["ls"] / 100))
            if skill and c == "mistik":
                P["cur"] = min(P["hp"], P["cur"] + round(P["hp"] * 0.2))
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
    return {"win": win, "t": t, "pa": round(fa * 100), "pb": round(fb * 100)}
