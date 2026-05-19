"""
auth.py
-------
Landing page + Login/Signup UI (email/password).
Rendered when no authenticated user is found in session state.
"""

import streamlit as st
from database import sign_in, sign_up


# ── Shared CSS ────────────────────────────────────────────────────────────────

GLOBAL_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap');

html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
.stApp { background-color: #F7F9FC; color: #1A1D23; }

[data-testid="stSidebar"] {
    background: #FFFFFF;
    border-right: 1px solid #E4E9F0;
}

.stButton > button {
    width: 100%;
    background: linear-gradient(135deg, #4F7EF7 0%, #6A5ACD 100%);
    color: #FFFFFF; border: none; border-radius: 8px;
    padding: 10px 16px; font-weight: 600; font-size: 14px;
    transition: opacity 0.2s, transform 0.1s; cursor: pointer;
}
.stButton > button:hover { opacity: 0.92; transform: translateY(-1px); }
.stButton > button:active { transform: translateY(0px); }

.stTextInput > div > div > input {
    border: 1.5px solid #D1D9E6; border-radius: 8px;
    padding: 10px 12px; font-size: 14px;
    background: #FFFFFF; color: #1A1D23;
    transition: border-color 0.2s;
}
.stTextInput > div > div > input:focus {
    border-color: #4F7EF7; outline: none;
    box-shadow: 0 0 0 3px rgba(79,126,247,0.15);
}

.kpi-card {
    background: #FFFFFF; border: 1px solid #E4E9F0; border-radius: 14px;
    padding: 22px 24px; box-shadow: 0 2px 8px rgba(30,60,120,0.06);
    transition: box-shadow 0.2s;
}
.kpi-card:hover { box-shadow: 0 4px 16px rgba(30,60,120,0.10); }
.kpi-icon   { font-size: 22px; margin-bottom: 8px; }
.kpi-label  { font-size: 11px; font-weight: 600; color: #6B7280; text-transform: uppercase; letter-spacing: 1px; margin-bottom: 6px; }
.kpi-value  { font-size: 26px; font-weight: 700; color: #1A1D23; line-height: 1.2; }
.kpi-sub    { font-size: 12px; color: #9CA3AF; margin-top: 5px; }

.alert-critical { background:#FFF1F0; border-left:4px solid #DC2626; border-radius:10px; padding:14px 18px; color:#991B1B; font-weight:500; }
.alert-warning  { background:#FFFBEB; border-left:4px solid #D97706; border-radius:10px; padding:14px 18px; color:#92400E; font-weight:500; }
.alert-healthy  { background:#F0FDF4; border-left:4px solid #16A34A; border-radius:10px; padding:14px 18px; color:#166534; font-weight:500; }

.section-title {
    font-size: 15px; font-weight: 600; color: #374151;
    margin: 0 0 14px; padding-bottom: 10px;
    border-bottom: 2px solid #E4E9F0;
}

.hero-badge {
    display: inline-block;
    background: linear-gradient(135deg,#EEF2FF,#E0E7FF);
    color: #4338CA; font-size: 12px; font-weight: 600;
    padding: 4px 12px; border-radius: 20px; letter-spacing: 0.5px;
    margin-bottom: 20px;
}
.hero-title { font-size: 42px; font-weight: 800; line-height: 1.15; color: #111827; margin-bottom: 16px; }
.hero-title span { color: #4F7EF7; }
.hero-sub { font-size: 16px; color: #6B7280; line-height: 1.6; max-width: 520px; margin-bottom: 32px; }
.feature-chip {
    display: inline-flex; align-items: center; gap: 6px;
    background: #F9FAFB; border: 1px solid #E4E9F0;
    border-radius: 8px; padding: 8px 14px;
    font-size: 13px; font-weight: 500; color: #374151; margin: 4px;
}

.auth-card {
    background: #FFFFFF; border: 1px solid #E4E9F0;
    border-radius: 16px; padding: 32px 28px;
    box-shadow: 0 4px 24px rgba(30,60,120,0.08);
}
.auth-title { font-size: 20px; font-weight: 700; color: #111827; margin-bottom: 4px; }
.auth-sub   { font-size: 13px; color: #6B7280; margin-bottom: 24px; }

#MainMenu{visibility:hidden;} footer{visibility:hidden;} header{visibility:hidden;}
</style>
"""


# ── Landing Page ──────────────────────────────────────────────────────────────

def render_landing():
    st.markdown(GLOBAL_CSS, unsafe_allow_html=True)

    left, spacer, right = st.columns([1.4, 0.15, 0.85])

    with left:
        st.markdown('<br><br>', unsafe_allow_html=True)
        st.markdown('<span class="hero-badge">🚀 Production-Ready SaaS</span>', unsafe_allow_html=True)
        st.markdown("""
        <div class="hero-title">Smart Inventory.<br><span>Zero Stockouts.</span></div>
        <p class="hero-sub">
            The Dynamic Supply Chain Forecaster helps modern businesses predict demand,
            prevent stockouts, and optimize reorder cycles — powered by AI and real-time data.
        </p>""", unsafe_allow_html=True)

        features = [
            ("📦", "Real-Time Stock Tracking"), ("📈", "14-Day Demand Forecast"),
            ("🔔", "Smart Reorder Alerts"),     ("🔒", "Secure Multi-Tenant Data"),
            ("📊", "Interactive Analytics"),    ("⚡", "Instant Insights"),
        ]
        chips = "".join(f'<span class="feature-chip">{i} {l}</span>' for i, l in features)
        st.markdown(chips, unsafe_allow_html=True)
        st.markdown('<br>', unsafe_allow_html=True)
        st.markdown("<small style='color:#9CA3AF;'>✦ Trusted by supply chain teams · Secured by Supabase RLS</small>", unsafe_allow_html=True)

    with right:
        st.markdown('<br><br>', unsafe_allow_html=True)
        st.markdown('<div class="auth-card">', unsafe_allow_html=True)

        login_tab, signup_tab = st.tabs(["🔑 Sign In", "✨ Create Account"])

        with login_tab:
            _render_login_form()

        with signup_tab:
            _render_signup_form()

        st.markdown('</div>', unsafe_allow_html=True)


# ── Login Form ────────────────────────────────────────────────────────────────

def _render_login_form():
    st.markdown('<div class="auth-title">Welcome back</div><div class="auth-sub">Sign in to access your dashboard</div>', unsafe_allow_html=True)
    with st.form("login_form", clear_on_submit=False):
        email    = st.text_input("Email address", placeholder="you@company.com", key="login_email")
        password = st.text_input("Password", type="password", placeholder="••••••••", key="login_password")
        submitted = st.form_submit_button("Sign In →", use_container_width=True)

    if submitted:
        if not email or not password:
            st.error("Please fill in both fields.")
            return
        with st.spinner("Authenticating…"):
            result = sign_in(email.strip(), password)
        if result["success"]:
            st.session_state["user"]          = result["user"]
            st.session_state["session"]       = result["session"]
            st.session_state["access_token"]  = result["session"].access_token
            st.session_state["refresh_token"] = result["session"].refresh_token
            st.session_state["user_email"]    = result["user"].email
            st.success("Signed in! Loading your dashboard…")
            st.rerun()
        else:
            st.error(result["message"])


# ── Signup Form ───────────────────────────────────────────────────────────────

def _render_signup_form():
    st.markdown('<div class="auth-title">Get started free</div><div class="auth-sub">Create your account in seconds</div>', unsafe_allow_html=True)
    with st.form("signup_form", clear_on_submit=True):
        email    = st.text_input("Work email", placeholder="you@company.com", key="signup_email")
        password = st.text_input("Password", type="password", placeholder="Min 8 characters", key="signup_password")
        confirm  = st.text_input("Confirm password", type="password", placeholder="Repeat password", key="signup_confirm")
        submitted = st.form_submit_button("Create Account →", use_container_width=True)

    if submitted:
        if not email or not password or not confirm:
            st.error("All fields are required.")
            return
        if len(password) < 8:
            st.error("Password must be at least 8 characters.")
            return
        if password != confirm:
            st.error("Passwords do not match.")
            return
        with st.spinner("Creating your account…"):
            result = sign_up(email.strip(), password)
        if result["success"]:
            st.success(result["message"])
        else:
            st.error(result["message"])


# ── Session State Bootstrap ───────────────────────────────────────────────────

def init_session_state() -> None:
    defaults = {
        "user": None, "session": None,
        "access_token": None, "refresh_token": None,
        "user_email": None, "selected_product": None,
        "forecast_days": 14, "alpha": 0.30, "use_mock": False,
        "theme_toggle": False,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def is_authenticated() -> bool:
    return st.session_state.get("user") is not None
