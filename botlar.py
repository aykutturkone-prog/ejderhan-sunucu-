"""Ejderhan · yapay oyuncular (botlar)

100 bot gerçek bir oyuncu gibi davranır: günün belli saatlerinde çevrimiçi olur (kasabada görünür), maceraya çıkıp
seviye atlar, ekipman kuşanır, dünya bossuna ve seviyesine uygun grup zindanlarına katılır, bazıları loncalara girer,
ara sıra dünya sohbetinde birbirleriyle kısa ve doğal konuşmalar yapar.

Botlar sunucuda normal hesap olarak durur (rastgele şifre, kimse giriş yapamaz). Bot durumu kv tablosunda "bot:<id>"
anahtarıyla tutulur. Oyuncu kayıtlarına dokunulmaz. BOT_SAYI=0 ortam değişkeni ile tamamen kapatılabilir.
"""
import json
import math
import os
import random
import re
import zlib
import secrets
import sys
import threading
import time
import traceback

import botai

S = None            # sunucu modülü (server.py) — start() ile verilir
BOT_N = int(os.environ.get("BOT_SAYI") or 100)
TICK = int(os.environ.get("BOT_TICK") or 10)   # saniye
# Bot sisteminin durumu (/api/health ve GM paneli bunu gösterir): döngü çalışıyor mu, kaç bot aktif/çevrimiçi, son hata
STAT = {"durum": "başlamadı", "basla": 0, "tur": 0, "son_tur": 0, "toplam": 0, "aktif": 0, "cevrimici": 0, "hedef": 0, "hata": "", "hata_t": 0, "hata_n": 0}


def stat_err(where):
    tb = traceback.format_exc()
    STAT["hata"] = (where + ": " + tb.strip().splitlines()[-1])[:300]
    STAT["hata_t"] = time.time()
    STAT["hata_n"] += 1
    print(tb, flush=True)
TEST_ON = os.environ.get("BOT_TEST") == "1"     # test: tüm botlar çevrimiçi, sohbet sık

# ---------- isimler (Almanca, Portekizce, Vietnamca, Endonezce, Filipince, İngilizce) ----------
NAMES = [
    ("Lukas88", "de"),
    ("FelixBauer", "de"),
    ("JonasKraus", "de"),
    ("maxhoffmann", "de"),
    ("LeonSchulz", "de"),
    ("PaulRichter", "de"),
    ("TimoBeck", "de"),
    ("NinaFischer", "de"),
    ("LenaVogel", "de"),
    ("SvenKoch", "de"),
    ("JoaoPedro7", "pt"),
    ("LucasSilva", "pt"),
    ("MateusCosta", "pt"),
    ("GabrielRocha", "pt"),
    ("RafaFerreira", "pt"),
    ("brunoalves", "pt"),
    ("AnaSouza", "pt"),
    ("CaioMendes", "pt"),
    ("TiagoNunes", "pt"),
    ("PedroLima22", "pt"),
    ("NguyenMinh", "vi"),
    ("TranHuy99", "vi"),
    ("LeThanhDat", "vi"),
    ("PhamDuc", "vi"),
    ("HoangLong", "vi"),
    ("VuQuang", "vi"),
    ("DangKhoa", "vi"),
    ("BuiTuan", "vi"),
    ("DoHai", "vi"),
    ("NgocAnh", "vi"),
    ("BudiSantoso", "id"),
    ("AgusPratama", "id"),
    ("RizkyFajar", "id"),
    ("DimasAdi", "id"),
    ("AndiWijaya", "id"),
    ("EkoSaputra", "id"),
    ("PutriAyu", "id"),
    ("YogaPutra", "id"),
    ("FarhanRizal", "id"),
    ("IndahSari", "id"),
    ("JhunReyes", "ph"),
    ("MarkDelaCruz", "ph"),
    ("JomarSantos", "ph"),
    ("KevinBautista", "ph"),
    ("PaoloGarcia", "ph"),
    ("JericRamos", "ph"),
    ("AngeloCruz", "ph"),
    ("RenzMendoza", "ph"),
    ("JuanMiguel", "ph"),
    ("KyleAquino", "ph"),
    ("OliverHayes", "en"),
    ("JackMorgan", "en"),
    ("HarryCole", "en"),
    ("EthanBrooks", "en"),
    ("LiamCarter", "en"),
    ("NoahReed", "en"),
    ("ChloeBennett", "en"),
    ("DylanWard", "en"),
    ("RyanFoster", "en"),
    ("MasonGray", "en"),
    ("Yeni61", "de"),
    ("Yeni62", "pt"),
    ("Yeni63", "vi"),
    ("Yeni64", "id"),
    ("Yeni65", "ph"),
    ("Yeni66", "en"),
    ("Yeni67", "de"),
    ("Yeni68", "pt"),
    ("Yeni69", "vi"),
    ("Yeni70", "id"),
    ("Yeni71", "ph"),
    ("Yeni72", "en"),
    ("Yeni73", "de"),
    ("Yeni74", "pt"),
    ("Yeni75", "vi"),
    ("Yeni76", "id"),
    ("Yeni77", "ph"),
    ("Yeni78", "en"),
    ("Yeni79", "de"),
    ("Yeni80", "pt"),
    ("Yeni81", "vi"),
    ("Yeni82", "id"),
    ("Yeni83", "ph"),
    ("Yeni84", "en"),
    ("Yeni85", "de"),
    ("Yeni86", "pt"),
    ("Yeni87", "vi"),
    ("Yeni88", "id"),
    ("Yeni89", "ph"),
    ("Yeni90", "en"),
    ("Yeni91", "de"),
    ("Yeni92", "pt"),
    ("Yeni93", "vi"),
    ("Yeni94", "id"),
    ("Yeni95", "ph"),
    ("Yeni96", "en"),
    ("Yeni97", "de"),
    ("Yeni98", "pt"),
    ("Yeni99", "vi"),
    ("Yeni100", "id"),
]
# Bot hesaplarının şifreleri (yalnızca tuz + özet; düz şifreler ayrı bir listede sahibinde)
BOT_PW = {"Lukas88":["a98c4c77e6df22bb3bdfafc3e617a60e","b177b096276a18b0baecd8e0e96eb90f707bd576d10bcd5b5c6a5c5ddbeba68a"],"FelixBauer":["d97fed46ab8b1ee242021693230691c3","059cf816415c1ca9efb49319d1a2721ae02791a61702b8159c46ea5bfb3d59a3"],"JonasKraus":["d972afb0735943b8caea065464f8d609","2b0d5918a55d75f2339227d6b933c0e76ee337d1c6d246b5c8481f3c05b7291e"],"maxhoffmann":["4e742322e2d330bd16c1f7cd3b800678","1c5398190830226345551cab7b656f5e3fd723bf8155f3f47e45fa6d87f84452"],"LeonSchulz":["56673c6f96580dd9fefc784049fa98ad","91f5a0cc2dcc143b4a1e3a7a8283cd80a0200a723edd083320193472eb5ec04d"],"PaulRichter":["288d589e7f222aa34421aba8c7bd6653","9410fe0d98dce805a8a1fcdce05a33bd0fd2349153cd3414cc9cf4a7d9382c50"],"TimoBeck":["6b16b06e1a97451c0730d3385a7ec871","27ee70391ab9fe639d0048956943e381b914aabbdcc25dc63514b15979e79a8a"],"NinaFischer":["dcea3d41561a1052548cb438307d8bbb","0ece0966ae174e871a3395e2dcf646a68c4b84a0051079aed73d058b453a1be5"],"LenaVogel":["caa7cff8642a1a15586e998e982a4bcc","374bba1b4f5f24f6d250ff9fcac14a673e1e35b13ed0cd4ad21328f941c26be6"],"SvenKoch":["4ba5e77984b98859d5eb71d5e2b43a3d","a2ff18b01affa9fba4fd3032a017db3f67308bccbf94d788c3b4b3f3265f2c99"],"JoaoPedro7":["678560c5513af7c9c406992fa1519a37","e0dfeb8ff3f36dc3b119635b0ecfbf68c17443deaec29332d59ecbb1e1918ab7"],"LucasSilva":["8b5cc73f2aa8d22fa8d8a5de1da1b7f1","ce8592bc928a94440c5e16db364f977be383412ba998f53daa3fb8c34677aa7c"],"MateusCosta":["51bd83be1f2b3e0e6a9c30dfd2a083dd","a17d6d7e00ed53fb531633c57224e8bdc772b852a2637bd4ea6846ea0e2f47dd"],"GabrielRocha":["2b4b5f68b0414308c72235559120a784","f74a2c2f123343f854e423ef270938e770cc47a3acee692d0ef8b5e9084a4d39"],"RafaFerreira":["3131804a00174a943d7740db96bcec51","04ca1fa1e7ddfbe84bc1b7cdd2d73127a0d878d4cbba4e3cc1d308fe4571dd27"],"brunoalves":["7088f3330d39db3002ae241777e1348d","6d2e30895f2af067ad788da89141b0cc8de0a63e2e64d7a7f5a66c1ace60a401"],"AnaSouza":["6189b25462b5402390827f84f182724d","392d2b4502f3d7d451395fd0dac95e59720a668cf3c1206b752853f800d4021c"],"CaioMendes":["9ef4cfacfbd3565d55328a756e02fb2d","97067a5e5c9a469767c11e01bc30255d119dc7b82838b144684e91336f92fc7e"],"TiagoNunes":["45420b3432ca3ee3e7d89245fe579758","490a7641333bbe2e2a4e054cc8598d33e1b0d9184f50a2a241efe69c7cc7a68d"],"PedroLima22":["fbd49d60defd1e93ee67f4472bd15936","3a7ee572c5ba7eca80ef4312f62c67834b8a5b62108c8fa5d4bd9481e1efd714"],"NguyenMinh":["dd1370890d646215593b0c2e3e25d580","9b0f1075667ef249de9880050b0fbcade79f8f68140017961d74d7324330b626"],"TranHuy99":["b7b82eea73d1fef98c88024da35cc787","88d6a467bae5f1f68bcede138d25057bdb4c3a5b2b6cea4f6b73241175b36532"],"LeThanhDat":["023d4b10f4461569a38c9076908169ae","0c6a27c2a59680c8273767f21e7eacd01b0717f4ffedf603489d41af5bf619a9"],"PhamDuc":["68c4b4f91c7e43b38edfa581e0f04d9c","d6f65775eaf9cf7e6cadf591f7120e5ec84b2146ea1a84ebe6ff2f820832b53f"],"HoangLong":["db6711e5724aa6065a0446847b64ff9a","9c4128ed9d8a9b71ebf7fb2ace7f4fd6ae2b6b51e8afef7bd4e5db1972766d51"],"VuQuang":["b2e6e64b83b7e7e4a0c1a3ab0ad7fe96","04ba7d5b1739b69ae62b3aa70f78530094d782889f2c685ceba8ba9cea7461f7"],"DangKhoa":["85007733dbcda941e24f50111fc1c97f","7b5aeb884dcc00e941780c4d626cc7257b531b992df9732c2cdfedc34e7ad7b7"],"BuiTuan":["633e50348fc9b735d31ef7506ea90348","1e9865a9e13e955f920c83e2cf2687c6d726b98311e0928a7456b7e7f30a9880"],"DoHai":["7c70e0af0c347b2bb6f3bfb1056a9509","9142a163177aee2b2b473671469dd1a8188f281fead6eef8a0cca8b38f7ee9ee"],"NgocAnh":["8918cbb6df7ff34060725191ff61ff9a","d0f013c44be38cbf98cc3c6b1d8aea2cb856c71d60e67dc05245af686c525540"],"BudiSantoso":["5ffb590b5b1f90a60b0b5a5806de2ac5","f7dffa057fe2e3bb562686211cb78ea9066951a9a35a94416c0aacbe3f41cbf6"],"AgusPratama":["4dde1413ce54a165dcc123306f6c4e6e","f1e7b4d007668837d34eac3d9d36a0d7840ae29750cc0ab1d31ba1e0865e7f86"],"RizkyFajar":["c79f0f35b2c9607bd2eaf2a900dd6841","519e1d7cd194bbc26619c572b21cce0ad40052a27e518c869ef63b1b79775078"],"DimasAdi":["889f84eeb77eae38d7b8c3f3d82e6a9d","6294258bde2e9f157458716f0fd5495b21aaf620e86c725262e7ccd99d8f2fb5"],"AndiWijaya":["6d681e0e0c9195ec031eb84e51687ae1","c031acd738966e44a43d57517cec36d15208369cd3d66ba8970b74e23ed46bac"],"EkoSaputra":["abc76a141c3b26a05398055dd536fc3a","da8d08b55930e678aa7a4f70830c5c602cd1ac99751ebf72b1384dbcfdd5b907"],"PutriAyu":["d8567bc84bd983c2d141251e87cc1d02","3e86db222fbfe241a7acbc01ecd94098b97d31322ab135a1fbbce4f3b80b278d"],"YogaPutra":["ae90cb42bf48fba40b6ccd5b1d2db446","7d5f3255b1959f7ad1ec251dbc418e78bb623f92ab3c52967c2720b72cee163d"],"FarhanRizal":["96390f77259eb16f46f330e0527904f4","f5dd06e7b68445a5162b87397fe6bb13b01e1a636e734c4584767a462612470e"],"IndahSari":["5cab88c34ec845053bc6503e66b37ca0","d116d4d5e3763cfd8039f1b8a41307400f53b13c0064d85bb7a9f5b1c665a994"],"JhunReyes":["293fb17e250db68ede51c227f888031c","450a03a605c1c477793dfef92196a6a006a7617e9b377583493d88e054004462"],"MarkDelaCruz":["51926589eed00404f3bfaa4d36010470","bf25935129ccb4c467776a6864e0bdccd9bb0732e03dc3f8a249d1d492f29564"],"JomarSantos":["b01d9c704fb7f3d56bfe3b37b8adce41","8aa740adf1be50d62cfad9be33bd4b0fabd9203c23b13a83123701749534459f"],"KevinBautista":["00b970f0e0acc4b98c4100576acc48cc","044a3937b8059396804f5e7b5dbdec9268242f3d9db911056d22b168ebb674e7"],"PaoloGarcia":["ca9417acfdd3b4a8c1f4c1272d4a437c","dfd4749006121eb915850c7c2069625c3ae420ab777f57211c87dce49fb43784"],"JericRamos":["c47d38a06648ad439657febfa1688683","7115655340efac318ed3a4c10cd903d51b4fa71f66ab540b7e45f819d0a7583b"],"AngeloCruz":["1bb6fa4d2612744c60f4183dd7ab7441","befdad847dbc3f58d256a05411623727951d1e76279f8a7147fa96d72be103a0"],"RenzMendoza":["6326c963c0bcc6984e38c5893890acae","54f941b294469e2bbccb51a114f5c1d4a72b46e61a734213949a48be8e7ae807"],"JuanMiguel":["9890d7c9ea2a70f60fd3fdb88e9e0f3a","578d9d1b89109323df4936850cfed0aac33699cf350e271cb03e52c12618f72c"],"KyleAquino":["7d81e7c5e8f0288dad3253d7f201107e","556d2cf8cde5928d4977683bf4b075256515da24875d1b8eabdaac4fd70e0060"],"OliverHayes":["1a16776f64c5cc04d8ed29ab9e020715","89e82d8978f2a62f956e6086ad76f6da719f154c884e57af3f8e2f24b476d78c"],"JackMorgan":["6fb31aeb008988a09c848f6058595d05","c7ee21074a5fee30c5433baf4ca4b8783977ba2a4a5fc461a7aeaf2c17551512"],"HarryCole":["06e238f8dd3bb90dcef090bf93a211b4","dfea9eed1eaaecbd602c5b224eb7316744fdde9e19f2edd02c73f873a814f733"],"EthanBrooks":["2f0e602698dd5d40a767686b4ff3a237","2a15d63b4bbbc364a57fee0635eb4c538870d8435fd5c96ab7052c9789297b84"],"LiamCarter":["75704215f369d1fb19f61ce84551dbb9","93e3a7d1022ec4e97f131634eec4d9bf7e7c206b3b73469e77b770cc33b81292"],"NoahReed":["7a16c6ccc0a69677d625fcf2c0575dc3","eeda3ad3d257ccfa76ee64276e579a1cafcea9a4bb44033b7ce40f7c9ba9c852"],"ChloeBennett":["2ce4ae2a010084752a01d215f3133be2","6483ff4308b6e9ba8e116c62f615bf91ebc134d84abb20460414806326eb7ce5"],"DylanWard":["8f57f38974da96f5290617f8b7aee2d9","69cffd8512969646cddfb9f2d7b63e1e3523f70d2e4b28694ab8b3911adf1df0"],"RyanFoster":["dd27f803964c01c0494bd57d83b3b65b","9fd0374b6901a8a2a84a2484d5048e412e3d195199f6b5d8f0a0ff694f79935d"],"MasonGray":["6b56f2c20ce26ecea8ada6c4d8191f22","8e783b56967cfcd8fadafa25a7d9e66fb9550edae1d517ccba1514aa84abf69a"],"Yeni61":["d3952d0498085f315144319db875d696","d74efc830f88bd524f419492a1020e8d83be26a3460b9c266572bfc56d2214af"],"Yeni62":["6e846701d448bc0a53618a4290a808d7","b31cced8068c42c1862541ba3c65ac6d037d282421b00391c0d61eb4da79ea3c"],"Yeni63":["808e01798971c8a9fc2aa2629ec1f96d","7f43d6f854e88751418169ad767aa6e6a750d8a9f45bf0a9bf9d6e022b72ebb0"],"Yeni64":["b18cf2309b9ebe672e72eae6a65fce71","3e8186349c4f3f51e993ff18ea8be03c5189acd200bf0c5f09b72f880955c0fd"],"Yeni65":["fd3d3193610089956b68b78d3a3b6e96","0c79bb14c127fede3dc5dc92e22c03ab4d69ec20d6b9cfede2899dc2a3217d78"],"Yeni66":["d3149fa81fd9b04867dcc0b9330b8856","09b4bf2140d5b53868eaa61dffdfd5b307d7019eaa428c2a1fbdff17ad68842b"],"Yeni67":["5bde41bfb5e530c8f69c5e237161eedd","cefd38fa3bbbdfffa12641c2fe3487e1c6cd94034c48ed9c48cfbe927cc1b748"],"Yeni68":["5cab8a0047be9fc6257c65a0666f7321","1f25c17b1ab1f4e2179dc05b0351b553e4aa16d2c3b2f03cdbf6ea53134f24b7"],"Yeni69":["bac6d100e588c91eefbb483be26b4fc3","7e2ef24077c09bb76b74891cfc90521b76a99bfc472a0021441fef7829ae8c57"],"Yeni70":["d813e0ae12b04bc1ed59e2b1a1661b11","5e294d1ccd1a0a463a986607245f7add536f7d6475d6de0c413c10c50ea1d7d6"],"Yeni71":["15a8415f641cd667882aac650354e116","fe748f0a9ef365ad3b58c2b341c5396b1abe42d4db71541084449d9cb9b0843e"],"Yeni72":["e78efd52b93ab5c0088cc0887cf0d2b4","f62ab9a54e4c87cbbf4fc39f2dc4fa7e8c20956c9650b9fb7f2a51e14969f2aa"],"Yeni73":["1ce8b53997c09462075371eef3e1d3a2","116615c04650c7af985a17463a931a5e902eaff967bb0656091f8e3cf60c6b2d"],"Yeni74":["deaade76c29aaa7f7686c0a7e051357c","b27ce99d01270aff5f9e6e9e290749605645057040b0a66be04768c646fc5da6"],"Yeni75":["4398e03f9f3d963b56ca9fcd8af6bd1b","d89fcff1dfd8090a820d3af83750af298d5457ca713a1cdf586a6c6272ae0fb9"],"Yeni76":["998dda1cfeffdf9415a51ee8af0ad048","69e1bbbcfc72c54a7d0fd410a383d729d75aa55545e90c43588bfbed20558330"],"Yeni77":["d459197997e1941a48b462c462c19161","93747f4cd560d88cabf6baefbd38c59af3b55a1365dc2c776b729f134aad8f2b"],"Yeni78":["1f2b3173f3dea2b081d865aca2583a26","d2c14b01edaae11b9bb4759298d87e3cfeb6ea75051ffed52da06f32ddee947f"],"Yeni79":["52bfc965e493d5b35df9eccba4255871","652006891e62149f04850101ca1e2e77a7ae49c24a0ba63ced63452f6aee1816"],"Yeni80":["58e856f59d66da0e5a8243006e72c494","2cac6a843b02bd23b1c2a2a13446513f94e86f97540e4edff908fa4c9995b4a2"],"Yeni81":["26bbee15121a24d85ea3e161fb433757","716801fe9fe84b3234180ea8d3ca431f24bcfe034eaf29f951739493332c6f0e"],"Yeni82":["0d00ce2a9bf47e1bf9e7b51fda4f34c9","de558a931c2a3e5b20f8765794bfd23857bfa65a622771c3cbeb14df4caa0ef8"],"Yeni83":["17d3e8ca651b2c99fd9aa99179261da2","631108c94d49d9ef490289d3b18d9a6bb31aaf1cac5ce03d93d21444da947fbe"],"Yeni84":["78a141435294577e0c15d8223732eeba","99d93478dca452e5b13ce4d21cdc121f06e639d10c8e05c37791412e6314233a"],"Yeni85":["a1961b30b9743dffa4140c29559f3fca","2f0745bb6d993d5c21aa0e2c261932ca6d82d8c7c89a0c7107d61f18dbbc1c95"],"Yeni86":["83b73f3d6bdaef5885dbbe83b9bdc095","fafde8ae25a214dd956d8afa136ee8cd94a1c2315da8a90b4ebf7478f2138dda"],"Yeni87":["e93bf9371bfc26dada3ee096d1925d50","0188cfa48f344b122baf71b244030f8c419cc30c5c8aabd26701b9906e281e9a"],"Yeni88":["c324885d5e1daba6a187b376d164e6de","5bfe0e28af68392649151d4d6d96ea8bf38df8a3a90c6da80872a23d9a55fe9b"],"Yeni89":["8b40ba19f5d89fe91d59f2422c248430","e4bb2e000206c35d054ea94e51758bf15d3249cd0fd1788fffaab8ebb5065597"],"Yeni90":["0b09466958c6a221a8a075c3b9349d50","eb2bce2051d6b55885ac6a85ea94a6545848b167829c5897caa508fedd46124f"],"Yeni91":["c436ad97abb19dce51c11a02041fa0ee","d18f814680a20012009758ea3598747933287d15e2f59cf822481f5aedd6281d"],"Yeni92":["bc7070d8b219da31482c3f7a6c1c578d","21bd475e03662ef897764329026fccf4d78b386d78579fb7ead472c6ac963cb1"],"Yeni93":["7c0ead48983372ee34d1fd834e4da11c","e5cb2dcb977e0b46a21a4387935daafc54be9a0040d4c483d16b09512349319e"],"Yeni94":["63e26ed32e9519fc818c000e19295c51","6db86c5ddc86829ec1537a16265acd90bc2fda0cb72489337fef06fc0fe8806b"],"Yeni95":["7faf96e71525945f8508ff45049d4dd0","bf3b7b3c6b3c5ca06b84a7f748d351d8ef56fa4fd966cc60150da62a4d8057d5"],"Yeni96":["4066cda72a2300f294b7deec1bab4581","49bc8ce64f9ad00ee2630e87de693262252ddc3bc84c0cb72f13c0e4dc42e945"],"Yeni97":["6c93a3d75f07a0e5c1d45da9791e9f8e","3bb29bc066b2c2100dd4bbe1b1d97269b2ec1a7a145c978498cb9d33e4b52a92"],"Yeni98":["fd02ee490223efe1754c8d1edb8406c7","335991e5e111f5af7320f559c8531c4f53d454e61c9124885d0d5b820ea3d964"],"Yeni99":["9700bfdeaf8c47164c13c5bedb387c0f","dca0a045cef70d9e7cbc659b135bdba0c909f03701d38f5b0eaff754686dee4f"],"Yeni100":["3487078b70d810db5eeb2ee61c879f57","842cb7a29d8380ebde4367f553a453fa2841469741b51d309822c204dcc0c947"]}
# Görünen oyuncu adları (MMORPG tarzı, sınıfa uygun). Anahtar: botun iç kimliği (ilk ad) → (nick, dil)
NICK = {"Lukas88":["HealBot","en"],"FelixBauer":["SpiritCaller","en"],"JonasKraus":["Geisterruf","de"],"maxhoffmann":["BestTank","en"],"LeonSchulz":["PocketHealer","en"],"PaulRichter":["Pyro","en"],"TimoBeck":["Shadow","en"],"NinaFischer":["FrostByte","en"],"LenaVogel":["Hawkeye","en"],"SvenKoch":["SilentBlade","en"],"JoaoPedro7":["Heiler","de"],"LucasSilva":["ArrowStorm","en"],"MateusCosta":["Clerico","pt"],"GabrielRocha":["Feuerball","de"],"RafaFerreira":["IronWall","en"],"brunoalves":["Penyembuh","id"],"AnaSouza":["TankDaddy","en"],"CaioMendes":["Sombra77","pt"],"TiagoNunes":["Arqueiro","pt"],"PedroLima22":["Manggagamot","ph"],"NguyenMinh":["NightFang","en"],"TranHuy99":["MagoBR","pt"],"LeThanhDat":["Xama","pt"],"PhamDuc":["Schatten","de"],"HoangLong":["ShieldBro","en"],"VuQuang":["Dukun","id"],"DangKhoa":["Bollwerk","de"],"BuiTuan":["ParedeBR","pt"],"DoHai":["Bogenmeister","de"],"NgocAnh":["Pemanah","id"],"BudiSantoso":["Bayangan","id"],"AgusPratama":["AninoX","ph"],"RizkyFajar":["Penyihir","id"],"DimasAdi":["PanaX","ph"],"AndiWijaya":["Babaylan","ph"],"EkoSaputra":["Mahika","ph"],"PutriAyu":["PhapSu","vi"],"YogaPutra":["Kalasag","ph"],"FarhanRizal":["ManaBurn","en"],"IndahSari":["Blizzard","en"],"JhunReyes":["ThayCung","vi"],"MarkDelaCruz":["ThayThuoc","vi"],"JomarSantos":["Perisai","id"],"KevinBautista":["CungThu","vi"],"PaoloGarcia":["LongShot","en"],"JericRamos":["Lifebloom","en"],"AngeloCruz":["QuickDraw","en"],"RenzMendoza":["BeastLord","en"],"JuanMiguel":["BongDem","vi"],"KyleAquino":["VenomKiss","en"],"OliverHayes":["StoneHeart","en"],"JackMorgan":["HealPlz","en"],"HarryCole":["TotemKing","en"],"EthanBrooks":["Juggernaut","en"],"LiamCarter":["Aegis88","en"],"NoahReed":["IceQueen","en"],"ChloeBennett":["GhostCut","en"],"DylanWard":["Soulbinder","en"],"RyanFoster":["Viper99","en"],"MasonGray":["GreenAura","en"],"Yeni61":["QuickShot","en"],"Yeni62":["Lifeline","en"],"Yeni63":["Bendito","pt"],"Yeni64":["Kagemaru","en"],"Yeni65":["Segen","de"],"Yeni66":["Pemulih","id"],"Yeni67":["TankItAll","en"],"Yeni68":["Incendio","en"],"Yeni69":["Invoker","en"],"Yeni70":["Flecha","pt"],"Yeni71":["Espirito","pt"],"Yeni72":["Pfeilhagel","de"],"Yeni73":["Lunas","ph"],"Yeni74":["Seelenruf","de"],"Yeni75":["Busur","id"],"Yeni76":["Arcanist","en"],"Yeni77":["Chama","pt"],"Yeni78":["Arwah","id"],"Yeni79":["Palaso","ph"],"Yeni80":["ChuaLanh","vi"],"Yeni81":["Saint","en"],"Yeni82":["Bless","en"],"Yeni83":["NoDmgTaken","en"],"Yeni84":["Sapphire","en"],"Yeni85":["Zauberer","de"],"Yeni86":["HolyLight","en"],"Yeni87":["MuiTen","vi"],"Yeni88":["DarkStep","en"],"Yeni89":["Escudo","pt"],"Yeni90":["WindArrow","en"],"Yeni91":["Renew","en"],"Yeni92":["Lamina","pt"],"Yeni93":["Sihir","id"],"Yeni94":["Eisenherz","de"],"Yeni95":["Remedy","en"],"Yeni96":["Volley","en"],"Yeni97":["Diwata","ph"],"Yeni98":["Salamangka","ph"],"Yeni99":["LuaThieng","vi"],"Yeni100":["Klinge","de"]}
# Türkçe nickli sessiz botlar: sınıfları sabit, sohbette hiç konuşmazlar (diğer her şeyi yaparlar)
TR_BOTS = [["ismailyk", "fedai"], ["Katliamci", "fedai"], ["Deniyoruzabi", "muhafiz"], ["Yunuss", "buyucu"], ["Burcu", "buyucu"], ["Elifnaz", "mistik"], ["Alina", "ruhban"], ["Babaakiyor", "ruhban"], ["Galatasaray", "muhafiz"], ["Soner", "fedai"]]
TR_PW = {"ismailyk": ["860407c520e5b33f8bcaff6889dde9bd", "1bcad16f359455e4f156050546057d83b47eb14a462d4bdcf5eebe50db14bb84"], "Katliamci": ["723a5f75987a5442d42605de45ea4829", "89ca6ec17ab7406d75439c837b8863132f22d3329ee78df4ee6a90b79c78a342"], "Deniyoruzabi": ["c42fa257a8670e04ede41482a0f16df1", "3282753351a0e570f27864168fbff9c98304be5a28dad4fb8e40347743b6ba4b"], "Yunuss": ["809bde449978841d2b66492ea13a2eca", "4242e99c12a9ead7ce8425ecf3ca3d2c46b90f95d44d58a829ad778984f9e53d"], "Burcu": ["7f240d4c4970ff6301b7b615bf7cce44", "9426b09ae6e3d99769dfd55e637f47b1244ecfb441204f4344602164893a15f6"], "Elifnaz": ["c727f24d98167b55ae12440a73f41cfd", "b4b898300428c8d503f7cb548f601d8b0f72d17d86ec3fe250f5b5ad48c1d897"], "Alina": ["ced9e9d1af43236c6dc71aa6db43b6e1", "a1a62466b396291da89853d0816c4c708a2908a1861cb4c57093e3692d9092a1"], "Babaakiyor": ["8dd5035526815c838c5dad95bc91e87c", "48cb38605c0a73007764a2df3f1ef545ef402bd9446de478947edad637ebf512"], "Galatasaray": ["16aa15c208f06b6faeabeec9bb283a14", "ccc85753314bbc9ce66fca50d51255e361f2c3a080c2ab5108ac9cf1295b5757"], "Soner": ["99a1019f6180764fe61a3cf35cc29adf", "3e78d05f40ae3369ef8168e263ff46511354f7e89d6a2e2296d41bf87f3e40ec"]}
# Ülke botları (50): seviye 3/5/9/13/16; her ülkeden ilk bot ulusal loncanın başkanı, diğerleri kendi ülke loncasına katılır
NAT_BOTS = {"ko": ["South Korea", "청룡단", "CRD", [["Hwarang", "muhafiz"], ["Haneul", "buyucu"], ["Byeolbit", "mistik"], ["Doyoon77", "fedai"], ["MinjunGG", "akinci"], ["SeoulArcher", "akinci"], ["Gumiho", "fedai"], ["Hodori", "muhafiz"], ["Jiyoo", "ruhban"], ["Daebak", "buyucu"]]], "ph": ["the Philippines", "Haribon", "HRB", [["Mandirigma", "muhafiz"], ["Bayani", "akinci"], ["Lakan", "muhafiz"], ["Kidlat", "buyucu"], ["DatuX", "fedai"], ["AgilaPH", "akinci"], ["Tikbalang", "ruhban"], ["PinoyPride", "fedai"], ["Bagwis", "akinci"], ["Sinag", "mistik"]]], "vi": ["Vietnam", "Thiên Long Hội", "TLH", [["RongVang", "muhafiz"], ["KiemSi", "muhafiz"], ["ChienBinh", "akinci"], ["PhuongHoang", "mistik"], ["SatThu", "fedai"], ["MaThuat", "buyucu"], ["HoangDe", "akinci"], ["BongMa", "fedai"], ["ThanhLong", "ruhban"], ["PhuThuy", "buyucu"]]], "de": ["Germany", "Eiserne Wölfe", "EWF", [["Donnerfaust", "muhafiz"], ["Nachtfalke", "akinci"], ["Eiswolf", "fedai"], ["Sturmklinge", "fedai"], ["Drachenherz", "muhafiz"], ["Feuerseele", "buyucu"], ["Schattenjaeger", "akinci"], ["Runenmeister", "buyucu"], ["Wolfsblut", "ruhban"], ["Lichtbringer", "mistik"]]], "pt": ["Portugal", "Lobos do Mar", "LDM", [["Lusitano", "muhafiz"], ["Navegador", "akinci"], ["Cavaleiro", "muhafiz"], ["Tempestade", "buyucu"], ["Viriato", "fedai"], ["Corsario", "fedai"], ["Falcao", "akinci"], ["LoboNegro", "ruhban"], ["Templario", "mistik"], ["Alquimista", "ruhban"]]]}
NAT_PW = {"Hwarang": ["d6d31c226ac54f51d724b000db4879ff", "e4a1c5e60b1cc65ce2208f742cc54726b0fe4baa2345d8f24639e7bf409a6713"], "Haneul": ["86a24bc2dfbd83b83eb65f1479d5db83", "fea32f6882bc651c7c73f1c7ea521c280fa7cbfffe158820a585c9528ab093e1"], "Byeolbit": ["7ff78a97a55628b9c36cb85bba5c9ebc", "0a75f1a2ce2e053b62befc3fadb3dc43403d9abd2aa23d1e1495cde4a02eb37e"], "Doyoon77": ["9a3eced06e872fe7ca2841a68a2b6bdb", "3927b4962e744a2060ddb32f724d2f31c1aeb2b11bba7c82fd958c92c1d6f3be"], "MinjunGG": ["e10f0bc0c927a9f3cee2f8dcd1875786", "61f2f45441019f37cefc880963d0ed125229141f45ea80a024a4380510070d69"], "SeoulArcher": ["edf0ba9d19bc89be82e29f3455ae4557", "82b324d5ad55dfa8447684adf7251f498d9a66e4dcc2cb4412d69c4d440a3471"], "Gumiho": ["a4b8ade3ba44ef3f02c226176f9b1d10", "b637a52972f96491d39b5bb6a590d64f27530a632563d9dd6fcec864b19ff244"], "Hodori": ["3e1202877b49d675b9c636185b8e2a7b", "a6378f2366998e8ceb41d4ac7c8c5b43e5f80449dd2943f24281199021b6facb"], "Jiyoo": ["c956c5e8002a767c58f9627e32cfe8b9", "5715bdc57538b5bf0cebaa2328b228b0126e002cc1e37f12a9f19109633ced18"], "Daebak": ["84603f6a2f841e5ed5c3b95be8fbf694", "ffd9f031eb05f66ff954d84fb1abbedb91c5c375d7b3002f0a2db44af45b2c33"], "Mandirigma": ["de103df40c9928f96282a1824df01521", "ed2155748f610f1cd6d8ef7f5cc7eccf4f3498d2e89c758c227de58fd96b7f09"], "Bayani": ["f2b2391a61c7c64a99f2f17c4b09167d", "7fb2d191c314d1c3a30eee384018a76ed87ed97e5e068608c91417d595368498"], "Lakan": ["f1bda23d32f39bc92223eff892fb57b1", "1ca83c58fb99223e0cc5fbe10da5857ebeb9b09e648c4ac67e184618abc72954"], "Kidlat": ["e7bfe15ecf66ca208e4662d673639e2d", "db4261abe3801a5b2dae7033163f1b9ba18e812c8b1b2446ef490a2999f47505"], "DatuX": ["bf1d5b9b2f9c537bf47d9cccab7fb504", "e9a5996775dc59e09c89ba7f00ed4658556836920fd7d311c03ffa2162da2b21"], "AgilaPH": ["c700fb2e4791c3a80d4c2dc03b2aca07", "2384e475be93babe5ed8639322968b85b353ab0e5ff4c819b2b422fae6a67c9f"], "Tikbalang": ["f1bedcab20ed74de67f242974eeacacd", "7e56d0605b185c1512afbcf82699ea0d22f50d02ad2b2894d0587d9d80b761c9"], "PinoyPride": ["73d3d72fd4fbf9200c3f0d66c29c0d73", "2dc58e267c01957844b21fa13274159ae64d249909470d584b4388ec89dae85e"], "Bagwis": ["c936458e1d87208fac82161ffaa592a4", "bc6bbc576662d46ad1e0e6c6e3f56f0e9ab4d0fe4b878b0c927f4970a973b3a1"], "Sinag": ["aa27d7fceb612bd015357bb294094880", "eb3a9f9863d8319e928ddf14f2ba02bdf0848b00decfc847eb01b161bbed44c2"], "RongVang": ["787c709b1f04476778bd23b82d749dd1", "9c891f62b4b7a0bf6635c2bed9b8e490e51271d36b2881d2114e9ea96d448f2c"], "KiemSi": ["83dcf59026efcf36e9e58170be5fc0d8", "c76a9c30cb1966caf3004d9aac0d8f45de896e20cde102a234850cf50b030982"], "ChienBinh": ["2ffaaa05f07360310d6f4d5976958e09", "3c772b63669c34ad14af60a731c258d956217b6abaf58b5965525596ae9291ba"], "PhuongHoang": ["856b5a8756058ffdf20000433e13c8c8", "cf1b432823bfd8cc4310b3e0387c4186cb6e590dbcd1f44ea54f681f13fd5d63"], "SatThu": ["f79dc67463c327482f1be90ef02bccae", "1875076d5d21ffc0f1ca1f46008306f8d13a0b19f6d03a143ec576587a9fdc12"], "MaThuat": ["e12846b428e7a6721266a45ae5654d65", "d958fecacb8639c84ebc484501314d64a5bd90c24c294559eb96fe57468ad60f"], "HoangDe": ["0d99dde7a3d00e01298a8a5a25ea161a", "64b87c7f157ceb7ab9e23174b668e27cfdf373e6ff501a301ec348f5b12b1a90"], "BongMa": ["5648207c11f1ff03b5b5f55eeeee65cd", "a68c9970035d573ca6d819a216728b4e6d27f40ed886ae464cb8ca9506ebb411"], "ThanhLong": ["753436e554239bd2af0736c77b7653b8", "b24f5c7910328cdda0ec02d3972c24d2250760ede301052848ab6450bdf695ed"], "PhuThuy": ["0f06231257cac8f83a2cb00e063f4df6", "a7ab5a50551348f18181a352c5fa4cc78552ac01923b992ca423048c286f35bc"], "Donnerfaust": ["0c8a02581b6f479d87d9faa2e94a17eb", "305e557ca07be0d625fc58ae82fd0b4f8339e355301a3e03743143adafbc5c33"], "Nachtfalke": ["b6d058d73e2fdbe6dfb94d6a8ed6b4ce", "0bc588242a79ffae3385df8fa021650d5e49c1ecba2cd54032069dd792b00ed9"], "Eiswolf": ["be999c3d65ca6dae02adba2a706d4054", "dcfcb6251a6329410e47da1eac88b0b3f890fd783537d36af3729a1fd23296df"], "Sturmklinge": ["ed257ae90177de82dd435f40da271518", "8fc01f7aa6226fbc7d4d30242d83f04b0271162b106fcde2d4c4b18a97633e82"], "Drachenherz": ["6a4069311c44026529359bc34c5979f4", "d1940df22bc5f68e0be0b72e97cd35e1d5ba470af9c71178b28e3852620180c5"], "Feuerseele": ["0d46b2ca538b14bafcc46d4a9a76fe06", "22f05f347d87b179349f59ef87af342fcbcb4039122f470c8caf8de1fc16d1ae"], "Schattenjaeger": ["3ca42fd91463101832fc2781828e7b2d", "7cf186727e4dfb063ec210bc00bb0f6f9fb69da1eaa18fd427507c275994b935"], "Runenmeister": ["98cbb20b409b0c7a4a12e95727de9a87", "bef7e049855cf57b61b246f0b0ee1db334b2e43ca227ef98ad41d418a258cb75"], "Wolfsblut": ["c9bd23acd90155d32fb55ac1aa5fbd8b", "2efcf53a8e25cfb4781e3561689a619fc499a8e272763bce3af9f05e798b2a3a"], "Lichtbringer": ["b1a9e4dcb0648b128e3661728e3f6661", "cc92df14ca234b5a884d4c7c47d90de119631cee57405fcaf44e7b273ed80d25"], "Lusitano": ["7c7deb1d29a4ec7023a9873cba63b897", "f01fef892474ce38786ba0c0a21905f58962a1f1e26724d01d7e895be69105a1"], "Navegador": ["4ce2ef35c18275358ac4a07bcae26dfe", "f122496b835f841cec7a2a0d9457055d3271d32b4f2bc74620f3dfa375f105e7"], "Cavaleiro": ["a3d4e485be7d5be3446ff7c6993395ed", "554ba6387a78df70843c0c75d969bd16a962c6e1ea000642607e7ccbe7097bd0"], "Tempestade": ["b44ea0332b4bcb47739805d7fd57f88b", "2eb39ffbed3119220ff19bf5d51d8e02a33f2455567425c60a9ec6a83eacc5db"], "Viriato": ["da3fe319ac5bc2cb24ea654be2eee07b", "e0c4376975e683e3ef8f232ca40123cade7cd079d78678bd14cf736dfedb59a9"], "Corsario": ["523bb5c09c04ec3b580c6177950fa91f", "8882a3ad475acd99a9c736991ec5f72fffe524b076227570234ad97ea73d06f9"], "Falcao": ["77fb8b19c109225293b2624df3e23e70", "1b8779097b69a34e574ef99696a62fcfdc8effb4eaeba92fa2a3e9e5d85a5c67"], "LoboNegro": ["80582ec99f349c1ec296e2e173244ab1", "c6d08039908a49b48d79f9eac2994f7887e12287511ea3cc66ef9e9e5e45139c"], "Templario": ["4e9bccb1676610696a93ca351e4839c7", "24eefd34360742a50ec885e899c7f23299f27a523db2cb86cb8bfda8d0b4f5e7"], "Alquimista": ["a62307f133b8a546b445d16a7454c81d", "da712ad3267084bd459f46c0c4c1eb37b24f6c87c99b0e8d2e35a163369f66b5"]}
NAT_LV = [3, 5, 9, 13, 16]
CLASSES = ["muhafiz", "akinci", "buyucu", "mistik", "fedai", "ruhban"]
# Ejder Binici sonradan eklendi: mevcut botların sınıfı değişmesin diye CLASSES listesine değil, yeni botlara ayrıca dağıtılır
CLASSES_NEW = CLASSES + ["binici"]
CLS_EN = {"muhafiz": "muhafiz", "akinci": "akinci", "buyucu": "buyucu", "mistik": "mistik", "fedai": "fedai", "ruhban": "ruhban", "binici": "binici"}
WEAPON = {"muhafiz": "kilic", "akinci": "yay", "buyucu": "asa", "mistik": "asa", "fedai": "hancer", "ruhban": "asa", "binici": "cift"}
ARMOR_OF = {"muhafiz": "a", "binici": "a", "akinci": "d", "fedai": "d", "buyucu": "h", "mistik": "h", "ruhban": "h"}
ARMOR_SLOTS = ("kask", "zirh", "pantolon", "eldiven", "cizme")
PETS = ["rengeyigi", "panda", "penguen", "maymun", "leopar", "kirkurt", "grifon", "bozayi", "koc", "yaban", "tuncejder", "ateskurt", "buzejder", "gecepars", "ateskusu", "deve", "kartal", "kizilpanda", "baykus", "vasak", "tosbaga"]
MOUNTS = ["karaaslan", "akgeyik", "mamut", "karaat", "kerberos", "ayazkurdu", "alevat", "gergedan", "magaraayisi", "golgepars", "gokkoc", "tulpar", "devakrep", "kaplumbaga", "karaejder", "hayaletat", "kilicdis", "altindeve", "semender", "simurg", "gecekaplan", "altinayi", "bozgrifon", "doruat", "buzkaplan", "esek", "bozgergedan"]
SETS_BY_TIER = {1: ["bozkurt", "boru"], 2: ["ayaz", "akdogan"], 3: ["kul", "alaz"], 4: ["serap", "turan"], 5: ["sahmeran", "sigin"],
                6: ["erlik", "kizilhan"], 7: ["ejder", "ulker"], 8: ["tengri", "umay", "kayra", "tunga", "lotus", "ejderruh", "titan", "simsek", "ayana", "golge", "kartal", "demirdag", "yanardag", "kut"]}
SLOTS = ["kask", "zirh", "pantolon", "eldiven", "cizme", "kolye", "kupe", "bilezik", "yuzuk", "kemer", "silah", "kalkan"]

GREET = {
    "tr": ["selam", "slm", "sa", "selamlar", "merhaba"], "zh": ["你好", "大家好", "嗨", "hi", "hello"],
    "de": ["hallo", "moin", "servus", "hi zusammen", "hey"], "pt": ["olá", "oi gente", "eae", "oi", "salve"],
    "vi": ["chào", "hi ae", "chào mọi người", "hello", "hi"], "id": ["halo", "hai semua", "halo gan", "hi", "pagi"],
    "ph": ["kumusta", "musta mga idol", "hello po", "hi guys", "yo"], "ko": ["안녕하세요", "ㅎㅇ", "안녕", "하이", "hi"], "en": ["hi", "hey all", "yo", "hello", "sup"],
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
    [("A", "what does 8 piece set do"), ("B", "every set gives its own passive. bozkurt is +10% dmg for 2 turns every 4 turns"), ("A", "nice")],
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
    [("A", "{boss} hits so hard"), ("B", "bring a muhafiz lol"), ("A", "true")],
    [("A", "ruhban pets show in dungeon now"), ("B", "yeah saw it, looks cool")],
    [("A", "good morning"), ("B", "morning")],
    [("A", "gn guys"), ("B", "gn")],
    [("A", "{gA} anyone online"), ("B", "{gB}"), ("A", "ah finally ppl lol")],
    [("A", "which set is best for {clsA}"), ("B", "bozkurt early, kul is nice at 30"), ("A", "{okA}")],
    [("A", "where do koruma parsomen come from"), ("B", "only from onur shop now"), ("A", "ty")],
    [("A", "lost my +7 to +6 again"), ("B", "use koruma parsomen next time"), ("A", "yeah forgot")],
    [("A", "my mount is so slow lol"), ("B", "it's just looks, same speed for everyone")],
    [("A", "{gA}"), ("B", "{gB}"), ("A", "{clsB} right?"), ("B", "yep")],
]
SOLO = ["lf {dg}", "wb soon?", "anyone selling {setname} pieces?", "{dg} anyone?", "gz to whoever got mitik lol", "this boss tho", "lag",
        "back", "who wants to dungeon", "any guild recruiting?"]
# gerçek oyuncunun selamına cevap (ara sıra)
GREET_RE = None

STATE = {"chatq": [], "next_chat": 0, "last_reply": 0}


# ---------- yardımcılar ----------
def ist_now():
    return time.gmtime(time.time() + 3 * 3600)


def bot_get(uid):
    b = S.kv_get("bot:%d" % uid)
    if isinstance(b, dict) and b.get("kd") not in ("lejyon", "ejder"):   # Bozkır kaldırıldı: botlar iki krallığa bölünür
        b["kd"] = ["lejyon", "ejder"][uid % 2]
        S.kv_set("bot:%d" % uid, b)
    return b


def bot_put(uid, b):
    S.kv_set("bot:%d" % uid, b)


def bot_ids():
    """Tüm bot hesapları (oyuna henüz katılmamış olanlar dahil)."""
    r = S.kv_get("bots") or []
    return [int(x) for x in r]


def active_ids():
    """Oyunda olan botlar: sıfırlamadan sonra sırası gelip katılmış olanlar."""
    return [uid for uid in bot_ids() if (bot_get(uid) or {}).get("rel", True)]


# ---------- sıfırlama sonrası: botlar 1. seviyeden, günde ~10 tane oyuna katılır ----------
BOT_KEEP = ("n", "id0", "lang", "cty", "c", "kd", "gear", "chat", "guildy", "nat", "lead", "cos", "seed", "mute", "ttw")
REL_PER_DAY = 10


def bot_sifir(b):
    """Botun kimliği (ad, dil, sınıf, huyu) kalır; ilerlemesi tamamen sıfırlanır. Oyuna sırası gelince katılır."""
    nb = {k: b[k] for k in BOT_KEEP if k in b}
    nb.update({"lv": 1.0, "pet": "", "pets": [], "mt": "", "gems": 200, "plus": {}, "arena": 1000, "onur": 0, "tk": 5, "rel": False, "dirty": False})
    return nb


def rel_plan(ids, now):
    """Katılış takvimi: rastgele sıra; ilk bot yarım saat içinde, sonra ortalama 2,4 saatte bir (günde ~10).
    Ulusal loncaların başkanları kendi ülkelerinin botlarından önce gelir."""
    rng = random.Random(int(now))
    order = list(ids)
    rng.shuffle(order)
    t, times = now + rng.uniform(300, 1800), []
    for _ in order:
        times.append(round(t))
        t += 86400 / REL_PER_DAY * rng.uniform(0.45, 1.55)
    return {"start": now, "order": order, "t": times, "n": 0}


def release_tick(now):
    """Sırası gelen botları oyuna katar (1. seviye, yeni oyuncu gibi)."""
    R = S.kv_get("bot_rel")
    if not R or R.get("n", 0) >= len(R.get("order", [])):
        return
    if not S.kv_get("bot_rel_hepsi"):
        # Bir kerelik: henüz oyuna katılmamış TÜM botlar şimdi katılır (hepsi aktif). Çevrimiçi saatleri her bot için ayrı ve
        # rastgele kalır (sessions_today), böylece botlar farklı saatlerde oynar.
        R["t"] = [min(t, now) for t in R["t"]]
        S.kv_set("bot_rel_hepsi", {"ts": now, "kalan": len(R["order"]) - R["n"]})
        print("[bot] tüm botlar oyuna katılıyor: %d bot" % (len(R["order"]) - R["n"]), flush=True)
    n = R["n"]
    order, times = R["order"], R["t"]
    # ulusal lonca başkanı, ülkesinden katılan ilk bot olsun
    while n < len(order) and times[n] <= now:
        uid = order[n]
        b = bot_get(uid)
        if b and b.get("nat") and not b.get("lead"):
            lead = next((u for u in order[n + 1:] if (bot_get(u) or {}).get("nat") == b["nat"] and (bot_get(u) or {}).get("lead")), None)
            if lead:
                j = order.index(lead)
                order[n], order[j] = order[j], order[n]
                uid, b = lead, bot_get(lead)
        n += 1
        if not b:
            continue
        try:
            bot_release_one(uid, b, now)
            print(f"[bot] {b.get('n')} oyuna katıldı ({n}/{len(order)})", flush=True)
        except Exception:
            traceback.print_exc()
        R["n"], R["order"] = n, order
        S.kv_set("bot_rel", R)       # her bottan sonra kaydedilir: bir hata olursa kalanlar yine katılır
    R["n"], R["order"] = n, order
    S.kv_set("bot_rel", R)


def bot_release_one(uid, b, now):
    b["rel"] = True
    b["lv"] = max(1.0, float(b.get("lv") or 1.0)) if b.get("relLv") else 1.0
    with S.LOCK:
        S.db.execute("UPDATE users SET created = ?, last_seen = ? WHERE id = ?", (now, now - 3600, uid))   # sırası gelince çevrimiçi görünür
        S.db.commit()
    store_state(uid, {}, now)
    bot_put(uid, b)
    try:
        refresh_bot(uid, b, now)
    except Exception:
        traceback.print_exc()
    bot_put(uid, b)
    if b.get("nat"):
        try:
            nat_setup(b["nat"])
        except Exception:
            traceback.print_exc()


def release_all(now):
    """Bir kerelik güvence: henüz katılmamış (rel=False) her bot hemen oyuna katılır; hata veren bot diğerlerini durdurmaz."""
    if S.kv_get("bot_rel_hepsi2"):
        return
    n_ok = 0
    for uid in bot_ids():
        b = bot_get(uid)
        if not b or b.get("rel", True):
            continue
        try:
            bot_release_one(uid, b, now)
            n_ok += 1
        except Exception:
            traceback.print_exc()
    R = S.kv_get("bot_rel")
    if R:
        R["n"] = len(R.get("order", []))
        S.kv_set("bot_rel", R)
    S.kv_set("bot_rel_hepsi2", {"ts": now, "n": n_ok})
    print("[bot] tüm botlar aktif: %d bot oyuna katıldı" % n_ok, flush=True)


def nat_setup(lang):
    """Ülke botlarının ulusal loncası: yalnızca oyuna katılmış olanlarla (başkan önce)."""
    if lang not in NAT_BOTS:
        return
    cty, gname, gtag, members = NAT_BOTS[lang]
    rel = []
    for uid in bot_ids():
        b = bot_get(uid) or {}
        if b.get("nat") == lang and b.get("rel", True):
            rel.append((0 if b.get("lead") else 1, uid))
    nat_guild(lang, gname, gtag, [u for _, u in sorted(rel)])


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


GEMBLEMS = ["kurukafa", "aslan", "kurt", "ejder", "kartal", "hilal", "kilic", "anka", "agac", "yilan"]


def nat_name(gid, gname, gtag):
    """Ulusal loncanın adını/etiketini kendi dilindeki doğal ada getirir (eski "...Power" adları da böylece değişir).
    Ad başka bir loncada varsa sonuna sayı eklenir; etiket alınamazsa eski etiket kalır. Üyelere, katkılara, binalara dokunmaz."""
    g = S.q("SELECT name, tag FROM guilds WHERE id = ?", (gid,), one=True)
    if not g:
        return
    if g["name"] != gname and not g["name"].startswith(gname):
        for k in range(6):
            nm = gname if k == 0 else f"{gname} {k + 1}"
            if not S.q("SELECT 1 FROM guilds WHERE name = ? AND id != ?", (nm, gid), one=True):
                S.q("UPDATE guilds SET name = ? WHERE id = ?", (nm, gid), commit=True)
                break
    if g["tag"] != gtag and not S.q("SELECT 1 FROM guilds WHERE tag = ? AND id != ?", (gtag, gid), one=True):
        S.q("UPDATE guilds SET tag = ? WHERE id = ?", (gtag, gid), commit=True)


def nat_guild(lang, gname, gtag, uids):
    """Ulusal lonca: başkan (ilk bot) yoksa kurar (rastgele bayrak); ülkenin diğer botları loncaya katılır."""
    if not uids:
        return
    key = "natg:" + lang
    gid = S.kv_get(key)
    g = S.q("SELECT id, tag FROM guilds WHERE id = ?", (gid,), one=True) if gid else None
    if not g:
        lead = uids[0]
        cur = S.q("SELECT guild_id FROM gmembers WHERE user_id = ?", (lead,), one=True)
        if cur:
            g = S.q("SELECT id, tag FROM guilds WHERE id = ?", (cur["guild_id"],), one=True)
        else:
            em = random.Random("em:" + lang).choice(GEMBLEMS)
            for k in range(6):
                base = gname if S.GNAME_RE.match(gname) else "Lonca " + gtag   # Korece/Vietnamca ad: önce geçici adla kurulur, sonra adlandırılır
                nm, tg = (base, gtag) if k == 0 else (f"{base}{k + 1}", f"{gtag[:3]}{k + 1}")
                if api(lead, "POST", "/api/guild/create", {"name": nm, "tag": tg, "em": em}) is not None:
                    break
            cur = S.q("SELECT guild_id FROM gmembers WHERE user_id = ?", (lead,), one=True)
            g = S.q("SELECT id, tag FROM guilds WHERE id = ?", (cur["guild_id"],), one=True) if cur else None
        if not g:
            return
        S.kv_set(key, g["id"])
    nat_name(g["id"], gname, gtag)
    g = S.q("SELECT id, tag FROM guilds WHERE id = ?", (g["id"],), one=True)
    for uid in uids:
        if not S.q("SELECT 1 FROM gmembers WHERE user_id = ?", (uid,), one=True):
            api(uid, "POST", "/api/guild/join", {"id": g["id"]})
        b = bot_get(uid)
        if b and b.get("gtag") != g["tag"] and S.q("SELECT 1 FROM gmembers WHERE user_id = ? AND guild_id = ?", (uid, g["id"]), one=True):
            b["gtag"] = g["tag"]
            refresh_bot(uid, b, time.time())
            bot_put(uid, b)


def leader_try(uid, b, now):
    """Lonca başkanı bot: aktif raid yoksa ara ara raid başlatır; loncada en az 6 üye varsa lonca savaşı başlatır (kayıt aşaması yok)."""
    if not b.get("lead") or random.random() > 0.02:
        return
    m = S.q("SELECT guild_id, role FROM gmembers WHERE user_id = ?", (uid,), one=True)
    if not m or m["role"] != "baskan":
        return
    gid = m["guild_id"]
    if now >= b.get("rdT", 0) and not S.raid_active(gid):
        g = S.q("SELECT xp FROM guilds WHERE id = ?", (gid,), one=True)
        glv = S.g_level(g["xp"]) if g else 1
        tiers = [t for t, rd in S.sim.RAID.items() if rd.get("glv", 1) <= glv]
        if tiers and api(uid, "POST", "/api/raid/start", {"tier": max(tiers)}) is not None:
            b["rdT"] = now + random.uniform(10, 20) * 3600
    if now >= b.get("gwT", 0):
        n = S.q("SELECT COUNT(*) n FROM gmembers WHERE guild_id = ?", (gid,), one=True)["n"]
        if n >= S.WAR_MIN and not S.war_of(gid):
            api(uid, "POST", "/api/gwar/register")
        b["gwT"] = now + random.uniform(4, 10) * 3600


def start_values(b, rng):
    """Botların başlangıcı: en fazla 15. seviye, başlangıç peti (kurt), bineksiz, az elmas."""
    b.update({"lv": rng.uniform(3, 15.9), "pet": "kirkurt", "pets": ["kirkurt"], "mt": "", "gems": rng.randint(20, 160), "plus": {}, "arena": 1000, "onur": 0, "tk": 5})


def ensure_bots():
    return v2_ensure()


def _ensure_bots_v1():
    """(eski) Bot hesaplarını ilk açılışta oluşturur; var olanları korur (adlarını MMORPG tarzı nicklere çevirir)."""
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
        b = {"n": nick, "id0": name, "lang": nlang, "c": rng.choice(CLASSES), "kd": rng.choice(["lejyon", "ejder"]), "lv": rng.random(),
             "gear": round(rng.uniform(0.88, 1.18), 3), "chat": round(rng.uniform(0.2, 1.0), 2), "guildy": rng.random() < 0.55,
             "pet": rng.choice(PETS) if rng.random() < 0.7 else "", "mt": rng.choice(MOUNTS) if rng.random() < 0.45 else "",
             "cos": rng.random() < 0.25, "arena": rng.randint(900, 1600), "seed": rng.randint(1, 10**9), "plus": {}}
        r2 = random.Random(name)
        if random.Random(name + ":c").random() < 1 / 7:
            b["c"] = "binici"
        if b["pet"]:
            b["pet"] = egg_pick(RAR_PET, r2)[0]
        if b["mt"]:
            b["mt"] = egg_pick(RAR_MT, r2)[0]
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
            cur = S.db.execute("INSERT INTO users (username, login, pass_hash, salt, created, last_seen) VALUES (?, ?, ?, ?, ?, ?)",
                               (nick, nick, ph or S.hash_pw(secrets.token_hex(24), salt), salt, created, created))
            S.db.commit()
            uid = cur.lastrowid
        start_values(b, random.Random(b["seed"]))
        b["kd"] = ["lejyon", "ejder"][len(have) % 2]
        bot_put(uid, b)
        have.add(uid)
        refresh_bot(uid, b, now)
    # Türkçe nickli sessiz botlar (ayrı rastgele dizi: diğer botların sınıf eşlemesi değişmez)
    trng = random.Random(9090)
    for nick, cls in TR_BOTS:
        b = {"n": nick, "id0": "tr:" + nick, "lang": "tr", "mute": True, "c": cls, "kd": "lejyon", "lv": 0, "gear": round(trng.uniform(0.9, 1.15), 3), "chat": 0,
             "guildy": trng.random() < 0.6, "pet": "kirkurt", "mt": "", "cos": trng.random() < 0.25, "arena": 1000, "seed": trng.randint(1, 10**9), "plus": {}}
        if b["id0"] in known or taken(nick):
            row = S.q("SELECT id FROM users WHERE username = ?", (nick,), one=True)
            if row and S.kv_get("bot:%d" % row["id"]):
                have.add(row["id"])
            continue  # bu adı gerçek bir oyuncu almışsa atlanır
        salt, ph = TR_PW[nick]
        now = time.time()
        created = now - trng.uniform(1, 10) * 86400
        with S.LOCK:
            cur = S.db.execute("INSERT INTO users (username, login, pass_hash, salt, created, last_seen) VALUES (?, ?, ?, ?, ?, ?)", (nick, nick, ph, salt, created, created))
            S.db.commit()
            uid = cur.lastrowid
        start_values(b, random.Random(b["seed"]))
        b["kd"] = ["lejyon", "ejder"][len(have) % 2]
        bot_put(uid, b)
        have.add(uid)
        refresh_bot(uid, b, now)
    # Ülke botları: Kore, Filipinler, Vietnam, Almanya, Portekiz (10'ar); ilk bot ulusal loncayı kurar, diğerleri katılır
    nrng = random.Random(7070)
    for lang, (cty, gname, gtag, members) in NAT_BOTS.items():
        uids = []
        for i, (nick, cls) in enumerate(members):
            b = {"n": nick, "id0": "nat:" + nick, "lang": lang, "cty": cty, "c": cls, "kd": "lejyon", "lv": 0, "gear": round(nrng.uniform(0.9, 1.15), 3),
                 "chat": round(nrng.uniform(0.15, 0.6), 2), "guildy": False, "nat": lang, "lead": i == 0, "pet": "kirkurt", "mt": "", "cos": nrng.random() < 0.25,
                 "arena": 1000, "seed": nrng.randint(1, 10**9), "plus": {}}
            lv0 = 16 if i == 0 else nrng.choice(NAT_LV)
            if b["id0"] in known:
                uids.append(known[b["id0"]])
                continue
            if taken(nick):
                continue        # bu adı gerçek bir oyuncu almışsa atlanır
            salt, ph = NAT_PW[nick]
            now = time.time()
            created = now - nrng.uniform(1, 20) * 86400
            with S.LOCK:
                cur = S.db.execute("INSERT INTO users (username, login, pass_hash, salt, created, last_seen) VALUES (?, ?, ?, ?, ?, ?)", (nick, nick, ph, salt, created, created))
                S.db.commit()
                uid = cur.lastrowid
            start_values(b, random.Random(b["seed"]))
            b["lv"] = float(lv0)
            b["kd"] = ["lejyon", "ejder"][len(have) % 2]
            bot_put(uid, b)
            have.add(uid)
            refresh_bot(uid, b, now)
            uids.append(uid)
        nat_guild(lang, gname, gtag, [u for u in uids if (bot_get(u) or {}).get("rel", True)])
    ids = sorted(have)
    S.kv_set("bots", ids)
    # bir kerelik: yuva güçlendirme seviyelerini (slp) kayda yaz, profilde ekipmanların +N'i görünsün
    if not S.kv_get("bot_mig:slp"):
        now = time.time()
        for uid in ids:
            b = bot_get(uid)
            if b:
                try:
                    refresh_bot(uid, b, now)
                    bot_put(uid, b)
                except Exception:
                    traceback.print_exc()
        S.kv_set("bot_mig:slp", {"ts": now, "n": len(ids)})
    lv_mig = not S.kv_get("bot_mig:lv15")
    for uid in ids:
        b = bot_get(uid) or {}
        if not b or not b.get("rel", True):
            continue
        key = b.get("id0") or b.get("n", "")
        b["id0"] = key
        # ilk sürümde oluşan botlar: yeni nick + en fazla 15. seviyeden yeniden başlangıç
        if key in NICK and b.get("n") != NICK[key][0] and b.get("n") == key:
            rename(uid, b, NICK[key][0])
            b["lang"] = NICK[key][1]
        if lv_mig and not b.get("nat"):
            start_values(b, random.Random(b["seed"] + 15))
            with S.LOCK:
                st = load_state(uid)
                st.update({"eq": {}, "bag": [], "gold": 0})
                store_state(uid, st, time.time())
            S.q("DELETE FROM market WHERE seller_id = ? AND status = 'aktif'", (uid,), commit=True)
        bot_put(uid, b)
        sp = BOT_PW.get(key) or TR_PW.get(key[3:] if key.startswith("tr:") else "") or NAT_PW.get(key[4:] if key.startswith("nat:") else "")
        if sp:
            S.q("UPDATE users SET salt = ?, pass_hash = ? WHERE id = ? AND pass_hash != ?", (sp[0], sp[1], uid, sp[1]), commit=True)
        if lv_mig or b.get("dirty"):
            refresh_bot(uid, b, time.time())
            bot_put(uid, b)
    if lv_mig:
        S.kv_set("bot_mig:lv15", 1)
    if S.kv_get("bot_mig:kd") != len(ids):   # botlar üç krallığa eşit dağılır (sayı değişince yeniden)
        for i, uid in enumerate(ids):
            b = bot_get(uid)
            if b:
                b["kd"] = ["lejyon", "ejder"][i % 2]
                if b.get("rel", True):
                    refresh_bot(uid, b, time.time())
                bot_put(uid, b)
        S.kv_set("bot_mig:kd", len(ids))
    if not S.kv_get("bot_mig:pz1"):          # bir kerelik: botların eski ucuz pazar ilanları güncel piyasa fiyatına çekilir
        n = mk_reprice(ids, force=True)
        S.kv_set("bot_mig:pz1", n)
        print(f"[bot] {n} pazar ilanı güncel piyasa fiyatına getirildi", flush=True)
    kitap_mig(ids)
    return ids


def sessions_today(uid, b):
    """Botun bugünkü çevrimiçi aralıkları (İstanbul saatine göre, dakika). Saatler ve süreler her gün rastgele."""
    day = S.ist_day()
    rng = random.Random(f"{b['seed']}:{day}")
    out = []
    n = rng.choice([1, 2, 2, 3, 3, 3, 4]) if rng.random() < 0.95 else 0
    for _ in range(n):
        # oturumların çoğu gündüz ve akşam (10:00–24:00, gerçek oyuncular gibi); bir kısmı gece ya da sabah
        st = rng.randint(10 * 60, 24 * 60 - 1) if rng.random() < 0.75 else rng.randint(0, 24 * 60 - 1)
        out.append((st, st + rng.randint(20, 180)))
    return out


# ---------- çevrimiçi sırası: 24 saat boyunca her an 15–30 arası (değişken) bot çevrimiçi ----------
# Botlar sırayla gelir, işlerini yapar (20 dk–2 saat), çıkar; yerlerine başkaları gelir. Çıkan bot 1–5 saat dinlenir.
BOT_ON_MIN, BOT_ON_MAX = 20, 10 ** 6
ON = {}       # uid -> oturum bitişi
REST = {}     # uid -> bu zamana kadar dinlenir
ON_LOADED = [False]


def target_online(now):
    """Şu an olması gereken çevrimiçi bot sayısı (15–30): gece az, akşam çok; her 20 dakikada bir rastgele değişir."""
    t = time.gmtime(now + 3 * 3600)
    h = t.tm_hour + t.tm_min / 60
    base = 25 if 3 <= h < 8 else 40 if h < 12 else 55 if h < 18 else 70 if h < 24 else 40
    if h < 3:
        base = 45
    r = random.Random("ton:%d" % int(now // 1200))
    return max(BOT_ON_MIN, min(BOT_ON_MAX, base + r.randint(-10, 10)))    # her an en az 20 bot; üst sınır yok (tüm botlar çevrimiçi olabilir)


def schedule_online(now, active):
    if not ON_LOADED[0]:
        ON_LOADED[0] = True
        d = S.kv_get("bot_on") or {}
        ON.update({int(k): v for k, v in (d.get("on") or {}).items()})
        REST.update({int(k): v for k, v in (d.get("rest") or {}).items()})
    rng = random.Random()
    for uid in list(ON):
        b = active.get(uid)
        if b and b.get("esess") and b.get("sess", 0) < ON[uid]:   # enerjiyle gelen bot: enerjisi ve işleri bitince çıkar
            ON[uid] = max(now, b.get("sess", 0))
        if not b or ON[uid] <= now or b.get("off", 0) > now:       # süresi bitti ya da işini bitirip çıktı
            ON.pop(uid, None)
            if b:
                b.pop("esess", None)
            REST[uid] = now + rng.uniform(2, 3) * 3600              # 2-3 saat sonra yeniden gelir
    for uid in [u for u, t in REST.items() if t <= now]:
        REST.pop(uid, None)
    # enerjisi dolan her bot (dinlenmiyorsa) oyuna girer: macerada enerjisini harcar, arenaya, zindana... girer; işi bitince çıkar
    for uid, b in active.items():
        if uid in ON or REST.get(uid, 0) > now:
            continue
        try:
            if energy_login(b, now):
                ON[uid] = b["sess"]
                b["esess"] = True
                b.pop("off", None)
                b["lon"] = now
        except Exception:
            pass
    T = target_online(now)
    if len(ON) < T:
        free = [u for u in active if u not in ON and REST.get(u, 0) <= now and active[u].get("off", 0) <= now]
        if not free:     # herkes dinleniyorsa en uzun dinleneni çağır
            free = sorted([u for u in active if u not in ON], key=lambda u: REST.get(u, 0))[:T]
        rng.shuffle(free)
        # enerjisi dolu olan bot önce gelir (maceraya çıkmak ister)
        free.sort(key=lambda u: (0 if now - active[u].get("lon", 0) > 8 * 3600 else 1, 0 if active[u].get("en", 0) >= MAX_EN else 1))
        for uid in free[:T - len(ON)]:
            ON[uid] = now + rng.uniform(25, 120) * 60
            active[uid].pop("off", None)
            active[uid]["lon"] = now
    if len(ON) < BOT_ON_MIN:        # garanti: dinlenenler de dahil, en uzun dinleneni çağırarak alt sınırı doldur
        rest = sorted([u for u in active if u not in ON], key=lambda u: REST.get(u, 0))
        for uid in rest[:BOT_ON_MIN - len(ON)]:
            REST.pop(uid, None)
            ON[uid] = now + rng.uniform(25, 120) * 60
            active[uid].pop("off", None)
            active[uid]["lon"] = now
    elif len(ON) > T + 2:                                          # fazla kalabalıksa en erken çıkacaklar biraz erken çıkar
        for uid in sorted(ON, key=ON.get)[:len(ON) - T]:
            ON[uid] = min(ON[uid], now + rng.uniform(1, 6) * 60)
    S.kv_set("bot_on", {"on": {str(k): v for k, v in ON.items()}, "rest": {str(k): v for k, v in REST.items()}})


def is_online(uid, b, now):
    if TEST_ON:
        return True
    return ON.get(uid, 0) > now and (b.get("off", 0) <= now or len(ON) <= BOT_ON_MIN)


# ---------- gerçek oyuncularla aynı hızda ilerleme ----------
# Botlar gerçek oyuncuların seviye ve güç dağılımını izler: her botun bir "oyunculuk" payı vardır (0..1, adından türer);
# o yüzdelikteki gerçek oyuncunun seviyesinin gerisindeyse daha hızlı EXP kazanır ve iksir içip daha çok oynar, öndeyse yavaşlar.
# Gücü de aynı seviyedeki gerçek oyuncuların gücüne doğru yavaşça yaklaşır (ekipman kalitesi / gear katsayısı).
REF = {"t": 0, "lv": [], "pl": []}


def ref_update(now, force=False):
    if not force and now - REF["t"] < 600:
        return
    REF["t"] = now
    bots = set(bot_ids())
    try:
        gms = set(S.gm_names())
    except Exception:
        gms = set()
    lv, pl = [], []
    for r in S.q("SELECT id, username, meta FROM users WHERE last_seen > ?", (now - 14 * 86400,)):
        if r["id"] in bots or str(r["username"]).lower() in gms:
            continue
        try:
            m = json.loads(r["meta"] or "{}")
        except Exception:
            continue
        L, p = int(m.get("l") or 0), float(m.get("p") or 0)
        if L >= 2:
            lv.append(L)
        if L >= 3 and p > 0:
            pl.append((L, p))
    REF["lv"], REF["pl"] = sorted(lv), pl


def bot_skill(b):
    return (zlib.crc32(("skill:" + str(b.get("n"))).encode()) % 1000) / 999.0


def target_lv(b):
    lv = REF["lv"]
    if not lv:
        return None
    q = 0.1 + 0.8 * bot_skill(b)                 # en zayıf bot alt %10'da, en iyisi üst %10'un seviyesinde
    i = min(len(lv) - 1, int(q * (len(lv) - 1) + 0.5))
    return max(1, min(80, lv[i]))


def bot_geri(now, botmap):
    """Bir kerelik: hızlı yetişmede bir anda yükselen botlar 13-17. seviyeye geri alınır; ekipmanları ve güçleri seviyelerine göre yeniden kurulur."""
    if S.kv_get("bot_geri1"):
        return
    rng = random.Random()
    n = 0
    for uid, b in botmap.items():
        try:
            if float(b.get("lv") or 1) <= 18:
                continue
            b["lv"] = min(17.9, 5 + 11 * bot_skill(b) + rng.uniform(0, 1.5))   # eski dağılıma yakın: zayıf botlar 5-8, iyiler 15-17
            b["gear"] = round(rng.uniform(0.9, 1.15), 3)
            b["plus"] = {k: min(int(v), 4) for k, v in (b.get("plus") or {}).items()}
            with S.LOCK:
                st = load_state(uid)
                st["eq"] = make_eq(b, rng)
                st["bag"] = []
                store_state(uid, st, now)
            b["rfT"] = now
            refresh_bot(uid, b, now)
            bot_put(uid, b)
            n += 1
        except Exception:
            traceback.print_exc()
    S.kv_set("bot_geri1", {"ts": now, "n": n})
    print("[bot] %d bot 13-17. seviyeye geri alındı" % n, flush=True)


def catchup_tick(now, botmap):
    """Her 10 dakikada bir: gerçek oyuncuların gerisinde kalan botlar (çevrimdışı olsalar bile) zamanla yetişir.
    Gerideyken her 10 dakikada aradaki farkın küçük bir kısmı kadar ilerler (10 seviye gerideki bot günde ~6-7 seviye)."""
    bot_geri(now, botmap)
    if not REF["lv"]:
        return
    rng = random.Random()
    for uid, b in botmap.items():
        tl = target_lv(b)
        if tl is None:
            continue
        L0 = float(b.get("lv") or 1)
        if L0 >= tl - 0.3:
            continue
        b["lv"] = min(float(tl), L0 + 0.01 + (tl - L0) * 0.004)
        if int(b["lv"]) != int(L0):
            try:
                with S.LOCK:
                    st = load_state(uid)
                    if int(b["lv"]) // 10 != int(L0) // 10:      # yeni bölgeye geçince ekipmanının bir kısmını yeniler
                        for sl in list(st.get("eq") or {}):
                            if rng.random() < 0.5:
                                it = new_item(b, rng, slot=sl)
                                if sl == "silah":
                                    it["w"] = WEAPON[b["c"]]
                                if sl in ARMOR_SLOTS:
                                    it["at"] = ARMOR_OF[b["c"]]
                                st["eq"][sl] = it
                        store_state(uid, st, now)
                b["rfT"] = now
                refresh_bot(uid, b, now)
            except Exception:
                traceback.print_exc()
        bot_put(uid, b)


def target_power(b, L):
    pl = REF["pl"]
    if not pl:
        return None
    near = sorted(p for l_, p in pl if abs(l_ - L) <= 4)
    if len(near) >= 2:
        med = near[len(near) // 2]
    else:
        sc = sorted(p * (L / l_) ** 1.7 for l_, p in pl)
        med = sc[len(sc) // 2]
    return med * (0.75 + 0.5 * bot_skill(b))


def tier_of(L):
    return max(0, min(8, int(L) // 10))


TOK = {}


def api(uid, method, path, body=None, qs=None):
    """Bot, gerçek oyuncularla aynı sunucu uç noktalarını kullanır (tüm oyun kuralları geçerli). Hata olursa None."""
    fn = S.ROUTES.get((method, path))
    if not fn:
        return None
    for attempt in (0, 1):
        if uid not in TOK:
            TOK[uid] = S.new_session(uid)
        try:
            return fn(body or {}, "Bearer " + TOK[uid], qs or {})
        except S.HTTPException as e:
            if getattr(e, "code", 0) == 401 and attempt == 0:
                TOK.pop(uid, None)          # oturum silinmiş/süresi dolmuş: yenisini aç, bir kez daha dene
                continue
            return None
        except Exception:
            traceback.print_exc()
            return None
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
    if it["slot"] in ARMOR_SLOTS and it.get("at", ARMOR_OF[b["c"]]) != ARMOR_OF[b["c"]]:
        return False
    return True


def new_item(b, rng, slot=None, tier=None, rar=None):
    L = int(b["lv"])
    slot = slot or rng.choice([s for s in SLOTS if s != "kalkan" or b["c"] == "muhafiz" or rng.random() < 0.3])
    t = tier_of(L) if tier is None else tier
    if rar is None:
        rar = rng.choices(range(6), [30, 34, 24, 9, 2.6, 0.4])[0]
    it = {"id": "b%x" % rng.randint(1, 16**9), "slot": slot, "tier": t, "rar": rar, "plus": 0, "efs": [], "sockets": 2 if rar >= 2 else 1, "stones": []}
    if slot == "silah":
        it["w"] = WEAPON[b["c"]] if rng.random() < 0.8 else rng.choice(["kilic", "cift", "yay", "asa", "hancer"])
    if slot in ARMOR_SLOTS:   # Knight tarzı: zırh türü sınıfa bağlı
        it["at"] = ARMOR_OF[b["c"]] if rng.random() < 0.8 else rng.choice(["a", "d", "h"])
    return it


RAR_OLD = (0.75, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0)
RAR_NEW = (0.75, 1.0, 1.5, 3.5, 6.0, 10.2, 14.5)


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


# Efsun (oyundaki EFSUN_POOL ile aynı): (stat, en az, en çok, kademe büyümesi, grup w=silah a=zırh/kalkan j=takı)
EFS = [("st_main", 1, 3, .6, "w"), ("atk", 6, 14, 1.1, "wj"), ("crit", 1, 3, 0, "wj"), ("ls", .5, 1.5, 0, "w"), ("aspd", 3, 8, .3, "wj"),
       ("hp", 40, 100, 1.1, "aj"), ("def", 5, 12, 1.1, "a"), ("st_vit", 1, 3, .6, "aj"), ("dodge", 1, 2.5, 0, "a"),
       ("resF", 3, 7, .6, "a"), ("resL", 3, 7, .6, "a"), ("resP", 3, 7, .6, "a"), ("resM", 3, 7, .6, "a"), ("resC", 3, 7, .6, "a"),
       ("st_str", 1, 3, .6, "j"), ("st_agi", 1, 3, .6, "j"), ("st_int", 1, 3, .6, "j"), ("st_wis", 1, 3, .6, "j")]
EFS_KEYS = {"st_str", "st_vit", "st_agi", "st_int", "st_wis", "atk", "crit", "ls", "aspd", "hp", "def", "dodge", "resF", "resL", "resP", "resM", "resC"}
EFS_MAIN = {"kilic": "st_str", "cift": "st_str", "yay": "st_agi", "hancer": "st_agi", "asa": "st_int"}


def efs_slots(rar):
    return max(1, min(6, int(rar or 0)))


def efs_roll(rng, it):
    g = "w" if it.get("slot") == "silah" else "a" if it.get("slot") in ARMOR_SLOTS or it.get("slot") == "kalkan" else "j"
    k, lo, hi, gr, _ = rng.choice([e for e in EFS if g in e[4]])
    if k == "st_main":
        k = EFS_MAIN.get(it.get("w"), "st_str")
    v = rng.uniform(lo, hi) * (1 + int(it.get("tier", 0) or 0) * gr) * (1 + int(it.get("rar", 0) or 0) * 0.12)
    return {"k": k, "v": round(v, 1) if k in ("crit", "ls", "dodge") else max(1, round(v))}


def efs_fix(rng, it):
    """Eski statlı efsunları yeni statlardan yeniden çeker (satır sayısı korunur)."""
    e = it.get("efs") or []
    if e and any((not isinstance(x, dict)) or x.get("k") not in EFS_KEYS for x in e):
        it["efs"] = [efs_roll(rng, it) for _ in range(min(len(e), efs_slots(it.get("rar"))))]
        return True
    return False


def load_state(uid):
    r = S.q("SELECT state FROM saves WHERE user_id = ?", (uid,), one=True)
    try:
        return json.loads(r["state"]) if r else {}
    except Exception:
        return {}


def store_state(uid, st, now):
    S.q("INSERT INTO saves (user_id, state, rev, updated) VALUES (?, ?, 1, ?) ON CONFLICT(user_id) DO UPDATE SET state = excluded.state, updated = excluded.updated",
        (uid, json.dumps(st, ensure_ascii=False, separators=(",", ":")), now), commit=True)


BOT_TITLES = [  # (id, istatistik, eşik) · oyundaki ünvan listesiyle aynı kimlikler (v2.js TITLES)
    ("avci1", "kills", 25), ("avci2", "kills", 250), ("avci3", "kills", 1000), ("avci4", "kills", 5000), ("avci5", "kills", 20000),
    ("boss1", "bosses", 10), ("boss2", "bosses", 50), ("boss3", "bosses", 250), ("boss4", "bosses", 1000),
    ("arena1", "arenaW", 10), ("arena2", "arenaW", 100), ("arena3", "arenaW", 500), ("arena4", "arenaW", 1500),
    ("kule1", "tower", 10), ("kule2", "tower", 30), ("kule3", "tower", 60), ("kule4", "tower", 100),
    ("dem1", "maxPlus", 5), ("dem2", "maxPlus", 7), ("dem3", "maxPlus", 9), ("dem4", "maxPlus", 10),
    ("lv0", "level", 5), ("lv1", "level", 10), ("lv2", "level", 20), ("lv3", "level", 30), ("lv4", "level", 40), ("lv5", "level", 60), ("lv6", "level", 80),
    ("kos1", "costumes", 1), ("zen1", "gold", 1e6), ("zen2", "gold", 1e7), ("zen3", "gold", 1e8),
    ("lonca1", "guild", 1), ("lonca2", "guildHead", 1), ("mitik1", "mythic", 1),
]


def bot_titles(uid, b, st):
    """Botun kazandığı ünvanlar: oyuncularla aynı kurallar (seviye, kule katı, arena galibiyeti, en yüksek +, servet, lonca…).
    Kesilen yaratık ve boss sayısı bot için tutulmadığından seviyesine göre tahmin edilir."""
    L = int(b["lv"])
    eq = st.get("eq") or {}
    head = bool(b.get("lead")) or bool(S.q("SELECT 1 FROM gmembers WHERE user_id = ? AND role = 'baskan'", (uid,), one=True))
    stat = {"kills": int(L ** 1.6 * 12), "bosses": int(L * 2.2), "arenaW": int(b.get("aw", 0)), "tower": max(0, int(b.get("tw", 1)) - 1),
            "maxPlus": max([int(v) for v in (b.get("plus") or {}).values()] + [0]), "level": L, "costumes": 1 if b.get("cos") else 0,
            "gold": int(st.get("gold", 0)), "guild": 1 if b.get("gtag") else 0, "guildHead": 1 if head else 0,
            "mythic": 1 if any(isinstance(it, dict) and it.get("rar", 0) >= 5 for it in eq.values()) else 0}
    return [tid for tid, k, n in BOT_TITLES if stat.get(k, 0) >= n]


def pick_title(b, owned, now):
    """Ünvan seçimi: her botun kendi huyu var (kimi hiç ünvan takmaz); takanlar sahip oldukları arasından rastgele birini seçer,
    arada bir değiştirir ya da çıkarır."""
    if "ttw" not in b:
        b["ttw"] = round(random.uniform(0.35, 0.95), 2) if random.random() < 0.8 else 0.0   # ünvan takma isteği
    day = S.ist_day()
    cur = b.get("tt", "")
    if cur and cur not in owned:
        cur = ""
    if b.get("ttd") != day or not cur and owned and b.get("ttn") != len(owned):
        b["ttd"], b["ttn"] = day, len(owned)
        if not owned or random.random() > b["ttw"]:
            cur = ""                                    # bugün ünvan takmıyor
        elif not cur or random.random() < 0.25:
            cur = random.choice(owned)                  # sahip olduklarından rastgele biri
    b["tt"] = cur
    return cur


BOT_PT = {"muhafiz": (22, 30), "akinci": (32, 18), "buyucu": (38, 14), "mistik": (30, 20), "fedai": (30, 16), "binici": (34, 26), "ruhban": (40, 26)}   # istemcideki PT_REC: (hasar statı %, dayanıklılık %)


def refresh_bot(uid, b, now, st=None):
    """Ekipmana, güçlendirme ve seviyeye göre istatistikleri (meta) yeniler; kayıt yoksa ekipman oluşturur."""
    L = int(b["lv"])
    rng = random.Random(f"{b['seed']}:{L}")
    with S.LOCK:
        st = st if st is not None else load_state(uid)
        if not st.get("eq"):
            st.update({"name": b["n"], "eq": make_eq(b, rng), "bag": [], "gold": int((2000 + L * 400) * 0.05), "mats": {"iksir": rng.randint(5, 40)}})
        st.update({"name": b["n"], "level": L, "cls": b["c"], "kingdom": b["kd"]})
        eq = st["eq"]
        for _it in list(eq.values()) + list(st.get("bag") or []):   # Knight tarzı eşyaya geçiş: zırh türü, Binici çift el kılıcı
            if isinstance(_it, dict):
                if _it.get("slot") in ARMOR_SLOTS and not _it.get("at"):
                    _it["at"] = ARMOR_OF.get(b["c"], "a")
                if _it.get("slot") == "silah" and b["c"] == "binici" and _it.get("w", "kilic") == "kilic":
                    _it["w"] = "cift"
                _it.pop("set", None)
        for _s in ("pantolon", "kemer"):   # yeni yuvalar boşsa doldur
            if _s not in eq:
                eq[_s] = new_item(b, rng, slot=_s)
        avg = sum(score(it) for it in eq.values()) / max(1, len(eq))
        q_ = 1 + (avg - tier_of(L) * 10 - 2) * 0.03          # ekipman kalitesi
        pl = b.setdefault("plus", {})
        st["slp"] = {s_: int(pl.get(s_, 0)) for s_ in SLOTS}            # oyuncularla aynı: yuva güçlendirme seviyeleri
        st["slg"] = {s_: 1 for s_ in SLOTS if pl.get(s_, 0) > 0}
        pavg = sum(pl.get(s, 0) for s in eq) / max(1, len(eq))
        pm = 1 + 0.18 * pavg + 0.008 * pavg * pavg             # güçlendirme çarpanı (oyundaki gibi)
        efs = {}
        for it in eq.values():
            efs_fix(rng, it)
            for e in it.get("efs") or []:
                efs[e["k"]] = efs.get(e["k"], 0) + e["v"]
        r = S.sim.ref_hero(L)
        g = b["gear"] * q_ * (1 + (pm - 1) * 0.35)
        # Nadirlik güç çarpanı (oyuncularla aynı): Destansı ×3,5 · Efsanevi ×6 · Mitik ×10,2 · İlahi ×14,5 (eski ×2 / ×2,5 / ×3 / ×4).
        # Temel kahraman değeri eski çarpanlarla ayarlı; ekipmanın gücü kahramanın ~%70'i sayılır.
        _rm = [RAR_NEW[min(6, max(0, int(it.get("rar", 0) or 0)))] / RAR_OLD[min(6, max(0, int(it.get("rar", 0) or 0)))] for it in eq.values()]
        g *= 1 + 0.7 * (sum(_rm) / max(1, len(_rm)) - 1)
        cls = b["c"]
        hp = r["hp"] * g * (1.25 if cls == "muhafiz" else 1.1 if cls == "binici" else 0.9 if cls in ("buyucu", "fedai") else 1.0) + efs.get("hp", 0) + 14 * efs.get("st_vit", 0)
        dmg_k = "mdmg" if cls in ("buyucu", "mistik", "ruhban") else "pdmg"
        atk = r["atk"] * g * (1.15 if cls in ("buyucu", "fedai", "akinci", "binici") else 0.9 if cls == "muhafiz" else 1.0) + efs.get("atk", 0) + 1.2 * (efs.get("st_str", 0) + efs.get("st_agi", 0) + efs.get("st_int", 0))
        df = r["def"] * g * (1.3 if cls == "muhafiz" else 0.9) + efs.get("def", 0) + efs.get("st_vit", 0)
        # stat puanları (oyuncuların önerilen dağılımı gibi): Güç/Zeka %0,12 hasar, Dayanıklılık %0,1 can + %0,06 savunma
        _pts = 5 * max(0, L - 1)
        _dm, _vt = BOT_PT.get(cls, (30, 20))
        atk *= 1 + _pts * _dm / 100 * 0.0012
        hp *= 1 + _pts * _vt / 100 * 0.001
        df *= 1 + _pts * _vt / 100 * 0.0006
        crit = round(8 + L * 0.25 + (6 if cls in ("fedai", "akinci") else 0) + efs.get("crit", 0))
        block = 0          # Blok ve Kritik Hasarı oyundan kaldırıldı
        cd = 60
        ls = round(L * 0.06) + efs.get("ls", 0)
        wp = pl.get("silah", 0) if pl.get("silah", 0) >= 5 else 0
        low = min((pl.get(s, 0) for s in eq), default=0)
        au = low if low >= 5 and len(eq) >= (10 if cls == "muhafiz" else 9) else 0
        _rk = max(1, int(b.get("rk", 1) or 1))   # rütbe bonusu (gerçek oyuncudaki gibi: sırayla +%0,5 saldırı/can/savunma)
        _rb = [0.0, 0.0, 0.0]
        for _k in range(2, _rk + 1):
            _rb[(_k - 2) % 3] += 0.5
        atk *= 1 + _rb[0] / 100
        hp *= 1 + _rb[1] / 100
        df *= 1 + _rb[2] / 100
        # Talent ağacı (gerçek oyuncudaki gibi seviye başına 1 puan): ortalama dağılımda puan başına ~%0,14 hasar, %0,14 can, %0,1 savunma
        _tp = max(0, L)
        atk *= 1 + _tp * 0.14 / 100
        hp *= 1 + _tp * 0.14 / 100
        df *= 1 + _tp * 0.10 / 100
        power = hp * 0.22 + atk * 2.4 + df * 1.9 + crit * 14 + ls * 20
        tp = target_power(b, L)
        if tp and power > 0:
            ratio = tp / power
            b.pop("gfix", None)
            k = max(0.97, min(1.04, ratio ** 0.35))   # gerçek oyunculara zamanla, yavaş yavaş yaklaşır
            b["gear"] = round(max(0.3, min(25.0, float(b.get("gear", 1)) * k)), 4)
        sets = {}
        for it in eq.values():
            if it.get("set"):
                sets[it["set"]] = sets.get(it["set"], 0) + 1
        sp = ""   # eski set pasifleri kaldırıldı (Knight tarzı setler yalnızca stat bonusu verir)
        sk = f"{cls}_ejder" if b.get("cos") and f"{cls}_ejder" in S.EJDER_KOSTUM and L >= 30 else ""
        fix_old(b)
        pt = f"{ {'rengeyigi': 'ren'}.get(b['pet'], b['pet'])}{1 + min(2, L // 25)}" if b.get("pet") else ""
        owned = bot_titles(uid, b, st)
        tt = pick_title(b, owned, now)
        st["titles"] = {"owned": owned, "on": tt or None}
        _kh = zlib.crc32(("kanat:" + b["n"]).encode())
        kn = "ev_%s_%d" % (S.EVK_TYPES[_kh % len(S.EVK_TYPES)], max(1, min(10, 1 + (L - 10) // 8 + (_kh // 7) % 2))) if L >= 10 and _kh % 3 else ""   # evrimleşen kanat
        st["wings"] = {"owned": [kn] if kn else [], "on": kn or None}
        meta = {"c": cls, "kd": b["kd"], "l": L, "p": round(power), "a": int(b.get("arena", 1000)), "k": max(1, int(L * 0.8)),
                "hp": round(hp), "atk": round(atk), "def": round(df), "crit": crit, "block": block, "cd": cd, "ls": ls, "dg": round(min(25, 2 + efs.get("dodge", 0)), 1),
                "rs": [round(efs.get(k_, 0)) for k_ in ("resF", "resI", "resL", "resM", "resP", "resC")],
                "sk": sk, "pt": pt, "pb": [b["pet"], max(1, min(30, int(L * 0.4)))] if b.get("pet") in S.sim.PET_SK else None, "mt": b.get("mt", ""), "wp": wp, "au": au, "g": b.get("gtag", ""), "sp": sp, "tt": tt, "rk": max(1, int(b.get("rk", 1) or 1)), "kn": kn,
                "sk3": bot_skl(b, st),
                # Çabukluk: silah tabanı + önerilen dağılımdaki Çeviklik payı (oyuncudaki PT_REC ile aynı, seviye başına 3 puan)
                "as": round({"fedai": 120, "akinci": 80, "muhafiz": 50, "buyucu": 30, "mistik": 30, "ruhban": 30, "binici": 0}.get(cls, 0)
                            + 3 * max(0, L - 1) * {"akinci": .60, "fedai": .45, "muhafiz": .15, "binici": .15, "buyucu": .10}.get(cls, 0) + efs.get("aspd", 0))}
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


# ---------- gerçek oyun kuralları: enerji, macera, tecrübe, günlük görevler, kule ----------
EXP_MULT = 0.25                      # oyundaki gibi (game.js EXP_MULT)
MAX_EN, EN_SEC = 100, 180            # en fazla 100 dayanıklılık, 3 dakikada 1 dolar
FIGHT_SEC = 25                       # bir macera savaşının ortalama süresi (sn)
GT_DROP_MOB = [0.015, 0.004, 0.00075, 0.00005, 0]
GT_DROP_BOSS = [0.175, 0.06, 0.0125, 0.001, 0]
ZONE_LV = [(1, 10), (10, 20), (20, 30), (30, 40), (40, 50), (50, 60), (60, 70), (70, 80)]
BOSS_DAY = 3
QUEST_DEF = [("kill", 30, {"gems": 10}), ("boss", 1, {"toz": 1}), ("arena", 3, {"gems": 8}), ("upg", 3, {"gold": 3000}),
             ("tower", 2, {"gems": 6}), ("wb", 1, {"toz": 1})]
QUEST_BONUS = 50


def exp_need(L):
    # oyuncularla aynı seviye eğrisi: 20-39 ×1,5 · 40-59 ×3,2 · 60+ ×6,2
    return int((50 * L ** 1.6 + 50) * (1 if L < 20 else 1.5 if L < 40 else 3.2 if L < 60 else 6.2))


def energy_tick(b, now):
    """Dayanıklılık oyunda değilken de dolar (3 dk'da 1, en fazla 100)."""
    if "en" not in b:
        b["en"], b["enAt"] = MAX_EN, now
    if b["en"] >= MAX_EN:
        b["enAt"] = now
        return
    n = int((now - b.get("enAt", now)) // EN_SEC)
    if n > 0:
        b["en"] = min(MAX_EN, b["en"] + n)
        b["enAt"] = now if b["en"] >= MAX_EN else b["enAt"] + n * EN_SEC


def add_exp(b, n):
    """Oyundaki addExp: tecrübe çarpanı, seviye atlama, seviye atlayınca dayanıklılık dolar. b['lv'] = seviye + ilerleme oranı."""
    L = int(b["lv"])
    tl = target_lv(b)
    k = 1.0 if tl is None else min(3.0, 1 + (tl - L) * 0.25) if tl > L else 0.6 if L > tl + 2 else 1.0
    n = round(n * EXP_MULT * k)
    if L >= 80:
        return 0
    cur = (b["lv"] - L) * exp_need(L) + n
    up = False
    while L < 80 and cur >= exp_need(L):
        cur -= exp_need(L)
        L += 1
        up = True
    b["lv"] = float(L) if L >= 80 else L + min(cur / exp_need(L), 0.999)
    if up:
        b["en"] = max(b.get("en", 0), MAX_EN)
    return n


def quest(b, k, n=1):
    day = S.ist_day()
    qd = b.get("qd")
    if not qd or qd.get("d") != day:
        qd = b["qd"] = {"d": day, "c": {}, "done": [], "bonus": False}
    qd["c"][k] = qd["c"].get(k, 0) + n


def quests_check(b, st):
    """Tamamlanan günlük görevlerin ödülünü alır; hepsi bitince +50 elmas."""
    quest(b, "_", 0)
    qd = b["qd"]
    mats = st.setdefault("mats", {})
    for k, need, rew in QUEST_DEF:
        if k not in qd["done"] and qd["c"].get(k, 0) >= need:
            qd["done"].append(k)
            b["gems"] = int(b.get("gems", 0)) + rew.get("gems", 0)
            st["gold"] = int(st.get("gold", 0)) + int(rew.get("gold", 0) * S.GOLD_K)
            if rew.get("toz"):
                mats["toz"] = mats.get("toz", 0) + rew["toz"]
    if not qd["bonus"] and len(qd["done"]) >= len(QUEST_DEF):
        qd["bonus"] = True
        b["gems"] = int(b.get("gems", 0)) + QUEST_BONUS


def drop_mats(mats, tbl, rng):
    for i, p in enumerate(tbl):
        if rng.random() < p:
            mats[f"gt{i + 1}"] = mats.get(f"gt{i + 1}", 0) + 1


def fight(b, st, rng, boss):
    """Bir macera savaşı (normal düşman ya da bölge bossu). Kazanırsa oyundaki ödülleri alır."""
    L = int(b["lv"])
    zi = min(7, L // 10)
    zmin, zmax = ZONE_LV[zi]
    if boss:
        if L < zmax - 3:
            if zi == 0:
                return False
            zi -= 1
            zmin, zmax = ZONE_LV[zi]
        Lm = zmax
        p = 0.72 + 0.04 * min(5, L - Lm) - 0.1 * max(0, Lm - L)
    else:
        Lm = max(zmin, min(zmax, rng.randint(L - 2, L + 1)))
        p = 0.94 - 0.08 * max(0, Lm - L)
    p = max(0.05, min(0.98, p * (0.9 + 0.1 * b.get("gear", 1))))
    if rng.random() > p:
        return False
    mats = st.setdefault("mats", {})
    exp = (14 + Lm * 8) * (6 if boss else 1)
    if L > Lm + 5:
        exp *= 0.3
    add_exp(b, exp)
    st["gold"] = int(st.get("gold", 0)) + int((8 + Lm * 6) * rng.uniform(0.8, 1.2) * (8 if boss else 1) * S.GOLD_K)
    if rng.random() < (0.03 if boss else 0.003):        # Yetenek Kitabı: oyuncularla aynı şans, tüm sınıflar eşit
        k = rng.choice(S.KITAPLAR)
        mats[k] = mats.get(k, 0) + 1
    tier = min(8, zi + (1 if rng.random() < 0.15 else 0))
    if boss:
        drop_mats(mats, GT_DROP_BOSS, rng)
        mats["toz"] = mats.get("toz", 0) + S.toz_k(rng.randint(1, 2))
        b["gems"] = int(b.get("gems", 0)) + rng.randint(5, 10)
        for _ in range(2 if rng.random() < 0.5 else 1):
            if rng.random() >= S.DROP_K:   # ekipman düşüşü oyuncularla aynı: %30
                continue
            give(b, st, new_item(b, rng, tier=tier, rar=rng.choices(range(6), [8, 30, 36, 18, 6.5, 1.5])[0]))
        quest(b, "boss")
    else:
        drop_mats(mats, GT_DROP_MOB, rng)
        if rng.random() < 0.08:
            mats["iksir"] = mats.get("iksir", 0) + 1
        if rng.random() < 0.02:
            b["gems"] = int(b.get("gems", 0)) + 1
        if rng.random() < 0.14 * S.DROP_K:
            give(b, st, new_item(b, rng, tier=tier))
        quest(b, "kill")
    return True


def adventure(uid, b, st, now, rng):
    """Enerjisi oldukça maceraya çıkar: normal savaş 2, bölge bossu 6 dayanıklılık (bölge bossu günde 3 kez)."""
    energy_tick(b, now)
    if int(b["lv"]) >= 80 or rng.random() < 0.15:      # arada pazara, sohbete bakar
        return False
    day = S.ist_day()
    if b.get("bd", {}).get("d") != day:
        b["bd"] = {"d": day, "n": 0}
    tl = target_lv(b)
    if b.get("en", 0) < 2 and tl is not None and tl - int(b["lv"]) >= 1:
        if b.get("pot", {}).get("d") != day:
            b["pot"] = {"d": day, "n": 0}
        if b["pot"]["n"] < 5:
            b["pot"]["n"] += 1
            b["en"] = MAX_EN
    fought = False
    n = TICK / FIGHT_SEC
    tries = int(n) + (1 if rng.random() < n - int(n) else 0)
    for _ in range(tries):
        if b["en"] >= 6 and b["bd"]["n"] < BOSS_DAY and rng.random() < 0.06:
            b["en"] -= 6
            b["bd"]["n"] += 1
            fight(b, st, rng, True)
            fought = True
        elif b["en"] >= 2:
            b["en"] -= 2
            fight(b, st, rng, False)
            fought = True
    return fought


def energy_login(b, now):
    """Çevrimdışı bot: dayanıklılığı dolunca kesin oyuna girer (gündüz birkaç dakika–45 dk içinde, gece uyuduğu için daha geç)
    ve maceraya çıkıp enerjisini bitirene kadar oynar. Döndürür: bu tikte oturum başladı mı."""
    if b.get("sess", 0) > now:
        return False
    energy_tick(b, now)
    if b.get("en", 0) < MAX_EN:
        b.pop("wantAt", None)
        return False
    if not b.get("wantAt"):
        h = time.gmtime(now + 3 * 3600).tm_hour
        night = 1 <= h < 8
        b["wantAt"] = now + (random.uniform(30, 300) if night else random.uniform(2, 45)) * 60
        return False
    if now < b["wantAt"]:
        return False
    b.pop("wantAt", None)
    b["sess"] = now + random.uniform(60, 180) * 60      # en fazla bu kadar; enerjisi bitince birkaç dk içinde çıkar
    b.pop("off", None)
    return True


def equip_best(b, st):
    bag = st.get("bag") or []
    st["bag"] = []
    for it in sorted(bag, key=score, reverse=True):
        if can_use(b, it) and score(it) > score(st["eq"].get(it["slot"])):
            old = st["eq"].get(it["slot"])
            st["eq"][it["slot"]] = it
            if old:
                st["bag"].append(old)
            b["dirty"] = True
        else:
            st["bag"].append(it)


def play_mode(b, now, rng):
    """Oyuncu gibi ritim: bir süre savaşır (5-25 dk), sonra kısa mola verir (2-10 dk), sonra yine maceraya döner."""
    if now >= b.get("mdu", 0):
        if b.get("md") == "savas":
            b["md"], b["mdu"] = "mola", now + rng.uniform(2, 10) * 60
        else:
            b["md"], b["mdu"] = "savas", now + rng.uniform(5, 25) * 60
        if "mdu0" not in b:                       # ilk girişte herkes aynı anda savaşmasın
            b["mdu0"] = 1
            if rng.random() < 0.4:
                b["md"], b["mdu"] = "mola", now + rng.uniform(1, 8) * 60
    return b["md"]


def tower_try(uid, b, now):
    """Kule: günde birkaç kat dener; kazanınca elmas, 5 katta bir toz, 10 katta bir koruma + şans parşömeni."""
    if random.random() > (0.03 if b.get("md") == "mola" else 0.005):
        return
    b["busyT"] = now + random.uniform(40, 120)    # kulede savaşırken "savaşta" görünür
    day = S.ist_day()
    if b.get("twd") != day:
        b["twd"], b["twn"] = day, 0
    if b["twn"] >= 4:
        return
    b["twn"] += 1
    f = int(b.get("tw", 1))
    L = int(b["lv"])
    p = max(0.05, min(0.95, 1.05 - f / (L * 1.6 + 8)))
    if random.random() > p:
        return
    with S.LOCK:
        st = load_state(uid)
        mats = st.setdefault("mats", {})
        b["gems"] = int(b.get("gems", 0)) + 3 + (f // 5) * 2
        if f % 5 == 0:
            mats["toz"] = mats.get("toz", 0) + S.toz_k(1)
        store_state(uid, st, now)
    b["tw"] = f + 1
    quest(b, "tower")


# ---------- davranışlar ----------
def act_online(uid, b, now, online_ids):
    rng = random.Random()
    S.q("UPDATE users SET last_seen = ? WHERE id = ?", (now, uid), commit=True)
    if b.get("ttd") != S.ist_day():
        b["dirty"] = True                     # günde bir kez ünvanını gözden geçirir (takar, değiştirir ya da çıkarır)
    seen = b.get("seen")
    b["seen"] = now
    with S.LOCK:
        st = load_state(uid)
        if not st.get("eq"):
            refresh_bot(uid, b, now)
            st = load_state(uid)
        mats = st.setdefault("mats", {})
        # macera: enerjisi oldukça kendi seviyesine uygun bölgede savaşır (gerçek oyunun kuralları)
        fought = adventure(uid, b, st, now, rng) if play_mode(b, now, rng) == "savas" else False
        quests_check(b, st)
        # güçlendirme (Demirci): 3 Güçlendirme Taşı ile yuva basar; Şans Parşömeni (+şans); başarısızlıkta 1 kademe düşer, eşya kaybolmaz
        mats = st.setdefault("mats", {})
        pl = b.setdefault("plus", {})
        stones = sum(mats.get(f"gt{i}", 0) for i in range(1, 6))
        if rng.random() < 0.03 and st["eq"] and stones >= 3:
            # oyuncu gibi: önce silahı basar (parlama +5'te başlar), arada en düşük parçayı yükseltir
            lowest = min(st["eq"], key=lambda k: pl.get(k, 0))
            s_ = "silah" if "silah" in st["eq"] and (rng.random() < 0.55 or pl.get("silah", 0) <= pl.get(lowest, 0)) else lowest
            lv = pl.get(s_, 0)
            if lv < 10:
                need = [3, 8, 22, 60, 160, 440, 1200, 3300, 9600, 38400][lv]
                # Demirci'de 4 taşı birleştirip bir üst taşa çevirir (oyunun kuralı), hedef yüksekse daha çok birleştirir
                for i in range(1, 5):
                    if need >= [8, 22, 160, 1200][i - 1] and (i < 2 or s_ == "silah" or lv >= 4):
                        keep = 3 if i == 1 and need < 60 else 0
                        n = max(0, mats.get(f"gt{i}", 0) - keep) // 4
                        if n:
                            mats[f"gt{i}"] -= n * 4
                            mats[f"gt{i + 1}"] = mats.get(f"gt{i + 1}", 0) + n
                cap = 5 if (s_ == "silah" or lv >= 4) else 2     # değerli taşları silaha saklar, diğer parçaları ucuz taşlarla basar
                best = sorted((i for i in range(1, cap + 1) for _ in range(mats.get(f"gt{i}", 0))), reverse=True)[:3]
                val = sum([1, 4, 16, 64, 256][t - 1] for t in best)
                luck = 0.25 if mats.get("muhur", 0) > 0 and lv >= 4 else 0
                chance = min(1.0, val / need * (1 + luck))
                risky = lv >= 3
                # şans çok düşükse ya da +5 üstünde koruma parşömeni yoksa çoğu zaman bekler, taş biriktirir (bazen sabırsızlanıp dener)
                if len(best) == 3 and (chance >= (0.45 if risky else 0.3) or rng.random() < 0.08):
                    quest(b, "upg")
                    for t in best:
                        mats[f"gt{t}"] -= 1
                    if luck:
                        mats["muhur"] -= 1
                    if rng.random() < chance:
                        pl[s_] = lv + 1
                    elif lv >= 1:
                        pl[s_] = lv - 1
                    b["dirty"] = True
        # efsun: Efsun Tozu harcar
        if rng.random() < 0.01 and st["eq"] and mats.get("toz", 0) > 0:
            it = rng.choice(list(st["eq"].values()))
            n = min(efs_slots(it.get("rar")), len(it.get("efs") or []) + 1)
            mats["toz"] -= 1
            it["efs"] = [efs_roll(rng, it) for _ in range(n)]
            b["dirty"] = True
        store_state(uid, st, now)
    if now - b.get("rfT", 0) > 1200:
        b["rfT"], b["dirty"] = now, True
    if int(b["lv"]) != b.get("metaL") or b.get("dirty"):
        lvup = int(b["lv"]) != b.get("metaL")
        if lvup:
            with S.LOCK:
                st = load_state(uid)
                equip_best(b, st)          # yeni seviyede giyebildiği çantadaki daha iyi eşyaları kuşanır
                store_state(uid, st, now)
        refresh_bot(uid, b, now)
    # kasabada savaşta/meşgul görünme
    # savaşırken "savaşta", demirci/pazar/kule gibi işlerdeyken bazen "meşgul", molada boşta görünür
    with S.LOCK:
        if fought or b.get("busyT", 0) > now:
            S.TOWN_BZ[uid] = (1, now)
        elif b.get("md") == "savas" and rng.random() < 0.03:
            S.TOWN_BZ[uid] = (2, now)
        elif S.TOWN_BZ.get(uid, (0, 0))[0] == 1 or rng.random() < 0.05:
            S.TOWN_BZ.pop(uid, None)
    # enerjisi bitince: enerji için girdiyse birkaç dakika içinde çıkar; diğer oturumlarda da çoğu zaman bir süre sonra çıkar
    if b.get("en", 100) < 2 and not TEST_ON:
        if b.get("sess", 0) > now:
            b["sess"] = min(b["sess"], now + rng.uniform(2, 15) * 60)
        elif rng.random() < TICK / 2400:
            b["off"] = now + rng.uniform(1, 4) * 3600
    for fn in (rutbe_try, wb_try, dg_try, guild_try, guild_events_try, tourn_try, market_try, kitap_try, maden_try, order_try, kervan_try, mail_claim, shop_try, el_try, arena_try, mat_shop_try, tower_try, donate_try, leader_try):
        try:
            fn(uid, b, now)
        except Exception:
            traceback.print_exc()


def wb_try(uid, b, now):
    c = S.wb_cycle()
    if S.wb_state(c, now) != "kayit" or b.get("wb") == c["gen"]:
        return
    left = c["close"] - now
    # kayıt boyunca ara ara katılırlar; kapanışa yaklaştıkça çevrimiçi botların çoğu kaydolur
    if random.random() < (0.02 if left > 1800 else 0.15 if left > 600 else 0.5):
        if api(uid, "POST", "/api/wb/join") is not None:
            b["wb"] = c["gen"]
            quest(b, "wb")


def dg_try(uid, b, now, force=False):
    if not force and random.random() > 0.12:
        return
    if S.dg_used(uid) >= S.DG_LIMIT or S.q("SELECT 1 FROM dg_queue WHERE user_id = ?", (uid,), one=True):
        return
    L = int(b["lv"])
    ok = [d for d in S.sim.DUNGEONS if L - 20 <= d["lv"] <= L]
    if not ok:
        return
    ids = set(active_ids())
    waiting = {}
    for r in S.q("SELECT dg, user_id FROM dg_queue"):
        waiting.setdefault(r["dg"], []).append(r["user_id"])
    real = [d for d in ok if any(x not in ids for x in waiting.get(d["id"], []))]
    if real:
        d = random.choice(real)          # gerçek oyuncunun beklediği sıraya katılır
    elif force or random.random() < 0.35:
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
    ids = active_ids()
    nb = {r["guild_id"]: r["n"] for r in S.q(f"SELECT guild_id, COUNT(*) n FROM gmembers WHERE user_id IN ({','.join('?' * len(ids))}) GROUP BY guild_id", tuple(ids))} if ids else {}
    gs = [g for g in gs if 1 <= g["n"] < S.G_MAX - 2 and nb.get(g["id"], 0) < 8]   # bir loncada en fazla 8 bot
    if not gs:
        return
    g = random.choice(gs)
    if api(uid, "POST", "/api/guild/join", {"id": g["id"]}) is None:
        return
    b["gtag"] = g["tag"]
    b["dirty"] = True
    if random.random() < 0.15:
        STATE["chatq"].append((now + random.uniform(15, 60), uid, f"lonca:{g['id']}", random.choice(["hi guys", "hello", "thx", "hey all", "hi :)"])))


def rutbe_try(uid, b, now):
    """Bot da gerçek oyuncu gibi: yeterli savaş puanı ve onuru olunca rütbe atlar (onur harcar)."""
    if "rk" not in b:   # ilk kez: Acemi rütbesi ve meta yenilemesi
        b["rk"], b["dirty"] = 1, True
        return
    r = max(1, int(b.get("rk", 1) or 1))
    if r >= S.RT_MAX or random.random() > 0.5:
        b["rk"] = r
        return
    n = r + 1
    if int(b.get("sp", 0)) >= S.RT_SP[n] and int(b.get("onur", 0)) >= S.RT_ONUR[n]:
        b["onur"] = int(b.get("onur", 0)) - S.RT_ONUR[n]
        b["rk"] = n
        b["dirty"] = True   # meta yenilensin: rütbe ikonu herkese görünür
        if n % 5 == 0 and random.random() < 0.6:
            S.sys_chat("savas", f"{b['n']} {RT_NAMES[n - 1]} rütbesine yükseldi!")
    else:
        b["rk"] = r


RT_NAMES = ['Acemi', 'Er', 'Kıdemli Er', 'Onbaşı', 'Çavuş', 'Alp', 'Alp Er', 'Bahadır', 'Kıdemli Bahadır', 'Alpagut',
            'Yüzbaşı', 'Kıdemli Yüzbaşı', 'Binbaşı', 'Kıdemli Binbaşı', 'Tümenbaşı', 'Tarkan', 'Tudun', 'Bey', 'Ulu Bey', 'Beylerbeyi',
            'Yabgu', 'Şad', 'Tegin', 'Ulu Tegin', 'Han', 'Kağan', 'Ulu Kağan', 'Gök Kağan', 'Ejder Kağan', "Tengri'nin Seçilmişi"]


def guild_events_try(uid, b, now):
    """Loncadaki bot: açık raide (seviyesi yetiyorsa), savaş sürerken (tüm üyeler otomatik savaştadır) saldırı haklarını kullanır."""
    if random.random() > 0.06:
        return
    m = S.q("SELECT guild_id FROM gmembers WHERE user_id = ?", (uid,), one=True)
    if not m:
        return
    gid, L = m["guild_id"], int(b["lv"])
    r = S.raid_active(gid)
    if r and not S.q("SELECT 1 FROM raid_regs WHERE raid_id = ? AND user_id = ?", (r["id"], uid), one=True):
        rd = S.sim.RAID.get(r["tier"]) or {}
        if L >= rd.get("lv", 1) - 10 and random.random() < (0.7 if b.get("nat") else 0.5):
            if api(uid, "POST", "/api/raid/join") is not None and random.random() < 0.08:
                STATE["chatq"].append((now + random.uniform(10, 40), uid, f"lonca:{gid}", random.choice(["joined raid", "im in", "in", "count me in"])))
    w = S.war_of(gid)
    if w and w["end_ts"] > now:
        me = S.q("SELECT att FROM gwp WHERE war_id = ? AND user_id = ?", (w["id"], uid), one=True)
        if (not me or me["att"] < S.WAR_ATT) and random.random() < 0.35:
            r = api(uid, "POST", "/api/gwar/attack")
            if isinstance(r, dict) and r.get("sp"):
                b["sp"] = int(b.get("sp", 0)) + int(r["sp"])


def tourn_try(uid, b, now):
    """Seviyesi 10 ve üstü olan bot ara sıra turnuvaya kayıt olur (turnuvanın yarısından fazlasını botlar doldurmaz)."""
    if int(b["lv"]) < 10 or random.random() > 0.01:
        return
    T, N = S.tourn_starts(now)
    if b.get("tn") == N:
        return
    regs = [r["user_id"] for r in S.q("SELECT user_id FROM tourn_reg WHERE start = ?", (N,))]
    ids = set(active_ids())
    if uid in regs or len(regs) >= S.T_MAX * 0.8 or sum(1 for x in regs if x in ids) >= max(2, S.T_MAX // 2):
        b["tn"] = N
        return
    if random.random() < 0.5:
        api(uid, "POST", "/api/tourn/join")
    b["tn"] = N


# Yoldaş ve binekler yalnızca yumurtadan çıkar (oyundaki gibi): pet yumurtası 500, binek yumurtası 1000 elmas.
# nadirlik: 0 sıradan .. 5 mitik; çıkma şansları oyundakiyle aynı
RAR_PET = {"yaban": 0, "kirkurt": 0, "penguen": 0, "deve": 0, "koc": 1, "vasak": 1, "maymun": 1, "panda": 2, "leopar": 2, "kizilpanda": 2,
           "tosbaga": 3, "kartal": 3, "baykus": 3, "bozayi": 4, "gecepars": 4, "ateskurt": 4, "grifon": 5, "tuncejder": 5, "buzejder": 5, "ateskusu": 5}
RAR_MT = {"bozgergedan": 0, "doruat": 1, "esek": 0, "altindeve": 0, "ayazkurdu": 1, "magaraayisi": 1, "karaat": 4, "devakrep": 1, "gokkoc": 1,
          "kaplumbaga": 2, "golgepars": 2, "semender": 2, "bozgrifon": 2, "gergedan": 3, "kilicdis": 3, "hayaletat": 3, "buzkaplan": 3, "tulpar": 3,
          "altinayi": 4, "karaaslan": 4, "kerberos": 4, "alevat": 4, "simurg": 4, "mamut": 5, "gecekaplan": 5, "karaejder": 5, "akgeyik": 5}
# oyundan kaldırılan eski pet/binekler → yerine gelenler (kayıtlı botlarda)
OLD_PET = {"kurt": "kirkurt", "buz": "kirkurt", "tazi": "vasak", "anka": "ateskusu", "guvercin": "baykus", "akrep": "gecepars", "golem": "tosbaga", "sahmaran": "buzejder"}
OLD_MT = {"domuz": "doruat", "ejder": "semender", "aslan": "karaaslan", "unicorn": "tulpar", "kaplan": "gecekaplan", "alfakurt": "ayazkurdu", "kutupayisi": "altinayi", "griffon": "bozgrifon"}


def fix_old(b):
    # Ejder Binici geldi: kılıç kullanan muhafız botlarının yaklaşık yarısı yeni sınıfa geçer (bir kez, ada göre sabit)
    if b.get("c") == "muhafiz" and not b.get("bfix"):
        b["bfix"] = 1
        if zlib.crc32(str(b.get("id0") or b.get("n")).encode()) % 2 == 0:
            b["c"] = "binici"
            b["dirty"] = True
    if b.get("pet") in OLD_PET:
        b["pet"] = OLD_PET[b["pet"]]
    if b.get("mt") in OLD_MT:
        b["mt"] = OLD_MT[b["mt"]]
    if b.get("pets"):
        b["pets"] = list(dict.fromkeys(OLD_PET.get(x, x) for x in b["pets"]))


EGG_ODDS = (47.25, 29, 15, 6, 2.5, 0.25)
EGG_COST = {"pet": 500, "mt": 1000}


def egg_pick(rar, rng=random):
    """Nadirliği oyundaki şanslarla seçer, o nadirlikten rastgele birini döndürür."""
    r = rng.choices(range(6), weights=EGG_ODDS)[0]
    pool = [k for k, v in rar.items() if v == r]
    return rng.choice(pool), r


def shop_try(uid, b, now):
    """Günlük giriş elması; elmas biriktikçe yumurta açar, daha nadir olanı kuşanır."""
    day = S.ist_day()
    if b.get("gday") != day:
        b["gday"] = day
        b["gems"] = int(b.get("gems", 0)) + random.randint(10, 40)
    eg = b.get("eggs") or {}
    free = "pet" if int(eg.get("pet", 0)) > 0 else "mt" if int(eg.get("mount", 0)) > 0 else None
    if random.random() > (0.3 if free else 0.03):
        return
    g = int(b.get("gems", 0))
    pets = b.setdefault("pets", [b.get("pet") or "kirkurt"])
    if free:   # ödül olarak gelen ücretsiz yumurtalar önce açılır
        kind = free
        eg["pet" if kind == "pet" else "mount"] = int(eg["pet" if kind == "pet" else "mount"]) - 1
        b["eggs"] = eg
    else:
        kind = "pet" if (g < EGG_COST["mt"] or random.random() < 0.5) else "mt"
        if g < EGG_COST[kind]:
            return
        b["gems"] = g - EGG_COST[kind]
    b["dirty"] = True
    if kind == "pet":
        got, r = egg_pick(RAR_PET)
        if got not in pets:
            pets.append(got)
        if r >= RAR_PET.get(b.get("pet") or "", -1):
            b["pet"] = got
    else:
        got, r = egg_pick(RAR_MT)
        if r >= RAR_MT.get(b.get("mt") or "", -1):
            b["mt"] = got
            if r >= 3 and random.random() < 0.5:
                queue_solo(uid, b, random.choice(["finally got a good mount from the egg", "new mount yay", "omg rare mount from egg lol"]), now + random.uniform(10, 60))


def el_try(uid, b, now):
    """Krallık seçimi: bot oyunu kendi krallığındaki adaylar arasında EŞİT dağıtır, böylece botlar sonucu değiştirmez.
    Aday listesi oturmuş olsun diye yalnızca oylamanın son 12 saatinde oy verir; her aday en fazla (krallıktaki bot sayısı / aday sayısı) bot oyu alır."""
    if random.random() > 0.05:
        return
    e = S.el_state()
    if e.get("phase") != "oy" or b.get("el") == e["id"]:
        return
    if now < e["end"] - 12 * 3600:      # yalnızca oylamanın son 12 saatinde
        return
    kd = b["kd"]
    cands = [r["user_id"] for r in S.q("SELECT user_id FROM kw_cand WHERE el = ? AND kd = ?", (e["id"], kd))]
    if not cands:
        return
    if S.q("SELECT 1 FROM kw_vote WHERE el = ? AND user_id = ?", (e["id"], uid), one=True):
        b["el"] = e["id"]
        return
    ids = active_ids()
    kd_bots = sum(1 for i in ids if (bot_get(i) or {}).get("kd") == kd)
    cap = kd_bots // len(cands)
    if cap < 1:
        b["el"] = e["id"]          # adaylara eşit oy verilemiyorsa bot oy kullanmaz
        return
    got = {c: 0 for c in cands}
    for r in S.q(f"SELECT cand, COUNT(*) n FROM kw_vote WHERE el = ? AND kd = ? AND user_id IN ({','.join('?' * len(ids))}) GROUP BY cand", (e["id"], kd, *ids)):
        if r["cand"] in got:
            got[r["cand"]] = r["n"]
    c = min(cands, key=lambda x: (got[x], random.random()))
    if got[c] >= cap:
        b["el"] = e["id"]
        return
    if api(uid, "POST", "/api/kw/vote", {"id": c}) is not None:
        b["el"] = e["id"]


ARENA_T, ARENA_MAX = 1800, 5   # 30 dakikada 1 hak, en fazla 5 (oyundaki gibi)


def my_power(uid):
    r = S.q("SELECT meta FROM users WHERE id = ?", (uid,), one=True)
    try:
        return max(1, int(json.loads(r["meta"] or "{}").get("p", 0))) if r else 1
    except Exception:
        return 1


def pick_foe(myp, cands, rng, pw=lambda c: c.get("p", 0)):
    """Akıllı rakip seçimi: çoğunlukla kendi gücüne yakın (en fazla ~%8 üstü) ya da daha zayıf rakip seçer;
    ara sıra (%12) kendinden güçlü birine şansını dener (en fazla ~%60 üstü). Uygun rakip yoksa None (saldırmaz, hakkını saklar)."""
    if not cands:
        return None
    if rng.random() < 0.12:
        up = [c for c in cands if myp * 1.08 < pw(c) <= myp * 1.6]
        if up:
            return rng.choice(up)
    ok = [c for c in cands if 0 < pw(c) <= myp * 1.08]
    if not ok:
        return None
    # yakın güçteki rakipler daha sık seçilir; çok zayıflar da seçilebilir ama daha seyrek
    wts = [0.25 + max(0.0, 1 - abs(1 - pw(c) / myp)) ** 2 for c in ok]
    return rng.choices(ok, wts)[0]


def arena_try(uid, b, now):
    """Arena: hakları (en fazla 5, 30 dk'da bir dolar) kullanarak gerçek kurallarla PvP savaşı yapar; kazanınca onur ve puan alır."""
    tk, t0 = b.get("tk", ARENA_MAX), b.get("tkT", now)
    if tk < ARENA_MAX:
        add = int((now - t0) // ARENA_T)
        if add:
            tk, t0 = min(ARENA_MAX, tk + add), t0 + add * ARENA_T
    else:
        t0 = now
    b["tk"], b["tkT"] = tk, t0
    if tk <= 0 or int(b["lv"]) < 5 or random.random() > 0.12:
        return
    myp, foe = my_power(uid), None
    for _ in range(3):                           # uygun rakip çıkmazsa listeyi yeniler (en fazla 3 kez)
        opps = (api(uid, "GET", "/api/arena") or {}).get("opps") or []
        foe = pick_foe(myp, opps, random)
        if foe:
            break
    if not foe:
        return
    foe = dict(foe)
    fr = S.q("SELECT id FROM users WHERE username = ?", (foe.get("n") or "",), one=True) if foe.get("n") else None
    res = S.arena_fight(uid, fr["id"], now, onur=False) if fr else None   # sunucudaki arena: haftalık puan + iki tarafa rapor
    if not res:
        return
    foe["n"] = foe.get("n") or "rakip"
    b["busyT"] = now + random.uniform(30, 90)     # arenada savaşırken "savaşta" görünür
    b["tk"] = tk - 1
    if b["tk"] < ARENA_MAX and tk >= ARENA_MAX:
        b["tkT"] = now
    if res["win"]:
        quest(b, "arena")
        b["aw"] = int(b.get("aw", 0)) + 1
        if foe["n"] != "rakip" and random.random() < 0.35:     # her zaferi değil, bir kısmını Savaş kanalında duyurur (kanal dolup taşmasın)
            S.sys_chat("savas", f"{b['n']} arenada {foe['n']} oyuncusunu yendi.")
        b["onur"] = int(b.get("onur", 0)) + random.randint(24, 38)
        b["sp"] = int(b.get("sp", 0)) + S.RT_SP_ARENA   # rütbe savaş puanı
        b["arena"] = int(b.get("arena", 1000)) + S.AP_ATK_W
    else:
        b["arena"] = max(0, int(b.get("arena", 1000)) + S.AP_ATK_L)
    b["dirty"] = True


def mat_shop_try(uid, b, now):
    """Yükseltme malzemeleri: onurla Dükkân'dan (Şans Parşömeni 1500, Efsun Tozu 400), sikkeyle Sikke Marketi'nden (Taş I–III)."""
    if random.random() > 0.02:
        return
    pl = b.get("plus", {})
    hi = max(pl.values(), default=0)
    with S.LOCK:
        st = load_state(uid)
        mats = st.setdefault("mats", {})
        on = int(b.get("onur", 0))
        if hi >= 4 and mats.get("muhur", 0) < 2 and on >= 1500:   # Şans Parşömeni yalnızca onurla Dükkân'dan
            b["onur"] = on - 1500
            mats["muhur"] = mats.get("muhur", 0) + 1
        elif mats.get("toz", 0) < 3 and on >= 400:
            b["onur"] = on - 400
            mats["toz"] = mats.get("toz", 0) + 1
        store_state(uid, st, now)
    v = api(uid, "GET", "/api/kervan") or {}
    sk = int(v.get("sikke", 0))
    pick = "gt3" if hi >= 6 and sk >= 1500 else "gt2" if hi >= 3 and sk >= 1000 else "gt1" if sk >= 500 else None
    if pick:
        api(uid, "POST", "/api/kervan/al", {"k": pick})   # ürün postayla gelir, mail_claim ile alınır


def fair_price(it):
    return round((40 + [1, 10, 20, 30, 40, 50, 60, 70, 80][it["tier"]] * 25) * [0.75, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0][min(6, it["rar"])])


def useful(b, st, it):
    """Eşya bota yarar mı: sınıfı kullanabiliyor ve kuşandığından daha iyiyse (şimdi ya da seviyesi gelince) saklar; gerisi pazarlık."""
    if it["slot"] == "kalkan" and b["c"] != "muhafiz":
        return False
    if it["slot"] == "silah" and it.get("w") and it["w"] != WEAPON[b["c"]]:
        return False
    return score(it) > score(st["eq"].get(it["slot"]))


def mk_price(it, rng=random):
    """Botun pazar ilanı fiyatı: bildiği piyasa değerinin biraz üstü (pazarlık payı), sipariş tekliflerinden biraz pahalı."""
    v = pz_value(it) * rng.uniform(1.0, 1.25)
    return max(S.mk_floor(it), int(round(v, -2) if v >= 1000 else round(v)))     # sistem satış fiyatının altına inmez


def mk_reprice(ids, force=False):
    """Botların aktif eşya ilanlarını güncel piyasa değerine göre yeniden fiyatlar (ilan ve eşya aynen kalır, yalnızca fiyat değişir).
    force=False iken yalnızca piyasadan %35'ten fazla sapan ilanlar düzeltilir."""
    if not ids:
        return 0
    n = 0
    rows = S.q(f"SELECT id, item, price FROM market WHERE status = 'aktif' AND item IS NOT NULL AND seller_id IN ({','.join('?' * len(ids))})", tuple(ids))
    for r in rows:
        try:
            it = json.loads(r["item"])
            target = pz_value(it)
            if force or not (0.65 <= r["price"] / max(1, target) <= 1.6):
                S.q("UPDATE market SET price = ? WHERE id = ? AND status = 'aktif'", (mk_price(it), r["id"]), commit=True)
                n += 1
        except Exception:
            pass
    return n


# ---------- Yetenek Kitapları ----------
SK_UP_GOLD = lambda lv: int(round(400 * lv ** 1.8 / 50) * 50)     # istemcideki skUpGold ile aynı (yeni ekonomi: %20)


def bot_skl(b, st):
    """Botun dizilimi (varsayılan en verimli dizilim) ve kitapla yükselttiği yetenek seviyeleri: meta.sk3."""
    own = (st.get("sk") or {}).get("lv") or {}
    return [[i, max(1, min(S.sim.SK_MAX, int(own.get(i) or 1)))] for i, _ in S.sim.default_loadout(b["c"], int(b["lv"]))]


def kitap_try(uid, b, now):
    """Bot kendi sınıfının kitaplarıyla kuşandığı en düşük seviyeli yeteneği yükseltir (altın da harcar);
    kendi sınıfına uymayan kitapları pazardaki güncel ortalama fiyattan satışa koyar; gerekirse pazardan kendi kitabını alır."""
    rng = random.Random()
    if rng.random() > 0.03:
        return
    key = "kt_" + b["c"]
    ids = [i for i, _ in S.sim.default_loadout(b["c"], int(b["lv"]))]
    ups = 0
    with S.LOCK:
        st = load_state(uid)
        mats = st.setdefault("mats", {})
        sk = st.get("sk") if isinstance(st.get("sk"), dict) else {}
        st["sk"] = sk
        lv = sk.setdefault("lv", {})
        while mats.get(key, 0) > 0:
            cand = [i for i in ids if int(lv.get(i) or 1) < S.sim.SK_MAX]
            if not cand:
                break
            i = min(cand, key=lambda x: (int(lv.get(x) or 1), ids.index(x)))
            g = SK_UP_GOLD(int(lv.get(i) or 1))
            if int(st.get("gold", 0)) < g:
                break
            st["gold"] = int(st["gold"]) - g
            mats[key] -= 1
            lv[i] = int(lv.get(i) or 1) + 1
            ups += 1
        if ups:
            store_state(uid, st, now)
    if ups:
        refresh_bot(uid, b, now)
    other = [k for k in S.KITAPLAR if k != key and mats.get(k, 0) > 0]
    if other and rng.random() < 0.6:
        mine = api(uid, "GET", "/api/market/mine") or {}
        lst = mine.get("list") or []
        if len(lst) < S.MK_MAX and sum(1 for l in lst if str(l.get("mat") or "").startswith("kt_")) < 4:
            k = rng.choice(other)
            n = min(int(mats[k]), rng.randint(1, 3))
            unit = S.kitap_fiyat(k)
            api(uid, "POST", "/api/market/list", {"mat": k, "n": n, "price": max(1000, int(round(unit * n * rng.uniform(0.95, 1.06), -3)))})
    need = any(int(((st.get("sk") or {}).get("lv") or {}).get(i) or 1) < S.sim.SK_MAX for i in ids)
    if need and mats.get(key, 0) < 1 and rng.random() < 0.35:
        d = api(uid, "GET", "/api/market", qs={"cat": ["malzeme"]}) or {}
        avg = (d.get("kfiyat") or {}).get(key) or S.kitap_fiyat(key)
        gold = int(load_state(uid).get("gold", 0))
        ok = [l for l in d.get("list") or [] if l.get("mat") == key and not l.get("mine") and l.get("n")
              and l["price"] / l["n"] <= avg * 1.12 and l["price"] <= gold * 0.5]
        if ok:
            l = min(ok, key=lambda x: x["price"] / x["n"])
            api(uid, "POST", "/api/market/buy", {"id": l["id"]})


def kitap_mig(ids):
    """Bir kerelik: botlar da oyuncular gibi yetenek seviyelerini sıfırlar ve (seviye - 1) / 3 kendi sınıfının kitabını alır."""
    if S.kv_get("bot_mig:kitap1"):
        return
    n = 0
    for uid in ids:
        b = bot_get(uid)
        if not b:
            continue
        with S.LOCK:
            st = load_state(uid)
            st["sk"] = {"lv": {}, "eq": []}
            st["skKitap"] = 1
            k = "kt_" + b["c"]
            st.setdefault("mats", {})[k] = int(st["mats"].get(k, 0)) + max(0, int(b["lv"]) - 1) // 3
            store_state(uid, st, time.time())
        refresh_bot(uid, b, time.time())
        bot_put(uid, b)
        n += 1
    S.kv_set("bot_mig:kitap1", n)
    print(f"[bot] {n} botun yetenekleri kitap sistemine geçirildi", flush=True)


def market_try(uid, b, now):
    rng = random.Random()
    # satış: işine yaramayan her eşyayı (her nadirlikte) pazara koyar; aynı anda en fazla 10 ilan (pazar sınırı)
    if rng.random() < 0.1:
        st = load_state(uid)
        junk = [it for it in (st.get("bag") or []) if not useful(b, st, it)]
        many_pots = (st.get("mats") or {}).get("iksir", 0) >= 30 and rng.random() < 0.15
        if junk or many_pots:
            mine = api(uid, "GET", "/api/market/mine") or {}
            lst = mine.get("list") or []
            if many_pots and sum(1 for l in lst if l.get("mat")) >= 2:
                many_pots = False                 # en fazla 2 iksir ilanı; gerisi ekipman
            if len(lst) < S.MK_MAX and (junk or many_pots):
                if junk and (not many_pots or rng.random() < 0.85):
                    it = max(junk, key=score) if rng.random() < 0.5 else rng.choice(junk)
                    api(uid, "POST", "/api/market/list", {"item": it, "price": mk_price(it, rng)})
                elif many_pots:
                    n = rng.randint(5, min(20, st["mats"]["iksir"] - 10))
                    api(uid, "POST", "/api/market/list", {"mat": "iksir", "n": n, "price": n * rng.randint(40, 90)})
    # piyasa değiştikçe kendi ilanlarının fiyatını günceller (çok sapan ilanlar)
    if rng.random() < 0.004:
        mk_reprice([uid])
    # alış: ihtiyacı olan, seviyesine uygun ve kuşandığından iyi bir eşyayı altını yetiyorsa alır
    if rng.random() < 0.02:
        d = api(uid, "GET", "/api/market", qs={"cat": ["tum"]}) or {}
        st = load_state(uid)
        gold = int(st.get("gold", 0))
        best = None
        for l in d.get("list") or []:
            it = l.get("item")
            if not it or l.get("mine") or not can_use(b, it):
                continue
            gain = score(it) - score(st["eq"].get(it["slot"]))
            if gain <= 0 or l["price"] > gold * 0.6 or l["price"] > pz_value(it) * 1.3:      # piyasa değerinden pahalıysa almaz
                continue
            if not best or gain > best[0]:
                best = (gain, l)
        if best:
            api(uid, "POST", "/api/market/buy", {"id": best[1]["id"]})


# ==================== Meslekler ve Eserler (botlar da oyuncular gibi) ====================
# Bot bir meslek seçer, Toplama Vadisi'nde gerçek uç noktalarla toplar (ortak noktalarda oyunculara görünür),
# kendi malzemesinin fazlasını Pazar'a koyar, Eser için eksik malzemeyi Pazar'dan alır ve Eser üretir (istemcideki kurallarla aynı).
MS_KIND = {"bitki": ("ms_ruh", "ms_ay"), "avci": ("ms_deri", "ms_yun"), "madenci": ("ms_demir", "ms_celik")}
MS_ALL = ("ms_ruh", "ms_ay", "ms_deri", "ms_yun", "ms_demir", "ms_celik")
MS_TIER = [(10, 4, 0, 1000, 1), (18, 6, 1, 2000, 1.35), (26, 9, 2, 3750, 1.75), (34, 13, 3, 6000, 2.2), (42, 18, 5, 10000, 2.7),
           (50, 24, 7, 15000, 3.25), (58, 32, 10, 22500, 3.85), (66, 42, 14, 32500, 4.5), (74, 54, 18, 45000, 5.2), (80, 70, 24, 62500, 6)]   # altın maliyeti yeni ekonomi: %5
MS_ODDS = (47, 29, 15, 6, 2.5, 0.5)
MS_RMUL = (1, 1.25, 1.55, 1.9, 2.3, 2.8)
# (anahtar, [(stat, taban)], ana ağırlık [ruh, deri, demir], değerli ağırlık [ay, yun, celik]) · maden.js ESER ile aynı
ESER_DEF = [("silah", [("atkP", 3), ("pen", 1)], (0.6, 0.8, 1.6), (0.5, 0.7, 1.8)),
            ("kask", [("hpP", 2.5), ("critRes", 1)], (0.8, 0.8, 1.4), (0.8, 0.8, 1.4)),
            ("zirh", [("defP", 3), ("red", 0.8)], (0.6, 1.4, 1), (0.6, 1.4, 1)),
            ("eldiven", [("crit", 1), ("critD", 3)], (0.6, 1.6, 0.8), (0.5, 1.8, 0.7)),
            ("cizme", [("dodge", 0.6), ("regen", 0.1)], (0.8, 1.6, 0.6), (0.7, 1.8, 0.5)),
            ("kolye", [("mcrit", 1), ("healP", 2)], (1.6, 0.6, 0.8), (1.8, 0.5, 0.7)),
            ("yuzuk", [("ls", 0.6), ("block", 0.8)], (1.2, 0.6, 1.2), (1.2, 0.6, 1.2)),
            ("kupe", [("expP", 2), ("goldP", 2)], (1.4, 1, 0.6), (1.4, 1, 0.6))]


def eser_need(d, t):
    T = MS_TIER[t]
    o = {m: max(1, round(T[1] * d[2][i])) for i, m in enumerate(("ms_ruh", "ms_deri", "ms_demir"))}
    if T[2]:
        for i, m in enumerate(("ms_ay", "ms_yun", "ms_celik")):
            v = round(T[2] * d[3][i])
            if v > 0:
                o[m] = v
    return o


def eser_bonus(st):
    o = {}
    es = ((st.get("ms") or {}).get("eser") or {}) if isinstance(st.get("ms"), dict) else {}
    for d in ESER_DEF:
        e = es.get(d[0])
        if isinstance(e, dict) and isinstance(e.get("v"), list):
            for i, (k, _) in enumerate(d[1]):
                if i < len(e["v"]):
                    o[k] = o.get(k, 0) + float(e["v"][i] or 0)
    return o


def eser_next(b, st):
    """Üretilebilecek bir sonraki Eser (en düşük seviyeli yuva önce): (tanım, seviye, ihtiyaç) ya da None."""
    es = st.setdefault("ms", {}).setdefault("eser", {})
    L = int(b["lv"])
    best = None
    for d in ESER_DEF:
        e = es.get(d[0])
        nt = (int(e.get("t", -1)) + 1) if isinstance(e, dict) else 0
        if nt > 9 or L < MS_TIER[nt][0]:
            continue
        if not best or nt < best[1]:
            best = (d, nt, eser_need(d, nt))
    return best


def meslek_try(uid, b, now):
    rng = random.Random()
    # meslek seçimi (bir kez, bota göre sabit) · her bot bir meslek seçer

    if not b.get("msp"):
        p = ("bitki", "avci", "madenci")[zlib.crc32(("meslek:" + b["n"]).encode()) % 3]
        if api(uid, "POST", "/api/meslek/sec", {"p": p}):
            b["msp"] = p
        return
    # süren toplama: süresi dolunca bitirir, malzemeyi kendi kaydına ekler
    g = b.get("vdg")
    if g:
        with S.LOCK:
            S.TOWN_AREA[uid] = ("vadi", 0, now)
        if now - g["t"] >= g["s"] + 1:
            r = api(uid, "POST", "/api/vadi/bitir", {"id": g["id"]})
            b.pop("vdg", None)
            if r and r.get("rew"):
                with S.LOCK:
                    st = load_state(uid)
                    mats = st.setdefault("mats", {})
                    for k, n in (r["rew"].get("mats") or {}).items():
                        mats[k] = int(mats.get(k, 0)) + int(n)
                    ms = st.setdefault("ms", {})
                    ms.update({"p": r.get("p"), "lv": r.get("lv", 1), "xp": r.get("xp", 0)})
                    store_state(uid, st, now)
            b["vdn"] = now + rng.uniform(15, 75)       # bir sonraki toplamaya kadar biraz bekler (oyuncu gibi)
        return
    # yeni toplama: hakkı varsa kendi mesleğine ait boş bir noktaya gider
    if now >= b.get("vdn", 0) and not b.get("mdg") and b.get("orT", 0) <= now:
        v = api(uid, "GET", "/api/vadi")
        if v and v.get("hak", 0) >= 1:       # günlük toplama hakkını eksiksiz kullanır
            free = [n for n in v.get("nodes") or [] if n["k"] == b["msp"] and n["s"] < 2 and not n.get("by")]
            if free:
                n = rng.choice(free)
                r = api(uid, "POST", "/api/vadi/basla", {"id": n["id"]})
                if r:
                    b["vdg"] = {"id": n["id"], "t": now, "s": S.VD_SURE[n["k"]]}
                    with S.LOCK:
                        S.TOWN_AREA[uid] = ("vadi", 0, now)
                    return
            b["vdn"] = now + rng.uniform(40, 150)     # boş nokta yok: biraz sonra yeniden bakar
        else:
            b["vdn"] = now + rng.uniform(600, 1500)   # hak bitti: saatte 1 dolar
    # Eser üretimi ve Pazar
    if rng.random() > 0.03:
        return
    crafted = False
    with S.LOCK:
        st = load_state(uid)
        mats = st.setdefault("mats", {})
        nx = eser_next(b, st)
        if nx:
            d, nt, need = nx
            T = MS_TIER[nt]
            if all(int(mats.get(k, 0)) >= n for k, n in need.items()) and int(st.get("gold", 0)) >= T[3] * 1.5:
                for k, n in need.items():
                    mats[k] = int(mats[k]) - n
                st["gold"] = int(st["gold"]) - T[3]
                z, r = rng.random() * 100, 0
                for i, o in enumerate(MS_ODDS):
                    z -= o
                    if z < 0:
                        r = i
                        break
                st["ms"]["eser"][d[0]] = {"t": nt, "r": r, "v": [round(a * T[4] * MS_RMUL[r] * rng.uniform(0.95, 1.05), 2) for _, a in d[1]]}
                store_state(uid, st, now)
                crafted = True
    if crafted:
        b["dirty"] = True
        return
    st = load_state(uid)
    mats = st.get("mats") or {}
    nx = eser_next(b, st)
    need = nx[2] if nx else {}
    own = MS_KIND[b["msp"]]
    # satış: kendi malzemesinin sıradaki Eser için gerekenden fazlasını Pazar'a koyar (en fazla 2 meslek ilanı)
    extra = [(k, int(mats.get(k, 0)) - need.get(k, 0) - (20 if k == own[0] else 5)) for k in own]
    extra = [(k, n) for k, n in extra if n >= 6]
    if extra and rng.random() < 0.6:
        mine = api(uid, "GET", "/api/market/mine") or {}
        lst = mine.get("list") or []
        if len(lst) < S.MK_MAX and sum(1 for l in lst if str(l.get("mat") or "").startswith("ms_")) < 2:
            k, n = rng.choice(extra)
            n = min(n, rng.randint(5, 30))
            unit = S.kitap_fiyat(k)
            api(uid, "POST", "/api/market/list", {"mat": k, "n": n, "price": max(100, int(round(unit * n * rng.uniform(0.92, 1.08), -2)))})
        return
    # alış: sıradaki Eser için eksik başka meslek malzemesini makul fiyattan alır
    miss = [k for k, n in need.items() if int(mats.get(k, 0)) < n]
    if miss:
        d_ = api(uid, "GET", "/api/market", qs={"cat": ["malzeme"]}) or {}
        avg = d_.get("kfiyat") or {}
        gold = int(st.get("gold", 0))
        ok = [l for l in d_.get("list") or [] if l.get("mat") in miss and not l.get("mine") and l.get("n")
              and l["price"] / l["n"] <= (avg.get(l["mat"]) or S.kitap_fiyat(l["mat"])) * 1.15 and l["price"] <= gold * 0.35]
        if ok:
            l = min(ok, key=lambda x: x["price"] / x["n"])
            api(uid, "POST", "/api/market/buy", {"id": l["id"]})


# ==================== Karanlık Orman (botlar) ====================
# Dark Energy'si olan bot zaman zaman Karanlık Orman'a girer (PK modu), yaratık keser (gerçek uç noktalarla, enerji harcar, sandığı toplar)
# ve enerjisi bitene kadar ormanda kalır. Ormanda dengi bir oyuncu (gerçek ya da bot) görürse saldırır; zayıfa çoğu zaman saldırır;
# kendisinden çok güçlü birini görünce bazen saldırır, bazen güvenli alana kaçıp bir süre orada bekler.
def _or_safe_set(uid, on, now):
    with S.LOCK:
        S.OR_SAFE_ST[uid] = (1 if on else 0, now)


def orman_try(uid, b, now):
    rng = random.Random()
    L = int(b["lv"])
    if L < getattr(S, "ORMAN_OPEN", 30):           # Karanlık Orman 30. seviyede açılır
        return
    T = b.get("orT", 0)
    if T <= now:
        if T:
            b["orT"], b["orSf"] = 0, 0
            _or_safe_set(uid, 0, now)
            with S.LOCK:
                if (S.TOWN_AREA.get(uid) or ("",))[0] == "orman":
                    S.TOWN_AREA.pop(uid, None)
        if b.get("vdg") or b.get("mdg") or rng.random() > 0.012:
            return
        with S.LOCK:
            en = S.orman_en(uid, now)[0]
        if en < 3:
            return
        b["orT"] = now + 3 * 3600                     # enerjisi bitene kadar kalır (en çok 3 saat)
        b["orK"] = now + rng.uniform(15, 40)
        b["orSf"] = 0
    with S.LOCK:
        en = S.orman_en(uid, now)[0]
        if en < 1:                                    # enerji bitti: ormandan çıkar
            S.TOWN_AREA.pop(uid, None)
            b["orT"], b["orSf"] = 0, 0
            S.OR_SAFE_ST[uid] = (0, now)
            return
        S.TOWN_AREA[uid] = ("orman", 0, now)
    # güvenli alana kaçmışsa bir süre orada bekler (saldırılamaz, yaratık kesmez)
    if b.get("orSf", 0) > now:
        _or_safe_set(uid, 1, now)
        return
    if b.get("orSf"):
        b["orSf"] = 0
        _or_safe_set(uid, 0, now)
        b["orK"] = now + rng.uniform(10, 30)
    # PK: ormandaki oyuncuları (gerçek ve bot) tarar
    if rng.random() < 0.06:
        try:
            bots = set(bot_ids())
        except Exception:
            bots = set()
        cands = []
        with S.LOCK:
            for pid, a in list(S.TOWN_AREA.items()):
                if pid == uid or a[0] != "orman" or now - a[2] > S.AREA_TTL or S.orman_safe(pid, now) or S.orman_en(pid, now)[0] < 1:
                    continue
                if now - float(S.kv_get("obotpk:%d" % pid) or 0) < (240 if pid not in bots else 90):   # aynı hedefe botlar en çok 4 dk'da (bota 1,5 dk'da) bir saldırır
                    continue
                cands.append(pid)
        if cands:
            pid = rng.choice(cands)
            t = S.q("SELECT username, meta FROM users WHERE id = ?", (pid,), one=True)
            if t:
                tm = json.loads(t["meta"] or "{}")
                myp = my_power(uid) or 1
                ratio = max((tm.get("p") or myp) / myp, (int(tm.get("l") or L) + 1) / (L + 1))
                x = rng.random()
                if ratio < 0.9:                       # zayıf rakip: çoğu zaman saldırır
                    go, flee = x < 0.7, False
                elif ratio <= 1.2:                    # denk rakip: saldırır
                    go, flee = x < 0.9, False
                elif ratio <= 1.6:                    # güçlü rakip: bazen saldırır, bazen kaçar
                    go, flee = x < 0.35, 0.35 <= x < 0.75
                else:                                 # çok güçlü / çok yüksek seviye: nadiren saldırır, çoğu zaman güvenli alana kaçar
                    go, flee = x < 0.15, 0.15 <= x < 0.75
                if go:
                    S.kv_set("obotpk:%d" % pid, str(now))
                    r = api(uid, "POST", "/api/orman/saldir", {"n": t["username"]})
                    if isinstance(r, dict) and r.get("win"):
                        b["sp"] = int(b.get("sp", 0)) + S.RT_SP_PK
                    b["orK"] = now + rng.uniform(20, 45)
                    return
                if flee:
                    b["orSf"] = now + rng.uniform(40, 120)
                    _or_safe_set(uid, 1, now)
                    return
    # yaratık kesme: 15–45 sn'de bir, sandığı toplar ve ganimeti kendi kaydına ekler (her kesim 1 enerji)
    if now >= b.get("orK", 0):
        b["orK"] = now + rng.uniform(15, 45)
        boss = rng.random() < 0.03
        r = api(uid, "POST", "/api/orman/kes", {"boss": 1 if boss else 0})
        cid = (r or {}).get("sandik")
        if cid:
            c = api(uid, "POST", "/api/orman/sandik", {"id": cid}) or {}
            rw = c.get("rew") or {}
            if rw:
                with S.LOCK:
                    st = load_state(uid)
                    st["gold"] = int(st.get("gold", 0)) + int(rw.get("gold", 0))
                    st["gems"] = int(st.get("gems", 0)) + int(rw.get("gems", 0))
                    mats = st.setdefault("mats", {})
                    for k, n in (rw.get("mats") or {}).items():
                        mats[k] = int(mats.get(k, 0)) + int(n)
                    store_state(uid, st, now)


def kervan_try(uid, b, now):
    """Kervan: günlük 5 yolculuk hakkını kullanır; yağma hakkı varsa yoldaki kervanlara (oyuncu ya da bot fark etmez) saldırır."""
    rng = random.Random()
    day = S.ist_day()
    if b.get("kvd") != day:                       # gün değişti: haklar yenilendi
        b["kvd"], b["kvh"], b["kvy"] = day, 1, 1
    if b.get("kvh") and rng.random() < 0.01:
        v = api(uid, "GET", "/api/kervan") or {}
        if not v.get("mine") and v.get("hak", 0) > 0:
            if api(uid, "POST", "/api/kervan/teklif") is not None:
                api(uid, "POST", "/api/kervan/yola")
        elif v.get("mine") and v["mine"].get("st") == "teklif":
            api(uid, "POST", "/api/kervan/yola")
        elif not v.get("mine") and v.get("hak", 0) <= 0:
            b["kvh"] = 0
    if b.get("kvy") and rng.random() < 0.03:
        v = api(uid, "GET", "/api/kervan") or {}
        if v.get("yagma", 0) <= 0:
            b["kvy"] = 0                          # bugünkü yağma hakları bitti
            return
        sure = (v.get("sure") or 1800) - 60
        c = [k for k in v.get("yol") or [] if not k["me"] and not k["soyuldu"] and not k["denedin"] and now - k["start"] < sure]
        pw = {}
        for k in c:
            r = S.q("SELECT meta FROM users WHERE username = ?", (k["n"],), one=True)
            try:
                pw[k["id"]] = int(json.loads(r["meta"] or "{}").get("p", 0)) if r else 0
            except Exception:
                pw[k["id"]] = 0
        k = pick_foe(my_power(uid), c, rng, pw=lambda x: pw.get(x["id"], 0))   # gücüne uygun ya da daha zayıf kervan; ara sıra güçlü birine dener
        if k:
            b["busyT"] = now + rng.uniform(30, 90)
            api(uid, "POST", "/api/kervan/yagma", {"id": k["id"]})


def donate_try(uid, b, now):
    """Lonca bağışı: her bot her gün bağış yapmaz; yapacağı gün ve miktar kendine göre değişir (altınına bakar, kenara para ayırır)."""
    day = S.ist_day()
    if b.get("dnd") != day:
        rng = random.Random(f"don:{uid}:{day}")
        b["dnd"] = day
        b["dnw"] = rng.random() < (0.25 + 0.3 * random.Random(f"don:{uid}").random())   # cömert botlar daha sık bağışlar
        b["dnn"] = rng.choices([1, 2, 3], [70, 22, 8])[0]                                 # o gün kaç kez
    if not b.get("dnw") or b.get("dnn", 0) <= 0 or random.random() > 0.01:
        return
    if not S.q("SELECT 1 FROM gmembers WHERE user_id = ?", (uid,), one=True):
        return
    gold = int(load_state(uid).get("gold", 0))
    opts = [g for g in S.DON_OPTS if g <= gold * random.uniform(0.3, 0.7)]                # altınının bir kısmını verir, kenara para ayırır
    if not opts:
        b["dnn"] = 0
        return
    amt = random.choices(opts, [6, 3, 1][:len(opts)])[0]
    if api(uid, "POST", "/api/guild/donate", {"gold": amt}) is not None:
        b["dnn"] -= 1
    else:
        b["dnn"] = 0



# ======================= PİYASA HAFIZASI ve SİPARİŞ TEKLİFLERİ =======================
# Botlar oyuncuların siparişlerine, ellerinde (çantalarında) uygun eşya varsa teklif verir.
# Fiyatı bir değer modelinden başlar (Lv 50 Destansı ≈ 85 bin, silah çok daha pahalı) ve gerçek piyasadan öğrenir:
#  - onaylanan sipariş teklifleri (en güçlü sinyal), oyuncudan oyuncuya pazar satışları, oyuncuların verdiği teklifler (zayıf sinyal).
# Öğrenilen fiyat kv "piyasa" içinde tutulur: her eşya türü (yuva · kademe · nadirlik) için hareketli ortalama, önceki değer (yükseliş/düşüş) ve gözlem sayısı.
PZ_TIER = [0.01, 0.03, 0.08, 0.18, 0.40, 1.0, 2.0, 3.5, 6.0]     # Lv 1, 10, 20 … 80 (Lv 50 = 1)
PZ_RAR = [0.15, 0.25, 0.50, 1.0, 2.2, 4.5, 12.0]                     # Sıradan, Sağlam, Nadir, Destansı (=1), Efsanevi, Mitik, İlahi
PZ_BASE, PZ_WEAPON, PZ_SET = 4_250, 2.6, 1.25   # yeni ekonomi: 85.000 × %5
PZ_W = {"kabul": 0.5, "satis": 0.35, "teklif": 0.12}            # öğrenme ağırlıkları


def pz_key(it, cat=False):
    sl = ("silah" if it["slot"] == "silah" else "zirh") if cat else it["slot"]
    return f"{sl}:{int(it.get('tier', 0))}:{int(it.get('rar', 0))}"


def pz_model(it):
    t, r = max(0, min(8, int(it.get("tier", 0)))), max(0, min(6, int(it.get("rar", 0))))
    v = PZ_BASE * PZ_TIER[t] * PZ_RAR[r]
    if it["slot"] == "silah":
        v *= PZ_WEAPON
    if it.get("set"):
        v *= PZ_SET
    return v * (1 + 0.15 * int(it.get("plus") or 0))


def pz_value(it):
    """Botun bu eşya için bildiği piyasa değeri (+N ve set farkı dahil). Yoksa modele, piyasanın genel seviyesine göre ayarlanmış olarak döner."""
    mem = S.kv_get("piyasa") or {}
    mul = (1 + 0.15 * int(it.get("plus") or 0)) * (PZ_SET if it.get("set") else 1)
    for k in (pz_key(it), pz_key(it, True)):
        e = mem.get(k)
        if e and e.get("n", 0) >= 1:
            return e["p"] * mul
    ratios = sorted(e["r"] for e in mem.values() if e.get("r"))
    g = ratios[len(ratios) // 2] if len(ratios) >= 3 else 1.0       # piyasa genel olarak modelden pahalı mı ucuz mu
    return pz_model(it) * max(0.4, min(4.0, g))


def pz_learn(it, price, kind):
    """Gerçek bir fiyat gözlemini hafızaya işler. it: eşya sözlüğü (malzeme değil); kind: kabul | satis | teklif."""
    try:
        if not it or not isinstance(it, dict) or "slot" not in it or price <= 0:
            return
        w = PZ_W.get(kind, 0.1)
        base = dict(it, plus=0, set=None)
        mul = (1 + 0.15 * int(it.get("plus") or 0)) * (PZ_SET if it.get("set") else 1)
        x = price / mul                                           # +N ve set farkını çıkarıp temel türe göre öğrenir
        with S.LOCK:
            mem = S.kv_get("piyasa") or {}
            for k, ww in ((pz_key(base), w), (pz_key(base, True), w * 0.5)):
                e = mem.get(k)
                cur = e["p"] if e else pz_value(base)
                x2 = max(cur / 3, min(cur * 3, x))                     # tek bir uç fiyat piyasayı bir anda bozamaz
                np_ = cur * (1 - ww) + x2 * ww if e else (cur + x2) / 2
                mem[k] = {"p": round(np_), "prev": round(cur), "n": (e or {}).get("n", 0) + 1, "ts": time.time(), "r": round(np_ / max(1, pz_model(base)), 3)}
            S.kv_set("piyasa", mem)
    except Exception:
        pass


def pz_trend(it):
    """Botun bildiği fiyat eğilimi: 1 yükseliyor, -1 düşüyor, 0 sabit/bilinmiyor."""
    e = (S.kv_get("piyasa") or {}).get(pz_key(it))
    if not e or not e.get("prev"):
        return 0
    d = e["p"] / max(1, e["prev"])
    return 1 if d > 1.05 else -1 if d < 0.95 else 0


def order_try(uid, b, now):
    """Sipariş teklifleri: açık siparişlerde aranan eşya botun çantasında varsa, bildiği piyasa değerinde teklif verir.
    Yalnızca elinde olanı teklif eder; kuşandığı eşyayı ya da işine yarayanı vermez; bir siparişte en fazla birkaç bot teklif verir."""
    if random.random() > 0.012:
        return
    st = load_state(uid)
    bag = [it for it in (st.get("bag") or []) if isinstance(it, dict) and it.get("slot")]
    if not bag:
        return
    d = api(uid, "GET", "/api/orders") or {}
    rng = random.Random()
    for o in d.get("list") or []:
        sp = o.get("spec") or {}
        if o.get("mine") or o.get("myOffer") or sp.get("k") != "item" or o.get("offers", 0) >= 6:
            continue
        if now - o.get("created", now) < rng.uniform(120, 1800):        # siparişi hemen değil, bir süre sonra fark eder
            continue
        cands = [it for it in bag if S.order_match(sp, S.clean_item(dict(it))) and not useful(b, st, it)]
        if not cands:
            continue
        it = min(cands, key=lambda x: (x.get("rar", 0), x.get("plus", 0)))   # siparişe uyan en ucuz eşyasını verir
        v = pz_value(it)
        tr = pz_trend(it)
        price = int(v * rng.uniform(0.88, 1.15) * (1.06 if tr > 0 else 0.95 if tr < 0 else 1.0))
        price = max(1, round(price, -2) if price >= 1000 else price)
        if api(uid, "POST", "/api/orders/offer", {"id": o["id"], "item": it, "price": price}) is not None:
            b["busyT"] = now + rng.uniform(20, 60)
            return                                                        # bir seferde tek teklif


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
            for k, n in (rew.get("eggs") or {}).items():   # ücretsiz Pet / Binek Yumurtası
                if k in ("pet", "mount"):
                    b.setdefault("eggs", {})[k] = int(b.get("eggs", {}).get(k, 0)) + int(n or 0)
                    b["dirty"] = True
            for k, n in (rew.get("mats") or {}).items():
                if k == "sp":   # savaş puanı botun rütbe sayacına
                    b["sp"] = int(b.get("sp", 0)) + int(n)
                    continue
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
             "umay": "umay", "kayra": "kayra", "tunga": "tunga", "lotus": "lotus", "ejderruh": "ejder ruhu", "titan": "titan", "simsek": "gok simsegi",
             "ayana": "ay ana", "golge": "golge", "kartal": "kartal", "demirdag": "demir dag", "yanardag": "yanardag", "kut": "kut"}
    return t.format(gA=rng.choice(GREET[a["lang"]]), gB=rng.choice(GREET[bb["lang"]]) if bb else "", lvA=int(a["lv"]), lvB=int(bb["lv"]) if bb else 0,
                    clsA=CLS_EN[a["c"]], clsB=CLS_EN[bb["c"]] if bb else "", dg=(rng.choice(dg)["name"] if dg else "Haydut İni"), boss=boss,
                    okA=rng.choice(OK), okB=rng.choice(OK), wpA=max(5, int(a["lv"]) // 9), setname=names[rng.choice(tset)])


def queue_solo(uid, b, t, at):
    rng = random.Random()
    if b.get("gtag") and ("guild" in t or "lonca" in t):
        return          # loncası olan bot lonca aramaz
    STATE["chatq"].append((at, uid, "dunya", fill(t, b, None, rng)))


def chat_plan(now, online):
    """Ara sıra iki çevrimiçi bot arasında kısa bir konuşma planlar (gece daha seyrek)."""
    if now < STATE["next_chat"] or len(online) < 2:
        return
    h = ist_now().tm_hour
    night = h < 9
    STATE["next_chat"] = now + (random.uniform(20, 40) if TEST_ON else random.uniform(100, 260) * 60 * (2.5 if night else 1))   # çok nadir
    rng = random.Random()
    pool = [(uid, b) for uid, b in online if rng.random() < b.get("chat", 0.5)]
    if len(pool) < 2:
        return
    (ua, a), (ub, bb) = rng.sample(pool, 2)
    if rng.random() < 0.45:                       # çoğu zaman aynı dili konuşan iki bot kendi dillerinde konuşur
        same = [x for x in pool if x[0] != ua and x[1].get("lang") == a.get("lang")]
        if same:
            ub, bb = rng.choice(same)
    if rng.random() < 0.7 and botai.gen_dialog((ua, a), (ub, bb), now):
        return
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
    STATE["chatq"].extend(botai.drain())
    keep = []
    for item in STATE["chatq"]:
        at, uid, ch, txt = item[:4]
        meta = item[4] if len(item) > 4 and isinstance(item[4], dict) else {}
        ai_ok = bool(meta.get("ai"))
        if at > now:
            keep.append(item)
            continue
        b = botmap.get(uid)
        if not b or (b.get("mute") and not ai_ok):   # sessiz botlar yalnızca kendilerine yazılınca cevap verir
            continue
        if not S.q("SELECT 1 FROM users WHERE id = ? AND last_seen > ?", (uid, now - 90), one=True):
            continue  # çevrimdışı olduysa konuşmaz
        if (not ai_ok or "?" in txt or QWORD_RE.search(txt)) and chat_seen(txt):
            continue  # aynı soru/cümle daha önce yazılmış: tekrar etmez
        if b.get("lang", "en") != "tr":
            txt = botai.localize(txt, meta.get("lang") or "en")   # oyun terimleri botun oynadığı dilde (Kurt Zırhı → Wolf Armor)
        txt = botai.humanize(txt, b)                 # insan gibi: noktalama yok, küçük harf, ara sıra yazım hatası
        S.q("INSERT INTO messages (ch, user, kingdom, text, sys, ts) VALUES (?, ?, ?, ?, 0, ?)", (ch, b["n"], b["kd"], txt[:200], now), commit=True)
    STATE["chatq"] = keep


def on_player_chat(u, ch, text):
    """Gerçek oyuncunun mesajı: soru, selam, teşekkür ya da bir botun adı geçiyorsa uygun bot doğal bir cevap verir (botai)."""
    try:
        if S is None:
            return
        botai.on_chat(u, ch, text)
    except Exception:
        traceback.print_exc()



# ==================== 2. kuşak botlar (150 bot) ====================
# Eski botlar bir kez silinir (gerçek oyunculara dokunulmaz); yerlerine 1–40. seviye arası 150 yeni bot gelir:
# 10 Türkçe, 28'er Çince, Endonezce, İngilizce, Almanca, Portekizce nickli. Bazıları lonca kurar; her bot loncasında 6–15 bot olur.
V2_KEY = "bot_v2"
V2_BOTS = [["KaraKartal", "KaraKartal", "tr", "muhafiz", "a0f89010413eaebb95e992ea5965dcbe", "681944cd67c91c39e4940f2e8107c62693f6c3bdbc5eb5ad4843a169ce1df640"], ["Yigit34", "Yigit34", "tr", "mistik", "464474c333c5ae4e9bb93dae3246eaec", "14d67c4c557ea84e28fa57281151b65e74d0432728c3ff24790a0543821c68a7"], ["AsenaX", "AsenaX", "tr", "buyucu", "93acff22f16e30283e10a7a073cd13d2", "5bf6f570152e7b82e9b55ecb4318b5e247edd0241c7a3aa5ca33b1dbde680b7e"], ["DeliBalta", "DeliBalta", "tr", "ruhban", "0db104c9f89a676211e8ebeb7a9fe402", "79d08a7b9da62327502666f2320cc0b07f6727226198ef0f5283370328af508c"], ["Toprak61", "Toprak61", "tr", "binici", "ce33fd13584e248d2148c4664c645791", "42b41a2a89f3adf3fdaeeb93303b557f122c76c866ad9fd05123abac4685e8fe"], ["SessizOk", "SessizOk", "tr", "fedai", "4eb321bc97d55c98b7d49078ea76e7e0", "0b599ecdf78d5cba65c735062158bbe962da9edbfd2330ff796ee0df410e6668"], ["Efsane35", "Efsane35", "tr", "mistik", "37144a64f1b49e005cb3e46cc7590400", "7a6185413dc4aef631f298253083656b9fd030138df09fe15506468afb885603"], ["Kuzgun", "Kuzgun", "tr", "buyucu", "6dfe6516061526acb633a15d93cae840", "f991f9493500eab7a87afcf1a6b263b1603f26b65eb6c11de0309f6e48953888"], ["Alparslan06", "Alparslan06", "tr", "mistik", "19e6a4abbec7b2f47e060be69e7011d9", "680c7aa81b74c195d747c4764a9f0343e20d91984302fb35863ec050426670b6"], ["Bozok", "Bozok", "tr", "ruhban", "3c4c4a2d8fe5ae46115b1a288153db2e", "47ea7783bcc7fc43b8e8eaae8863ae0b9f7cba7be4a26f9c1f339bbcfd91eeb3"], ["龙之怒", "longzhinu", "zh", "akinci", "99efdcf367f3935ec2d3cdf6520c5660", "5799a17a20618880d4bb4ba7140c0e147ad13e63d96edc1d973b5aeb136788d9"], ["风云再起", "fengyun", "zh", "binici", "6b5cd0fbb790f3b5583d89a6859e7f38", "4e4b7434a379d7781085da94b17cfa7d415bfb04a3a6ed93e9362717992dfb7f"], ["剑舞苍穹", "jianwu", "zh", "fedai", "d15e9ed877e315e4ddf8fd88a0bbed37", "f8cc1d18b02eb78dda35285c5df53e47d7fdbba8fb072c1f049c6a589287ec65"], ["夜猫子", "yemaozi", "zh", "ruhban", "bcd07ea7f9ae2df9156efc4c160a6d56", "24f8fd6ce0f25f054275db58e23b8be2b4f455b041c05fd53106d7fa3fd28030"], ["战神归来", "zhanshen", "zh", "akinci", "0085039fdf2cbc8b6779a323f412392a", "9ad78a14e64a3534ecf00e6c4e7aaf9204f586caeedc46b9776b7da433c3321b"], ["天下无双", "tianxia", "zh", "mistik", "c68f3740d54cef3a7d429b36cf096663", "1f96d2baa5ad0a5901603337f1a2816542581a3467419f9e5f87009a1c1a7dda"], ["冷月无声", "lengyue", "zh", "muhafiz", "1e1328f6186e87a883a88549ab903b79", "a8123254aa627765405aaee5af58787156251a5efd8d50081a45c71d952507de"], ["一剑倾城", "yijian", "zh", "ruhban", "8c627e10384f9c39e4de3f33625117ad", "2c0c4fec4e5d89759bf8a1cbc52fc02b6c9b0bc8ed1e2f0fb9d453813b7c0055"], ["醉清风", "zuiqingfeng", "zh", "akinci", "b9794045c64299441a5ec8e1bb328b65", "f83bdf88c5829be23c7e25addb128c8e792e63ca26297e2a9d69a53cc3066920"], ["墨染青衣", "moran", "zh", "binici", "7fe2f3326684f1f8bc11d9169fdc808e", "4e077d9d80f32d7885591507dccc36ea7f3380055c418edc75875f9853914d0e"], ["小火龙", "xiaohuolong", "zh", "fedai", "a42dcfd129094be21c19163d65157647", "c478a8f52047b176cb9f8adb83c730b1532550533f0b731e89232f94b7130a31"], ["铁血丹心", "tiexue", "zh", "mistik", "e905a4d2cb8d6217cd9a59b325bb0e4e", "2cab367a9f0bf05771752bea678461e36ee85cebe145f18357f136a8b4a6ccfe"], ["孤狼行者", "gulang", "zh", "akinci", "ad89412253895b8c6ca761bfad04e867", "0285544c501f0742e74998e3a8869121c5a6fd53cad86187e4c5de01136cf7de"], ["霸王枪", "bawangqiang", "zh", "muhafiz", "e9f563c054f988ee8aed75f63d1dafa0", "5c17308e915aa2dcdff6396b94d2aa3970fdc14729b46e8f4bf39cf1a2ed7cba"], ["LiWei88", "LiWei88", "zh", "fedai", "446581964431694ae19995af423ce458", "e5cb925cdb38d6511c374c1bfc1b8967b2d8530f70f7b357481fc171f129197a"], ["ZhangHao", "ZhangHao", "zh", "akinci", "6721948f05c505f9771283217af1503f", "e4f1ad85111ab9799590cdd8f4651daa0ccb4139c1fbba0fb85b60c3c0c7f16c"], ["ChenLong", "ChenLong", "zh", "mistik", "63b4075f40f2803f54eed52d0525adb0", "3298ad3f106f2dfa231b4ab8e978f8d90201b3532c49edcb20b07c964d6cc53e"], ["WangLei7", "WangLei7", "zh", "muhafiz", "aaceeb77e5556e8c14b438247120ee11", "6c30acc81a790bf3b6994a4956bf7e8208688c48b29df8f971076916a7f6d4c0"], ["XiaoMing", "XiaoMing", "zh", "fedai", "a90bda5eb8efafbaaada36a424c2ecb9", "9b0bb836bd9caffcc66077336638acaba67e1640e3f6dede30aa9e555c2acbb9"], ["LiuYang", "LiuYang", "zh", "ruhban", "dfb9abcecf3f7b80e92bf143345c92ff", "2163dc4fd3b2d9d674c0643cd9f42fe79f9df72bb136afeea9762ae04fb6c53d"], ["HuangJun", "HuangJun", "zh", "buyucu", "a1f23b08f1720e25dfd7a93c8a20f384", "bb224ea5b0cde0788ec36f1bd37c5141e957380b67fd2f0d3ef3a7a1b37c76e9"], ["ZhouKai", "ZhouKai", "zh", "mistik", "ac59fc5020095bf3be7d866ecfa3119a", "a2d17e75b4fa76206be366d7b628cd7d2eb5fe1a5e665f5f9e17eded676ec0d1"], ["WuFeng", "WuFeng", "zh", "fedai", "0b3a2cbca9eaeb913af5166d7f2a2e5c", "c093c4ca9d4be77dbb3f70db9a6afd8de12696a60ac045b4c508d6ddb4e9a78f"], ["SunYue", "SunYue", "zh", "akinci", "23e3475b064334266af4a5d64ef8bd50", "bd435db5d6db8da6660c7abd29e8806a66443017ff657826eac534e3dc34bea7"], ["XuMing99", "XuMing99", "zh", "mistik", "8cb6e6f51aac88c12c50f51c9fe34d09", "34186c78de0ad7c19c95f1f8e43944dcc3ab42e3b04a3cf37d90c33aee1692e0"], ["GuoJie", "GuoJie", "zh", "buyucu", "3c3e2f1c00c4db0358fcb12b26857961", "a4223a5aa91d6e1afca938672d740fe8fe774d8e4d9855a2f540c3545e92a846"], ["LinFei", "LinFei", "zh", "muhafiz", "78aed2024f02c8423fd88264fb44f52b", "aa563e66884148f723e2dd857bb354020ef5520a44df8e30e636c443d30e7223"], ["MaChao", "MaChao", "zh", "binici", "607a82217ff8f572d276df27352db853", "cdcdbe342af3920d537fe2bf516991f82b57fbc48fa8753b1c1fc3d4e8889c32"], ["BudiGamer", "BudiGamer", "id", "akinci", "8875635396ac5cab5c01a1573a3fe5a7", "7623427e479db476961e369cc2e189168966174f77aca11bc7ddebbe0fb5ea57"], ["AgungX", "AgungX", "id", "fedai", "54cf1d6a46cb991ad115b5721c85c484", "aa8c397e03de183cf226eb95f37652950b26fdc02be8631bfe6452761abfe79c"], ["RizalPro", "RizalPro", "id", "mistik", "a5de43938ed7b0e9d6817113ca2608bc", "0a67c5bc4f3c9d4412cd6f6410724cd395b4a19998f0729b53410d6562759641"], ["DewiLestari", "DewiLestari", "id", "binici", "2669f82d469d02ca89de060db9c902dc", "03a2bb923ec1a68ac8bf31df9dcc556be4581b8397db7ef6d338c93d6794d053"], ["SitiNur", "SitiNur", "id", "mistik", "cea454f240141e99603e169f47b20d94", "a3f10cd5417a71123bbf3b6a0aa2a8ae8dad8acbd15f56c609693f504f7720e1"], ["RanggaSakti", "RanggaSakti", "id", "buyucu", "d0de59069e4d75379e8892a08790686d", "b37a95a9cb4df7d809c2f3025207bd5a2cf0ecdea1014973a706ccf5804cfe07"], ["Bayu88", "Bayu88", "id", "akinci", "49d88fc0e761f2c0ef0a34690e79761a", "27800cf9413a2565a43677cbda288881043bdfa1bd17b7b3443a6a5cdf2a1321"], ["FajarNugroho", "FajarNugroho", "id", "buyucu", "c92fa8b8efd75ae842a043e73b184fa2", "ee74355ba21b43a4d1b3358a7ab9b88e5bb2536a4f103a9a504924339360b631"], ["AriWibowo", "AriWibowo", "id", "ruhban", "6ae05be720e1de0caeaef70071bd66c1", "792412abca2af4a0b2abc329d445e64a29ff4dcae918aac7484b2860a3d63062"], ["Wahyu77", "Wahyu77", "id", "akinci", "583c68ef4a1854695df20b19195f2760", "9791b212917793d4e63b76e0719ac21efc6b70f72dd2dfd6b5bee35089727f98"], ["HendraK", "HendraK", "id", "buyucu", "dbeecf228ebe975ce6de0162c122a175", "df7a07d2b4aabbbfd4f79a80ba06902cdac5a4b54775f6bda1705591ba7bb345"], ["IqbalRamadhan", "IqbalRamadhan", "id", "akinci", "cd8dc0952e24e42ac6ae8ae2992f86ec", "26815704f7085edd8986ec4fa28046f051c3fd2c4b5743fe33428bb10f640178"], ["NabilaPutri", "NabilaPutri", "id", "mistik", "1fb59306fbdd9c6e4d91c42ee7269b90", "0db1ff60f37216e4ca52fd4f0d76a2e8820d830d64ed363f0ac0cec0f6630f60"], ["Tegar99", "Tegar99", "id", "muhafiz", "511702ce5c21f290cd942783a5937647", "07b4a83b9ef54a41fd599c264bd85a0381506865678c55f157653e05412a4b64"], ["GalihPro", "GalihPro", "id", "binici", "917c06866784fe12a9751a866dbd59ae", "a9b09de30dd3165bfc6ca3095129faf8ff8caeb7da4a9f79298dd08f245656df"], ["RakaJaya", "RakaJaya", "id", "ruhban", "a8b46f8e3607688d855d7dff89e85c82", "d1998fec10a14f75e37d8ecf511b160e8d80f1a9c67d0d6c3d12f05654439438"], ["Dimas23", "Dimas23", "id", "binici", "6ba9f9aaa43e8b024d0b38f4ec6cd44b", "224a3bbf548d94f86e59168628f197534b487b80b35f15d1b47e9705feb2ef73"], ["YudhaPerkasa", "YudhaPerkasa", "id", "binici", "1dee0aedf93c8d09ea8288caab2d9c2d", "d4a4b8707bab3cde800328159ed1e3c91fcaa85ed697eadaf0ab2f1b96cad515"], ["SatriaBaja", "SatriaBaja", "id", "mistik", "d2642f6d708896e482b00b096f34f4ce", "755224b618438b8b8246c27671138b2f0130c06f725003e3343a63a47b307048"], ["Garuda99", "Garuda99", "id", "akinci", "8275b55186d5b9610bbd86dabdd643fa", "a263a42955dea87550492beb37da89b6f3f26d0be3a09a9bcbfc6eb8f25e4c97"], ["MacanTutul", "MacanTutul", "id", "mistik", "90dc374be6f58dbae267c19002639d07", "10d55cef4cabd07f564d4e9e32bf909e243ef68355f5ad5a004afbe698eff83f"], ["Kancil", "Kancil", "id", "fedai", "0f01e1a50f18289f59937856668ae1e0", "713925957ba54f328f306763dbb9e70aa2599d928032e9a1554f26a4d967eb50"], ["Cendana", "Cendana", "id", "mistik", "2d6359a30c3d3cda078818797a8010e4", "249f6986a9c375d2b4e175e390518bb48a9d29d1c3db6671f7f214495500968e"], ["WiraSakti", "WiraSakti", "id", "akinci", "c803a87e7c34237817037a2ec24a38c9", "0d639273ec8888a189859dae969759bcb7cd8efe1489cb79fbe019a143bc5e36"], ["BimaSena", "BimaSena", "id", "buyucu", "2c02e02f2eb827b966bf1b17a0c41f38", "0dcff17455a6bb24873e3bc08fa4267e978a465d1c174fd30e8f87d9da8d5ccc"], ["Arjuna77", "Arjuna77", "id", "akinci", "af5776bd9a199cf8e6c9123b5655061f", "ee604ecbbb840370804a7b1908e7b5dd3e927b5f8459cd817ebc1b5e3e7337c1"], ["NagaHitam", "NagaHitam", "id", "muhafiz", "2f9c60d1dfb7305d98d8d4624aee5780", "68613c8e9d0117dfb8a773827094e9145b72afe969cbb646bbcef7e3d6b13e09"], ["ElangJawa", "ElangJawa", "id", "ruhban", "a284233c9da58aa43476017fb24356a1", "0d99909a9efaf45a212b8b234044fb57d8d18dfadcb272078fb8c457cb9bb00c"], ["DarkKnight77", "DarkKnight77", "en", "fedai", "8819abb5c2c8b3a72ee807f7550ba8e0", "1c1b6accbc37f49ff4e3e8663ba7880aada8267abc4f6612f396fc964a3d58c2"], ["ShadowHunter", "ShadowHunter", "en", "mistik", "49b09a6739787155dd7818ef3fa9b584", "83ff900ffcf1b383b291421068d07690a4c06284332a9072bd8f6e2c59aa804b"], ["IronFist", "IronFist", "en", "buyucu", "24de0192ca2c90feb7ba4160cbf9cca8", "17c7c4eada7d51136d37b18afed65fab3eeef41c6bb9d8b3e4aef065f6463cf8"], ["NightRaven", "NightRaven", "en", "buyucu", "03b70a6ddbac16f44fa32668f93e2147", "e4731f47268b86fdefda60050dce032d60e38ccf6ec3c9029e79695e9cf70cda"], ["StormBringer", "StormBringer", "en", "ruhban", "ca31667c1a6e82456658554684b7107e", "90c53375d1dece17c9666d71b9173f4e7291a8622bb9848455a3c30ab7f7a03f"], ["FrostWolf", "FrostWolf", "en", "ruhban", "5c009f96fafc0131f374f8083205b0ca", "7c3768dc856b28f519f83f6aa12ef7b0df6ad937c8bf15ba81e45d479b0f0725"], ["BlazeRunner", "BlazeRunner", "en", "binici", "6d9e174ea6b9361bf79b9e61d3bcaae6", "282fd54394111e2a11be789d9d32a188493a2d5d8d29a3524bf529b6211acb37"], ["SilverArrow", "SilverArrow", "en", "akinci", "ae201bdf467db449b6de7e9e7675c017", "0c58df2d4938b1588edbea5b0f7573567444abeb119a25de688f125e0d9c760a"], ["ColdSteel", "ColdSteel", "en", "mistik", "cc0e571a4eb878390e3ff4000466321e", "95257a1102320166c7b537341ae8878ac140b28f392587b9d39d0128a01fb710"], ["MoonShade", "MoonShade", "en", "akinci", "790e2f17f048f3d83cfcd6d6ea754fb8", "583b79db7ea1ae67977a1da518b03c4874ec92a3cb827a9dc7cdda9b30ba7608"], ["VoidWalker", "VoidWalker", "en", "mistik", "a1520a5288a93f0283c2eab9ce711401", "ca5086fd6e9f61a4ec31f87ff7e561de7c6d623715e1fae06912c0423de5ae12"], ["Thornwood", "Thornwood", "en", "muhafiz", "278835e4bd8e528e64089f50860337f6", "490071d83d74ea323c9da4a5f2df64c4fcee3b17572763bc7db5a5a4edb7ab40"], ["RedFalcon", "RedFalcon", "en", "fedai", "e403b07089d57137c556c92ca3f6a489", "8ee0e2683d11e9803e23c1757e82fe9b03ef3fb6e4477e21c344b9fafae7d89c"], ["GrimReaperX", "GrimReaperX", "en", "mistik", "bb6cb71a81103e02df6738c883046c29", "2c186ea79ad412b21040ac2dab1a2867d64f4fa92471ecc03eef745ffbf51440"], ["CrimsonTide", "CrimsonTide", "en", "buyucu", "84e934a076428751061080af62d13ea6", "da7239205c65569de2b59fac80b47e49ec5b20d0438873f19b1881ed66858478"], ["Ashborn", "Ashborn", "en", "muhafiz", "57a51e3abe68e49ca4c01adfc784cabd", "8a85e4faa8e543cb6c5cc8b4ddb7b9d70839f5b9f0d93367ba5e85dc76c835d4"], ["EmberFox", "EmberFox", "en", "binici", "1d7776244f4fa47bdc995f6e476986c9", "54b31f6c6f938f96c94c5cb7e53915286cb186a81d3353d50e8a5b7d8c04f9cf"], ["HollowPoint", "HollowPoint", "en", "buyucu", "c804e160620cf9c71a8d054b3e1c2763", "fa2323e00798f4ea27a4d51abfa8da4f2129a33fa1a36ce68fef246f253cdf2b"], ["WildCard", "WildCard", "en", "buyucu", "37c94892ced7261065ccaf9ec520df0e", "2a663da9f202bf7f44ef8cd21b6b734087df1ce4849438b1e67677f85b7c3989"], ["NomadKing", "NomadKing", "en", "akinci", "a88aa6273a6adf0b7f3100b845c715b3", "9c4ca73417afcaea98bfdaf5dfdb62971b3d7a7331e7825095385746a997fd54"], ["Kodiak", "Kodiak", "en", "muhafiz", "d90477137ae7e269134aa47488f8e1cd", "8029c5dc0a1069c19e5453a29d2bfb21180ef81c6420089bf9e8a0851154393e"], ["VortexX", "VortexX", "en", "buyucu", "4a5fdccd0c5fa47dd067de90251f66cf", "1a9ea0079ee9b30aea9165707241419d8bfec2e53114da4d0d8d28acccc90c3c"], ["PhantomOne", "PhantomOne", "en", "binici", "970bfd45f6be080630fe7cdd2fe6be99", "162ec32210b8e7948566e9316b25a8314b34414ef53e38f3bf227f750c852df0"], ["Sentinel", "Sentinel", "en", "buyucu", "f6610115a61a2df76c22873123748503", "986a7c5be650425c137170ed461fece0274076ef4c10c8af58429f65411ac26b"], ["Wraith", "Wraith", "en", "akinci", "0342ea61235d81562bd9256d9c4ff7eb", "5708beb61c1df19a563d27656c3e675f52b58540e16849359b9c1deb74c2a6ab"], ["JakeMiller", "JakeMiller", "en", "buyucu", "a5eb405497666f1f32048525c2c0d9c0", "0da9b5a7ddc713b8ad09aead813947cbce4269dd8624cce1a874b1d97c9421ad"], ["EmilyStone", "EmilyStone", "en", "ruhban", "cec058b068eb0e084e32054b8702d1b5", "d497c5ddefa81df12f5cc41efc1b072d402f9b58c239a2aa39ca13c28435e82b"], ["TomHarris", "TomHarris", "en", "muhafiz", "770902115fca92d2e25cfff1c374fd66", "47155d2953c8fe7415d9c92d53be6f3107aaa472da71ed346d86c41ffefb0a9d"], ["Drachenblut", "Drachenblut", "de", "mistik", "a2524b72f795c2e114507ad535aa80e2", "1d8f2dc9acaeeaa0166ad23b56e64e82eec6a5076aa8045346a2a4e50c12ee6b"], ["Eisenfaust", "Eisenfaust", "de", "buyucu", "cdefe5af52d13bf5a9dce4865457bd67", "cc2ac890c9bc0c5a3f61ca12c2b07bcb29fbff53afef0ebc0a92c73d96a7777e"], ["Schattenwolf", "Schattenwolf", "de", "muhafiz", "78539bafd547bfb737af524217441600", "a77f0895f86a1f15c2d5e7565ee3be8c707b02e11fb633fceddf503cbd8daf72"], ["Sturmwind", "Sturmwind", "de", "ruhban", "7bdeeabe7d1363163b2874b0e72ea62c", "4ed9b445e54bbe694f84ffa6861d4f13bf310a37ef974211b599e514e011f2d9"], ["Kriegsherr", "Kriegsherr", "de", "muhafiz", "51969bab9a6adeeb16c644784c9d2f7b", "1e362c5dbcc054048a06a58924ae6465a210c842eb87f2a9d803c131ddb3b4a5"], ["Waldlaeufer", "Waldlaeufer", "de", "fedai", "05cb2bfb30fd8ffcc947193237441c90", "1b4fc629622f47c2afe92458b09b5243f95de5c5287440a1bf6d369fa8a666ec"], ["Nebelkraehe", "Nebelkraehe", "de", "mistik", "7d2a57abeede6891952a2b4eecd304cb", "1805410f653d2a1d31c156088793ef5dd5fd8dafa93db258f7da62f2e00887aa"], ["Grimmbart", "Grimmbart", "de", "mistik", "44ae6126c7d8aca89cbaa7eeb5901d01", "debdcefa4a5c2f0a6c703817f9574b88cfbe380b8d130cfc3f54989f0ff13ccf"], ["FelixK", "FelixK", "de", "fedai", "186dcced5f4f6be141be28b91c7e5f14", "56278e50e37fff8f9eb68ae78943d3dc865e5f66c9750d2b8bfaea4b93d890f2"], ["Moritz94", "Moritz94", "de", "binici", "0166090516708497dbb9ce3e8fe85037", "10b8194e933e1f50eaa4dee6d693154f8689bb688546ae561c7eb97aacf82b73"], ["JanniK", "JanniK", "de", "mistik", "eeb1948c61572b32d1b4d1ddb577a7ec", "31bf3fce82879605082e28e238426449648a6c3f247a83ce1acae7fd543c27a2"], ["TobiasW", "TobiasW", "de", "fedai", "f8ec72f9f41f38800421f2984273f215", "7c20ef889d7e553f961fb9d94b88eab0b3417e4ed28df3cd91e679c014fbd26c"], ["Kevin1337", "Kevin1337", "de", "binici", "b0cd688bb36b358b6985b0c7c579f290", "cfd4b05472e895ff326583fa69a420aa596c4ddf472e79adf2561b1323cbd011"], ["NiklasS", "NiklasS", "de", "muhafiz", "d004eb30112d222d5028d09af72959b3", "c95acd05f9f8eff1bd28abd5ebde4a866ba0cccd0e4f1533aefdd2eccf0942a2"], ["Fuchsjagd", "Fuchsjagd", "de", "binici", "139eb27bf36b14c8c3bcca8a12521428", "0bd4c6ccd4c5695c619dfefe9eb69b0c67023194264238c3f9119ac38ae1cacd"], ["Rabenherz", "Rabenherz", "de", "mistik", "cd76b32597b8cea01c3c01c670afb419", "a8155f7684077a16061661eb3d2e50ece8b8f106d05e227b1d8fd937c1738111"], ["Donnerkeil", "Donnerkeil", "de", "mistik", "dfec8e9b9b97dcd2014317e15888fb95", "93256752e0b233a72986b0aff863b8cec2ec42cc17bd67e8a73c6f5d10d93c36"], ["Silberpfeil", "Silberpfeil", "de", "mistik", "9707fc56d659654b479ce2b96a1d4be5", "14ea2fcb7bb8a47b1a18f4acec2c4a89f83897854667243a06ea9a7fa3c4bce0"], ["Bergkoenig", "Bergkoenig", "de", "mistik", "6fc2bb5f32b6e4171dec81af12da557b", "a93585faf8b48079952a1eb2db9f19e82c0eb29845d2cdf0a78ce50bd8a26e92"], ["Klingenmeister", "Klingenmeister", "de", "muhafiz", "aa4ffd27d2a77d03b0309dac2bffc496", "2b038c5e4394cb2d9942187d7fda2eabec76ac67025b45a316f90f407671de0c"], ["Nordwind", "Nordwind", "de", "mistik", "4d90c229b3451e7f6ad50f5caba8aeed", "7ac1df7b2c8bae2eb60a5d9843adaf6d59f4e38a5ff686f9cec0b29511b3f24f"], ["Frostbart", "Frostbart", "de", "akinci", "c518bfe01c77237afd1ef8aca0cbec17", "22e008b2a407f77eb0faa99e9531542969608e4df667274e6e5d83372fce2d30"], ["Wolfsheim", "Wolfsheim", "de", "ruhban", "66576b25a97feb7af5245d71ff6ab0b9", "f69a618572f5109c0eda5ba48ceec0278dec8aa4febb2c9ed88e614864d823d8"], ["Steinbrecher", "Steinbrecher", "de", "akinci", "8a1b880c2df194a3f124592d517f9ac7", "1795f6989307d6ffd726102ad0415a5e2ab20d51a2cb83e13c0c4d3e2dd6fa74"], ["Ritterlich", "Ritterlich", "de", "buyucu", "da5724054793f8243aa4ed5030b407d0", "6f6a9b8a40ec61f611b2318e13fdd2c2bd58b2ee39a405d21f95f5b6cc4be725"], ["Morgenstern", "Morgenstern", "de", "ruhban", "8573bf0b543531763fa82f362d50edbd", "082bab1b4f71829b141eceec2df91705914e2b1beaa0145f6dc6dd3524c86ab5"], ["Feuerkralle", "Feuerkralle", "de", "akinci", "78701a374ac01e71e11d35dc29460d63", "dbd3500b520dc8916e615571052a848569555a91ff87c5ca93ecc921ae620384"], ["LisaMaus", "LisaMaus", "de", "mistik", "e582d92258eda789f3953cccf11e799c", "422dd0fba3436d3e5a57210c0e2545397f3675e1a1133bc51cc68e8ec82c3838"], ["Guerreiro", "Guerreiro", "pt", "fedai", "eb23e13850ac4700f2d74d83053b769d", "a0319ada9f982e9463cc1352902c592943a7a9176bef15ae66f758d78b87d8a8"], ["Cangaceiro", "Cangaceiro", "pt", "akinci", "437935ebc26ba63320250548fb661a77", "1f195d84bde83903c28a57547169eba35df4a526ae4c9f5d3d3851d56e6a554a"], ["LoboSolitario", "LoboSolitario", "pt", "binici", "657fe215a558e8250c9cf4621695663d", "0aad0fb654ed995799312289531f64b115b4c2d238b59220bcc98558f5de48bb"], ["Bruxo", "Bruxo", "pt", "mistik", "66ae3538af7cacc6dbda86fd984f5825", "324927716f7d64177e9305316c952b92cddcde9e4c34dac0036550850b8cb0eb"], ["Sombrio", "Sombrio", "pt", "binici", "e0992f34a0f5b3e61342bcdd3d9391b3", "7b87c21cc4f3c7918ff884b9fc20d590caaa209d8bf822a43acb2432e357cc67"], ["Brabo", "Brabo", "pt", "fedai", "37d72ea59ee09250d2d59b39ef0261bf", "e2189c588cbd735c9da1e653e2a2c4e14657cd40b1257ce54c3590b4562c576c"], ["Craque10", "Craque10", "pt", "mistik", "8ec7c212bc7eee8a24c63e3596c97119", "d426345ed068fd229199b9320a75562806a6f0978bfc1e27e0b7ddc5385f06fc"], ["MestreBR", "MestreBR", "pt", "muhafiz", "2259d1e6d0d93277cfdada015e8b81c4", "2eec0cebac62286568b7e6e7217c219fb2728ac67c5b7239cb102d08701f6056"], ["Pistoleiro", "Pistoleiro", "pt", "binici", "12775c5ae82d3d3b73518e21ccd449ae", "47f484d3cd290dfd496d5763ac9f738a02a475bea74cf5ecb8e60d46afb2e4ea"], ["Furacao", "Furacao", "pt", "fedai", "8f7b8bad868a08beabc15fa34b316269", "46f3b50c83b08fcc8f53493ab47b40838e23963553a01db06983382fb1a68f64"], ["Trovao", "Trovao", "pt", "muhafiz", "a06c2ef0a5315017fa89b8c256ebd087", "d5f2913891ae12d5ccce960f20a6c7f79f38e67ff6f5ececc6a905791e1fc567"], ["Gaviao", "Gaviao", "pt", "fedai", "fd0f34a95e6ab8a50b07f30f0b83e78f", "5e2a160928d37eba7012b7dc80da2c03b263a62c20c0f43d62cc0d1504df47c2"], ["JaguarBR", "JaguarBR", "pt", "mistik", "dae598adf92c4c748c8f10c7e0d711b5", "9e39bbd6e25f761a36df14d302ea9c57d54009cdbcc42e5156ad7c5df3c80556"], ["Capoeira", "Capoeira", "pt", "binici", "8b6e30a77184a5f3d7448891c8a2091b", "88ae78c9a0e57c1c81f27cd94d11279bacf2952bc8a0bb713dadffde6606dcdc"], ["Malandro", "Malandro", "pt", "ruhban", "8d187f0980f75e6dde56d847272fb420", "1eea5d9d590e564a06b6883c652f7c1802840a795c4c23425569905234157c0e"], ["Sertanejo", "Sertanejo", "pt", "akinci", "2ed0761c027a6ccf5f6a586895d342e0", "091fa2cf364a9064ed58a6b9699e190213c7b0236878c87cf87f3fbd9b106c37"], ["Vaqueiro", "Vaqueiro", "pt", "fedai", "a3991fc09265bd668ba0d8a944f57a05", "2b92f122402627b6e1f32e50cba640f5d51f928e9ee4a962ecc232648d64ab1b"], ["PirataBR", "PirataBR", "pt", "akinci", "75113b721190e72bde892f5e0eff5a1e", "e2511661135bee7ebb6eb0693281d1968e6a6cac13812d310608d78272ff1065"], ["Valente", "Valente", "pt", "muhafiz", "f962065f9557434d2abe99d5b4f3ec91", "4d7a49c90e52cc2ec460b752418526f2d6ed91f3c9fc783343a10af1f959b741"], ["Tubarao", "Tubarao", "pt", "mistik", "dea5ffb60255c52067c3718ff30c14c8", "a5c8f6acc6a9cd52f117c2091cafb801d8325d636a14478bb89f954ec076b4ec"], ["FenixBR", "FenixBR", "pt", "akinci", "28d8506a8b51dd321583cf840f83f2a5", "384316f7aa3ca997e926e9c9419cb24d924fa219fdf6288f84129bec29037658"], ["CorvoNegro", "CorvoNegro", "pt", "fedai", "41a0f234a10ec5b41e95fa2448d17020", "8e2cdde07ad66f29c2eefdcd6a7469b065b78fd1a6645e3c0458cc221324691f"], ["RaioBR", "RaioBR", "pt", "akinci", "c94bca5b9a541b52919c67b9925a7259", "b84acca7dcb3d2d0591129477430b3c08ae3730d510988feb52a8c8fd2551c74"], ["Brutus", "Brutus", "pt", "fedai", "8ea1d70ba076f7336bb0d9f626c13923", "3963c247a8323d3a88747a10603830b9667d3f745cdeaabca15d6056e1dce692"], ["Muralha", "Muralha", "pt", "binici", "ea0b1439eca17750651fa37dab9cbd72", "af62375f24fdde2fdda13fa8c3500357df3a249c418e10b007281fe3c9513be5"], ["JuliaRibeiro", "JuliaRibeiro", "pt", "ruhban", "ce9a7b7bae758b2413ae7ee77a634806", "049565dd5e7675bc2aa462f410c8365506894e1a264b58d56c53c2d6f53863e6"], ["ThiagoGamer", "ThiagoGamer", "pt", "buyucu", "4339ba6a2a08a866501535305d5bd084", "c4ba123b45fab8ae0b9fdabe0a087351dcff36b0aac275df2ba7f8fd070f7174"], ["Rafinha", "Rafinha", "pt", "mistik", "07b1bae2dadd08e4bfd266574e64052e", "bd3a16a8980365fd48967b6dfd49b5e9f1e50da7dfbfacf4871ea80c11f63131"]]
V2_GUILDS = [("zh", "龙腾天下", "LTTX", "ejder"), ("id", "Garuda Nusantara", "GRD", "kartal"), ("en", "Iron Legion", "IRL", "kilic"),
             ("de", "Eiserne Krone", "EKR", "kurt"), ("pt", "Lobos do Sul", "LDS", "aslan"), ("tr", "Kayı Obası", "KAYI", "hilal"),
             (None, "Night Watchers", "NWT", "kurukafa")]
V2_KV = ("bot", "grant", "mclaim", "oen", "sikke", "osand", "okes", "oceza", "obotpk", "msp", "mshak", "mhak", "kostum", "ruhann")


def v2_purge(old):
    """Eski bot hesaplarını ve yalnızca onlara ait kayıtları siler. Gerçek oyuncunun teklifi postayla geri döner,
    içinde gerçek oyuncu olan loncalar korunur (başkan bot ise en kıdemli gerçek üye başkan olur)."""
    ids = sorted({int(x) for x in old})
    if not ids:
        return 0
    ph = ",".join("?" * len(ids))
    for r in S.q(f"SELECT * FROM orders WHERE status = 'aktif' AND buyer_id IN ({ph})", tuple(ids)):
        try:
            S._order_close(r, "iptal")
        except Exception:
            traceback.print_exc()
    with S.LOCK:
        db = S.db
        gids = [r["guild_id"] for r in db.execute(f"SELECT DISTINCT guild_id FROM gmembers WHERE user_id IN ({ph})", ids).fetchall()]
        for gid in gids:
            rest = db.execute(f"SELECT user_id, role FROM gmembers WHERE guild_id = ? AND user_id NOT IN ({ph}) ORDER BY CASE role WHEN 'baskan' THEN 0 WHEN 'yetkili' THEN 1 ELSE 2 END, contrib DESC, joined",
                              (gid, *ids)).fetchall()
            if not rest:
                for sql, a in (("DELETE FROM raid_regs WHERE raid_id IN (SELECT id FROM raids WHERE guild_id = ?)", (gid,)), ("DELETE FROM raids WHERE guild_id = ?", (gid,)),
                               ("DELETE FROM gwreg WHERE guild_id = ?", (gid,)), ("DELETE FROM gwmem WHERE guild_id = ?", (gid,)),
                               ("UPDATE gwar SET status = 'iptal' WHERE status = 'savas' AND (ga = ? OR gb = ?)", (gid, gid)), ("DELETE FROM guilds WHERE id = ?", (gid,))):
                    try:
                        db.execute(sql, a)
                    except Exception:
                        pass
            elif not any(r["role"] == "baskan" for r in rest):
                db.execute("UPDATE gmembers SET role = 'baskan' WHERE user_id = ?", (rest[0]["user_id"],))
        for sql, n in ((f"DELETE FROM gmembers WHERE user_id IN ({ph})", 1), (f"DELETE FROM market WHERE status = 'aktif' AND seller_id IN ({ph})", 1),
                       (f"UPDATE order_offers SET status = 'iade' WHERE status = 'bekliyor' AND seller_id IN ({ph})", 1),
                       (f"DELETE FROM raid_regs WHERE user_id IN ({ph})", 1), (f"DELETE FROM wb_reg WHERE user_id IN ({ph})", 1),
                       (f"DELETE FROM dg_queue WHERE user_id IN ({ph})", 1), (f"DELETE FROM dg_daily WHERE user_id IN ({ph})", 1),
                       (f"DELETE FROM tourn_reg WHERE user_id IN ({ph})", 1), (f"DELETE FROM kw_cand WHERE user_id IN ({ph})", 1),
                       (f"DELETE FROM kw_vote WHERE user_id IN ({ph}) OR cand IN ({ph})", 2), (f"DELETE FROM kw_reg WHERE user_id IN ({ph})", 1),
                       (f"DELETE FROM gwmem WHERE user_id IN ({ph})", 1), (f"DELETE FROM gwp WHERE user_id IN ({ph})", 1), (f"DELETE FROM gdon WHERE user_id IN ({ph})", 1),
                       (f"DELETE FROM sessions WHERE user_id IN ({ph})", 1), (f"DELETE FROM saves WHERE user_id IN ({ph})", 1), (f"DELETE FROM mail WHERE user_id IN ({ph})", 1),
                       (f"DELETE FROM flags WHERE user_id IN ({ph})", 1), (f"DELETE FROM slog WHERE user_id IN ({ph})", 1), (f"DELETE FROM sanc WHERE user_id IN ({ph})", 1),
                       (f"DELETE FROM dm WHERE a IN ({ph}) OR b IN ({ph})", 2),
                       (f"DELETE FROM yagma WHERE kid IN (SELECT id FROM kervan WHERE uid IN ({ph}))", 1), (f"DELETE FROM kervan WHERE uid IN ({ph})", 1),
                       (f"DELETE FROM users WHERE id IN ({ph})", 1)):
            try:
                db.execute(sql, tuple(ids) * n)
            except Exception:
                pass      # tablo bu sürümde yoksa geç
        keys = ["%s:%d" % (p, uid) for uid in ids for p in V2_KV]
        for i in range(0, len(keys), 400):
            part = keys[i:i + 400]
            db.execute(f"DELETE FROM kv WHERE k IN ({','.join('?' * len(part))})", part)
        db.commit()
        for uid in ids:
            S.TOWN_AREA.pop(uid, None)
            S.TOWN_BZ.pop(uid, None)
    TOK.clear()
    return len(ids)


def v2_new_bot(i, row, now, rng):
    nick, login, lang, cls, salt, ph = row
    L = rng.uniform(1, 40.99)
    Li = int(L)
    b = {"n": nick, "id0": "v2:" + login, "lang": lang, "c": cls, "kd": ["lejyon", "ejder"][i % 2], "lv": L,
         "gear": round(rng.uniform(0.9, 1.15), 3), "chat": round(rng.uniform(0.08, 0.4), 2), "guildy": rng.random() < 0.35,
         "pet": egg_pick(RAR_PET, rng)[0] if Li >= 5 and rng.random() < 0.8 else "kirkurt", "mt": egg_pick(RAR_MT, rng)[0] if rng.random() < Li / 45 else "",
         "cos": rng.random() < 0.2, "arena": max(900, int(950 + Li * 12 + rng.randint(-80, 120))), "seed": rng.randint(1, 10 ** 9),
         "plus": {s_: rng.randint(0, max(0, Li // 6)) for s_ in SLOTS}, "gems": rng.randint(40, 300 + Li * 15), "onur": Li * rng.randint(0, 12),
         "tk": 5, "rel": True, "v2": 1}
    b["pets"] = [b["pet"]] if b["pet"] else []
    created = now - rng.uniform(0.5, 2 + Li * 0.9) * 86400
    with S.LOCK:
        cur = S.db.execute("INSERT INTO users (username, login, pass_hash, salt, created, last_seen) VALUES (?, ?, ?, ?, ?, ?)", (nick, login, ph, salt, created, created))
        S.db.commit()
        uid = cur.lastrowid
    bot_put(uid, b)
    refresh_bot(uid, b, now)
    with S.LOCK:          # yetenekler: oyuncular gibi kitapla öğrenilir ((seviye - 1) / 3 kitap)
        st = load_state(uid)
        st["sk"] = {"lv": {}, "eq": []}
        st["skKitap"] = 1
        st.setdefault("mats", {})["kt_" + cls] = max(0, Li - 1) // 3
        store_state(uid, st, now)
    refresh_bot(uid, b, now)
    bot_put(uid, b)
    return uid


def v2_create(now):
    rng = random.Random()
    ids = bot_ids()
    known = {(bot_get(u) or {}).get("id0") for u in ids}
    for i, row in enumerate(V2_BOTS):
        if "v2:" + row[1] in known:
            continue
        if taken(row[0]) or S.q("SELECT 1 FROM users WHERE login = ? COLLATE NOCASE", (row[1],), one=True):
            continue     # bu adı gerçek bir oyuncu almış: o bot atlanır
        try:
            uid = v2_new_bot(i, row, now, rng)
        except Exception:
            traceback.print_exc()
            continue
        ids.append(uid)
        S.kv_set("bots", ids)
    return ids


def v2_guilds(ids, now):
    """Bot loncaları: kurucu başkan + 6–15 arası üye (önce kendi dilinden botlar)."""
    rng = random.Random()
    plan = S.kv_get("v2g") or {}
    free = {}
    for uid in ids:
        b = bot_get(uid) or {}
        if not S.q("SELECT 1 FROM gmembers WHERE user_id = ?", (uid,), one=True):
            free.setdefault(b.get("lang"), []).append(uid)
    for lang, gname, gtag, em in V2_GUILDS:
        if any(p.get("tag0") == gtag for p in plan.values()):
            continue
        pool = list(free.get(lang, [])) if lang else [u for l in free.values() for u in l]
        rng.shuffle(pool)
        size = rng.randint(6, 15)
        if len(pool) < 6:
            continue
        mem = pool[:size]
        lead = max(mem, key=lambda u: (bot_get(u) or {}).get("lv", 0))
        nm, tg = gname, gtag
        for k in range(2, 9):
            if not S.q("SELECT 1 FROM guilds WHERE name = ? OR tag = ?", (nm, tg), one=True):
                break
            nm, tg = f"{gname} {k}", f"{gtag[:3]}{k}"
        with S.LOCK:
            cur = S.db.execute("INSERT INTO guilds (name, tag, xp, b, created, em) VALUES (?, ?, ?, '{}', ?, ?)", (nm, tg, rng.randint(0, 2500), now - rng.uniform(1, 20) * 86400, em))
            gid = cur.lastrowid
            for j, uid in enumerate(sorted(mem, key=lambda u: u != lead)):
                role = "baskan" if uid == lead else "yetkili" if j <= 2 else "uye"
                S.db.execute("INSERT OR IGNORE INTO gmembers (user_id, guild_id, role, contrib, joined) VALUES (?, ?, ?, ?, ?)",
                             (uid, gid, role, rng.randint(0, 400), now - rng.uniform(0.2, 15) * 86400))
            S.db.commit()
        for uid in mem:
            for l in free.values():
                if uid in l:
                    l.remove(uid)
            b = bot_get(uid)
            if b:
                b["gtag"], b["guildy"] = tg, False
                if uid == lead:
                    b["lead"] = True
                refresh_bot(uid, b, now)
                bot_put(uid, b)
        plan[str(gid)] = {"tag0": gtag, "lang": lang, "n": size, "lead": lead}
        S.kv_set("v2g", plan)


def v2_guild_maint(now):
    """Bot loncalarında üye sayısı 6'nın altına (ya da hedefin altına) düşerse loncasız botlar katılır."""
    plan = S.kv_get("v2g") or {}
    ids = active_ids()
    for gid_s, p in plan.items():
        gid = int(gid_s)
        if not S.q("SELECT 1 FROM guilds WHERE id = ?", (gid,), one=True):
            continue
        n = S.q("SELECT COUNT(*) n FROM gmembers WHERE guild_id = ?", (gid,), one=True)["n"]
        want = max(6, int(p.get("n", 6)))
        if n >= want:
            continue
        cand = [u for u in ids if not S.q("SELECT 1 FROM gmembers WHERE user_id = ?", (u,), one=True)]
        cand.sort(key=lambda u: (0 if (bot_get(u) or {}).get("lang") == p.get("lang") else 1, random.random()))
        g = S.q("SELECT tag FROM guilds WHERE id = ?", (gid,), one=True)
        for uid in cand[:want - n]:
            if api(uid, "POST", "/api/guild/join", {"id": gid}) is not None:
                b = bot_get(uid)
                if b:
                    b["gtag"], b["dirty"] = g["tag"], True
                    bot_put(uid, b)


def v2_setup():
    now = time.time()
    old = [u for u in bot_ids() if not (bot_get(u) or {}).get("v2")]
    n_del = v2_purge(old)
    S.kv_set("bots", [u for u in bot_ids() if u not in set(old)])
    S.kv_set("bot_on", {})
    ON.clear()
    REST.clear()
    ON_LOADED[0] = False
    print(f"[bot] eski botlar silindi: {n_del}", flush=True)
    ids = v2_create(now)
    v2_guilds(ids, now)
    S.kv_set("bot_rel", {"start": now, "order": [], "t": [], "n": 0})
    for k in ("bot_rel_hepsi", "bot_rel_hepsi2", "bot_mig:slp", "bot_mig:lv15", "bot_mig:kitap1", "bot_mig:pz1"):
        S.kv_set(k, 1)
    S.kv_set(V2_KEY, {"ts": now, "silinen": n_del, "yeni": len(ids)})
    print(f"[bot] 2. kuşak: {len(ids)} yeni bot oyunda", flush=True)
    return ids


def v2_ensure():
    if not S.kv_get(V2_KEY):
        return v2_setup()
    ids = v2_create(time.time())          # adı sonradan boşalan ya da eksik kalan bot varsa eklenir
    S.kv_set("bots", ids)
    return ids


# ---------- Kristal Madeni (botlar) ----------
def maden_try(uid, b, now):
    """Kazma hakkı oldukça boş bir kristali kazar (60 sn), bitince Kristal Özü'nü kendi kaydına ekler."""
    rng = random.Random()
    g = b.get("mdg")
    if g:
        with S.LOCK:
            S.TOWN_AREA[uid] = ("maden", 0, now)
        if now - g["t"] >= S.MADEN_SURE + 1:
            r = api(uid, "POST", "/api/maden/bitir", {"id": g["id"]})
            b.pop("mdg", None)
            if r and r.get("rew"):
                with S.LOCK:
                    st = load_state(uid)
                    mats = st.setdefault("mats", {})
                    for k, n in r["rew"].items():
                        mats[k] = int(mats.get(k, 0)) + int(n)
                    store_state(uid, st, now)
            b["mdn"] = now + rng.uniform(15, 90)
        return
    if int(b.get("lv") or 1) < 20:         # Kristal Madeni 20. seviyede açılır
        return
    if b.get("vdg") or b.get("orT", 0) > now or now < b.get("mdn", 0):
        return
    if rng.random() < 0.6:                 # her fırsatta değil: arada başka işler de yapar
        b["mdn"] = now + rng.uniform(60, 400)
        return
    v = api(uid, "GET", "/api/maden")
    if v and v.get("hak", 0) >= 1:
        free = [n for n in v.get("nodes") or [] if n["s"] < 2 and not n.get("by")]
        if free:
            n = rng.choice(free)
            if api(uid, "POST", "/api/maden/kaz", {"id": n["id"]}) is not None:
                b["mdg"] = {"id": n["id"], "t": now}
                with S.LOCK:
                    S.TOWN_AREA[uid] = ("maden", 0, now)
                return
        b["mdn"] = now + rng.uniform(60, 180)
    else:
        b["mdn"] = now + rng.uniform(900, 2400)


# ---------- sohbet: aynı soru asla tekrar sorulmaz ----------
_SEEN = {"set": None, "list": None}
QWORD_RE = re.compile(r"\b(how|what|where|when|why|which|who|anyone|anybody|nasil|nerede|neden|hangi|kim|wie|was|wo|warum|como|onde|quem|bagaimana|apa|dimana|siapa|kenapa)\b|吗|怎么|什么|哪|谁", re.I)


def chat_key(t):
    return re.sub(r"[\W_]+", "", str(t).lower())[:90]


def chat_seen(txt):
    """Bu cümle (ya da aynı soru) daha önce yazıldı mı? Yazılmadıysa kaydeder."""
    if _SEEN["set"] is None:
        _SEEN["list"] = list(S.kv_get("chat_seen") or [])[-4000:]
        _SEEN["set"] = set(_SEEN["list"])
    k = chat_key(txt)
    if not k:
        return False
    if k in _SEEN["set"]:
        return True
    _SEEN["set"].add(k)
    _SEEN["list"].append(k)
    if len(_SEEN["list"]) > 4000:
        _SEEN["set"].discard(_SEEN["list"].pop(0))
    S.kv_set("chat_seen", _SEEN["list"])
    return False

# ---------- ana döngü ----------
def loop():
    STAT["durum"], STAT["basla"] = "hazırlanıyor", time.time()
    while True:   # açılış: hata olsa bile bot döngüsü ölmez, bir dakika sonra yeniden dener
        try:
            ids0 = ensure_bots()
            if ids0:
                S.q(f"DELETE FROM sessions WHERE user_id IN ({','.join('?' * len(ids0))})", tuple(ids0), commit=True)
                TOK.clear()
            break
        except Exception:
            stat_err("bot hazırlığı")
            STAT["durum"] = "hazırlık hatası, 1 dk sonra yeniden denenecek"
            time.sleep(60)
    try:
        release_all(time.time())
    except Exception:
        stat_err("botları katma")
    STAT["durum"] = "çalışıyor"
    last_mail_clean = 0
    last_nat = 0
    last_log = 0
    last_gm = 0
    while True:
        try:
            now = time.time()
            try:
                release_tick(now)
            except Exception:
                traceback.print_exc()
            try:
                ref_update(now)
            except Exception:
                stat_err("oyuncu dağılımı")
            if now - STATE.get("catchT", 0) > 600:
                STATE["catchT"] = now
                try:
                    cm = {}
                    for _u in bot_ids():
                        _b = bot_get(_u)
                        if _b and _b.get("rel", True):
                            cm[_u] = _b
                    catchup_tick(now, cm)
                except Exception:
                    stat_err("bot yetişme")
            if now - last_gm > 1800:
                last_gm = now
                try:
                    v2_guild_maint(now)
                except Exception:
                    stat_err("lonca bakımı")
            if now - last_nat > 6 * 3600 and S.kv_get("bot_rel"):   # ulusal loncalar: kurulamadıysa ara ara yeniden dene
                last_nat = now
                for lang in NAT_BOTS:
                    nat_setup(lang)
            ids = bot_ids()
            botmap, online = {}, []
            for uid in ids:
                b = bot_get(uid)
                if not b or not b.get("rel", True):
                    continue
                botmap[uid] = b
                if not is_online(uid, b, now):
                    snap = b.get("en")
                    energy_tick(b, now)          # çevrimdışıyken enerji dolmaya devam eder
                    if snap != b.get("en"):
                        bot_put(uid, b)
            if BOT_N > 0:
                schedule_online(now, botmap)
                online = [(uid, b) for uid, b in botmap.items() if is_online(uid, b, now)]
            for uid, b in online:
                try:    # bir botta hata olursa diğerleri oynamaya devam eder
                    act_online(uid, b, now, online)
                    if b.get("metaL") == -1:
                        refresh_bot(uid, b, now)
                    if b.get("dgwant") and now - b["dgwant"] < 600 and random.random() < 0.3:
                        b.pop("dgwant", None)
                        dg_try(uid, b, now, force=True)
                except Exception:
                    traceback.print_exc()
                bot_put(uid, b)
            STAT.update({"tur": STAT["tur"] + 1, "son_tur": now, "toplam": len(ids), "aktif": len(botmap), "cevrimici": len(online), "hedef": target_online(now)})
            if now - last_log > 600:   # Render günlüğünde bot durumu
                last_log = now
                print("[bot] durum: %d bot aktif, %d bot şu an çevrimiçi" % (len(botmap), len(online)), flush=True)
            chat_plan(now, online)
            chat_flush(now, botmap)
            if now - last_mail_clean > 6 * 3600:   # çevrimdışı botların biriken eski postaları
                last_mail_clean = now
                if ids:
                    S.q(f"DELETE FROM mail WHERE ts < ? AND user_id IN ({','.join('?' * len(ids))})", (now - 2 * 86400, *ids), commit=True)
        except Exception:
            stat_err("bot turu")
        time.sleep(TICK)


def start(server_module):
    global S
    S = server_module
    if BOT_N <= 0:
        STAT["durum"] = "kapalı (Render'da BOT_SAYI=0 ayarlı)"
        print("[bot] kapalı (BOT_SAYI=0)", flush=True)
        return
    botai.init(S, sys.modules[__name__])
    threading.Thread(target=loop, daemon=True).start()
    print(f"[bot] {BOT_N} yapay oyuncu etkin", flush=True)
