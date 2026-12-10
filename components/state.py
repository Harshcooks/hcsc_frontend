"""Session-state helpers: navigation, wizard state and persistent form inputs.

Streamlit forgets a widget's value once it is not rendered (e.g. after navigating to
another page). Inputs whose key starts with ``p_`` are re-assigned on every run so the
wizard and API forms keep their values while the user moves around the app.
"""
from __future__ import annotations

import streamlit as st

PAGES = ["Dashboard", "Integrations", "New Integration", "API Configuration", "Settings"]
PAGE_ICONS = {
    "Dashboard": ":material/space_dashboard:",
    "Integrations": ":material/hub:",
    "New Integration": ":material/add_circle:",
    "API Configuration": ":material/api:",
    "Settings": ":material/settings:",
}

FORM_DEFAULTS = {
    # Wizard: integration details
    "p_wiz_kind": "file",
    "p_wiz_file_type": "Excel Upload",
    "p_wiz_name": "",
    "p_wiz_broker": "",
    "p_wiz_desc": "",
}


def api_defaults(prefix: str) -> dict:
    return {
        f"p_{prefix}_name": "",
        f"p_{prefix}_broker": "",
        f"p_{prefix}_url": "",
        f"p_{prefix}_method": "GET",
        f"p_{prefix}_auth": "No Authentication",
        f"p_{prefix}_api_key_header": "X-API-Key",
        f"p_{prefix}_api_key": "",
        f"p_{prefix}_bearer": "",
        f"p_{prefix}_basic_user": "",
        f"p_{prefix}_basic_pwd": "",
        f"p_{prefix}_headers": "Accept: application/json",
        f"p_{prefix}_params": "",
        f"p_{prefix}_body": "",
    }


def empty_wizard() -> dict:
    return {
        "step": 1,
        "completed": set(),
        "meta": {},
        "api_config": None,
        "df": None,
        "file_name": None,
        "file_sig": None,
        "source_format": None,
        "suggestions": {},
        "mapping": {},
        "methods": {},
        "map_ver": 0,
        "validation": None,
        "validated_mapping": None,
        "activated": None,
        "preset": None,
        "load_error": None,
    }


def init_state() -> None:
    ss = st.session_state
    ss.setdefault("page", "Dashboard")
    ss.setdefault("wiz", empty_wizard())
    ss.setdefault("api_result", None)
    defaults = {**FORM_DEFAULTS, **api_defaults("wiz_api"), **api_defaults("api")}
    for key, value in defaults.items():
        ss.setdefault(key, value)
    # Keep persistent inputs alive across page switches.
    for key in [k for k in ss.keys() if isinstance(k, str) and k.startswith("p_")]:
        ss[key] = ss[key]


def go(page: str) -> None:
    st.session_state.page = page


def reset_wizard(page: str | None = "New Integration") -> None:
    """Start a fresh integration (used as a button callback)."""
    ss = st.session_state
    ss.wiz = empty_wizard()
    for key, value in {**FORM_DEFAULTS, **api_defaults("wiz_api")}.items():
        ss[key] = value
    if page:
        ss.page = page
