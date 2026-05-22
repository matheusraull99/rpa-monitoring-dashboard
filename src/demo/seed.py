"""Popula 30 dias de execuções fake para demo."""
import json
import random
import sqlite3
import uuid
from datetime import datetime, timedelta
from pathlib import Path

DB = Path(__file__).resolve().parents[2] / "rpa.db"
random.seed(0)

BOTS = ["consulta_inss", "baixa_comprovante", "atualiza_cnpj", "envio_proposta"]
ERROS = ["TimeoutError", "AssertionError", "PWTimeout", "RuntimeError", "ValueError"]
STEPS = ["abrir_site", "login", "consulta", "captcha", "download", "salvar"]


def seed(n_dias=30, runs_dia=80):
    inicio = datetime.utcnow() - timedelta(days=n_dias)
    con = sqlite3.connect(DB)
    for d in range(n_dias):
        # algumas tendências: bot consulta_inss degrada nos últimos 3 dias
        for _ in range(runs_dia):
            bot = random.choice(BOTS)
            ts = inicio + timedelta(days=d, minutes=random.randint(0, 1440))
            dur = max(2.0, random.gauss(25, 10))
            falhou = random.random() < (0.35 if (bot == "consulta_inss" and d > n_dias - 4) else 0.08)
            status = "fail" if falhou else "ok"
            row = (uuid.uuid4().hex, bot, status,
                   random.choice(STEPS) if falhou else None,
                   random.choice(ERROS) if falhou else None,
                   "Erro fake pra demonstração" if falhou else None,
                   ts.isoformat(), (ts + timedelta(seconds=dur)).isoformat(),
                   round(dur, 2), None, f"deal_{random.randint(1, 999)}", json.dumps({}))
            con.execute("""INSERT INTO rpa_runs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""", row)
    con.commit(); con.close()
    print(f"Seed OK: ~{n_dias * runs_dia:,} execuções")


if __name__ == "__main__":
    seed()
