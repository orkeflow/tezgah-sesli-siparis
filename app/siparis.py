"""Siparis kaydetme ve gecmis siparis okuma."""
from datetime import datetime, timedelta, timezone

from .db import satirlar

TR_SAATI = timezone(timedelta(hours=3))


class SiparisHatasi(Exception):
    def __init__(self, sorunlar: list[dict]):
        super().__init__("siparis kaydedilemedi")
        self.sorunlar = sorunlar


def _bayi(c, firma_id: int, bayi_kodu: str) -> dict | None:
    r = satirlar(c, "select id, kod, ad, yetkili, telefon, bolge from bayiler where firma_id=:f and lower(kod)=lower(:k)",
                 f=firma_id, k=bayi_kodu.strip())
    return r[0] if r else None


def gecen_siparis(c, firma_id: int, bayi_kodu: str) -> dict:
    b = _bayi(c, firma_id, bayi_kodu)
    if not b:
        return {"bulundu": False, "neden": "bayi_yok"}
    s = satirlar(c, """select id, no, olusturma from siparisler
                       where firma_id=:f and bayi_id=:b and durum <> 'iptal'
                       order by olusturma desc limit 1""", f=firma_id, b=b["id"])
    if not s:
        return {"bulundu": False, "neden": "onceki_siparis_yok"}
    kalemler = satirlar(c, """select u.kod as urun_kodu, k.urun_ad as ad, k.miktar, k.birim
                              from siparis_kalemleri k join urunler u on u.id = k.urun_id
                              where k.siparis_id=:s order by k.id""", s=s[0]["id"])
    return {"bulundu": True, "siparis_no": s[0]["no"],
            "tarih": s[0]["olusturma"].astimezone(TR_SAATI).strftime("%d.%m.%Y"), "kalemler": kalemler}


def kaydet(c, firma_id: int, bayi_kodu: str, kalemler: list[dict], notu: str | None, cagri_id: str | None) -> dict:
    b = _bayi(c, firma_id, bayi_kodu)
    if not b:
        raise SiparisHatasi([{"sorun": "bayi_yok", "bayi_kodu": bayi_kodu}])
    if not kalemler:
        raise SiparisHatasi([{"sorun": "kalem_yok"}])

    birlesik: dict[str, int] = {}
    for k in kalemler:
        kod, miktar = str(k.get("urun_kodu", "")).strip(), k.get("miktar")
        if not isinstance(miktar, int) or isinstance(miktar, bool) or miktar <= 0:
            raise SiparisHatasi([{"sorun": "gecersiz_miktar", "urun_kodu": kod, "miktar": miktar}])
        birlesik[kod] = birlesik.get(kod, 0) + miktar

    urunler = {u["kod"].lower(): u for u in satirlar(
        c, "select id, kod, ad, birim, fiyat, stok, aktif from urunler where firma_id=:f and lower(kod) = any(cast(:k as text[]))",
        f=firma_id, k=[k.lower() for k in birlesik])}
    sorunlar, satirlar_ = [], []
    for kod, miktar in birlesik.items():
        u = urunler.get(kod.lower())
        if not u or not u["aktif"]:
            sorunlar.append({"sorun": "urun_yok", "urun_kodu": kod})
        elif u["stok"] is not None and u["stok"] < miktar:
            sorunlar.append({"sorun": "yetersiz_stok", "urun_kodu": kod, "ad": u["ad"],
                             "istenen": miktar, "verilebilecek": max(u["stok"], 0), "birim": u["birim"]})
        else:
            satirlar_.append((u, miktar))
    if sorunlar:
        raise SiparisHatasi(sorunlar)

    simdi = datetime.now(TR_SAATI)
    gun = simdi.strftime("%y%m%d")
    c.run("begin")
    try:
        c.run("select pg_advisory_xact_lock(:f)", f=firma_id)  # ayni firmada sira numarasi cakismasin
        sira = c.run("select count(*) from siparisler where firma_id=:f and no like :p",
                     f=firma_id, p=f"TZ-{gun}-%")[0][0] + 1
        no = f"TZ-{gun}-{sira:03d}"
        toplam = sum(float(u["fiyat"] or 0) * m for u, m in satirlar_)
        sid = c.run("""insert into siparisler (firma_id, no, bayi_id, notu, toplam, cagri_id)
                       values (:f, :no, :b, :n, :t, :c) returning id""",
                    f=firma_id, no=no, b=b["id"], n=notu or None, t=toplam, c=cagri_id)[0][0]
        for u, m in satirlar_:
            c.run("""insert into siparis_kalemleri (siparis_id, urun_id, urun_ad, miktar, birim, birim_fiyat)
                     values (:s, :u, :a, :m, :b, :p)""", s=sid, u=u["id"], a=u["ad"], m=m, b=u["birim"], p=u["fiyat"])
            c.run("update urunler set stok = stok - :m where id=:u and stok is not null", m=m, u=u["id"])
        c.run("commit")
    except Exception:
        c.run("rollback")
        raise
    return {"siparis_no": no, "bayi": b, "kalemler": [{"ad": u["ad"], "miktar": m, "birim": u["birim"]} for u, m in satirlar_],
            "toplam": toplam, "notu": notu, "saat": simdi.strftime("%H:%M")}
