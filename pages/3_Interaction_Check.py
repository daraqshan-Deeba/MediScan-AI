"""Interaction Check page: compare saved medicines via backend API."""

from __future__ import annotations

import streamlit as st

from utils.api_client import check_interactions_api, list_cabinet_api
from utils.ui_helpers import (
    apply_accessible_styles,
    render_disclaimer_banner,
    render_footer_disclaimer,
    require_disclaimer_acknowledgement,
)

st.set_page_config(page_title="Interaction Check — MediScan AI", page_icon="⚠️", layout="wide")
apply_accessible_styles()
st.title("⚠️ Medicine Interaction Check")
render_disclaimer_banner()

if not require_disclaimer_acknowledgement():
    st.stop()

medicines = list_cabinet_api()
if len(medicines) < 2:
    st.info("Add at least 2 medicines to **My Cabinet** to check for possible interactions.")
else:
    options = {
        f"#{m['id']}: {m.get('brand_name') or m.get('generic_name') or 'Unnamed'} ({m.get('generic_name') or 'Unknown ingredient'})": m["id"]
        for m in medicines
    }
    selected_labels = st.multiselect(
        "Select medicines to compare",
        list(options.keys()),
        default=list(options.keys()),
    )
    use_lookup = st.checkbox("Also cross-check curated reference interaction text", value=True)

    if st.button("Run Interaction Check", type="primary"):
        selected_ids = [options[lbl] for lbl in selected_labels]
        if len(selected_ids) < 2:
            st.warning("Please select at least 2 medicines.")
        else:
            findings = check_interactions_api(selected_ids, use_lookup_fallback=use_lookup)
            if not findings:
                st.success(
                    "No known interactions were flagged in the reference dataset for the selected medicines. "
                    "Always verify with a doctor or pharmacist, as no database covers every medicine."
                )
            else:
                st.warning(f"Found {len(findings)} potential interaction caution(s):")
                for item in findings:
                    sev_color = {"high": "🔴", "moderate": "🟠", "caution": "🟡"}.get(item["severity"], "🟡")
                    with st.container(border=True):
                        st.markdown(
                            f"### {sev_color} {item['medicine_a']} ↔ {item['medicine_b']} "
                            f"(`{item['severity'].upper()}`)"
                        )
                        st.write(item["description"])
                        st.caption(f"Source: {item['source']}")

render_footer_disclaimer()
