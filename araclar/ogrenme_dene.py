"""Ogrenme dongusunun veritabani denemesi. Gecici 'deneme-ogrenme' firmasi acar, is bitince siler.
Ornek firmanin verisine dokunmaz. Kullanim: python araclar/ogrenme_dene.py"""
import ortak  # noqa: F401

from app import arama, ogrenme, panel_veri
from app.db import baglanti, satirlar
from app.metin import sade

K = "deneme-ogrenme"
with baglanti() as c:
    c.run("delete from firmalar where kisa_ad=:k", k=K)
    fid = c.run("insert into firmalar (kisa_ad, ad, arac_anahtari_ozet) values (:k, 'Deneme', 'x') returning id", k=K)[0][0]
    try:
        # ornek firmanin iki urununu vektorleriyle kopyala, iki bayi ac
        c.run("""insert into urunler (firma_id, kod, ad, marka, kategori, birim, koli_ici, fiyat, stok, diger_adlar, arama_metni, gomme)
                 select :f, kod, ad, marka, kategori, birim, koli_ici, fiyat, stok, diger_adlar, arama_metni, gomme
                 from urunler where firma_id=(select id from firmalar where kisa_ad='ornek-gida') and kod in ('ICE-001','ICE-002')""", f=fid)
        # kopyada sonradan ogrenilmis adlar (or. canli denemede eklenen 'teneke kola') silinir, deneme hep ayni yerden baslar
        for r in satirlar(c, "select id, ad, marka from urunler where firma_id=:f", f=fid):
            c.run("update urunler set diger_adlar=null, arama_metni=:a where id=:i",
                  a=sade(" ".join(filter(None, [r["ad"], r["marka"]]))), i=r["id"])
        for kod, ad in (("B1", "Bir Market"), ("B2", "Iki Market")):
            c.run("insert into bayiler (firma_id, kod, ad, arama_metni) values (:f, :k, :a, :m)", f=fid, k=kod, a=ad, m=sade(ad))
        bayi = {r["kod"]: r["id"] for r in satirlar(c, "select id, kod from bayiler where firma_id=:f", f=fid)}
        urun = {r["kod"]: r["id"] for r in satirlar(c, "select id, kod from urunler where firma_id=:f", f=fid)}

        once = arama.urun_ara(c, fid, "teneke kola", bayi_kodu="B1")
        print("1) ogrenmeden once:", once["eslesme"], [a["urun_kodu"] for a in once["adaylar"]])

        o1 = ogrenme.siparisten_ogren(c, fid, bayi["B1"], [("iki koli teneke kola", urun["ICE-002"])])
        sonra = arama.urun_ara(c, fid, "teneke kola", bayi_kodu="B1")
        print("2) B1 ogrendi:", sonra["eslesme"], sonra["adaylar"][0]["urun_kodu"], sonra["adaylar"][0].get("bayi_aliskanligi"),
              "| oneri:", o1)
        assert sonra["eslesme"] == "kesin" and sonra["adaylar"][0]["urun_kodu"] == "ICE-002" and not o1

        baska = arama.urun_ara(c, fid, "teneke kola", bayi_kodu="B2")
        print("3) B2 icin henuz aliskanlik yok:", baska["adaylar"][0].get("bayi_aliskanligi"))
        assert not baska["adaylar"][0].get("bayi_aliskanligi")

        o2 = ogrenme.siparisten_ogren(c, fid, bayi["B2"], [("teneke kola", urun["ICE-002"])])
        print("4) ikinci bayi ayni sozu kullandi, firmaya oneri:", o2)
        assert len(o2) == 1

        bekleyen = panel_veri.bekleyen_oneriler(c, fid)
        print("4b) panelde bekleyen:", [(o["ifade_orijinal"], o["urun_ad"], o["bayi_sayisi"]) for o in bekleyen],
              "| sayi:", panel_veri.oneri_sayisi(c, fid))
        assert [o["id"] for o in bekleyen] == [o2[0]["id"]] and bekleyen[0]["bayi_sayisi"] == 2
        assert ogrenme.oneri_karari(c, fid + 999999, o2[0]["id"], True) is None   # baska firma karar veremez
        assert panel_veri.oneri_sayisi(c, fid) == 1

        karar = ogrenme.oneri_karari(c, fid, o2[0]["id"], True, "Deneme Kisi")
        assert panel_veri.bekleyen_oneriler(c, fid) == [] and panel_veri.oneri_sayisi(c, fid) == 0
        assert c.run("select karar_veren from ad_onerileri where id=:i", i=o2[0]["id"])[0][0] == "Deneme Kisi"
        adlar = c.run("select diger_adlar, arama_metni from urunler where id=:u", u=urun["ICE-002"])[0]
        print("5) firma onayladi:", karar["durum"], "| diger adlar:", adlar[0])
        assert "teneke kola" in adlar[1]

        genel = arama.urun_ara(c, fid, "teneke kola")
        print("6) bayisiz aramada artik:", genel["eslesme"], genel["adaylar"][0]["urun_kodu"], [a["skor"] for a in genel["adaylar"]])
        print("\nOGRENME DENEMESI GECTI")
    finally:
        c.run("delete from firmalar where id=:f", f=fid)
        print("gecici firma silindi")
