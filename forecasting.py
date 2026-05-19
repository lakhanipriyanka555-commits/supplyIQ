"""
forecasting.py
--------------
Pure forecasting logic — no Streamlit or Supabase imports.
All functions are stateless and unit-testable.
"""

import numpy as np
import pandas as pd
from datetime import datetime, timedelta


# ── Exponential Smoothing with Drift ─────────────────────────────────────────

def exponential_smoothing(series: pd.Series, alpha: float = 0.30) -> list[float]:
    """
    Single exponential smoothing.  Returns the full smoothed series
    (same length as input) for plotting plus one-step-ahead tracking.
    """
    smoothed = [float(series.iloc[0])]
    for val in series.iloc[1:]:
        smoothed.append(alpha * float(val) + (1 - alpha) * smoothed[-1])
    return smoothed


def forecast_demand(
    series: pd.Series,
    periods: int = 14,
    alpha: float = 0.30,
) -> list[float]:
    """
    Forecast `periods` future values using exponential smoothing + linear drift.

    Parameters
    ----------
    series  : historical daily sales (sorted ascending, no gaps)
    periods : number of days to forecast
    alpha   : smoothing factor (0 < α < 1)

    Returns
    -------
    list of float — forecasted daily demand for each future day
    """
    smoothed = exponential_smoothing(series, alpha)
    last_smooth = smoothed[-1]

    # Drift from the last 30 days (or all available data)
    window = series.tail(min(30, len(series)))
    drift = (float(window.iloc[-1]) - float(window.iloc[0])) / max(len(window) - 1, 1)

    return [max(0.0, last_smooth + drift * i) for i in range(1, periods + 1)]


# ── KPI Calculations ──────────────────────────────────────────────────────────

def compute_kpis(
    current_stock: int,
    safety_stock: int,
    lead_time_days: int,
    forecast: list[float],
) -> dict:
    """
    Derive all KPIs from inventory parameters and the demand forecast.

    Returns
    -------
    dict with keys:
        avg_daily_demand   float
        days_until_safety  float   (days until stock hits safety_stock)
        stockout_date      date | None
        reorder_qty        int
        status             str   ('critical' | 'warning' | 'healthy')
    """
    avg_daily = float(np.mean(forecast)) if forecast else 0.0

    if avg_daily > 0:
        usable_stock = max(0, current_stock - safety_stock)
        days_until_safety = usable_stock / avg_daily
        stockout_date = datetime.now().date() + timedelta(days=int(days_until_safety))
    else:
        days_until_safety = 9999.0
        stockout_date = None

    # Reorder qty = cover lead time + replenish to safety stock
    reorder_qty = max(0, int(avg_daily * lead_time_days + safety_stock - current_stock))

    if current_stock <= safety_stock:
        status = "critical"
    elif days_until_safety < 21:
        status = "warning"
    else:
        status = "healthy"

    return {
        "avg_daily_demand": round(avg_daily, 1),
        "days_until_safety": round(days_until_safety, 1),
        "stockout_date": stockout_date,
        "reorder_qty": reorder_qty,
        "status": status,
    }


# ── Mock Data (used when Supabase has no rows yet) ───────────────────────────

def generate_mock_records(product_name: str, base_demand: int, noise: int) -> pd.DataFrame:
    """Generate 180 days of realistic mock sales data for a product."""
    np.random.seed(hash(product_name) % 2**32)
    end = datetime.now().date()
    start = end - timedelta(days=179)
    dates = pd.date_range(start=start, end=end, freq="D")
    n = len(dates)
    trend = np.linspace(0, base_demand * 0.15, n)
    seasonal = base_demand * 0.18 * np.sin(2 * np.pi * np.arange(n) / 30)
    rand = np.random.normal(0, noise, n)
    sales = np.maximum(0, base_demand + trend + seasonal + rand).round().astype(int)
    return pd.DataFrame({"date": dates.date, "units_sold": sales, "product_name": product_name})


MOCK_PRODUCTS = [
    {"product_name": "Wireless Headphones", "current_stock": 95,  "safety_stock": 60,  "lead_time_days": 7,  "base_demand": 18, "noise": 5},
    {"product_name": "Ergonomic Mouse",     "current_stock": 42,  "safety_stock": 90,  "lead_time_days": 5,  "base_demand": 30, "noise": 8},
    {"product_name": "USB-C Hub",           "current_stock": 310, "safety_stock": 120, "lead_time_days": 10, "base_demand": 45, "noise": 12},
]


def get_mock_data() -> tuple[list[dict], pd.DataFrame]:
    """
    Returns (products_list, sales_df) using generated mock data.
    Called when the user has no real data in Supabase yet.
    """
    all_sales = []
    products = []
    for p in MOCK_PRODUCTS:
        df = generate_mock_records(p["product_name"], p["base_demand"], p["noise"])
        all_sales.append(df)
        products.append({
            "product_name": p["product_name"],
            "current_stock": p["current_stock"],
            "safety_stock": p["safety_stock"],
            "lead_time_days": p["lead_time_days"],
        })
    return products, pd.concat(all_sales, ignore_index=True)
