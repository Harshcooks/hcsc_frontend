"""REST API configuration screen (and the reusable API form used by the wizard)."""
from __future__ import annotations

import json

import streamlit as st

from components.mapping_interface import load_dataframe
from components.state import empty_wizard
from components.ui import badge, esc, html_table, page_header, section
from services import api_client, mock_api
from services.field_mapper import METHOD_LABELS, suggest_mappings
from services.file_processor import FileProcessingError, records_from_payload

DEMO_PRESETS = {
    "open": {"name": "Broker C Member API", "broker": "Broker C", "path": "/api/v1/members",
             "method": "GET", "auth": "No Authentication", "params": "limit=50"},
    "bearer": {"name": "Broker C Secure API", "broker": "Broker C", "path": "/api/v1/secure/members",
               "method": "GET", "auth": "Bearer Token", "params": ""},
    "post": {"name": "Broker C PPO Search", "broker": "Broker C", "path": "/api/v1/members/search",
             "method": "POST", "auth": "No Authentication", "params": "", "body": '{\n  "plan": "PPO"\n}'},
}


def load_demo(prefix: str, preset: str, include_identity: bool = True) -> None:
    """Button callback: fill the form with one of the bundled mock-endpoint examples."""
    p = DEMO_PRESETS[preset]
    ss = st.session_state
    if include_identity:
        ss[f"p_{prefix}_name"] = p["name"]
        ss[f"p_{prefix}_broker"] = p["broker"]
    ss[f"p_{prefix}_url"] = mock_api.BASE_URL + p["path"]
    ss[f"p_{prefix}_method"] = p["method"]
    ss[f"p_{prefix}_auth"] = p["auth"]
    ss[f"p_{prefix}_params"] = p["params"]
    ss[f"p_{prefix}_body"] = p.get("body", "")
    ss[f"p_{prefix}_headers"] = "Accept: application/json"
    if p["auth"] == "Bearer Token":
        ss[f"p_{prefix}_bearer"] = mock_api.DEMO_BEARER_TOKEN


def build_config(prefix: str) -> dict:
    ss = st.session_state
    return {
        "url": ss[f"p_{prefix}_url"].strip(),
        "method": ss[f"p_{prefix}_method"],
        "auth_type": ss[f"p_{prefix}_auth"],
        "api_key_header": ss[f"p_{prefix}_api_key_header"],
        "api_key": ss[f"p_{prefix}_api_key"],
        "bearer_token": ss[f"p_{prefix}_bearer"],
        "basic_user": ss[f"p_{prefix}_basic_user"],
        "basic_password": ss[f"p_{prefix}_basic_pwd"],
        "headers": ss[f"p_{prefix}_headers"],
        "params": ss[f"p_{prefix}_params"],
        "body": ss[f"p_{prefix}_body"],
    }


def redacted(config: dict) -> dict:
    """Configuration safe to persist / display: secrets are masked."""
    safe = {k: v for k, v in config.items() if k not in ("api_key", "bearer_token", "basic_password")}
    for secret in ("api_key", "bearer_token", "basic_password"):
        if config.get(secret):
            safe[secret] = "•••• (not stored)"
    return safe


def render_api_form(prefix: str, include_identity: bool = True) -> None:
    if include_identity:
        c1, c2 = st.columns(2)
        c1.text_input("Integration Name *", key=f"p_{prefix}_name", placeholder="e.g. Broker C Member API")
        c2.text_input("Broker Name *", key=f"p_{prefix}_broker", placeholder="e.g. Broker C")
    c1, c2 = st.columns([1, 4])
    c1.selectbox("HTTP Method", ["GET", "POST"], key=f"p_{prefix}_method")
    c2.text_input("API Endpoint URL *", key=f"p_{prefix}_url", placeholder="https://api.broker.com/v1/members")

    st.selectbox("Authentication Type", api_client.AUTH_TYPES, key=f"p_{prefix}_auth")
    auth = st.session_state[f"p_{prefix}_auth"]
    if auth == "API Key":
        c1, c2 = st.columns([1, 2])
        c1.text_input("Header Name", key=f"p_{prefix}_api_key_header")
        c2.text_input("API Key", key=f"p_{prefix}_api_key", type="password")
    elif auth == "Bearer Token":
        st.text_input("Bearer Token", key=f"p_{prefix}_bearer", type="password")
    elif auth == "Basic Authentication":
        c1, c2 = st.columns(2)
        c1.text_input("Username", key=f"p_{prefix}_basic_user")
        c2.text_input("Password", key=f"p_{prefix}_basic_pwd", type="password")

    c1, c2 = st.columns(2)
    c1.text_area("Headers (one per line, Key: Value)", key=f"p_{prefix}_headers", height=110)
    c2.text_area("Request Parameters (one per line, key=value)", key=f"p_{prefix}_params", height=110,
                 placeholder="plan=PPO\nlimit=100")
    if st.session_state[f"p_{prefix}_method"] == "POST":
        st.text_area("Request Body (JSON)", key=f"p_{prefix}_body", height=110, placeholder='{"plan": "PPO"}')


def run_test(config: dict) -> dict:
    """Execute the request and try to turn the payload into records."""
    result = api_client.execute(config)
    df, parse_error = None, None
    if result.ok and result.json_body is not None:
        try:
            df = records_from_payload(result.json_body)
        except FileProcessingError as exc:
            parse_error = str(exc)
    elif result.ok:
        parse_error = "The response is not JSON, so records cannot be extracted."
    return {"config": config, "result": result, "df": df, "parse_error": parse_error}


def render_result(test: dict, show_mapping_preview: bool = True) -> None:
    r = test["result"]
    if r.status_code is None:
        st.error(f"Connection failed — {r.error}", icon=":material/link_off:")
        return
    kind = "ok" if r.ok else "err"
    st.markdown(
        f'{badge(f"HTTP {r.status_code}", kind)} &nbsp; {badge(f"{r.elapsed_ms} ms", "muted")} &nbsp; '
        f'<span class="chip">{esc(test["config"]["method"])} {esc(r.request_url)}</span>',
        unsafe_allow_html=True,
    )
    if r.ok:
        st.success("Live connection succeeded — the response below was returned by the endpoint.",
                   icon=":material/check_circle:")
    else:
        st.error(r.error, icon=":material/error:")

    tabs = st.tabs(["Records Preview", "Response Body", "Response Headers"])
    with tabs[0]:
        df = test["df"]
        if df is not None:
            st.caption(f"{len(df)} records · {len(df.columns)} fields detected: {', '.join(df.columns)}")
            st.dataframe(df.head(10), hide_index=True, width="stretch")
            if show_mapping_preview:
                sug = suggest_mappings(list(df.columns))
                rows = []
                for field, s in sug.items():
                    status = (badge(f"Auto-mapped · {METHOD_LABELS[s['method']]} {int(s['confidence']*100)}%", "ok")
                              if s["column"] else badge("Unmapped", "err"))
                    rows.append([esc(field), esc(s["column"] or "—"), status])
                st.markdown('<div class="nc-caption" style="margin-top:8px">Automatic mapping preview '
                            '(same engine used for file uploads):</div>', unsafe_allow_html=True)
                html_table(["NuuCare Field", "API Field", "Mapping Status"], rows, mono_cols=(0, 1))
        else:
            st.info(test["parse_error"] or "No records to preview.")
    with tabs[1]:
        if r.json_body is not None:
            st.json(r.json_body, expanded=2)
        else:
            st.code(r.body_text[:5000] or "(empty body)")
    with tabs[2]:
        st.json(r.headers, expanded=True)


def _continue_to_wizard() -> None:
    """Button callback: start the onboarding wizard at Step 2 with the API data loaded."""
    ss = st.session_state
    test = ss.api_result
    wiz = empty_wizard()
    wiz["meta"] = {"name": ss.p_api_name.strip(), "broker": ss.p_api_broker.strip(),
                   "description": f"REST API integration ({test['config']['method']} {test['config']['url']})",
                   "source_type": "REST API"}
    wiz["api_config"] = test["config"]
    wiz["step"], wiz["completed"] = 2, {1}
    load_dataframe(wiz, test["df"], test["config"]["url"], ("api", test["config"]["url"]), "REST API")
    ss.wiz = wiz
    # Mirror into the wizard's own form so "Back" shows the same values.
    ss.p_wiz_kind, ss.p_wiz_name, ss.p_wiz_broker = "api", wiz["meta"]["name"], wiz["meta"]["broker"]
    ss.p_wiz_desc = wiz["meta"]["description"]
    for key in [k for k in list(ss.keys()) if isinstance(k, str) and k.startswith("p_api_")]:
        ss["p_wiz_api_" + key[len("p_api_"):]] = ss[key]
    ss.page = "New Integration"


def render() -> None:
    page_header("REST API Configuration",
                "Configure an API-based broker data source, test it live and onboard it with the same mapping engine.")
    st.markdown(
        f'{badge("Functional frontend", "ok")} &nbsp; {badge("Live HTTP requests (Python requests)", "ok")} &nbsp; '
        f'{badge("OAuth / orchestration: out of POC scope", "preview")}',
        unsafe_allow_html=True,
    )
    st.write("")

    left, right = st.columns([3, 2], gap="large")
    with left:
        with st.container(border=True):
            section("Endpoint Configuration")
            render_api_form("api")
            if st.button("Test API Connection", type="primary", icon=":material/bolt:", key="api_test_btn"):
                with st.spinner("Calling endpoint..."):
                    st.session_state.api_result = run_test(build_config("api"))

    with right:
        with st.container(border=True):
            section("Demo endpoints",
                    "A small mock broker API runs locally with this POC so live calls work offline. "
                    "It stands in for a broker system; it is not a production service.")
            rows = [[badge(m, "manual"), f'{esc(p)}<div class="map-desc" style="font-family:Inter,sans-serif">'
                     f'{esc(d)} · Auth: {esc(a)}</div>'] for m, p, d, a in mock_api.ENDPOINTS]
            html_table(["Method", "Endpoint"], rows, mono_cols=(1,))
            st.caption(f"Base URL: {mock_api.BASE_URL} · Bearer token: {mock_api.DEMO_BEARER_TOKEN} · "
                       f"X-API-Key: {mock_api.DEMO_API_KEY} · Basic: demo / demo")
            st.button("Load: GET members (no auth)", on_click=load_demo, args=("api", "open"), width="stretch",
                      key="demo_open", icon=":material/input:")
            st.button("Load: GET secure members (Bearer)", on_click=load_demo, args=("api", "bearer"),
                      width="stretch", key="demo_bearer", icon=":material/lock:")
            st.button("Load: POST member search", on_click=load_demo, args=("api", "post"), width="stretch",
                      key="demo_post", icon=":material/send:")
        with st.container(border=True):
            section("Implementation status")
            status_rows = [
                ["Endpoint, method, headers, parameters", badge("Functional", "ok")],
                ["No auth / API Key / Bearer / Basic", badge("Functional", "ok")],
                ["Live connection test & response preview", badge("Functional", "ok")],
                ["Auto-mapping of API fields", badge("Functional", "ok")],
                ["Scheduled polling / pagination", badge("Not in POC scope", "muted")],
                ["OAuth 2.0 & enterprise orchestration", badge("Not in POC scope", "muted")],
            ]
            html_table(["Capability", "Status"], status_rows)

    test = st.session_state.api_result
    if test:
        st.write("")
        with st.container(border=True):
            section("Response Preview")
            render_result(test)
            if test["df"] is not None and test["result"].ok:
                st.divider()
                ready = bool(st.session_state.p_api_name.strip() and st.session_state.p_api_broker.strip())
                c1, c2 = st.columns([1.4, 3], vertical_alignment="center")
                c1.button("Continue onboarding with this API", type="primary", icon=":material/arrow_forward:",
                          on_click=_continue_to_wizard, disabled=not ready, key="api_to_wizard")
                c2.caption("Opens Step 2 of the integration wizard with these records loaded for mapping, "
                           "validation and activation." if ready else
                           "Enter an Integration Name and Broker Name above to continue.")
            st.download_button("Download configuration (JSON, secrets removed)",
                               json.dumps(redacted(test["config"]), indent=2), file_name="api_configuration.json",
                               mime="application/json", icon=":material/download:", key="api_cfg_dl")
