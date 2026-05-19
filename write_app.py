import pathlib

APP_CODE = r'''import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from datetime import datetime, timedelta

# ── Page Config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Supply Chain & Inventory Forecaster",
    page_icon="📦",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');
html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
.stApp { background-color: #F7F8FA; color: #1A1D23; }
[data-testid="stSidebar"] { background: #FFFFFF; border-right: 1px solid #E8ECF0; }
.kpi-card {
    background: #FFFFFF; border: 1px solid #E8ECF0; border-radius: 12px;
    padding: 20px 24px; box-shadow: 0 1px 4px rgba(0,0,0,0.06); margin-bottom: 4px;
}
.kpi-label { font-size: 12px; font-weight: 600; color: #6B7280; text-transform: uppercase; letter-spacing: 0.8px; margin-bottom: 6px; }
.kpi-value { font-size: 28px; font-weight: 700; color: #1A1D23; line-height: 1.2; }
.kpi-sub   { font-size: 12px; color: #9CA3AF; margin-top: 4px; }
.alert-red    { background:#FFF1F0; border-left:4px solid #E84646; border-radius:8px; padding:14px 18px; color:#B91C1C; font-weight:500; }
.alert-orange { background:#FFF8EE; border-left:4px solid #F59E0B; border-radius:8px; padding:14px 18px; color:#92400E; font-weight:500; }
.alert-green  { background:#F0FDF4; border-left:4px solid #22C55E; border-radius:8px; padding:14px 18px; color:#166534; font-weight:500; }
.section-title { font-size:16px; font-weight:600; color:#374151; margin-bottom:12px; padding-bottom:8px; border-bottom:2px solid #E8ECF0; }
#MainMenu {visibility:hidden;} footer {visibility:hidden;} header {visibility:hidden;}
</style>
""", unsafe_allow_html=True)


# ── Mock Data ─────────────────────────────────────────────────────────────────
@st.cache_data
def generate_mock_data():
    np.random.seed(42)
    end_date = datetime.now().date()
    start_date = end_date - timedelta(days=180)
    dates = pd.date_range(start=start_date, end=end_date, freq='D')
    products = {
        "Product A — Wireless Headphones": {
            "base_demand": 18, "noise": 5, "trend": 0.04,
            "current_stock": 95, "lead_time_days": 7, "safety_stock": 60,
        },
        "Product B — Ergonomic Mouse": {
            "base_demand": 30, "noise": 8, "trend": 0.02,
            "current_stock": 42, "lead_time_days": 5, "safety_stock": 90,
        },
        "Product C — USB-C Hub": {
            "base_demand": 45, "noise": 12, "trend": 0.06,
            "current_stock": 310, "lead_time_days": 10, "safety_stock": 120,
        },
    }
    data = {}
    for name, cfg in products.items():
        n = len(dates)
        trend_arr = np.linspace(0, cfg["trend"] * n, n)
        seasonal = cfg["base_demand"] * 0.2 * np.sin(2 * np.pi * np.arange(n) / 30)
        noise = np.random.normal(0, cfg["noise"], n)
        sales = np.maximum(0, cfg["base_demand"] + trend_arr + seasonal + noise).round()
        df = pd.DataFrame({"date": dates, "sales": sales})
        data[name] = {"df": df, **cfg}
    return data


# ── Exponential Smoothing Forecast ────────────────────────────────────────────
def exponential_smoothing_forecast(series: pd.Series, periods: int = 14, alpha: float = 0.3):
    smoothed = [series.iloc[0]]
    for val in series.iloc[1:]:
        smoothed.append(alpha * val + (1 - alpha) * smoothed[-1])
    last_smooth = smoothed[-1]
    recent = series.tail(30)
    drift = (recent.iloc[-1] - recent.iloc[0]) / max(len(recent) - 1, 1)
    return [max(0, last_smooth + drift * i) for i in range(1, periods + 1)]


# ── KPI Calculations ──────────────────────────────────────────────────────────
def compute_kpis(cfg, forecast):
    avg_daily = float(np.mean(forecast))
    stock = cfg["current_stock"]
    safety = cfg["safety_stock"]
    lead = cfg["lead_time_days"]
    if avg_daily > 0:
        days_until_stockout = stock / avg_daily
        stockout_date = datetime.now().date() + timedelta(days=int(days_until_stockout))
    else:
        days_until_stockout = 999
        stockout_date = None
    reorder_qty = max(0, int((avg_daily * lead) + safety - stock))
    return {
        "avg_daily": round(avg_daily, 1),
        "days_until_stockout": round(days_until_stockout, 1),
        "stockout_date": stockout_date,
        "reorder_qty": reorder_qty,
    }


# ── Forecast Chart ────────────────────────────────────────────────────────────
def build_forecast_chart(df, forecast_vals, cfg, forecast_days):
    hist_dates = df["date"].tolist()
    hist_sales = df["sales"].tolist()
    last_date = df["date"].iloc[-1]
    forecast_dates = [last_date + timedelta(days=i + 1) for i in range(forecast_days)]
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=hist_dates, y=hist_sales, mode='lines', name='Historical Sales',
        line=dict(color='#5B8DEF', width=2.5),
        hovertemplate='<b>%{x|%b %d}</b><br>Sales: %{y:.0f} units<extra></extra>',
    ))
    fig.add_trace(go.Scatter(
        x=[last_date] + forecast_dates,
        y=[hist_sales[-1]] + forecast_vals,
        mode='lines+markers', name='Forecasted Demand',
        line=dict(color='#F59E0B', width=2.5, dash='dash'),
        marker=dict(size=5, color='#F59E0B'),
        hovertemplate='<b>%{x|%b %d}</b><br>Forecast: %{y:.1f} units<extra></extra>',
    ))
    fig.add_hline(
        y=cfg["safety_stock"], line_dash="dot", line_color="#E84646", line_width=1.8,
        annotation_text=f"  Safety Stock: {cfg['safety_stock']} units",
        annotation_position="top left",
        annotation_font=dict(size=11, color="#E84646"),
    )
    fig.add_vrect(x0=last_date, x1=forecast_dates[-1], fillcolor="#FFF8EE", opacity=0.5, layer="below", line_width=0)
    fig.update_layout(
        paper_bgcolor='#FFFFFF', plot_bgcolor='#FFFFFF',
        font=dict(family='Inter', color='#374151'),
        legend=dict(orientation='h', yanchor='bottom', y=1.02, xanchor='right', x=1,
                    bgcolor='rgba(0,0,0,0)', font=dict(size=12)),
        xaxis=dict(title='', showgrid=True, gridcolor='#F1F3F5', tickfont=dict(size=11), zeroline=False),
        yaxis=dict(title='Units', showgrid=True, gridcolor='#F1F3F5', tickfont=dict(size=11), zeroline=False),
        hovermode='x unified', height=420,
        margin=dict(l=0, r=0, t=40, b=0),
    )
    return fig


# ══════════════════════════════════════════════════════════════════════════════
#  APP LAYOUT
# ══════════════════════════════════════════════════════════════════════════════
data = generate_mock_data()

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 📦 Supply Chain")
    st.markdown("### Inventory Forecaster")
    st.divider()
    selected_product = st.selectbox("Select Product", options=list(data.keys()))
    st.divider()
    st.markdown("**Forecast Settings**")
    forecast_days = st.slider("Forecast Horizon (days)", min_value=7, max_value=30, value=14)
    alpha = st.slider("Smoothing Factor (α)", min_value=0.05, max_value=0.95, value=0.30, step=0.05,
                      help="Higher α reacts faster to recent changes.")
    st.divider()
    st.markdown("<small style='color:#9CA3AF;'>Mock data · 6 months history<br>Exponential smoothing model</small>", unsafe_allow_html=True)

# ── Load Product ──────────────────────────────────────────────────────────────
cfg = data[selected_product]
df = cfg["df"]
forecast_vals = exponential_smoothing_forecast(df["sales"], periods=forecast_days, alpha=alpha)
kpis = compute_kpis(cfg, forecast_vals)

# ── Header ────────────────────────────────────────────────────────────────────
st.markdown("## 📦 Dynamic Supply Chain & Inventory Forecaster")
st.markdown(f"<span style='color:#6B7280;font-size:14px;'>Analyzing: <b>{selected_product}</b> &nbsp;·&nbsp; {datetime.now().strftime('%B %d, %Y')}</span>", unsafe_allow_html=True)
st.divider()

# ── KPI Cards ─────────────────────────────────────────────────────────────────
k1, k2, k3, k4 = st.columns(4)

with k1:
    st.markdown(f"""<div class="kpi-card">
        <div class="kpi-label">📦 Current Stock</div>
        <div class="kpi-value">{cfg['current_stock']:,}</div>
        <div class="kpi-sub">units on hand</div></div>""", unsafe_allow_html=True)

with k2:
    st.markdown(f"""<div class="kpi-card">
        <div class="kpi-label">📈 Avg Daily Demand</div>
        <div class="kpi-value">{kpis['avg_daily']}</div>
        <div class="kpi-sub">units / day (forecasted)</div></div>""", unsafe_allow_html=True)

with k3:
    d = kpis['days_until_stockout']
    stockout_str = kpis['stockout_date'].strftime('%b %d, %Y') if kpis['stockout_date'] else "No risk"
    scolor = "#E84646" if d < 14 else ("#F59E0B" if d < 30 else "#22C55E")
    st.markdown(f"""<div class="kpi-card">
        <div class="kpi-label">⚠️ Predicted Stockout</div>
        <div class="kpi-value" style="color:{scolor};font-size:22px;">{stockout_str}</div>
        <div class="kpi-sub">in ~{d:.0f} days</div></div>""", unsafe_allow_html=True)

with k4:
    rq = kpis['reorder_qty']
    rq_color = "#E84646" if rq > 0 else "#22C55E"
    rq_label = f"{rq:,} units" if rq > 0 else "Sufficient stock"
    st.markdown(f"""<div class="kpi-card">
        <div class="kpi-label">🛒 Recommended Reorder</div>
        <div class="kpi-value" style="color:{rq_color};font-size:22px;">{rq_label}</div>
        <div class="kpi-sub">to cover lead time + safety</div></div>""", unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# ── Alert ─────────────────────────────────────────────────────────────────────
stock = cfg['current_stock']
safety = cfg['safety_stock']
d_out = kpis['days_until_stockout']
if stock <= safety:
    st.markdown(f"""<div class="alert-red">🚨 <b>CRITICAL:</b> Current stock ({stock} units) is AT or BELOW safety stock ({safety} units). Immediate reorder of <b>{kpis['reorder_qty']} units</b> recommended!</div>""", unsafe_allow_html=True)
elif d_out < 21:
    st.markdown(f"""<div class="alert-orange">⚠️ <b>WARNING:</b> Stock projected to hit safety levels in <b>{d_out:.0f} days</b>. Consider placing a reorder of <b>{kpis['reorder_qty']} units</b> soon.</div>""", unsafe_allow_html=True)
else:
    st.markdown(f"""<div class="alert-green">✅ <b>HEALTHY:</b> Stock levels are comfortable. Stockout not expected for <b>{d_out:.0f} days</b>. No immediate action required.</div>""", unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# ── Main Chart ────────────────────────────────────────────────────────────────
st.markdown('<div class="section-title">📊 Demand Forecast Chart</div>', unsafe_allow_html=True)
fig = build_forecast_chart(df, forecast_vals, cfg, forecast_days)
st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

st.divider()

# ── Bottom Row ────────────────────────────────────────────────────────────────
col_left, col_right = st.columns([1, 1])

with col_left:
    st.markdown('<div class="section-title">📋 Product Inventory Summary</div>', unsafe_allow_html=True)
    summary_data = {
        "Metric": ["Current Stock","Safety Stock","Lead Time","Avg Daily (hist. 30d)","Avg Daily (forecast)","Forecast Horizon","Smoothing α"],
        "Value": [
            f"{cfg['current_stock']} units", f"{cfg['safety_stock']} units",
            f"{cfg['lead_time_days']} days", f"{df['sales'].tail(30).mean():.1f} units/day",
            f"{kpis['avg_daily']} units/day", f"{forecast_days} days", f"{alpha}",
        ],
    }
    st.dataframe(pd.DataFrame(summary_data), use_container_width=True, hide_index=True)

with col_right:
    st.markdown('<div class="section-title">🔢 Recent Sales (Last 14 Days)</div>', unsafe_allow_html=True)
    recent = df.tail(14)[["date", "sales"]].copy()
    recent["date"] = recent["date"].dt.strftime("%b %d, %Y")
    recent.columns = ["Date", "Units Sold"]
    recent = recent.iloc[::-1].reset_index(drop=True)
    st.dataframe(recent, use_container_width=True, hide_index=True, height=340)

st.divider()
st.markdown("<center><small style='color:#9CA3AF;'>Dynamic Supply Chain & Inventory Forecaster · Powered by Streamlit & Plotly · Mock Data</small></center>", unsafe_allow_html=True)
'''

target = pathlib.Path(r'c:\Users\LENOVO\OneDrive\Desktop\dynamic supply chain and inventory forecasting\app.py')
target.write_text(APP_CODE, encoding='utf-8')
print(f"Written: {target} ({target.stat().st_size} bytes)")
