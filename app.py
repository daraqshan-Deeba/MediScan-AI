"""MediScan AI home dashboard."""

from __future__ import annotations

import streamlit as st

from utils.api_client import (
    get_settings_api,
    list_cabinet_api,
    list_reminders_api,
    update_settings_api,
)
from utils.config import SUPPORTED_LANGUAGES
from utils.ui_helpers import (
    apply_accessible_styles,
    render_disclaimer_banner,
    render_footer_disclaimer,
)

st.set_page_config(
    page_title="MediScan AI",
    page_icon="💊",
    layout="wide",
    initial_sidebar_state="expanded",
)

apply_accessible_styles()
settings = get_settings_api()

if "language" not in st.session_state:
    st.session_state["language"] = settings.get("language") or "English"
if settings.get("disclaimer_acknowledged_at") is not None:
    st.session_state["disclaimer_accepted"] = True

with st.sidebar:
    st.markdown("#### Dashboard appearance")
    dashboard_style = st.radio(
        "Choose a layout",
        ["Modern", "Classic"],
        horizontal=True,
        label_visibility="collapsed",
        key="dashboard_style",
    )
    st.markdown("#### Explanation language")
    chosen_lang = st.selectbox(
        "Choose a language",
        SUPPORTED_LANGUAGES,
        index=SUPPORTED_LANGUAGES.index(st.session_state["language"])
        if st.session_state["language"] in SUPPORTED_LANGUAGES
        else 0,
        label_visibility="collapsed",
    )
    if chosen_lang != st.session_state["language"]:
        st.session_state["language"] = chosen_lang
        update_settings_api(language=chosen_lang)

if dashboard_style == "Classic":
    st.title("💊 MediScan AI — Medicine Label Reader Agent")
    st.caption(
        "Plain-language medicine label reader with verification, expiry checks, "
        "cabinet memory, and safety guardrails."
    )
else:
    st.markdown(
        """
        <section class="mediscan-hero">
            <div class="mediscan-hero-eyebrow">Your medicine wellness companion</div>
            <h1>Know your medicines.<br>Feel more confident.</h1>
            <p>Understand medicine labels, keep track of expiry dates, and organize your cabinet in one place.</p>
        </section>
        """,
        unsafe_allow_html=True,
    )

render_disclaimer_banner()

if not st.session_state.get("disclaimer_accepted"):
    st.subheader("Welcome — Please Read Before Starting")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown(
            """
            ### What MediScan AI Does
            - Reads printed medicine strips, boxes, and bottles from your photo.
            - Checks expiry dates using deterministic calendar math.
            - Looks up drug information and explains it in **English, Telugu, or Hindi**.
            - Helps organize saved medicines, interaction checks, and reminders.
            """
        )
    with col2:
        st.markdown(
            """
            ### What MediScan AI Never Does
            - Does **not** diagnose an illness or suggest treatment.
            - Does **not** recommend or change personal doses.
            - Does **not** identify loose pills by shape or colour.
            - Does **not** replace a doctor, pharmacist, or emergency services.
            """
        )

    agree = st.checkbox(
        "I understand that MediScan AI is an information tool only and I will consult a qualified doctor or pharmacist for medical advice."
    )
    if st.button("Accept & Open MediScan AI", type="primary", disabled=not agree):
        update_settings_api(acknowledge_disclaimer=True)
        st.session_state["disclaimer_accepted"] = True
        st.rerun()
else:
    medicines = list_cabinet_api()
    reminders = list_reminders_api()
    expired_count = sum(
        1 for medicine in medicines
        if (medicine.get("expiry_status") or {}).get("status") == "Expired"
    )
    soon_count = sum(
        1 for medicine in medicines
        if (medicine.get("expiry_status") or {}).get("status") == "Expiring within 30 days"
    )
    active_reminders = sum(1 for reminder in reminders if reminder.get("active"))

    if dashboard_style == "Classic":
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Saved in Cabinet", len(medicines))
        m2.metric("Expired", expired_count)
        m3.metric("Expiring <= 30 Days", soon_count)
        m4.metric("Active Reminders", active_reminders)

        st.subheader("Get Started")
        c1, c2, c3 = st.columns(3)
        with c1:
            st.markdown("### 📷 Scan a Medicine")
            st.write("Upload a label photo or use your camera for a verified plain-language breakdown.")
            st.page_link("pages/1_Scan_Medicine.py", label="Open Scan Medicine", icon="📷")
        with c2:
            st.markdown("### 🗄️ My Cabinet")
            st.write("Search saved medicines, inspect expiry badges, and ask follow-up questions.")
            st.page_link("pages/2_My_Cabinet.py", label="Open My Cabinet", icon="🗄️")
        with c3:
            st.markdown("### ⚠️ Interaction Check")
            st.write("Check saved medicines together for duplicate ingredients or known cautions.")
            st.page_link("pages/3_Interaction_Check.py", label="Open Interaction Check", icon="⚠️")
    else:
        st.subheader("Your medicine overview")
        st.caption("A quick snapshot of the medicines and reminders you have saved.")
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("In your cabinet", len(medicines))
        m2.metric("Expired", expired_count)
        m3.metric("Expiring soon", soon_count)
        m4.metric("Active reminders", active_reminders)

        st.subheader("What would you like to do?")
        c1, c2, c3 = st.columns(3)
        with c1:
            with st.container(border=True):
                st.markdown("### 📷 Scan a medicine")
                st.write("Read a medicine label and get a plain-language summary.")
                st.page_link("pages/1_Scan_Medicine.py", label="Start a scan", icon="➡️")
        with c2:
            with st.container(border=True):
                st.markdown("### 🗄️ My medicine cabinet")
                st.write("Find saved medicines and review their expiry information.")
                st.page_link("pages/2_My_Cabinet.py", label="Open cabinet", icon="➡️")
        with c3:
            with st.container(border=True):
                st.markdown("### ⚠️ Check interactions")
                st.write("Review possible cautions between medicines in your cabinet.")
                st.page_link("pages/3_Interaction_Check.py", label="Check medicines", icon="➡️")

        st.info(
            "Need a reminder? Visit **Reminders** from the medical menu. "
            "For medical advice, consult a qualified healthcare professional."
        )

render_footer_disclaimer()
