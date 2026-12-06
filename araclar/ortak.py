"""Araclar icin ortam yukleme: once proje .env, eksikse master.env."""
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

PROJE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJE))
load_dotenv(PROJE / ".env")
_master = PROJE.parent.parent / "_knowledge" / "credentials" / "master.env"
if _master.exists():
    load_dotenv(_master, override=False)
os.environ.setdefault("TEZGAH_DB_SSL", "acik")
