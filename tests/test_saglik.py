"""Saglik adresi veritabanina da bakar (2026-12-07). Eskiden her zaman {"durum": "ok"} donuyordu; veritabani
cokse de gozculer fark etmiyordu. HTTP her zaman 200: gozculer govdeye bakar (Tezgah Yazili ile ayni sozlesme)."""
from contextlib import contextmanager

from fastapi.testclient import TestClient

from app import main


class Baglanti:
    def run(self, sql):
        return [[1]]


def test_veritabani_ayakta(monkeypatch):
    @contextmanager
    def iyi():
        yield Baglanti()

    monkeypatch.setattr(main, "baglanti", iyi)
    r = TestClient(main.app).get("/saglik")
    assert r.status_code == 200 and r.json() == {"durum": "ok", "veritabani": "ok"}


def test_veritabani_cokunce_sorunlu_der(monkeypatch):
    @contextmanager
    def kotu():
        raise OSError("baglanti reddedildi")
        yield

    monkeypatch.setattr(main, "baglanti", kotu)
    r = TestClient(main.app).get("/saglik")
    assert r.status_code == 200
    assert r.json() == {"durum": "sorunlu", "veritabani": "hata: OSError"}
