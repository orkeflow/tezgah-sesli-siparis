from fastapi.testclient import TestClient

from app import denetci, main
from app.ogrenme import ifade_temizle


def test_ifade_temizle():
    assert ifade_temizle("iki koli beşlik yağ istiyorum") == "5 yag"
    assert ifade_temizle("iki koli kutu kola") == "kutu kola"
    assert ifade_temizle("beşlik yağ") == "5 yag"
    assert ifade_temizle("bir de üç koli küçük ayran") == "kucuk ayran"
    assert ifade_temizle("kola") == "kola"
    assert ifade_temizle(None) == ""


def test_dokum():
    m = [{"role": "system", "message": "gizli talimat"},
         {"role": "bot", "message": "Merhaba"}, {"role": "user", "message": "Kola"},
         {"role": "tool_calls", "toolCalls": [{"function": {"name": "urun_ara", "arguments": '{"sorgu":"kola"}'}}]},
         {"role": "tool_call_result", "result": '{"eslesme":"belirsiz"}'}]
    d = denetci.dokum(m)
    assert "gizli talimat" not in d
    assert d.splitlines() == ["TEZGAH: Merhaba", "BAYI: Kola", '[ARAC urun_ara {"sorgu":"kola"}]',
                              '[SONUC {"eslesme":"belirsiz"}]']


def test_telegram_sirsiz_reddedilir(monkeypatch):
    monkeypatch.setenv("TEZGAH_TELEGRAM_WEBHOOK_SIRRI", "dogru-sir")
    c = TestClient(main.app)
    assert c.post("/telegram/guncelleme", json={}).status_code == 401
    assert c.post("/telegram/guncelleme", json={}, headers={"X-Telegram-Bot-Api-Secret-Token": "yanlis"}).status_code == 401
    assert c.post("/telegram/guncelleme", json={}, headers={"X-Telegram-Bot-Api-Secret-Token": "dogru-sir"}).status_code == 200


def test_telegram_sir_tanimsizsa_kapali(monkeypatch):
    monkeypatch.delenv("TEZGAH_TELEGRAM_WEBHOOK_SIRRI", raising=False)
    assert TestClient(main.app).post("/telegram/guncelleme", json={},
                                     headers={"X-Telegram-Bot-Api-Secret-Token": ""}).status_code == 401
