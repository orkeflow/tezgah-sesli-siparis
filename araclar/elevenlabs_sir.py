"""master.env'deki bir degeri ElevenLabs sir deposuna koyar; degeri ekrana basmaz, yalniz secret_id basar.
Kullanim: python araclar/elevenlabs_sir.py <elevenlabs-sir-adi> <MASTER_ENV_ADI>"""
import os
import sys

import httpx

import ortak  # noqa: F401

ad, kaynak = sys.argv[1], sys.argv[2]
r = httpx.post("https://api.elevenlabs.io/v1/convai/secrets",
               headers={"xi-api-key": os.environ["ELEVENLABS_API_KEY"]},
               json={"type": "new", "name": ad, "value": os.environ[kaynak]}, timeout=30)
if r.status_code >= 400:
    sys.exit(f"hata {r.status_code}: {r.text[:200]}")
print("secret_id:", r.json().get("secret_id"))
