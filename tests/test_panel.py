"""Toptanci panelinin veritabanisiz denemesi: veri katmani sahte, yonlendirme/guvenlik kurallari gercek."""
from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient

from app import main, panel, panel_veri

SIR = "deneme-sirri"
OTURUM = {"firma_id": 7, "kisa_ad": "a", "ad": "A Gıda", "telegram_chat_id": "-100", "kim": "Ahmet", "csrf": "c1"}


@contextmanager
def _bos_baglanti():
    yield object()


@pytest.fixture
def istemci(monkeypatch):
    monkeypatch.setattr(panel, "baglanti", _bos_baglanti)
    monkeypatch.setattr(main, "baglanti", _bos_baglanti)
    return TestClient(main.app)


def _oturumlu(monkeypatch, istemci):
    monkeypatch.setattr(panel_veri, "oturum_bul", lambda c, t: OTURUM if t == "tok" else None)
    istemci.cookies.set("tezgah_oturum", "tok")
    return istemci


# --- durum kurallari ---

@pytest.mark.parametrize("eski,yeni,izin", [
    ("yeni", "hazirlaniyor", True), ("yeni", "iptal", True), ("hazirlaniyor", "yolda", True),
    ("yolda", "teslim", True), ("teslim", "yeni", False), ("iptal", "hazirlaniyor", False),
    ("yolda", "iptal", False), ("yeni", "teslim", False)])
def test_gecis_kurallari(eski, yeni, izin):
    assert panel_veri.gecis_izinli(eski, yeni) is izin


class _SahteBag:
    """Yalniz siparisin su anki durumunu donduren baglanti; baska sorgu gelirse kaydeder."""
    def __init__(self, durum):
        self.durum, self.sorgular, self.columns = durum, [], None

    def run(self, sql, **p):
        self.sorgular.append(sql)
        if "select id, durum" in sql:
            self.columns = [{"name": "id"}, {"name": "durum"}]
            return [[5, self.durum]]
        self.columns = None
        return []


def test_izinsiz_gecis_hicbir_sey_yazmaz():
    c = _SahteBag("teslim")
    with pytest.raises(panel_veri.DurumHatasi):
        panel_veri.durum_degistir(c, 7, "TZ-1", "yeni", "Ahmet")
    assert not any("update" in s or "insert" in s for s in c.sorgular)


# --- giris ---

def test_giris_sayfasi_tokeni_tuketmez(monkeypatch, istemci):
    cagrildi = []
    monkeypatch.setattr(panel_veri, "giris_tuket", lambda c, t: cagrildi.append(t))
    r = istemci.get("/panel/giris")
    assert r.status_code == 200 and "Panele gir" in r.text
    assert cagrildi == []


def test_gecersiz_token_cerez_vermez(monkeypatch, istemci):
    monkeypatch.setattr(panel_veri, "giris_tuket", lambda c, t: None)
    r = istemci.post("/panel/giris", data={"t": "bozuk"}, follow_redirects=False)
    assert r.status_code == 401 and "tezgah_oturum" not in r.headers.get("set-cookie", "")


def test_gecerli_token_guvenli_cerez_verir(monkeypatch, istemci):
    monkeypatch.setattr(panel_veri, "giris_tuket", lambda c, t: {"firma_id": 7, "kim": "Ahmet"} if t == "iyi" else None)
    monkeypatch.setattr(panel_veri, "oturum_ac", lambda c, f, k: "yeni-tok")
    r = istemci.post("/panel/giris", data={"t": "iyi"}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/panel"
    cerez = r.headers["set-cookie"].lower()
    assert "tezgah_oturum=yeni-tok" in cerez and "httponly" in cerez and "secure" in cerez and "samesite=lax" in cerez


def test_oturumsuz_panel_giris_ister(monkeypatch, istemci):
    monkeypatch.setattr(panel_veri, "oturum_bul", lambda c, t: None)
    r = istemci.get("/panel")
    assert r.status_code == 401 and "/panel" in r.text


def test_panel_sayfalari_cerceveye_alinamaz(istemci):
    r = istemci.get("/panel/giris")
    assert r.headers["x-frame-options"] == "DENY" and r.headers["referrer-policy"] == "no-referrer"


# --- liste ve ayrinti ---

def test_liste_oturumun_firmasiyla_sorgulanir_ve_kacislanir(monkeypatch, istemci):
    gorulen = {}

    def sahte_liste(c, firma_id, **suzgec):
        gorulen["firma"] = firma_id
        return [{"no": "TZ-261206-001", "saat": "10:05", "tarih": "06.12", "bayi_ad": "<script>x</script>",
                 "bayi_kod": "B1", "kalem_sayisi": 2, "toplam": 1500.5, "durum": "yeni"}]

    monkeypatch.setattr(panel_veri, "siparisler", sahte_liste)
    r = _oturumlu(monkeypatch, istemci).get("/panel")
    assert r.status_code == 200 and gorulen["firma"] == 7
    assert "TZ-261206-001" in r.text and "<script>x" not in r.text and "&lt;script&gt;" in r.text
    assert "1.500,50" in r.text


def test_baska_firmanin_siparisi_bulunamaz(monkeypatch, istemci):
    monkeypatch.setattr(panel_veri, "siparis", lambda c, firma_id, no: None)
    r = _oturumlu(monkeypatch, istemci).get("/panel/siparis/TZ-999")
    assert r.status_code == 404


# --- durum degistirme ---

def test_csrfsiz_durum_istegi_reddedilir(monkeypatch, istemci):
    cagrildi = []
    monkeypatch.setattr(panel_veri, "durum_degistir", lambda *a: cagrildi.append(a))
    r = _oturumlu(monkeypatch, istemci).post("/panel/siparis/TZ-1/durum", data={"durum": "iptal"})
    assert r.status_code == 403 and cagrildi == []


def test_iptal_gruba_not_atar(monkeypatch, istemci):
    giden = []
    monkeypatch.setattr(panel_veri, "durum_degistir",
                        lambda c, f, no, yeni, kim: {"no": no, "eski": "yeni", "yeni": yeni})
    monkeypatch.setattr(panel.bildirim, "gonder", lambda chat, metin, *a, **k: giden.append((chat, metin)))
    r = _oturumlu(monkeypatch, istemci).post("/panel/siparis/TZ-1/durum", data={"durum": "iptal", "csrf": "c1"},
                                              follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/panel/siparis/TZ-1"
    assert giden == [("-100", "❌ TZ-1 iptal edildi (Ahmet). Stok geri eklendi.")]


def test_hazirlaniyor_gruba_yazmaz(monkeypatch, istemci):
    giden = []
    monkeypatch.setattr(panel_veri, "durum_degistir",
                        lambda c, f, no, yeni, kim: {"no": no, "eski": "yeni", "yeni": yeni})
    monkeypatch.setattr(panel.bildirim, "gonder", lambda *a, **k: giden.append(a))
    _oturumlu(monkeypatch, istemci).post("/panel/siparis/TZ-1/durum", data={"durum": "hazirlaniyor", "csrf": "c1"},
                                         follow_redirects=False)
    assert giden == []


# --- Telegram /panel komutu ---

def _telegram(monkeypatch, istemci, sohbet, metin="/panel"):
    giden = []
    monkeypatch.setenv("TEZGAH_TELEGRAM_WEBHOOK_SIRRI", SIR)
    monkeypatch.setenv("TEZGAH_PANEL_ADRESI", "https://ornek.app")
    monkeypatch.setattr(main.bildirim, "gonder", lambda chat, m, *a, **k: giden.append((chat, m)))
    monkeypatch.setattr(panel_veri, "sohbetin_firmasi", lambda c, s: 7 if s == "-100" else None)
    monkeypatch.setattr(panel_veri, "giris_olustur", lambda c, f, kim, tg: "TOKEN123")
    r = istemci.post("/telegram/guncelleme", headers={"X-Telegram-Bot-Api-Secret-Token": SIR},
                     json={"message": {"chat": {"id": int(sohbet)}, "from": {"id": 9, "first_name": "Ahmet"}, "text": metin}})
    assert r.status_code == 200
    return giden


def test_panel_komutu_link_gonderir(monkeypatch, istemci):
    giden = _telegram(monkeypatch, istemci, "-100", "/panel@TezgahSiparis_Bot")
    assert len(giden) == 1 and giden[0][0] == "-100"
    assert "https://ornek.app/panel/giris#t=TOKEN123" in giden[0][1] and "Ahmet" in giden[0][1]


def test_panel_komutu_bagli_olmayan_sohbette_sessiz(monkeypatch, istemci):
    assert _telegram(monkeypatch, istemci, "-555") == []
