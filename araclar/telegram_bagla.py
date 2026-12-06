"""Tezgah Telegram botunu baglar.
  python araclar/telegram_bagla.py kaydet <token>   -> master.env'e TEZGAH_TELEGRAM_TOKEN yazar
  python araclar/telegram_bagla.py sohbetler         -> bota yazmis kisileri listeler (chat_id + ad)
  python araclar/telegram_bagla.py ata <kisa-ad> <chat_id>  -> firmaya baglar ve deneme mesaji atar
"""
import os
import sys

import httpx

import ortak

MASTER = ortak.PROJE.parent.parent / "_knowledge" / "credentials" / "master.env"
komut = sys.argv[1]

if komut == "kaydet":
    satirlar = [s for s in MASTER.read_text(encoding="utf-8").splitlines() if not s.startswith("TEZGAH_TELEGRAM_TOKEN=")]
    satirlar.append(f"TEZGAH_TELEGRAM_TOKEN={sys.argv[2].strip()}")
    MASTER.write_text("\n".join(satirlar) + "\n", encoding="utf-8")
    me = httpx.get(f"https://api.telegram.org/bot{sys.argv[2].strip()}/getMe", timeout=20).json()
    print("bot:", me.get("ok"), (me.get("result") or {}).get("username"))
elif komut == "sohbetler":
    r = httpx.get(f"https://api.telegram.org/bot{os.environ['TEZGAH_TELEGRAM_TOKEN']}/getUpdates", timeout=20).json()
    gorulen = {}
    for u in r.get("result", []):
        sohbet = (u.get("message") or {}).get("chat") or {}
        if sohbet:
            gorulen[sohbet["id"]] = f"{sohbet.get('first_name', '')} {sohbet.get('last_name', '')}".strip() or sohbet.get("title")
    print(gorulen or "kimse yazmamis")
elif komut == "ata":
    from app import bildirim
    from app.db import baglanti
    from app import panel_veri
    with baglanti() as c:
        fid = c.run("update firmalar set telegram_chat_id=:c where kisa_ad=:k returning id", c=sys.argv[3], k=sys.argv[2])
        if fid:  # grup degisti: eski gruptan alinmis panel oturumlari kapanir
            print("kapatilan panel oturumu:", panel_veri.firma_oturumlarini_kapat(c, fid[0][0]))
    print("deneme mesaji:", bildirim.gonder(sys.argv[3], "✅ Tezgah bağlandı. Telefondan alınan siparişler buraya gelecek."))
