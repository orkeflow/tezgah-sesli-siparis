"""Kucuk baglanti havuzu (pg8000). Bu bilgisayarda psycopg DLL'i engelli, o yuzden pg8000."""
import os
import queue
import ssl
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import unquote, urlparse

import pg8000.native

_havuz: "queue.LifoQueue[pg8000.native.Connection]" = queue.LifoQueue(maxsize=5)


SERTIFIKA = Path(__file__).resolve().parent.parent / "sema" / "db_kok_sertifika.pem"


def _ssl_baglami():
    if os.getenv("TEZGAH_DB_SSL", "acik") == "kapali":
        return None
    # Railway Postgres kendi kokuyle (CN=root-ca, 2029-01-31'e kadar gecerli) imzali. Koku sabitliyoruz ve
    # sunucu adini denetliyoruz: yalniz bu kokun imzaladigi, baglandigimiz ada kesilmis sertifika kabul edilir.
    # Sunucu sertifikasinin kendisini sabitleme: Railway guvenlik guncellemesinde onu yeniden uretiyor
    # (2026-12-12'de oldu, sunucu veritabanina baglanamadi). Kok, veritabani diskinde kalir.
    b = ssl.create_default_context(cafile=str(SERTIFIKA))
    # Railway'in kokunde "key usage" alani yok; Python 3.13+ varsayilani olan siki denetim onu reddeder.
    # Zincir ve sunucu adi denetimi aynen surer, yalniz bu bicim kurali kapanir.
    b.verify_flags &= ~ssl.VERIFY_X509_STRICT
    return b


def _yeni() -> pg8000.native.Connection:
    u = urlparse(os.environ["TEZGAH_DATABASE_URL"])
    return pg8000.native.Connection(
        user=unquote(u.username), password=unquote(u.password), host=u.hostname,
        port=u.port or 5432, database=u.path.lstrip("/"), ssl_context=_ssl_baglami(), timeout=30,
    )


@contextmanager
def baglanti():
    try:
        c = _havuz.get_nowait()
        try:
            c.run("select 1")  # bosta kalirken kopmus olabilir
        except Exception:
            c = _yeni()
    except queue.Empty:
        c = _yeni()
    try:
        yield c
    except (pg8000.exceptions.InterfaceError, OSError):
        try:
            c.close()
        except Exception:
            pass
        raise
    except Exception:
        try:
            c.run("rollback")
        except Exception:
            pass
        _geri_koy(c)
        raise
    else:
        _geri_koy(c)


def _geri_koy(c):
    try:
        _havuz.put_nowait(c)
    except queue.Full:
        c.close()


def satirlar(c, sql: str, **p) -> list[dict]:
    """Sorguyu kosar, satirlari sozluk olarak dondurur."""
    kayit = c.run(sql, **p)
    if not c.columns:
        return []
    adlar = [k["name"] for k in c.columns]
    return [dict(zip(adlar, s)) for s in kayit]
