"""Kayitli gorusmeleri denetciye okutur, sonucu yazdirir ve cagrilar.denetim'e kaydeder (bildirim gondermez).
Kullanim: python araclar/denetim_dene.py [adet]"""
import json
import sys

import ortak  # noqa: F401

from app import denetci
from app.db import baglanti, satirlar

adet = int(sys.argv[1]) if len(sys.argv) > 1 else 5
with baglanti() as c:
    cagrilar = satirlar(c, "select cagri_id, metin from cagrilar where metin is not null order by id desc limit :n", n=adet)
for cg in cagrilar:
    mesajlar = cg["metin"] if isinstance(cg["metin"], list) else json.loads(cg["metin"])
    metin = denetci.dokum(mesajlar)
    if not metin:
        continue
    d = denetci.denetle(metin)
    with baglanti() as c:
        c.run("update cagrilar set denetim=cast(:d as jsonb) where cagri_id=:c", d=json.dumps(d, ensure_ascii=False),
              c=cg["cagri_id"])
    print("\n>>> BILDIRILIR" if denetci.bildirilmeli(d) else "\n>>> sessiz")
    print(denetci.uyari_metni("Örnek Gıda Dağıtım", cg["cagri_id"], d))
