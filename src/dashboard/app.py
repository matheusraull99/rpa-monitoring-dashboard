"""Streamlit dashboard de saúde dos robôs."""
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

DB = Path(__file__).resolve().parents[2] / "rpa.db"
st.set_page_config(page_title="RPA Monitor", layout="wide")


@st.cache_data(ttl=30)
def load(since_hours: int) -> pd.DataFrame:
    cutoff = (datetime.utcnow() - timedelta(hours=since_hours)).isoformat()
    with sqlite3.connect(DB) as c:
        return pd.read_sql(f"SELECT * FROM rpa_runs WHERE started_at >= '{cutoff}' ORDER BY started_at DESC", c,
                           parse_dates=["started_at", "finished_at"])


st.title("RPA Monitor")
window = st.sidebar.select_slider("Janela", [1, 6, 24, 72, 168], value=24, format_func=lambda h: f"{h}h")
df = load(window)
if df.empty:
    st.warning("Sem execuções nesse período."); st.stop()

# KPIs
c1, c2, c3, c4 = st.columns(4)
c1.metric("Execuções", f"{len(df):,}")
c2.metric("Sucesso", f"{(df['status']=='ok').mean()*100:.1f}%")
c3.metric("p95 duração", f"{df['duration_s'].quantile(0.95):.1f}s")
c4.metric("Bots ativos", df["bot"].nunique())

# Aba por bot
tab1, tab2, tab3 = st.tabs(["Por bot", "Erros", "Drill"])

with tab1:
    by_bot = df.groupby("bot").agg(
        runs=("id", "count"),
        sucesso=("status", lambda s: (s == "ok").mean()),
        p95=("duration_s", lambda s: s.quantile(0.95)),
    ).round(3).sort_values("runs", ascending=False)
    st.dataframe(by_bot, use_container_width=True)

    timeline = df.set_index("started_at").groupby([pd.Grouper(freq="1h"), "bot", "status"]).size().reset_index(name="n")
    st.plotly_chart(px.bar(timeline, x="started_at", y="n", color="status", facet_row="bot", height=600),
                    use_container_width=True)

with tab2:
    fails = df[df["status"] == "fail"]
    if fails.empty:
        st.success("Nenhuma falha no período")
    else:
        cross = fails.groupby(["bot", "step_failed", "error_type"]).size().reset_index(name="n").sort_values("n", ascending=False)
        st.dataframe(cross, use_container_width=True)

with tab3:
    sel = st.selectbox("Execução", df["id"].head(50))
    row = df[df["id"] == sel].iloc[0]
    st.json(row.to_dict())
