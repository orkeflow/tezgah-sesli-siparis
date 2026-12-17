"""Guvenlik duzeltmelerinin (2026-12-17 taramasi) canli veritabani denemesi.
Gecici bir firma (deneme-guv-a) acar, is bitince siler. Ornek firmalarin verisine ve linkine dokunmaz.
Urun aramasi (OpenAI) kullanilmaz. Kullanim: python araclar/guvenlik_dene.py"""
import json
import re
import tempfile
from pathlib import Path

import openpyxl
import ortak  # noqa: F401
from fastapi.testclient import TestClient

from app import main, panel_veri
from app.db import baglanti
from app.metin import sade

FIRMA = "deneme-guv-a"
ANAHTAR = "deneme-guvenlik-anahtari"
B1_TEL, B2_TEL, YABANCI = "+905550000001", "+905550000002", "+905559999999"


def firma_ac(c):
    fid = c.run("insert into firmalar (kisa_ad, ad, arac_anahtari_ozet) values (:k, 'DENEME GUV', :o) returning id",
                k=FIRMA, o=main.anahtar_ozeti(ANAHTAR))[0][0]
    for kod, ad, tel in (("B1", "Bir Market", B1_TEL), ("B2", "Iki Market", B2_TEL)):
        c.run("""insert into bayiler (firma_id, kod, ad, yetkili, telefon, bolge, arama_metni)
                 values (:f, :k, :a, 'Yetkili Kisi', :t, 'Merkez', :m)""", f=fid, k=kod, a=ad, t=tel, m=sade(f"{ad} {kod}"))
    c.run("""insert into urunler (firma_id, kod, ad, birim, fiyat, stok, arama_metni)
             values (:f, 'U1', 'Deneme Kola', 'koli', 100, 10, 'deneme kola')""", f=fid)
    return fid


def firma_sil(c):
    c.run("delete from siparisler where firma_id in (select id from firmalar where kisa_ad=:k)", k=FIRMA)
    c.run("delete from firmalar where kisa_ad=:k", k=FIRMA)


def stok(c, fid):
    return c.run("select stok from urunler where firma_id=:f and kod='U1'", f=fid)[0][0]


def vapi(istemci, arayan, ad, arg):
    govde = {"message": {"type": "tool-calls", "call": {"id": f"deneme-{ad}", "customer": {"number": arayan}},
                         "toolCallList": [{"id": "t", "function": {"name": ad, "arguments": arg}}]}}
    r = istemci.post(f"/vapi/{FIRMA}", json=govde, headers={"X-Tezgah-Anahtar": ANAHTAR})
    assert r.status_code == 200, r.text
    return json.loads(r.json()["results"][0]["result"])


def siparis_arg(bayi, *kalemler):
    return {"bayi_kodu": bayi, "bayi_onay_sozu": "evet onayliyorum",
            "kalemler": [{"urun_kodu": k, "miktar": m, "bayinin_soyledigi": s} for k, m, s in kalemler]}


with baglanti() as c:
    firma_sil(c)
    fid = firma_ac(c)
    istemci = TestClient(main.app)
    try:
        r = vapi(istemci, B1_TEL, "bayi_bul", {"ad_veya_kod": "B2"})
        print("1) kayitli numara adla baska bayiye gecemez:", [b["kod"] for b in r["bayiler"]])
        assert [b["kod"] for b in r["bayiler"]] == ["B1"]

        r = vapi(istemci, B1_TEL, "siparis_kaydet", siparis_arg("B2", ("U1", 1, "kola")))
        print("2) kayitli numara baska bayi adina siparis veremez:", r["sorunlar"][0]["sorun"])
        assert r["kaydedildi"] is False and r["sorunlar"][0]["sorun"] == "bayi_numarasi_eslesmiyor"

        r = vapi(istemci, YABANCI, "gecen_siparis", {"bayi_kodu": "B1"})
        print("3) bilinmeyen numaraya gecmis siparis okunmaz:", r)
        assert r == {"bulundu": False, "neden": "numara_dogrulanmadi"}

        r = vapi(istemci, YABANCI, "bayi_bul", {"ad_veya_kod": "Iki Market"})
        print("4) bilinmeyen numaraya iletisim bilgisi yok:", r["bayiler"], r.get("dogrulanmadi"))
        assert r["bayiler"] == [{"kod": "B2", "ad": "Iki Market"}] and r["dogrulanmadi"] is True

        r = vapi(istemci, YABANCI, "siparis_kaydet", siparis_arg("B2", ("U1", 1, "kirmizi kutu")))
        no_dogrulanmamis = r["siparis_no"]
        d = c.run("select numara_dogrulandi from siparisler where firma_id=:f and no=:n", f=fid, n=no_dogrulanmamis)[0][0]
        ogrenen = c.run("select count(*) from bayi_urun_adlari a join bayiler b on b.id=a.bayi_id "
                        "where a.firma_id=:f and b.kod='B2'", f=fid)[0][0]
        print("5) bilinmeyen numaradan siparis:", no_dogrulanmamis, "| dogrulandi:", d, "| ogrenilen ad:", ogrenen)
        assert r["numara_dogrulanmadi"] is True and d is False and ogrenen == 0 and stok(c, fid) == 9

        r = vapi(istemci, B1_TEL, "siparis_kaydet", siparis_arg("B1", ("U1", 3, "deneme kola koli"), ("u1", 3, "kola")))
        no_b1 = r["siparis_no"]
        kalemler = c.run("select miktar, bayinin_soyledigi from siparis_kalemleri k join siparisler s on s.id=k.siparis_id "
                         "where s.firma_id=:f and s.no=:n", f=fid, n=no_b1)
        ogrenen = c.run("select ifade, sayac from bayi_urun_adlari a join bayiler b on b.id=a.bayi_id "
                        "where a.firma_id=:f and b.kod='B1'", f=fid)
        print("6) ayni urun iki harf bicimiyle tek kalem:", kalemler, "| stok:", stok(c, fid), "| ogrenilen:", ogrenen)
        assert [list(k) for k in kalemler] == [[6, "deneme kola koli"]] and stok(c, fid) == 3 and len(ogrenen) >= 1

        r = vapi(istemci, B1_TEL, "siparis_kaydet", siparis_arg("B1", ("U1", 5, None)))
        print("7) stoktan fazlasi:", r["sorunlar"][0]["sorun"], "verilebilecek:", r["sorunlar"][0]["verilebilecek"])
        assert r["kaydedildi"] is False and r["sorunlar"][0]["verilebilecek"] == 3 and stok(c, fid) == 3

        anahtar = panel_veri.panel_linki_olustur(c, fid)
        g = istemci.post("/panel/giris", data={"k": anahtar, "ad": "Denemeci"}, follow_redirects=False)
        cerez = re.search(r"tezgah_oturum=([^;]+)", g.headers["set-cookie"])[1]
        bagli = c.run("select count(*) from panel_oturumlari where firma_id=:f and giris_id is not null", f=fid)[0][0]
        liste = istemci.get("/panel", cookies={"tezgah_oturum": cerez})
        ayrinti = istemci.get(f"/panel/siparis/{no_dogrulanmamis}", cookies={"tezgah_oturum": cerez})
        print("8) oturum linke bagli:", bagli, "| listede isaret:", "Numara tanınmadı" in liste.text,
              "| ayrintida uyari:", "kayıtlı numarasından arayıp doğrulayın" in ayrinti.text)
        assert bagli == 1 and liste.text.count("Numara tanınmadı") == 1 and "doğrulayın" in ayrinti.text

        csrf = panel_veri.oturum_bul(c, cerez)["csrf"]
        r = istemci.post(f"/panel/siparis/{no_b1}/durum", data={"durum": "iptal", "csrf": csrf},
                         cookies={"tezgah_oturum": cerez}, follow_redirects=False)
        ogrenen_sonra = c.run("select ifade, sayac from bayi_urun_adlari a join bayiler b on b.id=a.bayi_id "
                              "where a.firma_id=:f and b.kod='B1'", f=fid)
        print("9) iptal: stok geri:", stok(c, fid), "| ogrenilen ad kaldi mi:", ogrenen_sonra)
        assert r.status_code == 303 and stok(c, fid) == 9 and ogrenen_sonra == []

        panel_veri.panel_linki_olustur(c, fid)
        eski = istemci.get("/panel", cookies={"tezgah_oturum": cerez}).status_code
        kalan = c.run("select count(*) from panel_oturumlari where firma_id=:f", f=fid)[0][0]
        print("10) link yenilenince eski oturum:", eski, "| kalan oturum:", kalan)
        assert eski == 401 and kalan == 0

        import yukle
        with tempfile.TemporaryDirectory() as d:
            yol = Path(d) / "bayiler.xlsx"
            wb = openpyxl.Workbook()
            wb.active.append(["Kod", "Bayi Adı", "Yetkili", "Telefon", "Adres", "Bölge"])
            wb.active.append(["B2", "Iki Market", "Yetkili Kisi", "05550000002", None, "Merkez"])
            wb.save(yol)
            yukle.bayileri_yukle(c, fid, yol)
        r1 = vapi(istemci, B1_TEL, "bayi_bul", {})
        r2 = vapi(istemci, YABANCI, "siparis_kaydet", siparis_arg("B1", ("U1", 1, None)))
        print("11) listeden cikan B1 tanınmaz:", r1, "| siparis:", r2.get("sorunlar"))
        assert r1["bulundu"] is False and r2["sorunlar"][0]["sorun"] == "bayi_yok"
        print("\nGUVENLIK DENEMESI GECTI")
    finally:
        firma_sil(c)
        print("gecici firma silindi")
