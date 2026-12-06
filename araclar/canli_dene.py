"""Canli sunucuya uctan uca deneme: bayi bul, urun ara, bilgi ara, siparis kaydet, gecen siparis.
Anahtari master.env'den okur, ekrana basmaz. Deneme siparisi 'deneme' notuyla kaydedilir.
Kullanim: python araclar/canli_dene.py [adres]"""
import json
import os
import sys

import httpx

import ortak  # noqa: F401

ADRES = sys.argv[1] if len(sys.argv) > 1 else "https://tezgah-sunucu-production.up.railway.app"
KISA = "ornek-gida"
basliklar = {"X-Tezgah-Anahtar": os.environ["TEZGAH_ARAC_ANAHTARI_ORNEK_GIDA"]}


def cagir(arac: str, govde: dict, anahtar=True) -> dict:
    r = httpx.post(f"{ADRES}/f/{KISA}/arac/{arac}", json=govde, headers=basliklar if anahtar else {}, timeout=30)
    print(f"\n[{arac}] {r.status_code} {r.elapsed.total_seconds():.2f}s")
    veri = r.json()
    print(json.dumps(veri, ensure_ascii=False)[:600])
    return veri


print("saglik:", httpx.get(f"{ADRES}/saglik", timeout=30).json())
assert httpx.post(f"{ADRES}/f/{KISA}/arac/urun_ara", json={"sorgu": "yag"}, timeout=30).status_code == 401
print("anahtarsiz istek reddedildi: OK")
cagir("bayi_bul", {"telefon": "0555 000 00 01"})
cagir("urun_ara", {"sorgu": "beş litrelik ayçiçek yağı"})
cagir("bilgi_ara", {"soru": "siparişi saat kaça kadar vermem lazım"})
cagir("siparis_kaydet", {"bayi_kodu": "B001", "kalemler": [{"urun_kodu": "KAS-999", "miktar": 1}]})
cagir("siparis_kaydet", {"bayi_kodu": "B001", "kalemler": [{"urun_kodu": "PYN-002", "miktar": 2}]})
s = cagir("siparis_kaydet", {"bayi_kodu": "B001", "notu": "deneme siparişi",
                             "kalemler": [{"urun_kodu": "YAG-001", "miktar": 2}, {"urun_kodu": "SUT-002", "miktar": 5}]})
assert s["kaydedildi"], "siparis kaydedilemedi"
cagir("gecen_siparis", {"bayi_kodu": "B001"})
