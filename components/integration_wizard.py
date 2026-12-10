"""Three-step onboarding wizard: Select Source → Upload & Map → Validate & Activate."""
from __future__ import annotations

import hashlib

import pandas as pd
import streamlit as st

from components.api_configuration import build_config, load_demo, redacted, render_api_form, render_result, run_test
from components.mapping_interface import load_dataframe, render_mapping
from components.state import go, reset_wizard
from components.ui import TEAL, AMBER, RED, NAVY, badge, chips, esc, html_table, kpi_row, page_header, section, stepper
from services import integration_manager as im
from services.data_validator import STANDARD_COLUMNS, validate
from services.field_mapper import STANDARD_FIELDS, duplicate_sources
from services.file_processor import FileProcessingError, read_file
from utils.helpers import SAMPLE_DIR, df_to_csv_bytes, df_to_excel_bytes, slugify

FILE_TYPES = {"Excel Upload": ["xlsx", "xls"], "CSV Upload": ["csv"]}

DEMO_META = {
    "A": {"name": "HCSC Broker Census A", "broker": "HCSC Broker A", "type": "Excel Upload",
          "desc": "Monthly employee census from Broker A (Excel)."},
    "B": {"name": "HCSC Broker Census B", "broker": "HCSC Broker B", "type": "CSV Upload",
          "desc": "Monthly employee census from Broker B (CSV)."},
    "C": {"name": "HCSC Broker C Member API", "broker": "HCSC Broker C", "type": None,
          "desc": "Member census pulled from Broker C's REST API."},
}


# --------------------------------------------------------------------------- #
# Callbacks
# --------------------------------------------------------------------------- #
def _prefill(key: str) -> None:
    ss = st.session_state
    d = DEMO_META[key]
    ss.p_wiz_name, ss.p_wiz_broker, ss.p_wiz_desc = d["name"], d["broker"], d["desc"]
    if d["type"]:
        ss.p_wiz_kind, ss.p_wiz_file_type = "file", d["type"]
    else:
        ss.p_wiz_kind = "api"
        load_demo("wiz_api", "open", include_identity=False)


def _set_kind(kind: str) -> None:
    st.session_state.p_wiz_kind = kind


def _set_step(step: int) -> None:
    st.session_state.wiz["step"] = step


def _go_step2() -> None:
    ss = st.session_state
    wiz = ss.wiz
    kind = ss.p_wiz_kind
    errors = []
    if not ss.p_wiz_name.strip():
        errors.append("Integration Name is required.")
    if not ss.p_wiz_broker.strip():
        errors.append("Broker Name is required.")
    if kind == "api" and not ss.p_wiz_api_url.strip():
        errors.append("API Endpoint URL is required for an API integration.")
    if errors:
        wiz["step1_errors"] = errors
        return
    wiz["step1_errors"] = []
    source_type = ss.p_wiz_file_type if kind == "file" else "REST API"
    # Changing the source type invalidates any data already loaded.
    if wiz["meta"].get("source_type") and wiz["meta"]["source_type"] != source_type:
        wiz.update(df=None, file_name=None, file_sig=None, validation=None, activated=None)
    wiz["meta"] = {"name": ss.p_wiz_name.strip(), "broker": ss.p_wiz_broker.strip(),
                   "description": ss.p_wiz_desc.strip(), "source_type": source_type}
    wiz["api_config"] = build_config("wiz_api") if kind == "api" else None
    wiz["completed"].add(1)
    wiz["step"] = 2


def _go_step3() -> None:
    wiz = st.session_state.wiz
    wiz["completed"].add(2)
    wiz["step"] = 3


def _load_sample(file_name: str) -> None:
    wiz = st.session_state.wiz
    content = (SAMPLE_DIR / file_name).read_bytes()
    _ingest(wiz, file_name, content)


def _ingest(wiz: dict, name: str, content: bytes) -> None:
    sig = (name, hashlib.md5(content).hexdigest())
    if sig == wiz.get("file_sig"):
        return
    try:
        df = read_file(name, content)
    except FileProcessingError as exc:
        wiz["load_error"] = str(exc)
        return
    fmt = "CSV" if name.lower().endswith(".csv") else "Excel"
    load_dataframe(wiz, df, name, sig, fmt)


def _fetch_api() -> None:
    wiz = st.session_state.wiz
    test = run_test(wiz["api_config"])
    wiz["api_fetch"] = test
    if test["df"] is not None and test["result"].ok:
        load_dataframe(wiz, test["df"], wiz["api_config"]["url"],
                       ("api", wiz["api_config"]["url"], len(test["df"])), "REST API")


def _activate() -> None:
    wiz = st.session_state.wiz
    res = wiz["validation"]
    meta = wiz["meta"]
    if meta["source_type"] == "REST API":
        source_config = {"kind": "api", **redacted(wiz["api_config"])}
    else:
        source_config = {"kind": "file", "file_name": wiz["file_name"], "format": wiz["source_format"]}
    methods = {f: (wiz["methods"].get(f) or ("manual" if wiz["mapping"].get(f) else None)) for f in STANDARD_FIELDS}
    record, created = im.save_integration(
        meta=meta, source_config=source_config, mapping=dict(wiz["mapping"]), mapping_methods=methods,
        metrics=res.metrics, normalized=res.valid[STANDARD_COLUMNS], source_columns=list(wiz["df"].columns),
    )
    wiz["activated"] = {"record": record, "created": created}
    wiz["completed"].add(3)


# --------------------------------------------------------------------------- #
# Step 1
# --------------------------------------------------------------------------- #
def _step1(wiz: dict) -> None:
    ss = st.session_state
    with st.container(border=True):
        c1, c2 = st.columns([3, 2], vertical_alignment="center")
        with c1:
            section("Choose a data source", "How will this broker send data to NuuCare?")
        with c2:
            st.markdown('<div class="nc-caption" style="text-align:right;margin:0">Demo presets</div>',
                        unsafe_allow_html=True)
            p1, p2, p3 = st.columns(3)
            p1.button("Broker A", on_click=_prefill, args=("A",), width="stretch", key="pre_a")
            p2.button("Broker B", on_click=_prefill, args=("B",), width="stretch", key="pre_b")
            p3.button("Broker C API", on_click=_prefill, args=("C",), width="stretch", key="pre_c")

        kind = ss.p_wiz_kind
        s1, s2 = st.columns(2, gap="medium")
        with s1:
            with st.container(border=True):
                st.markdown('<div class="src-title">File-Based Integration</div>'
                            '<div class="src-desc">Upload broker census files. Excel (.xlsx, .xls) and CSV (.csv).</div>'
                            + badge("Fully functional", "ok"), unsafe_allow_html=True)
                st.button("Selected" if kind == "file" else "Select file upload", key="kind_file",
                          icon=":material/upload_file:", type="primary" if kind == "file" else "secondary",
                          on_click=_set_kind, args=("file",), width="stretch")
        with s2:
            with st.container(border=True):
                st.markdown('<div class="src-title">API-Based Integration</div>'
                            '<div class="src-desc">Pull records from a broker REST endpoint with headers and auth.</div>'
                            + badge("Functional · live requests", "ok"), unsafe_allow_html=True)
                st.button("Selected" if kind == "api" else "Select REST API", key="kind_api",
                          icon=":material/api:", type="primary" if kind == "api" else "secondary",
                          on_click=_set_kind, args=("api",), width="stretch")

    with st.container(border=True):
        section("Integration details")
        c1, c2 = st.columns(2)
        c1.text_input("Integration Name *", key="p_wiz_name", placeholder="e.g. HCSC Broker Census")
        c2.text_input("Broker Name *", key="p_wiz_broker", placeholder="e.g. HCSC Broker A")
        st.text_area("Description (optional)", key="p_wiz_desc", height=80)
        if ss.p_wiz_kind == "file":
            st.radio("Source Type", list(FILE_TYPES), key="p_wiz_file_type", horizontal=True,
                     format_func=lambda t: f"{t} ({', '.join('.' + e for e in FILE_TYPES[t])})")
        existing = im.find_by_name(ss.p_wiz_name) if ss.p_wiz_name.strip() else None
        if existing:
            st.info(f"An integration named **{existing['name']}** already exists. Activating will update its "
                    "configuration.", icon=":material/info:")

    if ss.p_wiz_kind == "api":
        with st.container(border=True):
            section("REST API source", "Source Type: REST API")
            render_api_form("wiz_api", include_identity=False)
            if st.button("Test API Connection", icon=":material/bolt:", key="wiz_api_test"):
                with st.spinner("Calling endpoint..."):
                    wiz["api_test"] = run_test(build_config("wiz_api"))
            if wiz.get("api_test"):
                render_result(wiz["api_test"], show_mapping_preview=False)

    for err in wiz.get("step1_errors", []):
        st.error(err, icon=":material/error:")
    _, right = st.columns([3, 1.2])
    right.button("Continue to Upload & Map", type="primary", icon=":material/arrow_forward:",
                 on_click=_go_step2, width="stretch", key="to_step2")


# --------------------------------------------------------------------------- #
# Step 2
# --------------------------------------------------------------------------- #
def _source_panel_file(wiz: dict) -> None:
    source_type = wiz["meta"]["source_type"]
    exts = FILE_TYPES[source_type]
    with st.container(border=True):
        section(f"Upload broker file · {source_type}", f"Accepted: {', '.join('.' + e for e in exts)}")
        c1, c2 = st.columns([3, 1.3], gap="medium")
        with c1:
            uploaded = st.file_uploader("Broker file", type=exts, label_visibility="collapsed",
                                        key=f"uploader_{source_type}")
            # Only a *new* upload replaces the loaded data (so a sample loaded later isn't overwritten).
            up_sig = (getattr(uploaded, "file_id", None), uploaded.name, uploaded.size) if uploaded else None
            if uploaded is not None and up_sig != wiz.get("upload_sig"):
                wiz["upload_sig"] = up_sig
                _ingest(wiz, uploaded.name, uploaded.getvalue())
        with c2:
            st.markdown('<div class="nc-caption" style="margin-bottom:4px">Or load a sample file</div>',
                        unsafe_allow_html=True)
            ext = "xlsx" if source_type == "Excel Upload" else "csv"
            st.button(f"Broker A sample (.{ext})", on_click=_load_sample, args=(f"broker_a.{ext}",),
                      width="stretch", key="sample_a", icon=":material/description:")
            st.button(f"Broker B sample (.{ext})", on_click=_load_sample, args=(f"broker_b.{ext}",),
                      width="stretch", key="sample_b", icon=":material/description:")
        if wiz.get("load_error"):
            st.error(wiz["load_error"], icon=":material/error:")


def _source_panel_api(wiz: dict) -> None:
    cfg = wiz["api_config"]
    with st.container(border=True):
        section("Fetch records from REST API")
        st.markdown(f'<span class="chip">{esc(cfg["method"])} {esc(cfg["url"])}</span> &nbsp; '
                    f'{badge(cfg["auth_type"], "muted")}', unsafe_allow_html=True)
        st.write("")
        st.button("Fetch records from API", type="primary", icon=":material/cloud_download:",
                  on_click=_fetch_api, key="fetch_api")
        fetch = wiz.get("api_fetch")
        if fetch and not (fetch["result"].ok and fetch["df"] is not None):
            render_result(fetch, show_mapping_preview=False)


def _step2(wiz: dict) -> None:
    if wiz["meta"]["source_type"] == "REST API":
        _source_panel_api(wiz)
    else:
        _source_panel_file(wiz)

    df = wiz["df"]
    if df is None:
        st.info("Upload a file (or load a sample) to see the detected columns and mapping suggestions.",
                icon=":material/upload:")
        st.button("Back", icon=":material/arrow_back:", on_click=_set_step, args=(1,), key="back1")
        return

    kpi_row([
        ("Source", wiz["file_name"] if len(str(wiz["file_name"])) < 28 else "…" + str(wiz["file_name"])[-26:],
         wiz["source_format"], NAVY),
        ("Total Records", f"{len(df):,}", "rows detected", TEAL),
        ("Source Columns", len(df.columns), "fields detected", NAVY),
        ("Broker", wiz["meta"]["broker"], wiz["meta"]["name"], NAVY),
    ])
    st.write("")
    with st.container(border=True):
        section("Detected source columns")
        st.markdown(chips(df.columns), unsafe_allow_html=True)
        st.write("")
        st.markdown('<div class="nc-caption">Data preview (first 10 rows)</div>', unsafe_allow_html=True)
        st.dataframe(df.head(10), hide_index=True, width="stretch")

    render_mapping(wiz)

    dups = duplicate_sources(wiz["mapping"])
    c1, _, c3 = st.columns([1, 2.4, 1.4])
    c1.button("Back", icon=":material/arrow_back:", on_click=_set_step, args=(1,), width="stretch", key="back1b")
    c3.button("Continue to Validation", type="primary", icon=":material/arrow_forward:", on_click=_go_step3,
              disabled=bool(dups) or not any(wiz["mapping"].values()), width="stretch", key="to_step3")


# --------------------------------------------------------------------------- #
# Step 3
# --------------------------------------------------------------------------- #
def _downloads(df: pd.DataFrame, base: str, key: str) -> None:
    c1, c2, _ = st.columns([1, 1, 2.5])
    c1.download_button("Download CSV", df_to_csv_bytes(df), file_name=f"{base}.csv", mime="text/csv",
                       icon=":material/download:", width="stretch", key=f"dl_csv_{key}")
    c2.download_button("Download Excel", df_to_excel_bytes(df), file_name=f"{base}.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                       icon=":material/download:", width="stretch", key=f"dl_xlsx_{key}")


def _step3(wiz: dict) -> None:
    if wiz["df"] is None:
        st.warning("No source data loaded yet.")
        st.button("Back to Upload & Map", on_click=_set_step, args=(2,), key="back2x")
        return
    mapping = wiz["mapping"]
    with st.container(border=True):
        section("Mapping to be applied", "Source column → NuuCare standard field")
        rows = [[esc(mapping.get(f) or "—"), "→", esc(f),
                 badge("Mapped", "ok") if mapping.get(f) else badge("Unmapped", "err")] for f in STANDARD_FIELDS]
        html_table(["Source Column", "", "NuuCare Field", "Status"], rows, mono_cols=(0, 2))
        st.write("")
        c1, c2, _ = st.columns([1, 1.3, 2.5])
        c1.button("Back", icon=":material/arrow_back:", on_click=_set_step, args=(2,), width="stretch", key="back2")
        if c2.button("Validate Data", type="primary", icon=":material/fact_check:", width="stretch", key="validate"):
            with st.spinner("Normalizing and validating records..."):
                wiz["validation"] = validate(wiz["df"], mapping)
                wiz["validated_mapping"] = dict(mapping)
                wiz["activated"] = None

    res = wiz["validation"]
    if res is None:
        st.info("Click **Validate Data** to normalize the records and run the quality rules.", icon=":material/info:")
        return
    if wiz["validated_mapping"] != mapping:
        st.warning("The mapping changed since the last validation. Click **Validate Data** again.",
                   icon=":material/sync_problem:")
        return

    m = res.metrics
    st.write("")
    kpi_row([
        ("Total Records Processed", f"{m['total']:,}", "from source", NAVY),
        ("Valid Records", f"{m['valid']:,}", f"{m['valid_pct']}% pass rate", TEAL),
        ("Records with Exceptions", f"{m['exceptions']:,}", f"{m['missing_values']} missing · {m['invalid_values']} invalid",
         RED if m["exceptions"] else TEAL),
        ("Duplicate Records", f"{m['duplicates']:,}", "by employee_id", AMBER if m["duplicates"] else TEAL),
        ("Mapping Completion", f"{m['mapping_completion']:.0f}%",
         f"{sum(1 for v in mapping.values() if v)} of {len(STANDARD_FIELDS)} fields", TEAL if m["mapping_completion"] == 100 else AMBER),
    ])
    st.write("")

    base = slugify(wiz["meta"]["name"])
    tab_valid, tab_exc, tab_all = st.tabs([f"Valid Records ({m['valid']})", f"Exceptions ({m['exceptions']})",
                                           f"Processed Dataset ({m['total']})"])
    with tab_valid:
        st.caption("Records that passed every rule, in the standardized NuuCare schema. "
                   "`record_no` refers to the row number in the original source.")
        st.dataframe(res.valid, hide_index=True, width="stretch")
        _downloads(res.valid[STANDARD_COLUMNS], f"{base}_nuucare_standard", "valid")
    with tab_exc:
        if res.exceptions.empty:
            st.success("No exceptions — every record passed validation.", icon=":material/check_circle:")
        else:
            st.caption("Each row is one failed rule. `Record #` is the row number in the original source.")
            st.dataframe(res.exceptions, hide_index=True, width="stretch", column_config={
                "Record #": st.column_config.NumberColumn(width=70),
                "Employee ID": st.column_config.TextColumn(width=95),
                "Field": st.column_config.TextColumn(width=110),
                "Source Column": st.column_config.TextColumn(width=110),
                "Rule": st.column_config.TextColumn(width=120),
                "Detail": st.column_config.TextColumn(width=330),
                "Source Value": st.column_config.TextColumn(width=100),
            })
            summary = " &nbsp; ".join(badge(f"{r.Rule} · {r.Field}: {r.Occurrences}", "err" if r.Rule != "Duplicate record" else "warn")
                                      for r in res.rule_summary.itertuples(index=False))
            st.markdown(f'<div class="nc-caption">Exceptions by rule: &nbsp; {summary}</div>', unsafe_allow_html=True)
            _downloads(res.exceptions, f"{base}_exceptions", "exc")
    with tab_all:
        st.caption("Complete normalized dataset with validation status. Dates are normalized to YYYY-MM-DD.")
        st.dataframe(res.processed, hide_index=True, width="stretch")
        schema_rows = [[esc(f), esc(s["label"]), esc(s["description"]), "Yes" if s["required"] else "No"]
                       for f, s in STANDARD_FIELDS.items()]
        with st.expander("NuuCare standard schema (nuucare-standard-v1)"):
            html_table(["Field", "Label", "Format / Notes", "Required"], schema_rows, mono_cols=(0,))
        _downloads(res.processed, f"{base}_processed", "all")

    st.write("")
    with st.container(border=True):
        section("Activate Integration",
                "Saves the integration metadata, source-to-NuuCare field mapping and configuration to the local "
                "configuration store (data/integrations.json) and enables it in this POC.")
        act = wiz.get("activated")
        if act:
            rec = act["record"]
            verb = "activated" if act["created"] else "updated and re-activated"
            st.markdown(
                f"""<div class="ok-panel"><b>{esc(rec['name'])}</b> was {verb} in the local NuuCare POC configuration
                store.<br>Integration ID <b>{esc(rec['id'])}</b> · Broker <b>{esc(rec['broker'])}</b> ·
                Source <b>{esc(rec['source_type'])}</b> · {m['valid']} standardized records written to
                <span class="chip">data/outputs/{esc(rec.get('last_output_file') or '')}</span></div>""",
                unsafe_allow_html=True,
            )
            st.write("")
            c1, c2, _ = st.columns([1.2, 1.4, 2])
            c1.button("View Dashboard", type="primary", icon=":material/space_dashboard:", on_click=go,
                      args=("Dashboard",), width="stretch", key="done_dash")
            c2.button("Start Another Integration", icon=":material/add:", on_click=reset_wizard, width="stretch",
                      key="done_new")
        else:
            if m["exceptions"]:
                st.caption(f"{m['exceptions']} record(s) with exceptions are excluded from the standardized output; "
                           "they can be corrected at the source and re-processed.")
            st.button("Activate Integration", type="primary", icon=":material/rocket_launch:", on_click=_activate,
                      key="activate")


# --------------------------------------------------------------------------- #
def render() -> None:
    wiz = st.session_state.wiz
    title = wiz["meta"].get("name") or "New Integration"
    page_header(title, "Onboard a broker data source into the NuuCare standard data model in three steps.")
    stepper(wiz["step"], wiz["completed"])
    if wiz["step"] == 1:
        _step1(wiz)
    elif wiz["step"] == 2:
        _step2(wiz)
    else:
        _step3(wiz)
