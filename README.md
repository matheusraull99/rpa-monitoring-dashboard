# RPA Monitoring Dashboard

Plataforma de **observabilidade para frotas de RPA** — substitui o "fica olhando os logs" por dashboard real com SLA, falhas categorizadas e alerta automático no Slack/Discord quando a saúde cai.

Resolve o problema típico: 12 robôs rodam de hora em hora, alguém percebe que um quebrou só quando o cliente reclama 3 dias depois.

## Stack

- SQLite (default) ou Postgres (prod) — schema declarado em `src/db/schema.sql`
- Streamlit (dashboard)
- Plotly (gráficos)
- httpx (Slack webhook)
- pydantic (registro de execuções)
- APScheduler (avaliação periódica de regras de alerta)

## Como rodar

```bash
pip install -r requirements.txt
python -m src.db.init                # cria tabelas
python -m src.demo.seed              # popula 30 dias de execuções fake
streamlit run src/dashboard/app.py
python -m src.alerts.runner          # background: avalia regras a cada 5min
```

Dashboard abre em `http://localhost:8501`.

## Schema

```sql
CREATE TABLE rpa_runs (
  id TEXT PRIMARY KEY,
  bot TEXT NOT NULL,
  status TEXT NOT NULL,           -- ok | fail | running
  step_failed TEXT,               -- nome do step quando fail
  error_type TEXT,                -- TimeoutError, AssertionError, etc.
  error_msg TEXT,
  started_at TIMESTAMP NOT NULL,
  finished_at TIMESTAMP,
  duration_s REAL,
  artifacts_path TEXT,            -- pasta com screenshot/trace
  deal_id TEXT,                   -- correlação com CRM
  metadata JSON
);
CREATE INDEX ix_runs_bot_started ON rpa_runs(bot, started_at DESC);
```

Cada robô usa o helper `src/db/track.py` pra registrar:

```python
from src.db.track import RpaRun

with RpaRun(bot="consulta_inss", deal_id="42") as run:
    run.step("abrir_site")
    page.goto("https://meu.inss.gov.br")
    run.step("login")
    login_govbr(page, ...)
    # se algo levantar exceção, RpaRun grava status=fail + step_failed + error_type
```

## Dashboard — abas

1. **Visão geral**: taxa de sucesso 24h, robôs ativos, p95 de duração
2. **Por bot**: timeline de execuções, distribuição de erros, MTTR
3. **Drill-down**: clica numa execução → ve screenshots, log, link pro trace
4. **SLA**: % execuções dentro do target (configurável por bot)

## Regras de alerta

`alerts.yaml`:

```yaml
- bot: consulta_inss
  rule: success_rate_below
  window_minutes: 60
  threshold: 0.85
  channel: slack
- bot: any
  rule: consecutive_failures
  threshold: 3
  channel: slack
- bot: any
  rule: p95_duration_above_seconds
  threshold: 120
  channel: slack
```

`src/alerts/runner.py` avalia a cada 5min, **deduplica** alertas (não spamma) com TTL no SQLite, e envia pro webhook Slack:

```
[RPA ALERT] consulta_inss
- success_rate (1h): 73% (threshold 85%)
- failures: 8/30
- top error: TimeoutError on step=consulta_extrato (5x)
- last fail at 14:22:11
- ver: http://dashboard/run/abc123
```

## Por que não Grafana + Prometheus

- Prometheus é ótimo pra métricas numéricas; ruim pra correlação com **artefatos** (screenshot, trace)
- Streamlit lê o mesmo DB que os robôs gravam → zero duplicação
- Pra ops avançada, exportar pra Prometheus via `prometheus_client` em paralelo — não substitui este dashboard
