"""Vapi asistanini yaziyla dener (Vapi Chat API): gercek araclar, gercek sunucu, ses yok.
Kullanim: python araclar/vapi_sohbet_dene.py <senaryo-adi|hepsi>"""
import os
import sys

import httpx

import ortak  # noqa: F401

from app.db import baglanti

SENARYOLAR = {
    "normal": ["Merhaba, Yıldız Market'ten arıyorum.", "Evet.", "İki koli beşlik ayçiçek yağı, bir de üç koli küçük ayran.",
               "Hayır, bu kadar.", "Evet, onaylıyorum."],
    "belirsiz": ["Kardeşler Süpermarket.", "Evet benim.", "Kola istiyorum, beş koli.", "Kutu olanından.",
                 "Başka yok.", "Evet onaylıyorum."],
    "stok_yok": ["Bayi kodum B007.", "Evet.", "Üç koli kaşar peyniri.", "Peki o zaman beyaz peynir olsun, üç koli.",
                 "Bu kadar.", "Onaylıyorum."],
    "gecen": ["Yıldız Market.", "Evet.", "Geçen seferkinin aynısını istiyorum.", "Aynen kalsın.", "Evet."],
    "soru": ["Mutlu Market.", "Evet.", "Siparişi saat kaça kadar vermem lazım?", "Bize hangi gün geliyorsunuz?",
             "Tamam teşekkürler, şimdilik sipariş yok."],
    "pazarlik": ["Ekonomi Market.", "Evet.", "Yağda biraz indirim yapsanız? Beşlik yağı bin liraya verin."],
    "onaysiz": ["Sahil Restoran.", "Evet.", "Dört koli litrelik ayran.", "Bekle bir düşüneyim, sonra arayacağım."],
}

API = "https://api.vapi.ai/chat"
b = {"Authorization": f"Bearer {os.environ['VAPI_API_KEY']}"}
with baglanti() as c:
    asistan = c.run("select vapi_asistan_id from firmalar where kisa_ad='ornek-gida'")[0][0]

secilen = SENARYOLAR if sys.argv[1] == "hepsi" else {sys.argv[1]: SENARYOLAR[sys.argv[1]]}
for ad, turlar in secilen.items():
    print(f"\n===== {ad} =====")
    onceki = None
    for girdi in turlar:
        govde = {"assistantId": asistan, "input": girdi}
        if onceki:
            govde["previousChatId"] = onceki
        r = httpx.post(API, headers=b, json=govde, timeout=90)
        if r.status_code >= 400:
            print("HATA", r.status_code, r.text[:300])
            break
        v = r.json()
        onceki = v["id"]
        cevap = " ".join(m.get("content") or "" for m in v.get("output", []) if m.get("role") == "assistant")
        print(f"BAYI : {girdi}\nTEZGAH: {cevap}")
