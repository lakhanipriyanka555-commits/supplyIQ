"""
app.py — SupplyIQ entry point
"""

import streamlit as st

st.set_page_config(
    page_title="SupplyIQ — Supply Chain Forecaster",
    page_icon="📦",
    layout="wide",
    initial_sidebar_state="expanded",
)

from auth import init_session_state, is_authenticated, render_landing, GLOBAL_CSS
from dashboard import render_dashboard


def main() -> None:
    init_session_state()
    st.markdown(GLOBAL_CSS, unsafe_allow_html=True)

    if is_authenticated():
        render_dashboard()
    else:
        render_landing()


if __name__ == "__main__":
    main()
