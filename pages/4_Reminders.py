"""Reminders page: schedule dose or expiry reminders via backend API."""

from __future__ import annotations

import streamlit as st

from utils.api_client import (
    create_reminder_api,
    delete_reminder_api,
    list_cabinet_api,
    list_reminders_api,
    toggle_reminder_api,
)
from utils.ui_helpers import (
    apply_accessible_styles,
    render_disclaimer_banner,
    render_footer_disclaimer,
    require_disclaimer_acknowledgement,
)

st.set_page_config(page_title="Reminders — MediScan AI", page_icon="⏰", layout="wide")
apply_accessible_styles()
st.title("⏰ Dose & Expiry Reminders")
render_disclaimer_banner()

if not require_disclaimer_acknowledgement():
    st.stop()

medicines = list_cabinet_api()
if not medicines:
    st.info("Save a medicine to **My Cabinet** first to set reminders.")
else:
    med_map = {
        f"{m.get('brand_name') or m.get('generic_name') or 'Medicine'} (#{m['id']})": m["id"]
        for m in medicines
    }
    with st.form("create_reminder_form"):
        st.subheader("Create a New Reminder")
        c1, c2 = st.columns(2)
        with c1:
            selected_med_label = st.selectbox("Medicine", list(med_map.keys()))
            r_type = st.selectbox("Reminder Type", ["dose", "expiry"])
            r_time = st.text_input("Time or Date (e.g. 08:00 AM or 2027-07-15)", value="09:00 AM")
        with c2:
            r_repeat = st.selectbox("Repeat", ["daily", "weekly", "one-time"])
            r_channel = st.selectbox("Notification Channel", ["in-app", "telegram", "email"])
            r_target = st.text_input("Optional Telegram Chat ID / Email override", value="")

        submitted = st.form_submit_button("Save Reminder", type="primary")
        if submitted:
            resp = create_reminder_api(
                {
                    "medicine_id": med_map[selected_med_label],
                    "reminder_type": r_type,
                    "time_str": r_time.strip(),
                    "repeat_rule": r_repeat,
                    "channel": r_channel,
                    "target": r_target.strip() or None,
                }
            )
            st.success("Reminder saved.")
            if r_channel in {"telegram", "email"}:
                if resp.get("alert_sent"):
                    st.info(resp.get("alert_message"))
                else:
                    st.warning(resp.get("alert_message"))

st.subheader("Active & Saved Reminders")
reminders = list_reminders_api()
if not reminders:
    st.caption("No reminders created yet.")
else:
    for rem in reminders:
        rem_id = rem["id"]
        with st.container(border=True):
            c1, c2, c3 = st.columns([3, 1, 1])
            with c1:
                status_str = "🟢 Active" if rem["active"] else "⚪ Paused"
                st.markdown(
                    f"**{rem['medicine_name']}** — `{rem['type']}` at `{rem['time']}` "
                    f"({rem['repeat_rule']}) via `{rem['channel']}` • {status_str}"
                )
            with c2:
                btn_label = "Pause" if rem["active"] else "Resume"
                if st.button(btn_label, key=f"tog_rem_{rem_id}"):
                    toggle_reminder_api(rem_id, not rem["active"])
                    st.rerun()
            with c3:
                if st.button("Delete", key=f"del_rem_{rem_id}"):
                    delete_reminder_api(rem_id)
                    st.rerun()

render_footer_disclaimer()
