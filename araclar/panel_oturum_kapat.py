"""Bir firmanin tum acik panel oturumlarini kapatir (herkes yeniden linki acip girer).
LINK GECERLI KALIR. Calisan ayrildiysa bu yetmez: araclar/panel_linki.py ile yeni link uretin
(eski link ve ondan acilmis butun oturumlar birlikte kapanir), yeni linki kalan calisanlara verin.
Kullanim: python araclar/panel_oturum_kapat.py <kisa-ad>"""
import sys

import ortak  # noqa: F401

from app import panel_veri
from app.db import baglanti

with baglanti() as c:
    r = c.run("select id from firmalar where kisa_ad=:k", k=sys.argv[1])
    if not r:
        sys.exit("firma yok")
    print("kapatilan oturum:", panel_veri.firma_oturumlarini_kapat(c, r[0][0]))
print("Panel linki hala gecerli. Calisan ayrildiysa: python araclar/panel_linki.py", sys.argv[1])
