"""Cria o SQLite com schema."""
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "rpa.db"
SCHEMA = (Path(__file__).resolve().parent / "schema.sql").read_text()

con = sqlite3.connect(DB)
con.executescript(SCHEMA)
con.commit()
con.close()
print(f"DB inicializado em {DB}")
