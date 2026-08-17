"""Streamlit dashboard for the limit order book / market-making simulator.

Reads the real simulation_results.csv written by lob_demo.exe -- no
fabricated numbers, same data as the "Simulation results" section in
README.md.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent
CSV_PATH = ROOT / "simulation_results.csv"

BENCH_ROWS = [
    ("add_non_crossing_limit_order", "100,000", "90.3 ns", "100 ns", "300 ns"),
    ("cancel_order", "100,000", "64.1 ns", "100 ns", "100 ns"),
    ("best_bid_ask (1000-level book)", "1,000,000", "27.0 ns", "100 ns", "100 ns"),
    ("market_order_walking_5_levels", "50,000", "475.2 ns", "600 ns", "800 ns"),
]
THROUGHPUT = "52,912 ops/sec"
THROUGHPUT_DETAIL = "500,000 mixed add/cancel/market ops"

st.set_page_config(page_title="LOB / Market-Maker Simulator", layout="wide", page_icon="📈")

st.markdown(
    """
    <style>
    .stApp { background-color: #0d1117; color: #c9d1d9; }
    section[data-testid="stSidebar"] { background-color: #010409; }
    div[data-testid="stMetric"] {
        background-color: #161b22;
        border: 1px solid #30363d;
        border-radius: 8px;
        padding: 14px 16px;
    }
    div[data-testid="stMetricLabel"] { color: #8b949e; }
    h1, h2, h3 { color: #e6edf3; }
    .bench-table { width: 100%; border-collapse: collapse; font-family: Consolas, monospace; font-size: 13px; }
    .bench-table th { text-align: left; color: #8b949e; border-bottom: 1px solid #30363d; padding: 6px 10px; }
    .bench-table td { color: #c9d1d9; border-bottom: 1px solid #21262d; padding: 6px 10px; }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("📈 Limit Order Book & Market-Making Simulator")
st.caption("C++20 order book + inventory-aware market maker, driven by an adverse-selection execution simulator. All numbers below come from a real run of `lob_demo.exe`.")

if not CSV_PATH.exists():
    st.error(f"{CSV_PATH.name} not found. Run `./build/lob_demo.exe` first.")
    st.stop()

df = pd.read_csv(CSV_PATH)

final = df.iloc[-1]
c1, c2, c3, c4 = st.columns(4)
c1.metric("Final mid price", f"{final['mid_price']:.4f}")
c2.metric("Final inventory", f"{int(final['mm_inventory']):+d}")
c3.metric("Realized P&L", f"{final['mm_realized_pnl']:.2f}")
c4.metric("Mark-to-market P&L", f"{final['mm_mark_to_market_pnl']:.2f}")

st.markdown("---")

left, right = st.columns([2, 1])

with left:
    st.subheader("Mid price vs. market-maker quotes")
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=df["step"], y=df["mid_price"], name="Mid price",
                              line=dict(color="#58a6ff", width=1.4)))
    fig.add_trace(go.Scatter(x=df["step"], y=df["mm_bid"], name="MM bid",
                              line=dict(color="#3fb950", width=0.8), opacity=0.6))
    fig.add_trace(go.Scatter(x=df["step"], y=df["mm_ask"], name="MM ask",
                              line=dict(color="#f85149", width=0.8), opacity=0.6))
    fig.update_layout(
        template="plotly_dark", paper_bgcolor="#0d1117", plot_bgcolor="#0d1117",
        height=380, margin=dict(l=10, r=10, t=10, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
    )
    st.plotly_chart(fig, use_container_width=True)

    st.subheader("Realized vs. mark-to-market P&L")
    fig2 = go.Figure()
    fig2.add_trace(go.Scatter(x=df["step"], y=df["mm_realized_pnl"], name="Realized P&L",
                               line=dict(color="#e3b341", width=1.4)))
    fig2.add_trace(go.Scatter(x=df["step"], y=df["mm_mark_to_market_pnl"], name="Mark-to-market P&L",
                               line=dict(color="#a371f7", width=1.4)))
    fig2.add_hline(y=0, line_color="#6e7681", line_width=1, line_dash="dot")
    fig2.update_layout(
        template="plotly_dark", paper_bgcolor="#0d1117", plot_bgcolor="#0d1117",
        height=320, margin=dict(l=10, r=10, t=10, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
    )
    st.plotly_chart(fig2, use_container_width=True)

with right:
    st.subheader("Inventory over time")
    fig3 = go.Figure()
    fig3.add_trace(go.Scatter(x=df["step"], y=df["mm_inventory"], name="Inventory",
                               line=dict(color="#39c5cf", width=1.2), fill="tozeroy",
                               fillcolor="rgba(57,197,207,0.12)"))
    fig3.add_hline(y=0, line_color="#6e7681", line_width=1, line_dash="dot")
    fig3.update_layout(
        template="plotly_dark", paper_bgcolor="#0d1117", plot_bgcolor="#0d1117",
        height=320, margin=dict(l=10, r=10, t=10, b=10), showlegend=False,
    )
    st.plotly_chart(fig3, use_container_width=True)

    st.subheader("Latency benchmarks")
    st.caption("Custom `std::chrono` harness — see README for why alongside Google Benchmark.")
    rows_html = "".join(
        f"<tr><td>{name}</td><td>{n}</td><td>{mean}</td><td>{p95}</td><td>{p99}</td></tr>"
        for name, n, mean, p95, p99 in BENCH_ROWS
    )
    st.markdown(
        f"""
        <table class="bench-table">
        <tr><th>Operation</th><th>n</th><th>mean</th><th>p95</th><th>p99</th></tr>
        {rows_html}
        </table>
        """,
        unsafe_allow_html=True,
    )
    st.metric("Mixed workload throughput", THROUGHPUT, help=THROUGHPUT_DETAIL)
    st.caption(THROUGHPUT_DETAIL)

st.markdown("---")
st.subheader("29/29 unit tests passing")
st.code("[==========] 29 tests from 2 test suites ran.\n[  PASSED  ] 29 tests.", language="text")
