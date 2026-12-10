"""Saved integrations: details, mapping, run history and lifecycle actions."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from components.state import empty_wizard, reset_wizard
from components.ui import badge, esc, html_table, page_header, section, status_badge
from services import integration_manager as im
from services.field_mapper import METHOD_LABELS, STANDARD_FIELDS
from utils.helpers import OUTPUT_DIR, pretty_ts


def _process_new_file(integration_id: str) -> None:
    """Reuse a saved configuration: open the wizard at Step 2 with its mapping preset."""
    rec = im.get_integration(integration_id)
    if not rec:
        return
    ss = st.session_state
    reset_wizard()
    wiz = empty_wizard()
    wiz["meta"] = {"name": rec["name"], "broker": rec["broker"], "description": rec.get("description", ""),
                   "source_type": rec["source_type"]}
    wiz["preset"] = rec
    ss.p_wiz_name, ss.p_wiz_broker, ss.p_wiz_desc = rec["name"], rec["broker"], rec.get("description", "")
    if rec["source_type"] == "REST API":
        cfg = {k: v for k, v in rec["source_config"].items() if k != "kind"}
        for secret in ("api_key", "bearer_token", "basic_password"):
            cfg[secret] = ""  # secrets are never stored; the user re-enters them in Step 1
        wiz["api_config"] = cfg
        ss.p_wiz_kind = "api"
        if cfg.get("auth_type", "No Authentication") != "No Authentication":
            ss.p_wiz_api_url = cfg.get("url", "")
            ss.p_wiz_api_method = cfg.get("method", "GET")
            ss.p_wiz_api_auth = cfg.get("auth_type")
            wiz["step"] = 1  # credentials needed
            ss.wiz = wiz
            return
    else:
        ss.p_wiz_kind, ss.p_wiz_file_type = "file", rec["source_type"]
    wiz["step"], wiz["completed"] = 2, {1}
    ss.wiz = wiz


def _toggle(integration_id: str, status: str) -> None:
    im.set_status(integration_id, status)


def _delete(integration_id: str) -> None:
    im.delete_integration(integration_id)


def render() -> None:
    page_header("Integrations", "Saved broker integrations and their source-to-NuuCare mappings.")
    items = im.list_integrations()
    c1, c2 = st.columns([3, 1])
    status_filter = c1.segmented_control("Status", ["All", "Active", "Inactive"], default="All",
                                         key="int_filter", label_visibility="collapsed")
    c2.button("Add New Integration", type="primary", icon=":material/add:", on_click=reset_wizard,
              width="stretch", key="int_new")
    if status_filter and status_filter != "All":
        items = [i for i in items if i.get("status") == status_filter]

    if not items:
        st.info("No integrations to show.", icon=":material/info:")
        return

    for rec in items:
        lm = rec.get("last_metrics") or {}
        title = f"{rec['name']}  ·  {rec['broker']}  ·  {rec['source_type']}  ·  {rec.get('status', 'Active')}"
        with st.expander(title, expanded=len(items) <= 2):
            meta_l, meta_r = st.columns([2.2, 1.3], gap="large")
            with meta_l:
                section("Field mapping")
                rows = []
                for field in STANDARD_FIELDS:
                    src = rec["mapping"].get(field)
                    method = rec.get("mapping_methods", {}).get(field)
                    how = METHOD_LABELS.get(method, "Manual" if src else "—")
                    rows.append([esc(src or "—"), esc(field), badge(how, "ok" if method in METHOD_LABELS else "manual")
                                 if src else badge("Unmapped", "err")])
                html_table(["Source Column", "NuuCare Field", "Mapped By"], rows, mono_cols=(0, 1))
            with meta_r:
                section("Details")
                src_cfg = rec.get("source_config", {})
                source_desc = (f"{src_cfg.get('method', '')} {src_cfg.get('url', '')}" if src_cfg.get("kind") == "api"
                               else src_cfg.get("file_name", "—"))
                html_table(["Property", "Value"], [
                    ["Integration ID", f'<span class="chip">{esc(rec["id"])}</span>'],
                    ["Status", status_badge(rec.get("status", "Active"))],
                    ["Last source", esc(source_desc)],
                    ["Last load", esc(f"{lm.get('valid', 0)} valid / {lm.get('total', 0)} total") if lm else "—"],
                    ["Target schema", esc(rec.get("target_schema", ""))],
                    ["Created", esc(pretty_ts(rec.get("created_at")))],
                    ["Updated", esc(pretty_ts(rec.get("updated_at")))],
                ])
                if rec.get("description"):
                    st.caption(rec["description"])

            runs = rec.get("runs", [])
            if runs:
                st.markdown('<div class="nc-caption" style="margin-top:12px">Load history</div>', unsafe_allow_html=True)
                hist = pd.DataFrame(runs[::-1]).rename(columns={"at": "Processed At", "source": "Source",
                                                                "total": "Total", "valid": "Valid",
                                                                "exceptions": "Exceptions"})
                hist["Processed At"] = hist["Processed At"].map(pretty_ts)
                st.dataframe(hist, hide_index=True, width="stretch")

            b1, b2, b3, b4, b5 = st.columns(5)
            b1.button("Process New File" if rec["source_type"] != "REST API" else "Re-run API Load",
                      icon=":material/play_arrow:", type="primary", on_click=_process_new_file, args=(rec["id"],),
                      width="stretch", key=f"run_{rec['id']}",
                      help="Reuse this saved mapping for a new file / API pull")
            if rec.get("status") == "Active":
                b2.button("Deactivate", icon=":material/pause_circle:", on_click=_toggle, args=(rec["id"], "Inactive"),
                          width="stretch", key=f"deact_{rec['id']}")
            else:
                b2.button("Activate", icon=":material/check_circle:", on_click=_toggle, args=(rec["id"], "Active"),
                          width="stretch", key=f"act_{rec['id']}")
            b3.download_button("Config JSON", im.export_config(rec), file_name=f"{rec['id']}_config.json",
                               mime="application/json", icon=":material/data_object:", width="stretch",
                               key=f"cfg_{rec['id']}")
            out = OUTPUT_DIR / rec["last_output_file"] if rec.get("last_output_file") else None
            if out and out.exists():
                b4.download_button("Standardized CSV", out.read_bytes(), file_name=out.name, mime="text/csv",
                                   icon=":material/download:", width="stretch", key=f"out_{rec['id']}")
            with b5.popover("Delete", icon=":material/delete:", width="stretch"):
                st.write(f"Delete **{rec['name']}** and its saved output? This cannot be undone.")
                st.button("Confirm delete", type="primary", on_click=_delete, args=(rec["id"],),
                          key=f"del_{rec['id']}")
