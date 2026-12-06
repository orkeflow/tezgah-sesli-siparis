"""Bir firmanin tum panel oturumlarini ve acik giris linklerini kapatir (or. calisan ayrilinca).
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
