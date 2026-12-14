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


# --- giris (firmaya verilen kalici link) ---

def test_giris_sayfasi_anahtari_kullanmaz(monkeypatch, istemci):
    cagrildi = []
    monkeypatch.setattr(panel_veri, "anahtarla_firma", lambda c, k: cagrildi.append(k))
    monkeypatch.setattr(panel_veri, "oturum_bul", lambda c, t: None)
    r = istemci.get("/panel/giris")
    assert r.status_code == 200 and "Panele gir" in r.text and "Adınız" in r.text
    assert cagrildi == []


def test_oturumu_olan_giris_sayfasindan_panele_gecer(monkeypatch, istemci):
    r = _oturumlu(monkeypatch, istemci).get("/panel/giris", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/panel"


def test_gecersiz_anahtar_cerez_vermez(monkeypatch, istemci):
    monkeypatch.setattr(panel_veri, "anahtarla_firma", lambda c, k: None)
    r = istemci.post("/panel/giris", data={"k": "bozuk", "ad": "Ali"}, follow_redirects=False)
    assert r.status_code == 401 and "tezgah_oturum" not in r.headers.get("set-cookie", "")


def test_gecerli_anahtar_adla_guvenli_cerez_verir(monkeypatch, istemci):
    acilan = []
    monkeypatch.setattr(panel_veri, "anahtarla_firma", lambda c, k: 7 if k == "iyi" else None)
    monkeypatch.setattr(panel_veri, "oturum_ac", lambda c, f, kim: acilan.append((f, kim)) or "yeni-tok")
    r = istemci.post("/panel/giris", data={"k": "iyi", "ad": "  Ayşe  "}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/panel" and acilan == [(7, "Ayşe")]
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


# --- Telegram: /panel komutu artik giris vermez ---

def test_panel_komutu_telegramda_sessiz(monkeypatch, istemci):
    giden = []
    monkeypatch.setenv("TEZGAH_TELEGRAM_WEBHOOK_SIRRI", SIR)
    monkeypatch.setattr(main.bildirim, "gonder", lambda chat, m, *a, **k: giden.append((chat, m)))
    r = istemci.post("/telegram/guncelleme", headers={"X-Telegram-Bot-Api-Secret-Token": SIR},
                     json={"message": {"chat": {"id": -100}, "from": {"id": 9, "first_name": "Ahmet"}, "text": "/panel"}})
    assert r.status_code == 200 and giden == []


class _DetayBag:
    """Telefonla gelmis (cagri_id dolu) bir siparisin detay sorgularini cevaplar."""
    def __init__(self):
        self.columns = None

    def run(self, sql, **p):
        from datetime import datetime, timezone
        if "from siparisler s join bayiler" in sql:
            ad = ["id", "no", "durum", "notu", "toplam", "cagri_id", "olusturma",
                  "bayi_ad", "bayi_kod", "yetkili", "telefon", "adres", "bolge"]
            self.columns = [{"name": a} for a in ad]
            return [[5, "TZ-1", "yeni", None, 100, "cagri-9", datetime(2026, 12, 6, 9, tzinfo=timezone.utc),
                     "Bayi", "B001", "Ali", "+90", "Adres", "Ege"]]
        if "from cagrilar" in sql:
            assert "cagri-9" in p.values()
            self.columns = [{"name": "ozet"}, {"name": "sure_sn"}]
            return [["Kola siparisi", 42]]
        self.columns = None
        return []


def test_telefon_siparisi_detayi_acilir():
    s = panel_veri.siparis(_DetayBag(), 7, "TZ-1")
    assert s["ozet"] == "Kola siparisi" and s["sure_sn"] == 42


def test_ana_adres_panele_gider(istemci):
    r = istemci.get("/", follow_redirects=False)
    assert r.status_code in (302, 303, 307) and r.headers["location"] == "/panel"
