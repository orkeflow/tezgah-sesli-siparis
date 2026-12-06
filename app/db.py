"""Kucuk baglanti havuzu (pg8000). Bu bilgisayarda psycopg DLL'i engelli, o yuzden pg8000."""
import os
import queue
import ssl
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import unquote, urlparse

import pg8000.native

_havuz: "queue.LifoQueue[pg8000.native.Connection]" = queue.LifoQueue(maxsize=5)


SERTIFIKA = Path(__file__).resolve().parent.parent / "sema" / "db_sertifika.pem"


def _ssl_baglami():
    if os.getenv("TEZGAH_DB_SSL", "acik") == "kapali":
        return None
    # Railway Postgres kendi kok sertifikasiyla imzali (CN=localhost). Sunucunun sertifikasini
    # sabitliyoruz: yalniz tam bu sertifikayi sunan sunucuya baglaniriz (2029'a kadar gecerli).
    b = ssl.create_default_context(cafile=str(SERTIFIKA))
    b.check_hostname = False
    b.verify_flags |= ssl.VERIFY_X509_PARTIAL_CHAIN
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
