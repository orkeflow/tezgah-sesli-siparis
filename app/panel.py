"""Toptanci paneli: Orkeflow'un firmaya verdigi kalici linkle girilir, siparisler listelenir, durum degistirilir,
urun adi onerileri karara baglanir.
Bayi bu panele giremez."""
import hmac
import logging
import os
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qs, quote

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from jinja2 import Environment, FileSystemLoader

from . import bicim, ogrenme, panel_veri
from .db import baglanti
from .siparis import TR_SAATI

log = logging.getLogger("tezgah.panel")
router = APIRouter(prefix="/panel")
CEREZ = "tezgah_oturum"
VARSAYILAN_ADRES = "https://tezgah-sunucu-production.up.railway.app"

_sablon = Environment(loader=FileSystemLoader(Path(__file__).parent / "sablonlar"), autoescape=True)
_sablon.filters["tl"] = bicim.tl
_sablon.globals["DURUMLAR"] = panel_veri.DURUMLAR


def _sayfa(ad: str, http_kodu: int = 200, **v) -> HTMLResponse:
    return HTMLResponse(_sablon.get_template(ad).render(**v), status_code=http_kodu)


def _mesaj(baslik: str, metin: str, durum: int) -> HTMLResponse:
    return _sayfa("mesaj.html", durum, baslik=baslik, metin=metin)


def _giris_gerekli() -> HTMLResponse:
    return _mesaj("Giriş gerekli", "Size verilen panel linkini açın. Linkiniz yoksa Orkeflow'a yazın.", 401)


async def _form(istek: Request) -> dict:
    return {k: v[0] for k, v in parse_qs((await istek.body()).decode("utf-8", "replace")).items()}


def _oturum(istek: Request) -> dict | None:
    token = istek.cookies.get(CEREZ)
    if not token:
        return None
    with baglanti() as c:
        return panel_veri.oturum_bul(c, token)


def _tarih(metin: str | None, varsayilan: date) -> date:
    try:
        return date.fromisoformat(metin) if metin else varsayilan
    except ValueError:
        return varsayilan


def panel_linki(anahtar: str) -> str:
    return f"{os.getenv('TEZGAH_PANEL_ADRESI', VARSAYILAN_ADRES).rstrip('/')}/panel/giris#k={anahtar}"


# --- giris / cikis ---

@router.get("/giris")
def giris_sayfasi(istek: Request):
    # Anahtar adresin # kisminda: sunucuya, kayitlara ve link onizlemesine hic gelmez. Sayfa onu POST ile gonderir.
    if _oturum(istek):
        return RedirectResponse("/panel", status_code=303)
    return _sayfa("giris.html")


@router.post("/giris")
async def giris(istek: Request):
    form = await _form(istek)
    kim = " ".join(form.get("ad", "").split())[:40] or None
    with baglanti() as c:
        firma_id = panel_veri.anahtarla_firma(c, form.get("k", "")) if form.get("k") else None
        if not firma_id:
            return _mesaj("Link geçersiz", "Bu panel linki artık geçerli değil. Yeni link için Orkeflow'a yazın.", 401)
        oturum = panel_veri.oturum_ac(c, firma_id, kim)
    log.info("panel_giris firma=%s", firma_id)
    r = RedirectResponse("/panel", status_code=303)
    r.set_cookie(CEREZ, oturum, max_age=int(panel_veri.OTURUM_SURESI.total_seconds()), path="/panel",
                 httponly=True, secure=True, samesite="lax")
    return r


@router.post("/cikis")
async def cikis(istek: Request):
    o = _oturum(istek)
    if o and hmac.compare_digest(o["csrf"], (await _form(istek)).get("csrf", "")):
        with baglanti() as c:
            panel_veri.oturum_kapat(c, istek.cookies[CEREZ])
    r = _mesaj("Çıkış yapıldı", "Yeniden girmek için size verilen panel linkini açın.", 200)
    r.delete_cookie(CEREZ, path="/panel")
    return r


# --- siparisler ---

@router.get("")
def liste(istek: Request, bas: str | None = None, bit: str | None = None, durum: str | None = None,
          ara: str | None = None):
    o = _oturum(istek)
    if not o:
        return _giris_gerekli()
    bugun = datetime.now(TR_SAATI).date()
    b1, b2 = _tarih(bas, bugun), _tarih(bit, bugun)
    if b2 < b1:
        b1, b2 = b2, b1
    durum = durum if durum in panel_veri.DURUMLAR else ""
    with baglanti() as c:
        hepsi = panel_veri.siparisler(c, o["firma_id"], bas=b1, bit=b2, ara=ara)
    sayac = {d: sum(1 for s in hepsi if s["durum"] == d) for d in panel_veri.DURUMLAR}
    satirlar = [s for s in hepsi if not durum or s["durum"] == durum]
    hizli = [("Bugün", bugun, bugun), ("Dün", bugun - timedelta(days=1), bugun - timedelta(days=1)),
             ("Son 7 gün", bugun - timedelta(days=6), bugun), ("Son 30 gün", bugun - timedelta(days=29), bugun)]
    return _sayfa("liste.html", oturum=o, siparisler=satirlar, sayac=sayac, adet=len(hepsi),
                  bas=b1.isoformat(), bit=b2.isoformat(), durum=durum, ara=ara or "",
                  hizli=[(ad, x.isoformat(), y.isoformat(), x == b1 and y == b2) for ad, x, y in hizli],
                  toplam=sum(s["toplam"] for s in satirlar if s["durum"] != "iptal"))


@router.get("/siparis/{no}")
def ayrinti(istek: Request, no: str):
    o = _oturum(istek)
    if not o:
        return _giris_gerekli()
    with baglanti() as c:
        s = panel_veri.siparis(c, o["firma_id"], no)
    if not s:
        return _mesaj("Sipariş bulunamadı", "Bu numarada bir sipariş yok.", 404)
    return _sayfa("siparis.html", oturum=o, s=s)


@router.post("/siparis/{no}/durum")
async def durum_degistir(istek: Request, no: str):
    o = _oturum(istek)
    if not o:
        return _giris_gerekli()
    form = await _form(istek)
    if not hmac.compare_digest(o["csrf"], form.get("csrf", "")):
        return _mesaj("İstek reddedildi", "Sayfayı yenileyip yeniden deneyin.", 403)
    try:
        with baglanti() as c:
            d = panel_veri.durum_degistir(c, o["firma_id"], no, form.get("durum", ""), o["kim"])
    except panel_veri.DurumHatasi as e:
        return _mesaj("Durum değiştirilemedi", str(e), 409)
    log.info("panel_durum firma=%s no=%s %s->%s", o["firma_id"], no, d["eski"], d["yeni"])
    return RedirectResponse(f"/panel/siparis/{quote(no)}", status_code=303)


@router.get("/durum.json")
def durum_ozeti(istek: Request):
    """Panel sayfalari 15 saniyede bir sorar: yeni siparis geldiyse zil calar."""
    o = _oturum(istek)
    if not o:
        return JSONResponse({"hata": "giris_gerekli"}, status_code=401)
    with baglanti() as c:
        return panel_veri.son_durum(c, o["firma_id"])


# --- urun adi onerileri ---

@router.get("/oneriler")
def oneriler(istek: Request):
    o = _oturum(istek)
    if not o:
        return _giris_gerekli()
    with baglanti() as c:
        liste = panel_veri.bekleyen_oneriler(c, o["firma_id"])
    return _sayfa("oneriler.html", oturum=o, oneriler=liste)


@router.post("/oneri/{oneri_id}")
async def oneri_karari(istek: Request, oneri_id: int):
    o = _oturum(istek)
    if not o:
        return _giris_gerekli()
    form = await _form(istek)
    if not hmac.compare_digest(o["csrf"], form.get("csrf", "")):
        return _mesaj("İstek reddedildi", "Sayfayı yenileyip yeniden deneyin.", 403)
    if form.get("karar") not in ("e", "h"):
        return _mesaj("Karar anlaşılmadı", "Ekle ya da Ekleme düğmesine basın.", 400)
    with baglanti() as c:
        sonuc = ogrenme.oneri_karari(c, o["firma_id"], oneri_id, form["karar"] == "e", o["kim"])
    if not sonuc:
        return _mesaj("Öneri bulunamadı", "Bu öneri yok ya da başka bir firmaya ait.", 404)
    log.info("panel_oneri firma=%s oneri=%s %s", o["firma_id"], oneri_id, sonuc["durum"])
    return RedirectResponse("/panel/oneriler", status_code=303)
