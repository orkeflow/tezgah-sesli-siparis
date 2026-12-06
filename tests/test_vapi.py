"""Vapi ucunun veritabanisiz denemesi: firma ve isleyiciler sahte."""
import json

from fastapi.testclient import TestClient

from app import main


def _hazirla(monkeypatch):
    gorulen = {}
    main.app.dependency_overrides[main.firma] = lambda: {"id": 1, "kisa_ad": "x", "telegram_chat_id": None}

    def sahte_bayi(g, f):
        gorulen["bayi"] = g.model_dump()
        return {"bulundu": True}

    def sahte_kaydet(g, arka, f):
        gorulen["kaydet"] = g.model_dump()
        return {"kaydedildi": True}

    monkeypatch.setitem(main._VAPI_ARACLAR, "bayi_bul", (main.BayiBul, sahte_bayi))
    monkeypatch.setitem(main._VAPI_ARACLAR, "siparis_kaydet", (main.SiparisKaydet, sahte_kaydet))
    return gorulen


def test_arac_cagrisi_arayan_ve_cagri_id_eklenir(monkeypatch):
    gorulen = _hazirla(monkeypatch)
    govde = {"message": {"type": "tool-calls", "call": {"id": "c1", "customer": {"number": "+905550000001"}},
                         "toolCallList": [
                             {"id": "t1", "function": {"name": "bayi_bul", "arguments": {}}},
                             {"id": "t2", "function": {"name": "siparis_kaydet", "arguments": json.dumps(
                                 {"bayi_kodu": "B001", "kalemler": [{"urun_kodu": "YAG-001", "miktar": 2}]})}},
                             {"id": "t3", "function": {"name": "siparis_kaydet", "arguments": {"bayi_kodu": "B001"}}},
                             {"id": "t4", "function": {"name": "yok_boyle", "arguments": {}}},
                         ]}}
    r = TestClient(main.app).post("/vapi/x", json=govde)
    main.app.dependency_overrides.clear()
    sonuc = {s["toolCallId"]: json.loads(s["result"]) for s in r.json()["results"]}
    assert gorulen["bayi"]["telefon"] == "+905550000001"
    assert gorulen["kaydet"]["cagri_id"] == "c1"
    assert sonuc["t2"] == {"kaydedildi": True}
    assert sonuc["t3"]["hata"] == "eksik ya da hatali bilgi"
    assert "bilinmeyen" in sonuc["t4"]["hata"]


def test_onay_kilidi():
    for evet in ["Evet", "Evet, onaylıyorum.", "Tamam kaydet", "Hı hı", "Evet başka bir şey yok", "Aynen öyle", "Olur"]:
        assert main.onay_var_mi(evet), evet
    for hayir in ["Kolay istiyorum.", "Kola istiyorum", "", "Hayır", "Bekle bir düşüneyim",
                  "Evet ama bir de su ekle", "Vazgeçtim", "Beş koli daha"]:
        assert not main.onay_var_mi(hayir), hayir


def test_onaysiz_siparis_kaydedilmez():
    main.app.dependency_overrides[main.firma] = lambda: {"id": 1, "kisa_ad": "x", "telegram_chat_id": None}
    r = TestClient(main.app).post("/f/x/arac/siparis_kaydet", json={
        "bayi_kodu": "B001", "kalemler": [{"urun_kodu": "YAG-001", "miktar": 2}], "bayi_onay_sozu": "Kolay istiyorum."})
    main.app.dependency_overrides.clear()
    assert r.json()["kaydedildi"] is False and r.json()["sorunlar"][0]["sorun"] == "onay_yok"


def test_diger_mesajlar_bos_doner(monkeypatch):
    _hazirla(monkeypatch)
    r = TestClient(main.app).post("/vapi/x", json={"message": {"type": "status-update"}})
    main.app.dependency_overrides.clear()
    assert r.json() == {}
