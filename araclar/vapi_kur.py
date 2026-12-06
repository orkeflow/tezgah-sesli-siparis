"""Firmanin Vapi asistanini kurar ya da gunceller. Anahtarlari master.env'den okur, ekrana basmaz.
Kullanim: python araclar/vapi_kur.py <kisa-ad> [--model gpt-4.1] [--ses 11labs|azure]"""
import argparse
import os
import sys

import httpx

import ortak

from app.db import baglanti

SUNUCU = "https://tezgah-sunucu-production.up.railway.app"
API = "https://api.vapi.ai"

p = argparse.ArgumentParser()
p.add_argument("kisa_ad")
p.add_argument("--model", default="gpt-4.1")
p.add_argument("--ses", default="NWc9YnQGIYYS3jEBQKN5", help="azure ya da 11labs voiceId (varsayilan: Zeynep, zarif ve sicak)")
a = p.parse_args()

with baglanti() as c:
    r = c.run("select ad, vapi_asistan_id from firmalar where kisa_ad=:k", k=a.kisa_ad)
if not r:
    sys.exit("firma yok")
firma_adi, asistan_id = r[0]
anahtar = os.environ["TEZGAH_ARAC_ANAHTARI_" + a.kisa_ad.upper().replace("-", "_")]
talimat = (ortak.PROJE / "ajan" / "talimat.md").read_text(encoding="utf-8").replace("{FIRMA}", firma_adi)


def fonksiyon(ad, aciklama, ozellikler, zorunlu):
    return {"type": "function", "function": {"name": ad, "description": aciklama, "parameters": {
        "type": "object", "properties": ozellikler, "required": zorunlu}}}


araclar = [
    fonksiyon("bayi_bul", "Arayan bayiyi bulur. Gorusmenin basinda parametresiz cagir (arayan numara otomatik eklenir). "
              "Bulunamazsa bayinin soyledigi ad ya da kodla tekrar cagir.",
              {"ad_veya_kod": {"type": "string", "description": "Bayinin adi ya da bayi kodu, bayinin soyledigi gibi"}}, []),
    fonksiyon("urun_ara", "Firmanin urun listesinde arar. eslesme: kesin, belirsiz ya da bulunamadi doner; adaylarda "
              "urun_kodu, ad, satis_birimi, koli_ici_adet, liste_fiyati_tl, stok (var/yok) vardir.",
              {"sorgu": {"type": "string", "description": "Bayinin urun icin soyledigi sozler, boyutuyla birlikte"},
               "bayi_kodu": {"type": "string", "description": "Bayi tanindiysa bayi_bul'dan gelen kod; bayinin "
                             "aliskanliklari once gelir (sonucta bayi_aliskanligi=true)"}}, ["sorgu"]),
    fonksiyon("bilgi_ara", "Firmanin teslimat, kesim saati, minimum tutar, odeme, kampanya, iade kurallarini arar.",
              {"soru": {"type": "string", "description": "Bayinin sorusu"}}, ["soru"]),
    fonksiyon("gecen_siparis", "Bayinin son siparisini getirir ('gecen seferkinin aynisi').",
              {"bayi_kodu": {"type": "string", "description": "bayi_bul'dan gelen bayi kodu"}}, ["bayi_kodu"]),
    fonksiyon("siparis_kaydet", "Bayi ozeti acikca onayladiktan SONRA siparisi kaydeder. kaydedildi:false ise sorunlar listesini bayiye anlat.",
              {"bayi_kodu": {"type": "string", "description": "bayi_bul'dan gelen bayi kodu"},
               "bayi_onay_sozu": {"type": "string", "description": "Bayinin 'onayliyor musunuz' sorusuna verdigi cevap, "
                                  "kelimesi kelimesine. Uydurma, duzeltme, ozetleme."},
               "kalemler": {"type": "array", "description": "Siparis kalemleri", "items": {
                   "type": "object", "properties": {
                       "urun_kodu": {"type": "string", "description": "urun_ara'dan gelen urun_kodu"},
                       "miktar": {"type": "integer", "description": "Urunun satis biriminde miktar (koli, paket, cuval, adet)"},
                       "bayinin_soyledigi": {"type": "string", "description": "Bayinin bu urun icin ILK kullandigi ad, "
                                             "miktarsiz ve kelimesi kelimesine (ornek: 'besli yag'). Tezgah bundan ogrenir."}},
                   "required": ["urun_kodu", "miktar"]}},
               "notu": {"type": "string", "description": "Bayinin siparise ekledigi not, yoksa bos birak"}},
              ["bayi_kodu", "bayi_onay_sozu", "kalemler"]),
]
# Arac beklerken sistemin soyleyecegi kisa, saygili cumleler (ajan kendi dolgu cumlesini uydurmasin)
BEKLEME = {"bayi_bul": "Bir saniye.", "urun_ara": "Bir saniye, bakıyorum.", "bilgi_ara": "Bir bakayım.",
           "gecen_siparis": "Geçen siparişinize bakıyorum.", "siparis_kaydet": "Siparişinizi kaydediyorum."}
for arac in araclar:
    metin = BEKLEME.get(arac["function"]["name"])
    if metin:
        arac["messages"] = [{"type": "request-start", "content": metin, "blocking": False}]

# Konusmayi yaziya ceviren servise firmanin urun ve bayi adlarini ogret (Deepgram keyterm)
with baglanti() as c:
    terimler = [s[0] for s in c.run("""select distinct split_part(u.ad, ' ', 1) || ' ' || split_part(u.ad, ' ', 2)
                                       from urunler u join firmalar f on f.id = u.firma_id
                                       where f.kisa_ad=:k and u.aktif""", k=a.kisa_ad)]
    terimler += [s[0] for s in c.run("select b.ad from bayiler b join firmalar f on f.id=b.firma_id where f.kisa_ad=:k",
                                     k=a.kisa_ad)]
terimler = sorted({t.strip() for t in terimler if t and t.strip()} | {"koli", "paket", "çuval", "ayçiçek yağı", "onaylıyorum"})[:100]

ses = ({"provider": "azure", "voiceId": "tr-TR-EmelNeural", "speed": 1.05}
       if a.ses == "azure" else {"provider": "11labs", "voiceId": a.ses, "model": "eleven_flash_v2_5", "language": "tr"})

asistan = {
    "name": f"Tezgah - {firma_adi}"[:40],
    "firstMessage": f"{firma_adi}, merhaba. Ben Tezgah, yapay zeka sipariş asistanıyım. "
                    "Görüşmemiz hizmet kalitesi için kaydedilir. Siparişinizi alabilirim.",
    "firstMessageMode": "assistant-speaks-first",
    "model": {"provider": "openai", "model": a.model, "temperature": 0.3,
              "messages": [{"role": "system", "content": talimat}], "tools": araclar},
    "voice": ses,
    "transcriber": {"provider": "deepgram", "model": "nova-3", "language": "tr", "keyterm": terimler},
    "analysisPlan": {"summaryPlan": {"enabled": True, "messages": [
        {"role": "system", "content": "Bu bir toptanci siparis telefonudur. Gorusmeyi Turkce en fazla iki cumleyle ozetle: "
                                      "arayan bayi, siparis edilenler ve varsa sorun."},
        {"role": "user", "content": "Gorusme metni:\n\n{{transcript}}\n\nBitis nedeni: {{endedReason}}"}]}},
    "server": {"url": f"{SUNUCU}/vapi/{a.kisa_ad}", "headers": {"X-Tezgah-Anahtar": anahtar}, "timeoutSeconds": 20},
    "serverMessages": ["tool-calls", "end-of-call-report"],
    "endCallFunctionEnabled": True,
    "endCallMessage": "İyi günler dilerim.",
    "maxDurationSeconds": 900,
    "silenceTimeoutSeconds": 30,
}

b = {"Authorization": f"Bearer {os.environ['VAPI_API_KEY']}"}
if asistan_id:
    yanit = httpx.patch(f"{API}/assistant/{asistan_id}", headers=b, json=asistan, timeout=30)
else:
    yanit = httpx.post(f"{API}/assistant", headers=b, json=asistan, timeout=30)
if yanit.status_code >= 400:
    sys.exit(f"hata {yanit.status_code}: {yanit.text[:700]}")
yeni_id = yanit.json()["id"]
if not asistan_id:
    with baglanti() as c:
        c.run("update firmalar set vapi_asistan_id=:v where kisa_ad=:k", v=yeni_id, k=a.kisa_ad)
print("asistan:", yeni_id, "guncellendi" if asistan_id else "olusturuldu")
