"""Avalia regras a cada 5min e envia alerta no webhook."""
import os
import sqlite3
import time
from datetime import datetime, timedelta
from pathlib import Path

import httpx
import structlog
import yaml

log = structlog.get_logger()
ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "rpa.db"
RULES = yaml.safe_load((ROOT / "alerts.yaml").read_text())
WEBHOOK = os.getenv("SLACK_WEBHOOK", "")
DEDUP_MIN = 30


def query(sql: str, params=()) -> list:
    with sqlite3.connect(DB) as c:
        return c.execute(sql, params).fetchall()


def send_slack(text: str, rule_id: str) -> None:
    # dedup: não repete o mesmo rule em DEDUP_MIN minutos
    cutoff = (datetime.utcnow() - timedelta(minutes=DEDUP_MIN)).isoformat()
    recent = query("SELECT 1 FROM alerts_sent WHERE rule_id=? AND fired_at>=?", (rule_id, cutoff))
    if recent:
        log.info("alert_deduped", rule=rule_id); return
    if WEBHOOK:
        try:
            httpx.post(WEBHOOK, json={"text": text}, timeout=10)
        except Exception as e:
            log.error("slack_send_fail", error=str(e))
    with sqlite3.connect(DB) as c:
        c.execute("INSERT INTO alerts_sent (rule_id, payload) VALUES (?, ?)", (rule_id, text))
    log.warning("alert_fired", rule=rule_id, text=text)


def eval_rule(rule: dict) -> None:
    bot = rule["bot"]; rule_type = rule["rule"]
    rule_id = f"{bot}:{rule_type}"
    bot_filter = "" if bot == "any" else f"AND bot = '{bot}'"
    win = rule.get("window_minutes", 60)
    cutoff = (datetime.utcnow() - timedelta(minutes=win)).isoformat()

    if rule_type == "success_rate_below":
        rows = query(f"""SELECT bot, AVG(status='ok') AS rate, COUNT(*) AS n
                         FROM rpa_runs WHERE started_at>=? {bot_filter}
                         GROUP BY bot HAVING n >= 5""", (cutoff,))
        for b, rate, n in rows:
            if rate < rule["threshold"]:
                send_slack(f"[RPA] {b}: success_rate {rate*100:.1f}% < {rule['threshold']*100:.0f}% (n={n} em {win}min)",
                           f"{b}:success_rate")
    elif rule_type == "consecutive_failures":
        rows = query(f"""SELECT bot, status FROM rpa_runs WHERE 1=1 {bot_filter}
                         ORDER BY started_at DESC LIMIT ?""", (rule["threshold"] * 4,))
        seq = {}
        for b, s in rows:
            seq.setdefault(b, []).append(s)
        for b, statuses in seq.items():
            if all(s == "fail" for s in statuses[:rule["threshold"]]):
                send_slack(f"[RPA] {b}: {rule['threshold']} falhas consecutivas", f"{b}:consec_fail")
    elif rule_type == "p95_duration_above_seconds":
        rows = query(f"""SELECT bot, duration_s FROM rpa_runs WHERE started_at>=? {bot_filter}""", (cutoff,))
        per_bot = {}
        for b, d in rows: per_bot.setdefault(b, []).append(d or 0)
        for b, ds in per_bot.items():
            if len(ds) < 5: continue
            ds_sorted = sorted(ds); p95 = ds_sorted[int(len(ds) * 0.95) - 1]
            if p95 > rule["threshold"]:
                send_slack(f"[RPA] {b}: p95 duração {p95:.1f}s > {rule['threshold']}s", f"{b}:p95")


def main():
    log.info("alert_runner_start")
    while True:
        for r in RULES:
            try: eval_rule(r)
            except Exception as e: log.error("rule_eval_fail", rule=r, error=str(e))
        time.sleep(300)


if __name__ == "__main__":
    main()
