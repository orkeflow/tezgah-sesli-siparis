"""Telegram mesajlari: yeni siparis (firmaya), ad onerisi (firmaya, dugmeli), denetim uyarisi (isletmeciye)."""
import logging
import os

import httpx

log = logging.getLogger("tezgah.bildirim")


def _tl(tutar: float) -> str:
    return f"{tutar:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def siparis_metni(s: dict) -> str:
    b = s["bayi"]
    satirlar = [f"🧾 Yeni sipariş {s['siparis_no']}",
                f"Bayi: {b['ad']} ({b['kod']})" + (f", {b['bolge']}" if b.get("bolge") else "")]
    if b.get("yetkili"):
        satirlar.append(f"Yetkili: {b['yetkili']}")
    satirlar.append("")
    satirlar += [f"• {k['miktar']} {k['birim']} {k['ad']}" for k in s["kalemler"]]
    satirlar.append("")
    if s["toplam"]:
        satirlar.append(f"Liste toplamı: {_tl(s['toplam'])} TL (KDV hariç)")
    if s.get("notu"):
        satirlar.append(f"Not: {s['notu']}")
    satirlar.append(f"Telefondan Tezgah ile alındı, saat {s['saat']}.")
    return "\n".join(satirlar)


def oneri_metni(o: dict) -> str:
    return (f"💡 Tezgah yeni bir ürün adı öğrendi\n\n"
            f"{o['bayi_sayisi']} farklı bayi \"{o['ifade_orijinal']}\" deyip {o['urun_ad']} aldı.\n\n"
            f"Bu adı tüm bayiler için ekleyeyim mi? Eklersem Tezgah bir daha sormadan bu ürünü bulur.")


def oneri_dugmeleri(oneri_id: int) -> dict:
    return {"inline_keyboard": [[{"text": "✅ Ekle", "callback_data": f"ad:{oneri_id}:e"},
                                 {"text": "❌ Ekleme", "callback_data": f"ad:{oneri_id}:h"}]]}


def _cagir(yontem: str, govde: dict) -> dict | None:
    jeton = os.getenv("TEZGAH_TELEGRAM_TOKEN")
    if not jeton:
        log.warning("telegram_ayarli_degil")
        return None
    try:
        r = httpx.post(f"https://api.telegram.org/bot{jeton}/{yontem}", json=govde, timeout=10)
        r.raise_for_status()
        return r.json()
    except Exception as e:  # asil is bildirim yuzunden bozulmasin
        log.error("telegram_hatasi yontem=%s %s", yontem, type(e).__name__)
        return None


def gonder(chat_id: str | None, metin: str, dugmeler: dict | None = None) -> bool:
    if not chat_id:
        log.warning("telegram_sohbet_yok")
        return False
    govde = {"chat_id": chat_id, "text": metin}
    if dugmeler:
        govde["reply_markup"] = dugmeler
    return _cagir("sendMessage", govde) is not None


def duzenle(chat_id, mesaj_id, metin: str) -> bool:
    return _cagir("editMessageText", {"chat_id": chat_id, "message_id": mesaj_id, "text": metin}) is not None


def dugme_cevapla(sorgu_id: str, metin: str) -> None:
    _cagir("answerCallbackQuery", {"callback_query_id": sorgu_id, "text": metin})
