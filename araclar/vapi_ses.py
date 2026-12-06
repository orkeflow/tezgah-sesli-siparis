"""ElevenLabs sesini Vapi'de kullanilabilir yapar. Anahtarlari master.env'den okur, ekrana basmaz.
1) ElevenLabs hesabi bu sesi seslendirebiliyor mu? Gerekirse sesi hesabin kutuphanesine ekler.
2) Vapi'de ElevenLabs baglantisi (credential) yoksa olusturur.
Kullanim: python araclar/vapi_ses.py <voice_id>"""
import os
import sys

import httpx

import ortak  # noqa: F401

ses = sys.argv[1]
el = {"xi-api-key": os.environ["ELEVENLABS_API_KEY"]}
vb = {"Authorization": f"Bearer {os.environ['VAPI_API_KEY']}"}


def tts_dene() -> int:
    r = httpx.post(f"https://api.elevenlabs.io/v1/text-to-speech/{ses}", headers=el, timeout=60,
                   json={"text": "Merhaba, siparişinizi alabilirim.", "model_id": "eleven_flash_v2_5", "language_code": "tr"})
    print("seslendirme denemesi:", r.status_code, f"{len(r.content)} bayt" if r.status_code == 200 else r.text[:200])
    return r.status_code


if tts_dene() != 200:
    paylasim = httpx.get("https://api.elevenlabs.io/v1/shared-voices", headers=el, timeout=30,
                         params={"search": "Zeynep", "language": "tr", "page_size": 50}).json()
    bulunan = next((v for v in paylasim.get("voices", []) if v.get("voice_id") == ses), None)
    if not bulunan:
        sys.exit("ses ortak kutuphanede bulunamadi")
    r = httpx.post(f"https://api.elevenlabs.io/v1/voices/add/{bulunan['public_owner_id']}/{ses}", headers=el,
                   json={"new_name": bulunan.get("name", "Zeynep")[:40]}, timeout=30)
    print("kutuphaneye ekleme:", r.status_code, r.text[:200] if r.status_code >= 400 else "")
    if tts_dene() != 200:
        sys.exit("ElevenLabs hesabi bu sesi seslendiremiyor")

mevcut = httpx.get("https://api.vapi.ai/credential", headers=vb, timeout=30).json()
saglayicilar = [c.get("provider") for c in mevcut] if isinstance(mevcut, list) else []
print("vapi baglantilari:", saglayicilar)
if "11labs" not in saglayicilar:
    r = httpx.post("https://api.vapi.ai/credential", headers=vb, timeout=30,
                   json={"provider": "11labs", "apiKey": os.environ["ELEVENLABS_API_KEY"], "name": "Tezgah ElevenLabs"})
    print("vapi elevenlabs baglantisi:", r.status_code, r.text[:200] if r.status_code >= 400 else "olusturuldu")
