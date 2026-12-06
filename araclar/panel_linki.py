"""Firmaya verilecek panel linkini uretir. Yeni link eskisini ve acik oturumlari gecersiz kilar.
Kullanim: python araclar/panel_linki.py <kisa-ad>"""
import sys

import ortak  # noqa: F401

from app import panel, panel_veri
from app.db import baglanti

with baglanti() as c:
    r = c.run("select id, ad from firmalar where kisa_ad=:k", k=sys.argv[1])
    if not r:
        sys.exit("firma yok")
    anahtar = panel_veri.panel_linki_olustur(c, r[0][0])
print(f"{r[0][1]} panel linki (eskisi artik gecmez):\n{panel.panel_linki(anahtar)}")
