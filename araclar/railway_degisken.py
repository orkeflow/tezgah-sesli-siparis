"""master.env'deki degerleri Railway servisine yazar; degerleri ekrana basmaz.

Kullanim: python araclar/railway_degisken.py HEDEF=KAYNAK [HEDEF=KAYNAK ...]
  HEDEF: Railway'deki ad, KAYNAK: master.env'deki ad. Ornek: OPENAI_API_KEY=OPENAI_API_KEY
"""
import os
import sys

import httpx

import ortak  # noqa: F401

PROJE_ID = "3c72cfdb-f782-4f86-80cb-9ab50341ac29"
ORTAM_ID = "14a56c97-9196-403f-b4f2-50537d68da13"
SERVIS_ID = "0e9c7437-efd4-4117-92f9-da8c558e18aa"

degiskenler = {}
for cift in sys.argv[1:]:
    hedef, kaynak = cift.split("=", 1)
    deger = os.getenv(kaynak)
    if not deger:
        sys.exit(f"master.env'de yok: {kaynak}")
    degiskenler[hedef] = deger

r = httpx.post("https://backboard.railway.com/graphql/v2",
               headers={"Authorization": f"Bearer {os.environ['RAILWAY_TOKEN']}"},
               json={"query": "mutation($i: VariableCollectionUpsertInput!) { variableCollectionUpsert(input: $i) }",
                     "variables": {"i": {"projectId": PROJE_ID, "environmentId": ORTAM_ID, "serviceId": SERVIS_ID,
                                         "variables": degiskenler, "skipDeploys": True}}}, timeout=30)
veri = r.json()
print("hata:", veri["errors"][0]["message"]) if veri.get("errors") else print("yazildi:", ", ".join(degiskenler))
