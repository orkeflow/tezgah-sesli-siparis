"""Telegram ucunun veritabanisiz denemesi: gonderilen mesajlar yakalanir."""
from fastapi.testclient import TestClient

from app import main

SIR = "deneme-sirri"


def _gonder(monkeypatch, govde):
    giden = []
    monkeypatch.setenv("TEZGAH_TELEGRAM_WEBHOOK_SIRRI", SIR)
    monkeypatch.setattr(main.bildirim, "gonder", lambda chat, metin, *a, **k: giden.append((chat, metin)))
    r = TestClient(main.app).post("/telegram/guncelleme", json=govde,
                                  headers={"X-Telegram-Bot-Api-Secret-Token": SIR})
    assert r.status_code == 200
    return giden


def test_bot_gruba_eklenince_kimlik_yazar(monkeypatch):
    giden = _gonder(monkeypatch, {"message": {"chat": {"id": -100123}, "new_chat_members": [
        {"is_bot": True, "username": "TezgahSiparis_Bot"}]}})
    assert giden and giden[0][0] == "-100123" and "-100123" in giden[0][1]


def test_grup_botla_kurulunca_kimlik_yazar(monkeypatch):
    giden = _gonder(monkeypatch, {"message": {"chat": {"id": -555}, "group_chat_created": True}})
    assert giden and giden[0][0] == "-555"


def test_baska_biri_eklenince_sessiz(monkeypatch):
    giden = _gonder(monkeypatch, {"message": {"chat": {"id": -1}, "new_chat_members": [
        {"is_bot": False, "username": "ahmet"}]}})
    assert giden == []


def test_start_kimlik_yazar(monkeypatch):
    giden = _gonder(monkeypatch, {"message": {"chat": {"id": 42}, "text": "/start@TezgahSiparis_Bot"}})
    assert giden[0][0] == "42"


def test_dugmeye_basanin_adi_yazilir(monkeypatch):
    duzenlenen = []
    monkeypatch.setattr(main.bildirim, "duzenle", lambda chat, mid, metin: duzenlenen.append(metin))
    monkeypatch.setattr(main.bildirim, "dugme_cevapla", lambda *a: None)
    monkeypatch.setattr(main.ogrenme, "oneri_karari", lambda c, i, onay: {"durum": "onaylandi"})

    class SahteBag:
        def run(self, *a, **k):
            return [[1]]

    class SahteBaglanti:
        def __enter__(self):
            return SahteBag()

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(main, "baglanti", lambda: SahteBaglanti())
    _gonder(monkeypatch, {"callback_query": {"id": "q1", "data": "ad:7:e", "from": {"first_name": "Ahmet"},
                                             "message": {"message_id": 3, "chat": {"id": -9}, "text": "Öneri"}}})
    assert duzenlenen and "Eklendi" in duzenlenen[0] and "(Karar: Ahmet)" in duzenlenen[0]
