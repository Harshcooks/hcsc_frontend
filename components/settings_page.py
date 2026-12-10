"""Basic settings: synonym dictionary, sample data, local storage."""
from __future__ import annotations

import streamlit as st

from components.ui import badge, chips, esc, html_table, page_header, section
from services import integration_manager as im
from services import mock_api
from services.field_mapper import (DEFAULT_SYNONYMS, FUZZY_THRESHOLD, KEYWORD_RULES, STANDARD_FIELDS,
                                   load_custom_synonyms, save_custom_synonyms)
from services.sample_data import ensure_sample_files
from utils.helpers import INTEGRATIONS_FILE, SAMPLE_DIR


def render() -> None:
    page_header("Settings", "Mapping rules, sample data and local configuration storage.")

    with st.container(border=True):
        section("Field synonym dictionary",
                "Matching is case-insensitive and ignores spaces, underscores and punctuation. "
                f"Fuzzy matches need ≥ {int(FUZZY_THRESHOLD * 100)}% similarity; keyword rules catch names like 'planType'.")
        custom = load_custom_synonyms()
        rows = []
        for field in STANDARD_FIELDS:
            kw = " + ".join("(" + " | ".join(g) + ")" for g in KEYWORD_RULES[field])
            rows.append([f"<b>{esc(field)}</b>", chips(DEFAULT_SYNONYMS[field]) +
                         (chips(custom.get(field, [])).replace('class="chip"', 'class="chip" style="background:#E3F6F2"')
                          if custom.get(field) else ""), f'<span class="map-desc">{esc(kw)}</span>'])
        html_table(["NuuCare Field", "Recognized Source Column Names", "Keyword Rule"], rows)
        st.write("")
        st.markdown('<div class="nc-caption">Add custom synonyms (comma-separated). They are saved to '
                    '<span class="chip">data/synonyms.json</span> and used by Auto Mapping immediately.</div>',
                    unsafe_allow_html=True)
        with st.form("synonyms_form", border=False):
            cols = st.columns(len(STANDARD_FIELDS))
            values = {}
            for col, field in zip(cols, STANDARD_FIELDS):
                values[field] = col.text_input(field, value=", ".join(custom.get(field, [])))
            if st.form_submit_button("Save synonyms", type="primary", icon=":material/save:"):
                save_custom_synonyms({f: [s.strip() for s in v.split(",") if s.strip()] for f, v in values.items()})
                st.success("Custom synonyms saved.", icon=":material/check_circle:")
                st.rerun()

    c1, c2 = st.columns(2, gap="medium")
    with c1:
        with st.container(border=True):
            section("Sample data", f"Location: data/sample_files ({len(list(SAMPLE_DIR.glob('*')))} files)")
            if st.button("Regenerate sample files", icon=":material/refresh:", key="regen"):
                written = ensure_sample_files(force=True)
                st.success(f"Regenerated: {', '.join(written)}")
    with c2:
        with st.container(border=True):
            section("Local configuration store", f"File: data/{INTEGRATIONS_FILE.name}")
            stats = im.overview_stats()
            st.markdown(f"{badge(str(stats['total']) + ' integrations', 'manual')} &nbsp; "
                        f"{badge('Mock API ' + ('online' if mock_api.is_running() else 'offline'), 'ok' if mock_api.is_running() else 'warn')}",
                        unsafe_allow_html=True)
            st.write("")
            confirm = st.checkbox("I understand this deletes all saved integrations", key="confirm_wipe")
            if st.button("Delete all integrations", icon=":material/delete_forever:", disabled=not confirm, key="wipe"):
                im.delete_all()
                st.success("All integrations deleted.")
