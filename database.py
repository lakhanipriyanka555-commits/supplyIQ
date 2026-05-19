"""
database.py
-----------
All Supabase interactions live here.
Import only from this module — never call supabase directly in UI files.
"""

import streamlit as st
import pandas as pd
from supabase import create_client, Client


# ── Client Singleton ──────────────────────────────────────────────────────────

@st.cache_resource(show_spinner=False)
def get_supabase_client() -> Client:
    """
    Create and cache a Supabase client for the lifetime of the server process.
    Reads credentials from .streamlit/secrets.toml — never hardcoded.
    """
    url: str = st.secrets["supabase"]["url"]
    key: str = st.secrets["supabase"]["anon_key"]
    return create_client(url, key)


# ── Auth Wrappers ─────────────────────────────────────────────────────────────

def sign_up(email: str, password: str) -> dict:
    """
    Register a new user with Supabase Auth.
    Returns a result dict: {"success": bool, "message": str, "user": ...|None}
    """
    client = get_supabase_client()
    try:
        resp = client.auth.sign_up({"email": email, "password": password})
        if resp.user:
            return {"success": True, "message": "Account created! Check your email to confirm.", "user": resp.user}
        return {"success": False, "message": "Sign-up failed. Please try again.", "user": None}
    except Exception as e:
        return {"success": False, "message": str(e), "user": None}


def sign_in(email: str, password: str) -> dict:
    """
    Authenticate an existing user.
    On success, stores session tokens in st.session_state.
    """
    client = get_supabase_client()
    try:
        resp = client.auth.sign_in_with_password({"email": email, "password": password})
        if resp.user and resp.session:
            return {
                "success": True,
                "message": "Logged in successfully.",
                "user": resp.user,
                "session": resp.session,
            }
        return {"success": False, "message": "Invalid credentials.", "user": None, "session": None}
    except Exception as e:
        return {"success": False, "message": str(e), "user": None, "session": None}


def sign_out() -> None:
    """Sign out and clear session state."""
    try:
        client = get_supabase_client()
        client.auth.sign_out()
    except Exception:
        pass
    # Clear all auth-related session keys
    for key in ["user", "session", "access_token", "user_email"]:
        st.session_state.pop(key, None)


def restore_session(access_token: str, refresh_token: str) -> dict:
    """
    Attempt to restore a previous session from stored tokens.
    Used on page reload to keep the user logged in.
    """
    client = get_supabase_client()
    try:
        resp = client.auth.set_session(access_token, refresh_token)
        if resp.user:
            return {"success": True, "user": resp.user, "session": resp.session}
        return {"success": False}
    except Exception:
        return {"success": False}


# ── Data Fetching ─────────────────────────────────────────────────────────────

def fetch_products(user_id: str) -> list[dict]:
    """
    Fetch product/inventory config for the logged-in user.

    Expected table: inventory_records
    Columns: id, user_id, product_name, current_stock, safety_stock, lead_time_days
    Row Level Security on user_id ensures users only see their own data.
    """
    client = get_supabase_client()
    try:
        resp = (
            client.table("inventory_records")
            .select("product_name, current_stock, safety_stock, lead_time_days")
            .eq("user_id", user_id)
            .order("product_name")
            .execute()
        )
        return resp.data or []
    except Exception as e:
        st.warning(f"Could not fetch products: {e}")
        return []


def fetch_sales_history(user_id: str, product_name: str) -> pd.DataFrame:
    """
    Fetch daily sales history for a specific product.

    Expected table: sales_history
    Columns: id, user_id, product_name, date (YYYY-MM-DD), units_sold
    """
    client = get_supabase_client()
    try:
        resp = (
            client.table("sales_history")
            .select("date, units_sold")
            .eq("user_id", user_id)
            .eq("product_name", product_name)
            .order("date")
            .execute()
        )
        if not resp.data:
            return pd.DataFrame(columns=["date", "units_sold"])
        df = pd.DataFrame(resp.data)
        df["date"] = pd.to_datetime(df["date"]).dt.date
        df["units_sold"] = pd.to_numeric(df["units_sold"], errors="coerce").fillna(0)
        return df.sort_values("date").reset_index(drop=True)
    except Exception as e:
        st.warning(f"Could not fetch sales history: {e}")
        return pd.DataFrame(columns=["date", "units_sold"])


def upsert_product(user_id: str, product: dict) -> bool:
    """
    Insert or update a product row in inventory_records.
    `product` must include: product_name, current_stock, safety_stock, lead_time_days
    """
    client = get_supabase_client()
    try:
        payload = {**product, "user_id": user_id}
        client.table("inventory_records").upsert(payload, on_conflict="user_id,product_name").execute()
        return True
    except Exception as e:
        st.error(f"Failed to save product: {e}")
        return False


def delete_product(user_id: str, product_name: str) -> bool:
    """Delete a product and its sales history for the logged-in user."""
    client = get_supabase_client()
    try:
        client.table("inventory_records").delete().eq("user_id", user_id).eq("product_name", product_name).execute()
        client.table("sales_history").delete().eq("user_id", user_id).eq("product_name", product_name).execute()
        return True
    except Exception as e:
        st.error(f"Failed to delete product: {e}")
        return False


def fetch_all_sales_history(user_id: str) -> pd.DataFrame:
    """
    Fetch sales history for ALL products belonging to the user.
    Returns a DataFrame with columns: date, units_sold, product_name
    """
    client = get_supabase_client()
    try:
        resp = (
            client.table("sales_history")
            .select("date, units_sold, product_name")
            .eq("user_id", user_id)
            .order("date")
            .execute()
        )
        if not resp.data:
            return pd.DataFrame(columns=["date", "units_sold", "product_name"])
        df = pd.DataFrame(resp.data)
        df["date"] = pd.to_datetime(df["date"]).dt.date
        df["units_sold"] = pd.to_numeric(df["units_sold"], errors="coerce").fillna(0)
        return df.sort_values("date").reset_index(drop=True)
    except Exception as e:
        st.warning(f"Could not fetch sales history: {e}")
        return pd.DataFrame(columns=["date", "units_sold", "product_name"])


def bulk_insert_sales(user_id: str, df: pd.DataFrame) -> tuple[bool, str]:
    """
    Bulk upsert sales records from a cleaned DataFrame.
    df must have columns: product_name, date (str YYYY-MM-DD), units_sold (int)

    Returns (success, message)
    """
    client = get_supabase_client()
    try:
        records = []
        for _, row in df.iterrows():
            records.append({
                "user_id": user_id,
                "product_name": str(row["product_name"]).strip(),
                "date": str(row["date"]),
                "units_sold": int(row["units_sold"]),
            })
        # Batch in chunks of 500
        chunk_size = 500
        for i in range(0, len(records), chunk_size):
            chunk = records[i: i + chunk_size]
            client.table("sales_history").upsert(chunk, on_conflict="user_id,product_name,date").execute()
        return True, f"Successfully imported {len(records)} sales records."
    except Exception as e:
        return False, f"Import failed: {e}"
