"""
dashboard.py — 4-tab authenticated dashboard
Tabs: Overview | Manage Products | Upload Data | Compare Products
"""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from datetime import timedelta

from database import (
    fetch_products, fetch_sales_history, fetch_all_sales_history,
    upsert_product, delete_product, bulk_insert_sales, sign_out,
)
from forecasting import forecast_demand, compute_kpis, get_mock_data
from email_utils import send_reorder_alert, email_configured


# ── Theme CSS ─────────────────────────────────────────────────────────────────

DARK_CSS = """
<style>
* { transition: background-color 0.25s ease, color 0.2s ease, border-color 0.2s ease !important; }
.stApp { background-color: #0E1117 !important; color: #E8EAED !important; }
[data-testid="stSidebar"] { background-color: #1C1E26 !important; border-right: 1px solid #2D3748 !important; }
[data-testid="stSidebar"] * { color: #E8EAED !important; }
.stApp h1,.stApp h2,.stApp h3,.stApp p,.stApp label,.stApp div { color: #E8EAED !important; }
.stTabs [data-baseweb="tab-list"] { background-color: #1C1E26 !important; }
.stTabs [data-baseweb="tab"] { color: #9CA3AF !important; }
.stTabs [aria-selected="true"] { color: #60A5FA !important; border-bottom-color: #60A5FA !important; }
.kpi-card { background: #1C1E26 !important; border-color: #2D3748 !important; box-shadow: 0 2px 12px rgba(0,0,0,0.4) !important; }
.kpi-label { color: #9CA3AF !important; }
.kpi-value { color: #F9FAFB !important; }
.kpi-sub   { color: #6B7280 !important; }
.section-title { color: #D1D5DB !important; border-bottom-color: #2D3748 !important; }
.stTextInput > div > div > input { background: #262730 !important; border-color: #374151 !important; color: #E8EAED !important; }
.stNumberInput > div > div > input { background: #262730 !important; border-color: #374151 !important; color: #E8EAED !important; }
[data-testid="stDataFrame"] { background: #1C1E26 !important; }
.stButton > button { background: linear-gradient(135deg,#3B5BDB,#7950F2) !important; }
.stSelectbox > div > div { background: #262730 !important; border-color: #374151 !important; color: #E8EAED !important; }
div[data-testid="metric-container"] { background: #1C1E26 !important; }
.alert-critical { background:#2D1515 !important; border-left-color:#EF4444 !important; color:#FCA5A5 !important; }
.alert-warning  { background:#2D2010 !important; border-left-color:#F59E0B !important; color:#FCD34D !important; }
.alert-healthy  { background:#0F2D1A !important; border-left-color:#10B981 !important; color:#6EE7B7 !important; }
</style>
"""

LIGHT_CSS = "<style>* { transition: background-color 0.25s ease, color 0.2s ease !important; }</style>"


def inject_theme_css() -> bool:
    """Inject dark or light CSS. Returns True if dark mode is active."""
    dark = st.session_state.get("theme_toggle", False)
    st.markdown(DARK_CSS if dark else LIGHT_CSS, unsafe_allow_html=True)
    return dark


# ── Sidebar ───────────────────────────────────────────────────────────────────

def render_sidebar(products: list[dict]) -> dict:
    with st.sidebar:
        st.markdown("""
        <div style='padding:10px 0 6px;'>
            <span style='font-size:22px;'>📦</span>
            <span style='font-weight:700;font-size:16px;color:#111827;margin-left:8px;'>SupplyIQ</span>
        </div>
        <div style='font-size:11px;color:#9CA3AF;margin-bottom:8px;letter-spacing:0.5px;'>SUPPLY CHAIN FORECASTER</div>
        """, unsafe_allow_html=True)
        st.divider()

        email = st.session_state.get("user_email", "User")
        st.markdown(f"""
        <div style='background:#F3F4F6;border-radius:10px;padding:10px 12px;margin-bottom:12px;'>
            <div style='font-size:11px;color:#6B7280;'>Logged in as</div>
            <div style='font-weight:600;font-size:13px;color:#111827;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;'>{email}</div>
        </div>""", unsafe_allow_html=True)

        product_names = [p["product_name"] for p in products]
        if st.session_state.get("selected_product") not in product_names:
            st.session_state["selected_product"] = product_names[0] if product_names else None

        selected_name = st.selectbox("📦 Product", options=product_names,
            index=product_names.index(st.session_state["selected_product"])
            if st.session_state["selected_product"] in product_names else 0)
        st.session_state["selected_product"] = selected_name

        st.divider()
        st.markdown("**⚙️ Forecast Settings**")
        st.session_state["forecast_days"] = st.slider("Horizon (days)", 7, 30, st.session_state["forecast_days"])
        st.session_state["alpha"] = st.slider("Smoothing α", 0.05, 0.95, st.session_state["alpha"], 0.05,
            help="Higher α = reacts faster to recent demand.")

        if st.session_state.get("use_mock"):
            st.info("🔮 Demo mode: using mock data.")

        st.divider()
        # ── Dark Mode Toggle ──────────────────────────────────────────────────
        st.toggle("🌙 Dark Mode", key="theme_toggle")
        st.divider()
        if st.button("🚪 Sign Out"):
            sign_out()
            st.rerun()

        st.markdown("<center><small style='color:#D1D5DB;'>SupplyIQ v2.0</small></center>", unsafe_allow_html=True)

    return next((p for p in products if p["product_name"] == selected_name), products[0])


# ── KPI Cards ─────────────────────────────────────────────────────────────────

def render_kpi_row(product, kpis):
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(f"""<div class="kpi-card"><div class="kpi-icon">📦</div>
            <div class="kpi-label">Current Stock</div>
            <div class="kpi-value">{product['current_stock']:,}</div>
            <div class="kpi-sub">units on hand</div></div>""", unsafe_allow_html=True)
    with c2:
        st.markdown(f"""<div class="kpi-card"><div class="kpi-icon">📈</div>
            <div class="kpi-label">Avg Daily Demand</div>
            <div class="kpi-value">{kpis['avg_daily_demand']}</div>
            <div class="kpi-sub">units / day (forecast)</div></div>""", unsafe_allow_html=True)
    with c3:
        d = kpis["days_until_safety"]
        sd = kpis["stockout_date"]
        sd_str = sd.strftime("%b %d, %Y") if sd else "N/A"
        color = {"critical":"#DC2626","warning":"#D97706","healthy":"#16A34A"}[kpis["status"]]
        st.markdown(f"""<div class="kpi-card"><div class="kpi-icon">⚠️</div>
            <div class="kpi-label">Safety Level Date</div>
            <div class="kpi-value" style="color:{color};font-size:20px;">{sd_str}</div>
            <div class="kpi-sub">in ~{d:.0f} days</div></div>""", unsafe_allow_html=True)
    with c4:
        rq = kpis["reorder_qty"]
        rc = "#DC2626" if rq > 0 else "#16A34A"
        rl = f"{rq:,} units" if rq > 0 else "Sufficient"
        st.markdown(f"""<div class="kpi-card"><div class="kpi-icon">🛒</div>
            <div class="kpi-label">Recommended Reorder</div>
            <div class="kpi-value" style="color:{rc};font-size:20px;">{rl}</div>
            <div class="kpi-sub">covers lead time + safety</div></div>""", unsafe_allow_html=True)


# ── Alert Banner ──────────────────────────────────────────────────────────────

def render_alert(product, kpis):
    stock, safety = product["current_stock"], product["safety_stock"]
    d, rq, status = kpis["days_until_safety"], kpis["reorder_qty"], kpis["status"]
    if status == "critical":
        st.markdown(f"""<div class="alert-critical">🚨 <b>CRITICAL:</b> Stock ({stock:,}) is at/below safety level ({safety:,}). Reorder <b>{rq:,} units</b> immediately.</div>""", unsafe_allow_html=True)
    elif status == "warning":
        st.markdown(f"""<div class="alert-warning">⚠️ <b>WARNING:</b> Safety level in <b>{d:.0f} days</b> ({kpis['stockout_date'].strftime('%b %d')}). Reorder <b>{rq:,} units</b> soon.</div>""", unsafe_allow_html=True)
    else:
        st.markdown(f"""<div class="alert-healthy">✅ <b>HEALTHY:</b> No action needed. Safety level not expected for <b>{d:.0f} days</b>.</div>""", unsafe_allow_html=True)

    # Email alert button (only for critical/warning)
    if status in ("critical", "warning") and email_configured():
        st.markdown("<br>", unsafe_allow_html=True)
        user_email = st.session_state.get("user_email", "")
        col_e, col_b = st.columns([3, 1])
        with col_e:
            alert_email = st.text_input("Send alert to:", value=user_email, key="alert_email_input", label_visibility="collapsed")
        with col_b:
            if st.button("📧 Send Alert", key="send_alert_btn"):
                ok, msg = send_reorder_alert(
                    alert_email, product["product_name"], stock, safety,
                    rq, kpis["stockout_date"], status,
                )
                if ok:
                    st.success(msg)
                else:
                    st.error(msg)


# ── Forecast Chart ────────────────────────────────────────────────────────────

def render_forecast_chart(sales_df, forecast_vals, product, forecast_days, dark_mode=False):
    st.markdown('<div class="section-title">📊 Demand Forecast</div>', unsafe_allow_html=True)
    if sales_df.empty:
        st.info("No sales history yet. Upload data or seed your Supabase table.")
        return

    hist_dates = pd.to_datetime(sales_df["date"])
    hist_sales = sales_df["units_sold"].tolist()
    last_date = hist_dates.iloc[-1]
    fcast_dates = [last_date + timedelta(days=i+1) for i in range(forecast_days)]

    bg   = "#161B27" if dark_mode else "#FFFFFF"
    grid = "#2D3748"  if dark_mode else "#F1F5F9"
    font_color = "#E8EAED" if dark_mode else "#374151"
    vrect_color = "#2D2A1A" if dark_mode else "#FFFBEB"

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=hist_dates, y=hist_sales, mode="lines", name="Historical Sales",
        line=dict(color="#60A5FA" if dark_mode else "#4F7EF7", width=2.5),
        hovertemplate="<b>%{x|%b %d}</b><br>Sales: %{y:.0f}<extra></extra>"))
    fig.add_trace(go.Scatter(x=[last_date]+fcast_dates, y=[hist_sales[-1]]+forecast_vals,
        mode="lines+markers", name="Forecast",
        line=dict(color="#FCD34D" if dark_mode else "#F59E0B", width=2.5, dash="dash"),
        marker=dict(size=5, color="#FCD34D" if dark_mode else "#F59E0B"),
        hovertemplate="<b>%{x|%b %d}</b><br>Forecast: %{y:.1f}<extra></extra>"))
    fig.add_hline(y=product["safety_stock"], line_dash="dot", line_color="#F87171", line_width=1.8,
        annotation_text=f"  Safety: {product['safety_stock']}", annotation_position="top left",
        annotation_font=dict(size=11, color="#F87171"))
    if fcast_dates:
        fig.add_vrect(x0=last_date, x1=fcast_dates[-1], fillcolor=vrect_color, opacity=0.6, layer="below", line_width=0)
    fig.update_layout(
        paper_bgcolor=bg, plot_bgcolor=bg,
        font=dict(family="Inter", color=font_color),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1, bgcolor="rgba(0,0,0,0)"),
        xaxis=dict(showgrid=True, gridcolor=grid, zeroline=False, color=font_color),
        yaxis=dict(title="Units", showgrid=True, gridcolor=grid, zeroline=False, color=font_color),
        hovermode="x unified", height=400, margin=dict(l=0, r=0, t=40, b=0),
    )
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


# ── Bottom Tables ─────────────────────────────────────────────────────────────

def render_bottom_row(product, kpis, sales_df):
    col_l, col_r = st.columns(2)
    with col_l:
        st.markdown('<div class="section-title">📋 Inventory Summary</div>', unsafe_allow_html=True)
        st.dataframe(pd.DataFrame({
            "Metric": ["Current Stock","Safety Stock","Lead Time","30d Avg Sales","Forecast Avg","Status"],
            "Value": [
                f"{product['current_stock']:,} units", f"{product['safety_stock']:,} units",
                f"{product['lead_time_days']} days",
                f"{sales_df['units_sold'].tail(30).mean():.1f}/day" if not sales_df.empty else "—",
                f"{kpis['avg_daily_demand']} units/day", kpis["status"].upper(),
            ],
        }), use_container_width=True, hide_index=True)
    with col_r:
        st.markdown('<div class="section-title">🔢 Recent Sales (Last 14 Days)</div>', unsafe_allow_html=True)
        if not sales_df.empty:
            recent = sales_df.tail(14)[["date","units_sold"]].copy().iloc[::-1].reset_index(drop=True)
            recent.columns = ["Date","Units Sold"]
            st.dataframe(recent, use_container_width=True, hide_index=True, height=320)
        else:
            st.info("No sales data yet.")


# ── TAB 2: Manage Products ────────────────────────────────────────────────────

def render_product_manager(user_id, products):
    st.markdown('<div class="section-title">➕ Add / Update Product</div>', unsafe_allow_html=True)
    with st.form("add_product_form"):
        col1, col2 = st.columns(2)
        with col1:
            pname = st.text_input("Product Name *", placeholder="e.g. Wireless Headphones")
            stock = st.number_input("Current Stock (units)", min_value=0, value=100)
        with col2:
            safety = st.number_input("Safety Stock (units)", min_value=0, value=50)
            lead = st.number_input("Lead Time (days)", min_value=1, value=7)
        submitted = st.form_submit_button("💾 Save Product", use_container_width=True)

    if submitted:
        if not pname.strip():
            st.error("Product name is required.")
        else:
            ok = upsert_product(user_id, {
                "product_name": pname.strip(),
                "current_stock": stock,
                "safety_stock": safety,
                "lead_time_days": lead,
            })
            if ok:
                st.success(f"✅ '{pname}' saved successfully!")
                st.cache_data.clear()
                st.rerun()

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown('<div class="section-title">📋 Your Products</div>', unsafe_allow_html=True)

    if not products:
        st.info("No products yet. Add one above.")
        return

    for p in products:
        col_name, col_stock, col_safety, col_lead, col_del = st.columns([2.5, 1, 1, 1, 0.7])
        with col_name:
            st.markdown(f"**{p['product_name']}**")
        with col_stock:
            st.markdown(f"Stock: `{p['current_stock']}`")
        with col_safety:
            st.markdown(f"Safety: `{p['safety_stock']}`")
        with col_lead:
            st.markdown(f"Lead: `{p['lead_time_days']}d`")
        with col_del:
            if st.button("🗑️", key=f"del_{p['product_name']}", help=f"Delete {p['product_name']}"):
                if delete_product(user_id, p["product_name"]):
                    st.success(f"Deleted '{p['product_name']}'")
                    st.cache_data.clear()
                    st.rerun()
        st.divider()


# ── TAB 3: CSV Upload ─────────────────────────────────────────────────────────

def render_csv_upload(user_id, existing_products):
    st.markdown('<div class="section-title">📤 Upload Sales History (CSV / Excel)</div>', unsafe_allow_html=True)

    # Template download
    template_df = pd.DataFrame({
        "product_name": ["Wireless Headphones", "Wireless Headphones"],
        "date": ["2024-01-01", "2024-01-02"],
        "units_sold": [15, 22],
    })
    st.markdown("**Required columns:** `product_name` · `date` (YYYY-MM-DD) · `units_sold`")
    st.download_button("⬇️ Download Template CSV", template_df.to_csv(index=False),
        "sales_template.csv", "text/csv", key="dl_template")

    st.markdown("<br>", unsafe_allow_html=True)
    uploaded = st.file_uploader("Drop your CSV or Excel file here", type=["csv", "xlsx", "xls"], key="csv_uploader")

    if uploaded is None:
        return

    try:
        if uploaded.name.endswith(".csv"):
            df = pd.read_csv(uploaded)
        else:
            df = pd.read_excel(uploaded)
    except Exception as e:
        st.error(f"Could not read file: {e}")
        return

    # Validate columns
    required = {"product_name", "date", "units_sold"}
    if not required.issubset(set(df.columns)):
        st.error(f"Missing columns. Found: {list(df.columns)}. Need: {list(required)}")
        return

    df = df[["product_name", "date", "units_sold"]].copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    df["units_sold"] = pd.to_numeric(df["units_sold"], errors="coerce").fillna(0).astype(int)
    df = df.dropna(subset=["date"])

    if df.empty:
        st.error("No valid rows found after cleaning.")
        return

    st.markdown(f"**Preview** — {len(df):,} rows · {df['product_name'].nunique()} products")
    st.dataframe(df.head(20), use_container_width=True, hide_index=True)

    # Warn if product doesn't exist in inventory_records
    new_products = set(df["product_name"].unique()) - {p["product_name"] for p in existing_products}
    if new_products:
        st.warning(f"⚠️ These products aren't in your inventory yet: {', '.join(new_products)}. "
                   "Add them in the **Manage Products** tab first, or they'll be imported as sales-only.")

    if st.button("✅ Import All Records", use_container_width=True, key="import_btn"):
        with st.spinner(f"Importing {len(df):,} records…"):
            ok, msg = bulk_insert_sales(user_id, df)
        if ok:
            st.success(f"🎉 {msg}")
            st.cache_data.clear()
        else:
            st.error(msg)


# ── TAB 4: Multi-Product Comparison ──────────────────────────────────────────

def render_comparison_chart(products, all_sales_df, use_mock, mock_sales_all, forecast_days, alpha, dark_mode=False):
    st.markdown('<div class="section-title">📈 Multi-Product Demand Comparison</div>', unsafe_allow_html=True)

    if not products:
        st.info("No products found.")
        return

    COLORS_LIGHT = ["#4F7EF7","#F59E0B","#10B981","#EF4444","#8B5CF6","#F97316","#06B6D4","#84CC16"]
    COLORS_DARK  = ["#60A5FA","#FCD34D","#34D399","#F87171","#A78BFA","#FB923C","#22D3EE","#A3E635"]
    COLORS = COLORS_DARK if dark_mode else COLORS_LIGHT

    bg   = "#161B27" if dark_mode else "#FFFFFF"
    grid = "#2D3748"  if dark_mode else "#F1F5F9"
    font_color = "#E8EAED" if dark_mode else "#374151"

    fig = go.Figure()

    for idx, product in enumerate(products):
        color = COLORS[idx % len(COLORS)]
        pname = product["product_name"]

        if use_mock and mock_sales_all is not None:
            pdf = mock_sales_all[mock_sales_all["product_name"] == pname][["date","units_sold"]].copy()
        elif not all_sales_df.empty:
            pdf = all_sales_df[all_sales_df["product_name"] == pname][["date","units_sold"]].copy()
        else:
            continue

        if pdf.empty:
            continue

        pdf = pdf.sort_values("date").reset_index(drop=True)
        hist_dates = pd.to_datetime(pdf["date"])
        hist_sales = pdf["units_sold"].tolist()
        last_date = hist_dates.iloc[-1]

        fcast_vals = forecast_demand(pdf["units_sold"], periods=forecast_days, alpha=alpha)
        fcast_dates = [last_date + timedelta(days=i+1) for i in range(forecast_days)]

        # Historical
        fig.add_trace(go.Scatter(
            x=hist_dates, y=hist_sales, mode="lines", name=f"{pname} (hist.)",
            line=dict(color=color, width=2),
            hovertemplate=f"<b>{pname}</b><br>%{{x|%b %d}}: %{{y:.0f}} units<extra></extra>",
        ))
        # Forecast
        fig.add_trace(go.Scatter(
            x=[last_date]+fcast_dates, y=[hist_sales[-1]]+fcast_vals,
            mode="lines", name=f"{pname} (forecast)",
            line=dict(color=color, width=2, dash="dash"),
            hovertemplate=f"<b>{pname} forecast</b><br>%{{x|%b %d}}: %{{y:.1f}} units<extra></extra>",
        ))

    if not fig.data:
        st.info("No sales data available for comparison. Upload data first.")
        return

    fig.update_layout(
        paper_bgcolor=bg, plot_bgcolor=bg,
        font=dict(family="Inter", color=font_color),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1,
                    bgcolor="rgba(0,0,0,0)", font=dict(size=11)),
        xaxis=dict(showgrid=True, gridcolor=grid, zeroline=False, color=font_color),
        yaxis=dict(title="Units Sold", showgrid=True, gridcolor=grid, zeroline=False, color=font_color),
        hovermode="x unified", height=460,
        margin=dict(l=0, r=0, t=50, b=0),
    )
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    # Summary table
    st.markdown('<div class="section-title">📊 Forecast Summary (All Products)</div>', unsafe_allow_html=True)
    rows = []
    for product in products:
        pname = product["product_name"]
        if use_mock and mock_sales_all is not None:
            pdf = mock_sales_all[mock_sales_all["product_name"] == pname][["date","units_sold"]].copy()
        elif not all_sales_df.empty:
            pdf = all_sales_df[all_sales_df["product_name"] == pname][["date","units_sold"]].copy()
        else:
            continue
        if pdf.empty:
            continue
        fcast = forecast_demand(pdf["units_sold"], periods=forecast_days, alpha=alpha)
        kpis = compute_kpis(product["current_stock"], product["safety_stock"], product["lead_time_days"], fcast)
        rows.append({
            "Product": pname,
            "Stock": product["current_stock"],
            "Avg Demand/Day": kpis["avg_daily_demand"],
            "Safety Date": kpis["stockout_date"].strftime("%b %d, %Y") if kpis["stockout_date"] else "—",
            "Reorder Qty": kpis["reorder_qty"],
            "Status": kpis["status"].upper(),
        })
    if rows:
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)


# ── Main Dashboard Entry Point ────────────────────────────────────────────────

def render_dashboard():
    user = st.session_state["user"]
    user_id = user.id

    with st.spinner("Loading inventory…"):
        products = fetch_products(user_id)

    if not products:
        st.session_state["use_mock"] = True
        mock_products, mock_sales_all = get_mock_data()
        products = mock_products
    else:
        st.session_state["use_mock"] = False
        mock_sales_all = None

    product = render_sidebar(products)

    # Inject theme CSS AFTER sidebar renders (toggle is set by now)
    dark_mode = inject_theme_css()

    forecast_days = st.session_state["forecast_days"]
    alpha = st.session_state["alpha"]
    use_mock = st.session_state["use_mock"]

    header_color = "#F9FAFB" if dark_mode else "#111827"
    sub_color    = "#9CA3AF" if dark_mode else "#6B7280"

    # Page header
    st.markdown(
        f"<h2 style='margin-bottom:2px;color:{header_color};'>📦 SupplyIQ Dashboard</h2>"
        f"<span style='color:{sub_color};font-size:14px;'>{st.session_state.get('user_email','')}</span>",
        unsafe_allow_html=True,
    )
    st.divider()

    # 4 Tabs
    tab1, tab2, tab3, tab4 = st.tabs(["📊 Overview", "📦 Manage Products", "📤 Upload Data", "📈 Compare"])

    # ── Tab 1: Overview ───────────────────────────────────────────────────────
    with tab1:
        if use_mock:
            pdf = mock_sales_all[mock_sales_all["product_name"] == product["product_name"]]
            sales_df = pdf[["date","units_sold"]].reset_index(drop=True)
        else:
            with st.spinner("Fetching sales…"):
                sales_df = fetch_sales_history(user_id, product["product_name"])

        fcast = forecast_demand(sales_df["units_sold"], periods=forecast_days, alpha=alpha) if not sales_df.empty else [0.0]*forecast_days
        kpis = compute_kpis(product["current_stock"], product["safety_stock"], product["lead_time_days"], fcast)

        render_kpi_row(product, kpis)
        st.markdown("<br>", unsafe_allow_html=True)
        render_alert(product, kpis)
        st.markdown("<br>", unsafe_allow_html=True)
        render_forecast_chart(sales_df, fcast, product, forecast_days, dark_mode=dark_mode)
        st.divider()
        render_bottom_row(product, kpis, sales_df)

    # ── Tab 2: Manage Products ────────────────────────────────────────────────
    with tab2:
        render_product_manager(user_id, products)

    # ── Tab 3: Upload Data ────────────────────────────────────────────────────
    with tab3:
        render_csv_upload(user_id, products)

    # ── Tab 4: Compare ────────────────────────────────────────────────────────
    with tab4:
        if use_mock:
            all_sales = mock_sales_all
        else:
            with st.spinner("Fetching all product data…"):
                all_sales = fetch_all_sales_history(user_id)
        render_comparison_chart(products, all_sales, use_mock, mock_sales_all, forecast_days, alpha, dark_mode=dark_mode)

    st.divider()
    st.markdown("<center><small style='color:#D1D5DB;'>SupplyIQ v2.0 · Secured by Supabase RLS</small></center>", unsafe_allow_html=True)
