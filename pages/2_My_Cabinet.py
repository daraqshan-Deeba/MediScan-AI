"""My Cabinet page: search, filter by expiry, inspect details, delete, and follow-up chat."""

from __future__ import annotations

import streamlit as st

from utils.api_client import (
    chat_followup_api,
    delete_medicine_api,
    get_chat_history_api,
    list_cabinet_api,
)
from utils.ui_helpers import (
    apply_accessible_styles,
    format_field,
    render_disclaimer_banner,
    render_expiry_badge,
    render_footer_disclaimer,
    require_disclaimer_acknowledgement,
)

st.set_page_config(page_title="My Cabinet — MediScan AI", page_icon="🗄️", layout="wide")
apply_accessible_styles()
st.title("🗄️ My Medicine Cabinet")
render_disclaimer_banner()

if not require_disclaimer_acknowledgement():
    st.stop()

col_s, col_f = st.columns([2, 1])
with col_s:
    search_query = st.text_input("Search by brand, generic name, manufacturer, or note", "")
with col_f:
    expiry_filter = st.selectbox(
        "Filter by expiry status",
        ["All", "Expired", "Expiring within 30 days", "Valid", "Unknown"],
    )

medicines = list_cabinet_api(search=search_query)

filtered = []
for med in medicines:
    exp = med.get("expiry_status") or {}
    if expiry_filter == "All" or exp.get("status") == expiry_filter:
        filtered.append((med, exp))

if not filtered:
    st.info("No saved medicines match your filter yet. Scan a medicine on the Scan Medicine page to add one.")
else:
    for med, exp in filtered:
        med_id = med["id"]
        title = med.get("brand_name") or med.get("generic_name") or f"Medicine #{med_id}"
        subtitle = f"{med.get('generic_name') or 'Unknown ingredient'} • {med.get('strength') or 'Strength N/A'}"
        with st.expander(f"💊 {title} — {subtitle} [{exp.get('status', 'Unknown')}]", expanded=False):
            render_expiry_badge(exp)
            c1, c2 = st.columns(2)
            with c1:
                st.markdown(f"**Brand Name:** {format_field(med.get('brand_name'))}")
                st.markdown(f"**Generic Name:** {format_field(med.get('generic_name'))}")
                st.markdown(f"**Strength:** {format_field(med.get('strength'))}")
                st.markdown(f"**Dosage Form:** {format_field(med.get('dosage_form'))}")
                st.markdown(f"**Manufacturer:** {format_field(med.get('manufacturer'))}")
            with c2:
                st.markdown(f"**Batch Number:** {format_field(med.get('batch_number'))}")
                st.markdown(f"**Manufacturing Date:** {format_field(med.get('manufacturing_date'))}")
                st.markdown(f"**Expiry Date:** {format_field(med.get('expiry_date'))}")
                st.markdown(f"**Storage:** {format_field(med.get('storage_instructions'))}")
                st.markdown(f"**Personal Notes:** {format_field(med.get('notes'))}")

            if med.get("explanation_text"):
                st.markdown("**Saved Explanation:**")
                st.markdown(med["explanation_text"])

            # Follow-up chat for this saved medicine
            st.divider()
            st.markdown("**Ask a follow-up question about this saved medicine:**")
            history_records = get_chat_history_api(med_id)
            for h in history_records:
                with st.chat_message(h["role"]):
                    st.markdown(h["message"])

            with st.form(f"cab_chat_form_{med_id}"):
                q_text = st.text_input("Question", key=f"cab_q_{med_id}")
                ask = st.form_submit_button("Ask")
                if ask and q_text.strip():
                    chat_followup_api(
                        {
                            "question": q_text.strip(),
                            "medicine_id": med_id,
                            "language": st.session_state.get("language", "English"),
                        }
                    )
                    st.rerun()

            if st.button("🗑️ Delete from Cabinet", key=f"del_med_{med_id}"):
                delete_medicine_api(med_id)
                st.success("Deleted from cabinet.")
                st.rerun()

render_footer_disclaimer()
