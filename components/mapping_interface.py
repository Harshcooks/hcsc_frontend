"""Field-mapping UI. Selections are stored in the wizard state and drive the transformation."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from components.ui import badge, chips, esc, section
from services import integration_manager as im
from services.field_mapper import (METHOD_LABELS, STANDARD_FIELDS, duplicate_sources, mapping_completion,
                                   parse_date, suggest_mappings)

NOT_MAPPED = "— Not mapped —"


def load_dataframe(wiz: dict, df: pd.DataFrame, name: str, sig, fmt: str) -> None:
    """Attach a new source dataset to the wizard and compute automatic mapping suggestions."""
    wiz.update(df=df, file_name=name, file_sig=sig, source_format=fmt, validation=None,
               validated_mapping=None, activated=None, load_error=None)
    wiz["suggestions"] = suggest_mappings(list(df.columns))
    preset = wiz.get("preset")
    if preset and all(c in df.columns for c in preset["mapping"].values() if c):
        # Re-running a saved integration: reuse its stored mapping as-is.
        wiz["mapping"] = dict(preset["mapping"])
        wiz["methods"] = {f: "saved" if c else None for f, c in preset["mapping"].items()}
    else:
        apply_auto(wiz)
    wiz["map_ver"] += 1


def apply_auto(wiz: dict) -> None:
    wiz["mapping"] = {f: s["column"] for f, s in wiz["suggestions"].items()}
    wiz["methods"] = {f: s["method"] for f, s in wiz["suggestions"].items()}
    wiz["map_ver"] += 1


def _auto_cb():
    apply_auto(st.session_state.wiz)


def _reset_cb():
    wiz = st.session_state.wiz
    wiz["mapping"] = {f: None for f in STANDARD_FIELDS}
    wiz["methods"] = {f: None for f in STANDARD_FIELDS}
    wiz["map_ver"] += 1


def _apply_saved_cb(integration_id: str):
    wiz = st.session_state.wiz
    rec = im.get_integration(integration_id)
    if rec:
        wiz["mapping"] = {f: rec["mapping"].get(f) for f in STANDARD_FIELDS}
        wiz["methods"] = {f: "saved" if c else None for f, c in wiz["mapping"].items()}
        wiz["map_ver"] += 1


def field_status(wiz: dict, field: str) -> tuple[str, str]:
    """Return (label, badge kind) for a field's current mapping state."""
    col = wiz["mapping"].get(field)
    if not col:
        return ("Unmapped", "err") if STANDARD_FIELDS[field]["required"] else ("Unmapped", "warn")
    method = wiz["methods"].get(field)
    if method == "saved":
        return "Saved config", "ok"
    sug = wiz["suggestions"].get(field, {})
    if sug.get("column") == col and sug.get("method"):
        return f"Auto-mapped · {METHOD_LABELS[sug['method']].split()[0]} {int(sug['confidence'] * 100)}%", "ok"
    return "Manually mapped", "manual"


def _sample_preview(df: pd.DataFrame, field: str, col: str | None) -> str:
    if not col or col not in df.columns:
        return '<span style="color:#A93226">No source column selected</span>'
    values = [v for v in df[col].tolist() if v][:3]
    if field == "date_of_birth":
        shown = []
        for v in values:
            p = parse_date(v)
            shown.append(f"{v} → {p.strftime('%Y-%m-%d')}" if p is not None and p.strftime('%Y-%m-%d') != v else v)
        values = shown
    return esc(", ".join(values)) if values else "(all blank)"


def compatible_saved(df: pd.DataFrame) -> list[dict]:
    return [i for i in im.list_integrations()
            if i.get("mapping") and all(c in df.columns for c in i["mapping"].values() if c)
            and any(i["mapping"].values())]


def render_mapping(wiz: dict) -> None:
    df: pd.DataFrame = wiz["df"]
    options = [NOT_MAPPED] + list(df.columns)
    ver = wiz["map_ver"]

    section("Field Mapping",
            "Source columns are matched to the NuuCare standard model automatically. "
            "Override any suggestion with the dropdowns — your selection drives the normalized output.")

    a1, a2, a3 = st.columns([1.1, 1.1, 3])
    a1.button("Auto Mapping", icon=":material/auto_fix_high:", on_click=_auto_cb, width="stretch",
              help="Re-run synonym / fuzzy / keyword matching on the source columns")
    a2.button("Reset Mapping", icon=":material/restart_alt:", on_click=_reset_cb, width="stretch",
              help="Clear every mapping")
    saved = compatible_saved(df)
    if saved:
        with a3:
            c1, c2 = st.columns([2.2, 1])
            choice = c1.selectbox("Reuse saved configuration", [s["id"] for s in saved], label_visibility="collapsed",
                                  format_func=lambda i: "Reuse mapping from: " + next(s["name"] for s in saved if s["id"] == i),
                                  key=f"reuse_pick_{ver}")
            c2.button("Apply", icon=":material/history:", on_click=_apply_saved_cb, args=(choice,), width="stretch")

    with st.container(border=True):
        h = st.columns([2.1, 2.4, 1.9, 2.6])
        for col, title in zip(h, ["NuuCare Field", "Detected Source Column", "Mapping Status", "Sample Values"]):
            col.markdown(f'<div class="map-head">{title}</div>', unsafe_allow_html=True)
        for field, spec in STANDARD_FIELDS.items():
            c = st.columns([2.1, 2.4, 1.9, 2.6], vertical_alignment="center")
            req = ' <span style="color:#A93226">*</span>' if spec["required"] else ""
            c[0].markdown(f'<div class="map-field">{field}{req}</div><div class="map-desc">{esc(spec["description"])}</div>',
                          unsafe_allow_html=True)
            current = wiz["mapping"].get(field)
            idx = options.index(current) if current in options else 0
            picked = c[1].selectbox(f"Source column for {field}", options, index=idx,
                                    key=f"map_{field}_{ver}", label_visibility="collapsed")
            new_val = None if picked == NOT_MAPPED else picked
            if new_val != current:
                wiz["mapping"][field] = new_val
                wiz["methods"][field] = None
            label, kind = field_status(wiz, field)
            c[2].markdown(badge(label, kind), unsafe_allow_html=True)
            c[3].markdown(f'<div class="map-sample">{_sample_preview(df, field, wiz["mapping"].get(field))}</div>',
                          unsafe_allow_html=True)

    completion = mapping_completion(wiz["mapping"])
    st.progress(completion / 100, text=f"Mapping completion: {completion:.0f}% "
                f"({sum(1 for v in wiz['mapping'].values() if v)} of {len(STANDARD_FIELDS)} NuuCare fields)")

    unmapped = [f for f in STANDARD_FIELDS if not wiz["mapping"].get(f)]
    dups = duplicate_sources(wiz["mapping"])
    used = {v for v in wiz["mapping"].values() if v}
    unused = [c for c in df.columns if c not in used]
    if unmapped:
        st.warning(f"Unmapped required field(s): **{', '.join(unmapped)}**. Every record will be reported "
                   "as an exception for these fields until a source column is selected.", icon=":material/warning:")
    if dups:
        st.error(f"Source column(s) mapped to more than one NuuCare field: **{', '.join(dups)}**. "
                 "Please check the mapping.", icon=":material/error:")
    if not unmapped and not dups:
        st.success("All NuuCare fields are mapped.", icon=":material/check_circle:")
    if unused:
        st.markdown(f'<div class="nc-caption">Source columns not used in the NuuCare model (ignored): '
                    f'{chips(unused)}</div>', unsafe_allow_html=True)
