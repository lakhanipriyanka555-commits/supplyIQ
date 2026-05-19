# 📦 SupplyIQ — Dynamic Supply Chain & Inventory Forecaster

A production-ready **SaaS application** built with **Streamlit + Supabase** that helps businesses predict demand, prevent stockouts, and optimize reorder cycles using AI-powered forecasting.

---

## 🚀 Features

| Feature | Description |
|---------|-------------|
| 🔐 **Auth** | Secure email/password login via Supabase Auth |
| 📊 **Forecast** | 14-day exponential smoothing demand forecast |
| 🔔 **Smart Alerts** | Critical/Warning/Healthy stock status banners |
| 📧 **Email Alerts** | Automated reorder alert emails via SMTP |
| 📦 **Product Manager** | Add / edit / delete inventory products in-app |
| 📤 **CSV Upload** | Bulk-import sales history from CSV or Excel |
| 📈 **Comparison** | Multi-product demand overlay chart |
| 🌙 **Dark Mode** | Smooth one-click dark/light theme toggle |
| 🔒 **RLS Security** | Row Level Security — users see only their data |

---

## 🛠️ Tech Stack

- **Frontend:** Streamlit
- **Backend/Auth/DB:** Supabase (PostgreSQL + Auth + RLS)
- **Forecasting:** Exponential Smoothing (custom pure Python)
- **Charts:** Plotly Graph Objects
- **Data:** Pandas + NumPy

---

## 📁 Project Structure

```
├── app.py              # Entry point — routing
├── auth.py             # Landing page + login/signup
├── dashboard.py        # 4-tab authenticated dashboard
├── database.py         # All Supabase interactions
├── forecasting.py      # Pure forecasting logic
├── email_utils.py      # SMTP email alert system
├── requirements.txt    # Dependencies
└── .streamlit/
    └── secrets.toml    # ⚠️ NOT committed (see below)
```

---

## ⚙️ Setup

### 1. Clone & Install

```bash
git clone https://github.com/lakhanipriyanka555-commits/supplyIQ
cd supplyIQ
pip install -r requirements.txt
```

### 2. Configure Supabase Secrets

Create `.streamlit/secrets.toml` (never commit this):

```toml
[supabase]
url      = "https://YOUR_PROJECT_ID.supabase.co"
anon_key = "YOUR_ANON_KEY"

[app]
redirect_url = "http://localhost:8501"

# Optional — for email alerts
# [email]
# smtp_host       = "smtp.gmail.com"
# smtp_port       = 587
# sender_email    = "you@gmail.com"
# sender_password = "your_app_password"
```

### 3. Create Supabase Tables

Run in your [Supabase SQL Editor](https://supabase.com/dashboard):

```sql
CREATE TABLE inventory_records (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    product_name TEXT NOT NULL, current_stock INT DEFAULT 0,
    safety_stock INT DEFAULT 0, lead_time_days INT DEFAULT 7,
    UNIQUE (user_id, product_name)
);

CREATE TABLE sales_history (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    product_name TEXT NOT NULL, date DATE NOT NULL, units_sold INT DEFAULT 0,
    UNIQUE (user_id, product_name, date)
);

ALTER TABLE inventory_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE sales_history ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users manage own inventory" ON inventory_records FOR ALL
    USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
CREATE POLICY "Users manage own sales" ON sales_history FOR ALL
    USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
```

### 4. Run

```bash
streamlit run app.py
```

---

## 🔒 Security

- `secrets.toml` is in `.gitignore` — credentials are never committed
- Supabase Row Level Security enforces per-user data isolation
- Passwords are hashed by Supabase Auth (bcrypt)

---

*Built with ❤️ using Streamlit & Supabase*
