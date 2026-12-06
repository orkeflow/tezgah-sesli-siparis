"""Toptanci panelinin canli veritabani denemesi. Gecici iki firma (A, B) acar, is bitince siler.
Ornek firmanin verisine dokunmaz. Kullanim: python araclar/panel_dene.py"""
import re

import ortak  # noqa: F401
from fastapi.testclient import TestClient

from app import main, panel_veri, siparis
from app.db import baglanti
from app.metin import sade

FIRMALAR = ("deneme-panel-a", "deneme-panel-b")


def firma_ac(c, kisa_ad):
    fid = c.run("insert into firmalar (kisa_ad, ad, arac_anahtari_ozet) values (:k, :a, 'x') returning id",
                k=kisa_ad, a=kisa_ad.upper())[0][0]
    c.run("insert into bayiler (firma_id, kod, ad, arama_metni) values (:f, 'B1', 'Deneme Market', :m)",
          f=fid, m=sade("Deneme Market"))
    c.run("""insert into urunler (firma_id, kod, ad, birim, fiyat, stok, arama_metni)
             values (:f, 'U1', 'Deneme Kola', 'koli', 100, 10, 'deneme kola')""", f=fid)
    return fid


def firma_sil(c, kisa_ad):
    # siparis kalemleri urunlere bagli: once siparisler, sonra firma
    c.run("delete from siparisler where firma_id in (select id from firmalar where kisa_ad=:k)", k=kisa_ad)
    c.run("delete from firmalar where kisa_ad=:k", k=kisa_ad)


def stok(c, fid):
    return c.run("select stok from urunler where firma_id=:f and kod='U1'", f=fid)[0][0]


def oturum_cerezi(istemci, c, fid, anahtar=None):
    anahtar = anahtar or panel_veri.panel_linki_olustur(c, fid)
    r = istemci.post("/panel/giris", data={"k": anahtar, "ad": "Denemeci"}, follow_redirects=False)
    assert r.status_code == 303, r.status_code
    return anahtar, re.search(r"tezgah_oturum=([^;]+)", r.headers["set-cookie"])[1]


with baglanti() as c:
    for k in FIRMALAR:
        firma_sil(c, k)
    a, b = (firma_ac(c, k) for k in FIRMALAR)
    try:
        s = siparis.kaydet(c, a, "B1", [{"urun_kodu": "U1", "miktar": 3}], "deneme", None)
        no = s["siparis_no"]
        print("1) A firmasinda siparis:", no, "stok:", stok(c, a))
        assert stok(c, a) == 7

        istemci = TestClient(main.app)
        anahtar_a, cerez_a = oturum_cerezi(istemci, c, a)
        _, cerez_a2 = oturum_cerezi(istemci, c, a, anahtar_a)
        print("2) ayni link ikinci kisi icin de calisir:", cerez_a2 != cerez_a)
        assert cerez_a2 != cerez_a

        uydurma = istemci.post("/panel/giris", data={"k": "uydurma", "ad": "x"}, follow_redirects=False)
        print("3) uydurma link:", uydurma.status_code)
        assert uydurma.status_code == 401

        liste_a = istemci.get("/panel", cookies={"tezgah_oturum": cerez_a})
        print("4) A paneli siparisi goruyor:", no in liste_a.text)
        assert liste_a.status_code == 200 and no in liste_a.text

        _, cerez_b = oturum_cerezi(istemci, c, b)
        liste_b = istemci.get("/panel", cookies={"tezgah_oturum": cerez_b})
        ayrinti_b = istemci.get(f"/panel/siparis/{no}", cookies={"tezgah_oturum": cerez_b})
        print("5) B paneli A'nin siparisini goremez:", no not in liste_b.text, ayrinti_b.status_code)
        assert no not in liste_b.text and ayrinti_b.status_code == 404

        csrf_b = panel_veri.oturum_bul(c, cerez_b)["csrf"]
        r = istemci.post(f"/panel/siparis/{no}/durum", data={"durum": "iptal", "csrf": csrf_b},
                         cookies={"tezgah_oturum": cerez_b}, follow_redirects=False)
        print("6) B, A'nin siparisini iptal edemez:", r.status_code, "durum:",
              c.run("select durum from siparisler where firma_id=:f and no=:n", f=a, n=no)[0][0])
        assert r.status_code == 409 and stok(c, a) == 7

        csrf_a = panel_veri.oturum_bul(c, cerez_a)["csrf"]
        for yeni in ("hazirlaniyor", "iptal"):
            r = istemci.post(f"/panel/siparis/{no}/durum", data={"durum": yeni, "csrf": csrf_a},
                             cookies={"tezgah_oturum": cerez_a}, follow_redirects=False)
            assert r.status_code == 303, (yeni, r.status_code)
        print("7) A: hazirlaniyor -> iptal, stok geri:", stok(c, a))
        assert stok(c, a) == 10

        tekrar = istemci.post(f"/panel/siparis/{no}/durum", data={"durum": "hazirlaniyor", "csrf": csrf_a},
                              cookies={"tezgah_oturum": cerez_a}, follow_redirects=False)
        ayrinti = istemci.get(f"/panel/siparis/{no}", cookies={"tezgah_oturum": cerez_a})
        print("8) iptal edilen geri alinamaz:", tekrar.status_code, "| gecmiste Denemeci:", "Denemeci" in ayrinti.text)
        assert tekrar.status_code == 409 and stok(c, a) == 10 and "Denemeci" in ayrinti.text

        yeni_anahtar = panel_veri.panel_linki_olustur(c, a)
        eski = istemci.post("/panel/giris", data={"k": anahtar_a, "ad": "x"}, follow_redirects=False)
        eski_oturum = istemci.get("/panel", cookies={"tezgah_oturum": cerez_a}).status_code
        oturum_cerezi(istemci, c, a, yeni_anahtar)
        print("9) link yenilenince eski link:", eski.status_code, "| eski oturum:", eski_oturum, "| yeni link calisiyor")
        assert eski.status_code == 401 and eski_oturum == 401
        print("\nPANEL DENEMESI GECTI")
    finally:
        for k in FIRMALAR:
            firma_sil(c, k)
        print("gecici firmalar silindi")
