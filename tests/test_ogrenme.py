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


def test_telegram_ucu_kaldirildi():
    assert TestClient(main.app).post("/telegram/guncelleme", json={}).status_code == 404


def test_denetim_sorunu_eposta_ile_gider(monkeypatch):
    giden = []
    monkeypatch.setattr(main.denetci, "denetle", lambda metin: {
        "puan": 4, "kisa_ozet": "Yanlis urun", "sorunlar": [{"onem": "yuksek", "tur": "yanlis_urun", "aciklama": "x"}]})
    monkeypatch.setattr(main.eposta, "gonder", lambda konu, metin, *a, **k: giden.append((konu, metin)))

    class Bag:
        def run(self, *a, **k):
            return []

    class Baglanti:
        def __enter__(self):
            return Bag()

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(main, "baglanti", lambda: Baglanti())
    main.denetle_ve_bildir({"kisa_ad": "a", "ad": "A Gıda"}, "cagri-1", [{"role": "user", "message": "Kola"}])
    assert len(giden) == 1 and "A Gıda" in giden[0][0] and "4/10" in giden[0][0] and "cagri-1" in giden[0][1]


def test_eposta_ayarsizsa_sessizce_vazgecer(monkeypatch):
    from app import eposta
    for k in ("GMAIL_ISTEMCI_ID", "GMAIL_ISTEMCI_SIRRI", "GMAIL_YENILEME_JETONU", "GMAIL_GONDEREN"):
        monkeypatch.delenv(k, raising=False)
    assert eposta.gonder("konu", "metin") is False


def test_eposta_iletisi_turkce_konu_tasir():
    import base64
    from email import message_from_bytes
    from email.header import decode_header, make_header
    from app import eposta
    m = message_from_bytes(base64.urlsafe_b64decode(eposta.ileti("a@orkeflow.com", "info@orkeflow.com", "Tezgah denetimi: Ege Gıda", "Görüşme")))
    assert str(make_header(decode_header(m["Subject"]))) == "Tezgah denetimi: Ege Gıda" and m["To"] == "info@orkeflow.com"
