"""Arama kalitesi denemesi: telefonda soylenebilecek ifadeler -> beklenen urun kodu.
Kullanim: python araclar/arama_dene.py ornek-gida"""
import sys

import ortak  # noqa: F401

from app import arama
from app.db import baglanti

DENEMELER = [
    ("beşlik yağ", "YAG-001"),
    ("5 litrelik ayçiçek yağı", "YAG-001"),
    ("litrelik sıvı yağ", "YAG-002"),
    ("çuval şeker", "SKR-002"),
    ("kesme şeker", "SKR-003"),
    ("yirmi beş kiloluk un", "UN-002"),
    ("baldo pirinç", "BKL-001"),
    ("mercimek", "BKL-003"),
    ("spagetti", "MKR-001"),
    ("salça", "SLC-001"),
    ("acı biber salçası", "SLC-002"),
    ("dökme çay", "CAY-001"),
    ("poşet çay", "CAY-002"),
    ("küçük ayran", "SUT-002"),
    ("kutu kola", "ICE-002"),
    ("litrelik kola", "ICE-001"),
    ("vişne suyu", "ICE-005"),
    ("soda", "ICE-006"),
    ("yarımlık su", "SU-001"),
    ("damacana", "SU-003"),
    ("cips", "ATS-003"),
    ("bulaşık deterjanı", "TMZ-001"),
    ("tuvalet kağıdı", "TMZ-003"),
    ("pul biber", "BHR-002"),
    ("otuzlu yumurta", "YMR-001"),
    ("kaşar", "PYN-002"),
    ("ice tea", "ICE-007"),
    ("ton balığı", "KNS-001"),
    ("altınbaşak yağ", None),       # iki aday var (5 L ve 1 L): belirsiz beklenir
    ("kola", None),                 # litrelik mi kutu mu: belirsiz beklenir
    ("matkap ucu", "YOK"),          # listede yok: bulunamadi beklenir
]

kisa = sys.argv[1] if len(sys.argv) > 1 else "ornek-gida"
dogru = 0
with baglanti() as c:
    fid = c.run("select id from firmalar where kisa_ad=:k", k=kisa)[0][0]
    for ifade, beklenen in DENEMELER:
        s = arama.urun_ara(c, fid, ifade)
        ilk = s["adaylar"][0] if s["adaylar"] else {}
        skorlar = [a["skor"] for a in s["adaylar"][:3]]
        if beklenen is None:
            tamam = s["eslesme"] == "belirsiz"
        elif beklenen == "YOK":
            tamam = s["eslesme"] == "bulunamadi"
        else:
            tamam = ilk.get("urun_kodu") == beklenen and s["eslesme"] in ("kesin", "belirsiz")
        dogru += tamam
        print(f"{'OK ' if tamam else 'XX '} {ifade:28} -> {s['eslesme']:10} {ilk.get('urun_kodu')} {ilk.get('ad', '')[:28]:28} {skorlar}")
    print("bilgi:", arama.bilgi_ara(c, fid, "sahile hangi gün geliyorsunuz")["parcalar"][:1])
    print("bayi tel:", arama.bayi_bul(c, fid, tel="+905550000004"))
    print("bayi ad:", arama.bayi_bul(c, fid, ad_veya_kod="yildiz market"))
print(f"\n{dogru}/{len(DENEMELER)} dogru")
