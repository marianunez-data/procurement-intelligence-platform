"""Procurement Intelligence Platform: dashboard entry point.

    streamlit run app/streamlit_app.py
"""
import streamlit as st

st.set_page_config(page_title="Procurement Intelligence Platform", page_icon=":material/insights:", layout="wide",
                   initial_sidebar_state="expanded")

from ui import setup_page  # noqa: E402

setup_page()

pages = {
    "Overview": [
        st.Page("pages/cockpit.py", title="Executive KPI Cockpit", icon=":material/dashboard:", default=True),
    ],
    "Operations": [
        st.Page("pages/backlog.py", title="Backlog and Ageing", icon=":material/inventory_2:"),
        st.Page("pages/suppliers.py", title="Supplier Performance", icon=":material/local_shipping:"),
        st.Page("pages/spend_cash.py", title="Spend and Cash", icon=":material/payments:"),
    ],
    "Forecasting and planning": [
        st.Page("pages/forecast_arena.py", title="Forecast Arena", icon=":material/leaderboard:"),
        st.Page("pages/scenario_planner.py", title="Scenario Planner", icon=":material/tune:"),
        st.Page("pages/lead_time.py", title="Lead-Time Predictor", icon=":material/schedule:"),
    ],
    "Data": [
        st.Page("pages/sql_explorer.py", title="SQL Explorer", icon=":material/terminal:"),
        st.Page("pages/data_quality.py", title="Data Quality", icon=":material/verified:"),
    ],
    "Assistant": [
        st.Page("pages/agent.py", title="Procurement Agent", icon=":material/forum:"),
        st.Page("pages/about.py", title="About this project", icon=":material/info:"),
    ],
}
with st.sidebar:
    st.markdown("### Procurement Intelligence Platform")
    st.caption("Procure-to-pay analytics, forecasting and decision support. Fictional data.")
nav = st.navigation(pages)
nav.run()
