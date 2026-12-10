"""NuuCare – Self-Service Integration Onboarding (HCSC POC).

Run with:  streamlit run app.py
"""
from __future__ import annotations

import streamlit as st

st.set_page_config(
    page_title="NuuCare · Integration Onboarding",
    page_icon=":material/hub:",
    layout="wide",
    initial_sidebar_state="expanded",
)

from components import api_configuration, dashboard, integration_wizard, integrations_page, settings_page  # noqa: E402
from components.state import PAGE_ICONS, PAGES, go, init_state, reset_wizard  # noqa: E402
from components.ui import inject_css  # noqa: E402
from services import mock_api  # noqa: E402
from services.sample_data import ensure_sample_files  # noqa: E402


@st.cache_resource(show_spinner=False)
def _bootstrap() -> bool:
    """Runs once per server process: sample files + local mock REST endpoint."""
    ensure_sample_files()
    return mock_api.start()


mock_ok = _bootstrap()
init_state()
inject_css()

with st.sidebar:
    st.markdown(
        """<div class="nc-brand"><div class="nc-logo">N</div><div>
        <div class="nc-brand-name">Nuu<span>Care</span></div>
        <div class="nc-brand-sub">Integration Onboarding</div></div></div>""",
        unsafe_allow_html=True,
    )
    for page in PAGES:
        # "New Integration" resumes the wizard in progress; the dashboard's
        # "Add New Integration" button starts a fresh one.
        st.button(page, key=f"nav_{page}", icon=PAGE_ICONS[page], width="stretch",
                  type="primary" if st.session_state.page == page else "secondary",
                  on_click=go, args=(page,))
    mock_color = "#2EC4B6" if mock_ok else "#E0A100"
    mock_text = "Mock broker API online" if mock_ok else "Mock broker API unavailable"
    st.markdown(
        f"""<div class="nc-side-foot">
        <div><span class="nc-dot" style="background:{mock_color}"></span>{mock_text}</div>
        <div><span class="nc-dot" style="background:#2EC4B6"></span>Config store: local JSON</div>
        <div style="margin-top:8px">HCSC Proof of Concept · v1.0</div></div>""",
        unsafe_allow_html=True,
    )

page = st.session_state.page
if page == "Dashboard":
    dashboard.render()
elif page == "Integrations":
    integrations_page.render()
elif page == "New Integration":
    integration_wizard.render()
elif page == "API Configuration":
    api_configuration.render()
elif page == "Settings":
    settings_page.render()
else:
    reset_wizard("Dashboard")
    st.rerun()
