"""Telegram dugmeleri icin botu sunucuya baglar. Sir yoksa uretir ve master.env'e yazar; ekrana basmaz.
Kullanim: python araclar/telegram_webhook.py"""
import os
import secrets

import httpx

import ortak

MASTER = ortak.PROJE.parent.parent / "_knowledge" / "credentials" / "master.env"
sir = os.getenv("TEZGAH_TELEGRAM_WEBHOOK_SIRRI")
if not sir:
    sir = secrets.token_urlsafe(32)
    with open(MASTER, "a", encoding="utf-8") as f:
        f.write(f"TEZGAH_TELEGRAM_WEBHOOK_SIRRI={sir}\n")
    print("yeni sir master.env'e yazildi")

r = httpx.post(f"https://api.telegram.org/bot{os.environ['TEZGAH_TELEGRAM_TOKEN']}/setWebhook", timeout=20,
               json={"url": "https://tezgah-sunucu-production.up.railway.app/telegram/guncelleme",
                     "secret_token": sir, "allowed_updates": ["message", "callback_query"]})
print("webhook:", r.json().get("ok"), r.json().get("description"))
