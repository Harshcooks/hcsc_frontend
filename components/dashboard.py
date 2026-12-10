"""Landing dashboard: KPIs, quick actions, saved integrations and the unified schema view."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from components.state import go, reset_wizard
from components.ui import NAVY, TEAL, badge, esc, html_table, kpi_row, page_header, section, status_badge
from services import integration_manager as im
from services.field_mapper import STANDARD_FIELDS
from utils.helpers import SAMPLE_DIR, pretty_ts


def _open_upload() -> None:
    reset_wizard()
    st.session_state.p_wiz_kind = "file"


def _open_api() -> None:
    go("API Configuration")


def render() -> None:
    page_header("Self-Service Integration Onboarding",
                "Connect broker data sources to the NuuCare standard data model — configuration, not custom code.")

    stats = im.overview_stats()
    kpi_row([
        ("Total Integrations", stats["total"], "configured", NAVY),
        ("Active Integrations", stats["active"], f"{stats['total'] - stats['active']} inactive", TEAL),
        ("Files Processed", stats["files_processed"], "file & API loads", NAVY),
        ("Records Validated", f"{stats['records_validated']:,}", f"{stats['valid_records']:,} passed validation", TEAL),
    ])
    st.write("")

    a1, a2, a3, a4 = st.columns(4)
    a1.button("Add New Integration", type="primary", icon=":material/add:", on_click=reset_wizard,
              width="stretch", key="dash_new")
    a2.button("View Integrations", icon=":material/hub:", on_click=go, args=("Integrations",),
              width="stretch", key="dash_view")
    a3.button("Upload Broker File", icon=":material/upload_file:", on_click=_open_upload,
              width="stretch", key="dash_upload")
    a4.button("API Integration", icon=":material/api:", on_click=_open_api, width="stretch", key="dash_api")
    st.write("")

    items = im.list_integrations()
    left, right = st.columns([3.4, 1.2], gap="medium")
    with left:
        with st.container(border=True):
            section("Integration Management", "Populated from the local configuration store.")
            if not items:
                st.info("No integrations yet. Click **Add New Integration** to onboard Broker A or Broker B.",
                        icon=":material/info:")
            else:
                rows = []
                for i in items:
                    lm = i.get("last_metrics") or {}
                    quality = f"{lm.get('valid', 0)}/{lm.get('total', 0)} valid" if lm else "—"
                    rows.append([f"<b>{esc(i['name'])}</b>", esc(i["broker"]), esc(i["source_type"]),
                                 status_badge(i.get("status", "Active")), esc(quality), esc(pretty_ts(i.get("updated_at")))])
                html_table(["Integration Name", "Broker", "Source Type", "Status", "Last Load", "Last Updated"], rows)

        if items:
            with st.container(border=True):
                section("Unified NuuCare Schema",
                        "Different broker column names, one standardized data model.")
                headers = ["NuuCare Field"] + [i["broker"] for i in items[:5]]
                rows = []
                for field in STANDARD_FIELDS:
                    row = [f"<b>{esc(field)}</b>"]
                    for i in items[:5]:
                        src = i["mapping"].get(field)
                        row.append(f'<span class="chip">{esc(src)}</span>' if src else badge("Unmapped", "err"))
                    rows.append(row)
                html_table(headers, rows)

    with right:
        with st.container(border=True):
            section("How it works")
            for n, title, text in [
                ("1", "Select source", "Excel, CSV or REST API"),
                ("2", "Upload & map", "Auto-suggested field mapping, editable"),
                ("3", "Validate & activate", "Quality rules, normalized output, saved config"),
            ]:
                st.markdown(f'<div style="display:flex;gap:10px;margin:8px 0"><div class="badge b-manual">{n}</div>'
                            f'<div><b style="color:#0B2545">{title}</b><div class="map-desc">{text}</div></div></div>',
                            unsafe_allow_html=True)
        with st.container(border=True):
            section("Sample broker files", "Synthetic data, includes deliberate errors.")
            for name in ["broker_a.csv", "broker_a.xlsx", "broker_b.csv", "broker_b.xlsx"]:
                path = SAMPLE_DIR / name
                if path.exists():
                    st.download_button(name, path.read_bytes(), file_name=name, icon=":material/download:",
                                       width="stretch", key=f"dash_dl_{name}")
