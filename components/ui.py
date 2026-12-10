"""Shared visual building blocks: CSS theme, header, KPI cards, badges, stepper."""
from __future__ import annotations

import html

import streamlit as st

NAVY = "#13315C"
TEAL = "#0F9D8A"
AMBER = "#C77700"
RED = "#C0392B"

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
.stApp, .stApp p, .stApp label, .stApp input, .stApp textarea, .stApp button, .stMarkdown {
  font-family: 'Inter', -apple-system, 'Segoe UI', Roboto, sans-serif;
}
.block-container { padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1320px; }
[data-testid="stHeader"] { background: transparent; }
[data-testid="stDecoration"] { display: none; }
h1, h2, h3 { color: #0B2545; letter-spacing: -0.01em; }

/* Sidebar */
[data-testid="stSidebar"] .stButton button {
  justify-content: flex-start; border: none; background: transparent;
  color: #C9D5E6; font-weight: 500; padding: 0.55rem 0.8rem;
}
[data-testid="stSidebar"] .stButton button:hover { background: rgba(255,255,255,0.07); color: #fff; }
[data-testid="stSidebar"] .stButton button[kind="primary"] {
  background: rgba(46,196,182,0.16); color: #FFFFFF; box-shadow: inset 3px 0 0 #2EC4B6;
}
.nc-brand { display:flex; align-items:center; gap:10px; padding: 4px 4px 18px 4px; }
.nc-logo { width:38px; height:38px; border-radius:10px; display:flex; align-items:center; justify-content:center;
  background: linear-gradient(135deg,#2EC4B6,#1B6CA8); color:#fff; font-weight:700; font-size:17px; }
.nc-brand-name { font-size:20px; font-weight:700; color:#fff; line-height:1.1; }
.nc-brand-name span { color:#2EC4B6; }
.nc-brand-sub { font-size:11px; color:#8FA3BF; letter-spacing:.08em; text-transform:uppercase; }
.nc-side-foot { font-size:12px; color:#8FA3BF; line-height:1.7; border-top:1px solid #1E3E6B; padding-top:12px; margin-top:8px; }
.nc-dot { display:inline-block; width:8px; height:8px; border-radius:50%; margin-right:6px; }

/* Page header */
.nc-header { background: linear-gradient(120deg,#0B2545 0%,#13315C 60%,#1B4F80 100%);
  border-radius: 16px; padding: 22px 28px; color: #fff; margin-bottom: 22px;
  display:flex; justify-content:space-between; align-items:center; gap:16px; flex-wrap:wrap;
  box-shadow: 0 6px 20px rgba(11,37,69,0.18); }
.nc-header h1 { color:#fff; font-size:26px; margin:0; padding:0; font-weight:700; }
.nc-header p { color:#BFD0E6; margin:4px 0 0 0; font-size:14.5px; }
.nc-pill { background: rgba(46,196,182,0.18); border:1px solid rgba(46,196,182,0.55); color:#BFF3EC;
  padding:6px 14px; border-radius:999px; font-size:12px; font-weight:600; letter-spacing:.06em; white-space:nowrap; }

/* KPI cards */
.kpi-card { background:#fff; border:1px solid #E3E8EF; border-radius:14px; padding:16px 18px;
  box-shadow: 0 1px 3px rgba(16,24,40,0.05); position:relative; overflow:hidden; height:100%; }
.kpi-card:before { content:""; position:absolute; left:0; top:0; bottom:0; width:4px; background: var(--accent,#13315C); }
.kpi-label { font-size:12px; text-transform:uppercase; letter-spacing:.06em; color:#5B6B82; font-weight:600; }
.kpi-value { font-size:30px; font-weight:700; color:#0B2545; margin-top:4px; line-height:1.2; }
.kpi-sub { font-size:12.5px; color:#6B7A90; margin-top:2px; }

/* Section titles */
.nc-section { font-size:17px; font-weight:650; color:#0B2545; margin: 6px 0 2px 0; }
.nc-caption { font-size:13.5px; color:#5B6B82; margin-bottom: 10px; }

/* Badges */
.badge { display:inline-block; padding:3px 10px; border-radius:999px; font-size:12px; font-weight:600; white-space:nowrap; }
.b-ok { background:#E3F6F2; color:#0B7A6B; }
.b-manual { background:#E6EEFA; color:#1B4F80; }
.b-warn { background:#FFF3DC; color:#9A5B00; }
.b-err { background:#FDE8E6; color:#A93226; }
.b-muted { background:#EEF1F5; color:#5B6B82; }
.b-preview { background:#EFE9FB; color:#5B3E99; }
.chip { display:inline-block; padding:3px 9px; margin:2px 4px 2px 0; border-radius:6px; background:#EEF2F7;
  border:1px solid #DDE3EC; font-family: 'SFMono-Regular', Consolas, monospace; font-size:12.5px; color:#1B2433; }

/* Stepper */
.stepper { display:flex; gap:0; margin: 4px 0 20px 0; background:#fff; border:1px solid #E3E8EF; border-radius:14px; padding:14px 18px; }
.step { flex:1; display:flex; align-items:center; gap:10px; color:#8A97AB; font-size:14px; font-weight:500; }
.step .num { width:30px; height:30px; border-radius:50%; display:flex; align-items:center; justify-content:center;
  border:2px solid #CBD4E1; font-weight:700; font-size:13px; background:#fff; flex-shrink:0; }
.step.active { color:#0B2545; font-weight:650; }
.step.active .num { border-color:#13315C; background:#13315C; color:#fff; }
.step.done { color:#0B7A6B; }
.step.done .num { border-color:#0F9D8A; background:#0F9D8A; color:#fff; }
.step .bar { flex:1; height:2px; background:#E3E8EF; margin: 0 12px; }
.step.done .bar { background:#0F9D8A; }
.step small { display:block; font-size:12px; color:#8A97AB; font-weight:400; }

/* Mapping grid */
.map-head { font-size:12px; text-transform:uppercase; letter-spacing:.06em; color:#5B6B82; font-weight:600; padding: 2px 0 6px 0; }
.map-field { font-weight:650; color:#0B2545; font-family: Consolas, monospace; font-size:14px; }
.map-desc { font-size:12.5px; color:#6B7A90; }
.map-sample { font-size:12.5px; color:#3B4A5F; font-family: Consolas, monospace; padding-top:6px; }

/* Simple HTML tables */
table.nc-table { width:100%; border-collapse:separate; border-spacing:0; font-size:13.5px; background:#fff;
  border:1px solid #E3E8EF; border-radius:12px; overflow:hidden; }
table.nc-table td { overflow-wrap:anywhere; }
table.nc-table th { white-space:nowrap; }
[data-testid="stSidebar"] .stButton button > div { justify-content:flex-start; width:100%; }
table.nc-table th { background:#F4F6FA; color:#5B6B82; text-align:left; font-weight:600; font-size:12px;
  text-transform:uppercase; letter-spacing:.05em; padding:10px 14px; border-bottom:1px solid #E3E8EF; }
table.nc-table td { padding:10px 14px; border-bottom:1px solid #EEF1F5; color:#1B2433; }
table.nc-table tr:last-child td { border-bottom:none; }
table.nc-table td.mono { font-family: Consolas, monospace; font-size:13px; }

/* Source cards */
.src-card { border-radius:14px; padding:4px 2px; }
.src-title { font-size:16px; font-weight:650; color:#0B2545; }
.src-desc { font-size:13px; color:#5B6B82; margin: 4px 0 8px 0; }
.ok-panel { background:#E9F8F5; border:1px solid #9ADFD3; border-radius:12px; padding:16px 20px; color:#0B5E52; }
.ok-panel b { color:#08483F; }
div[data-testid="stVerticalBlockBorderWrapper"] { background: #FFFFFF; }
</style>
"""


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def esc(value) -> str:
    return html.escape(str(value))


def page_header(title: str, subtitle: str, pill: str = "HCSC POC") -> None:
    st.markdown(
        f"""<div class="nc-header"><div><h1>{esc(title)}</h1><p>{esc(subtitle)}</p></div>
        <div class="nc-pill">{esc(pill)}</div></div>""",
        unsafe_allow_html=True,
    )


def kpi(label: str, value, sub: str = "", accent: str = NAVY) -> None:
    st.markdown(
        f"""<div class="kpi-card" style="--accent:{accent}"><div class="kpi-label">{esc(label)}</div>
        <div class="kpi-value">{esc(value)}</div><div class="kpi-sub">{esc(sub) or '&nbsp;'}</div></div>""",
        unsafe_allow_html=True,
    )


def kpi_row(items: list[tuple]) -> None:
    cols = st.columns(len(items))
    for col, item in zip(cols, items):
        with col:
            kpi(*item)


def badge(text: str, kind: str = "muted") -> str:
    return f'<span class="badge b-{kind}">{esc(text)}</span>'


def chips(values) -> str:
    return "".join(f'<span class="chip">{esc(v)}</span>' for v in values)


def section(title: str, caption: str = "") -> None:
    st.markdown(f'<div class="nc-section">{esc(title)}</div>', unsafe_allow_html=True)
    if caption:
        st.markdown(f'<div class="nc-caption">{esc(caption)}</div>', unsafe_allow_html=True)


def stepper(current: int, completed: set[int]) -> None:
    steps = [("Select Data Source", "Source & details"), ("Upload & Map Fields", "Auto + manual mapping"),
             ("Validate & Activate", "Quality checks & save")]
    parts = []
    for i, (name, sub) in enumerate(steps, start=1):
        state = "active" if i == current else ("done" if i in completed else "")
        num = "&#10003;" if state == "done" else str(i)
        bar = '<div class="bar"></div>' if i < len(steps) else ""
        parts.append(f'<div class="step {state}"><div class="num">{num}</div>'
                     f'<div>{esc(name)}<small>{esc(sub)}</small></div>{bar}</div>')
    st.markdown(f'<div class="stepper">{"".join(parts)}</div>', unsafe_allow_html=True)


def html_table(headers: list[str], rows: list[list[str]], mono_cols: tuple[int, ...] = ()) -> None:
    """Rows may contain pre-escaped HTML (badges); plain strings are escaped by the caller."""
    head = "".join(f"<th>{esc(h)}</th>" for h in headers)
    body = "".join(
        "<tr>" + "".join(f'<td class="{"mono" if i in mono_cols else ""}">{c}</td>' for i, c in enumerate(r)) + "</tr>"
        for r in rows
    )
    st.markdown(f'<table class="nc-table"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>',
                unsafe_allow_html=True)


def status_badge(status: str) -> str:
    return badge(status, {"Active": "ok", "Inactive": "muted", "Draft": "warn"}.get(status, "muted"))
