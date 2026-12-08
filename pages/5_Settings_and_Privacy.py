"""Settings and Privacy page: language, notifications, export, and delete all data (FR-18)."""

from __future__ import annotations

import json
import streamlit as st

from utils.api_client import (
    delete_all_data_api,
    get_settings_api,
    list_cabinet_api,
    update_settings_api,
)
from utils.config import SUPPORTED_LANGUAGES
from utils.ui_helpers import (
    apply_accessible_styles,
    render_disclaimer_banner,
    render_footer_disclaimer,
)

st.set_page_config(page_title="Settings & Privacy — MediScan AI", page_icon="⚙️", layout="wide")
apply_accessible_styles()
st.title("⚙️ Settings & Privacy")
render_disclaimer_banner()

settings = get_settings_api()

st.subheader("Preferences")
lang = st.selectbox(
    "Default Language",
    SUPPORTED_LANGUAGES,
    index=SUPPORTED_LANGUAGES.index(settings["language"])
    if settings.get("language") in SUPPORTED_LANGUAGES
    else 0,
)
channel = st.selectbox(
    "Preferred Notification Channel",
    ["in-app", "telegram", "email"],
    index=["in-app", "telegram", "email"].index(settings["notification_channel"])
    if settings.get("notification_channel") in ["in-app", "telegram", "email"]
    else 0,
)

if st.button("Save Settings", type="primary"):
    update_settings_api(language=lang, notification_channel=channel)
    st.session_state["language"] = lang
    st.success("Settings saved.")

st.subheader("Privacy Notice & Data Control")
st.markdown(
    """
    - **Minimal Data Storage:** Uploaded photos are processed in memory for label reading and are **not** stored on disk by default.
    - **Local Cabinet Storage:** Saved medicine fields, reminders, and chat history are stored locally in your SQLite database (`data/mediscan.db`).
    - **External AI Processing:** When you scan or chat, the image and query text are sent to Google Gemini API under your configured API key. Do not upload other people's private medical records without consent.
    """
)

medicines = list_cabinet_api()
st.download_button(
    "⬇️ Export My Cabinet (JSON)",
    data=json.dumps(medicines, indent=2),
    file_name="mediscan_cabinet_export.json",
    mime="application/json",
)

st.divider()
st.subheader("Delete All My Data")
confirm_delete = st.checkbox("I understand this will permanently delete all saved medicines, reminders, and chat history.")
if st.button("🗑️ Delete All Data", disabled=not confirm_delete):
    delete_all_data_api()
    for key in ("last_scan_result", "scan_chat_history", "saved_medicine_id", "disclaimer_accepted"):
        st.session_state.pop(key, None)
    st.success("All stored cabinet data, reminders, and chat history have been deleted.")

render_footer_disclaimer()
