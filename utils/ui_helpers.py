"""Shared Streamlit UI styling, mandatory disclaimers, badges, and agent trace rendering."""

from __future__ import annotations

from typing import Any
import streamlit as st

from utils.api_client import get_settings_api, update_settings_api
from utils.backend_launcher import ensure_backend_running
from utils.config import MANDATORY_DISCLAIMER


@st.cache_resource(show_spinner="Preparing your medicine workspace...")
def start_backend_once() -> str:
    """Ensure the Uvicorn backend is started automatically once per Streamlit server."""
    return ensure_backend_running()


def apply_accessible_styles() -> None:
    """Apply high-contrast, large-font CSS suitable for elderly and mobile users."""
    start_backend_once()
    st.markdown(
        """
        <style>
        html, body, [class*="css"] {
            font-size: 16px;
        }
        [data-testid="stAppViewContainer"] .main .block-container {
            max-width: 1440px;
            padding-top: 2rem;
            padding-bottom: 3rem;
        }
        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, #ECFEFF 0%, #F8FAFC 100%);
            border-right: 1px solid #D8E7E5;
        }
        [data-testid="stSidebar"] .block-container {
            padding-top: 1.4rem;
        }
        .mediscan-brand {
            color: #0F172A;
            font-size: 1.35rem;
            font-weight: 800;
            letter-spacing: -0.02em;
            margin-bottom: 0;
        }
        .mediscan-brand-caption {
            color: #475569;
            font-size: 0.88rem;
            margin: 0.1rem 0 1.2rem;
        }
        .mediscan-menu-heading {
            color: #0F766E;
            font-size: 0.72rem;
            font-weight: 800;
            letter-spacing: 0.12em;
            margin: 1.2rem 0 0.4rem;
            text-transform: uppercase;
        }
        .mediscan-hero {
            background: linear-gradient(120deg, #E6FFFB 0%, #F0FDFA 55%, #F8FAFC 100%);
            border: 1px solid #CDECE7;
            border-radius: 22px;
            margin: 0.5rem 0 1.2rem;
            padding: clamp(1.4rem, 4vw, 2.8rem);
        }
        .mediscan-hero-eyebrow {
            color: #0F766E;
            font-size: 0.78rem;
            font-weight: 800;
            letter-spacing: 0.14em;
            text-transform: uppercase;
        }
        .mediscan-hero h1 {
            color: #0F172A;
            font-size: clamp(2rem, 4vw, 3.2rem);
            letter-spacing: -0.045em;
            line-height: 1.1;
            margin: 0.75rem 0;
        }
        .mediscan-hero p {
            color: #475569;
            font-size: 1.05rem;
            margin: 0;
            max-width: 680px;
        }
        div[data-testid="stMetric"] {
            background: #FFFFFF;
            border: 1px solid #D8E7E5;
            border-radius: 16px;
            padding: 1rem 1.1rem;
        }
        div[data-testid="stMetricLabel"] {
            color: #475569;
        }
        div.stButton > button, div[data-testid="stFormSubmitButton"] > button {
            border-radius: 10px;
        }
        .mediscan-disclaimer {
            background-color: #FEF3C7;
            border-left: 6px solid #D97706;
            color: #451A03;
            padding: 14px 18px;
            border-radius: 8px;
            margin-bottom: 16px;
            font-size: 0.98rem;
            line-height: 1.5;
        }
        .mediscan-badge {
            display: inline-block;
            padding: 6px 14px;
            border-radius: 999px;
            font-weight: 700;
            font-size: 0.95rem;
            margin: 4px 0;
        }
        .badge-green { background: #DCFCE7; color: #14532D; border: 1px solid #86EFAC; }
        .badge-amber { background: #FEF3C7; color: #78350F; border: 1px solid #FCD34D; }
        .badge-red   { background: #FEE2E2; color: #7F1D1D; border: 1px solid #FCA5A5; }
        .badge-grey  { background: #E2E8F0; color: #1E293B; border: 1px solid #CBD5E1; }
        .mediscan-footer {
            margin-top: 28px;
            padding-top: 12px;
            border-top: 1px solid #CBD5E1;
            font-size: 0.9rem;
            color: #334155;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
    with st.sidebar:
        st.markdown(
            '<div class="mediscan-brand">💊 MediScan AI</div>'
            '<div class="mediscan-brand-caption">Medicine safety &amp; wellness</div>'
            '<div class="mediscan-menu-heading">Medical menu</div>',
            unsafe_allow_html=True,
        )
        st.page_link("app.py", label="Overview", icon="🏠")
        st.page_link("pages/1_Scan_Medicine.py", label="Scan a Medicine", icon="📷")
        st.page_link("pages/2_My_Cabinet.py", label="My Medicine Cabinet", icon="🗄️")
        st.page_link("pages/3_Interaction_Check.py", label="Interaction Check", icon="⚠️")
        st.page_link("pages/4_Reminders.py", label="Reminders", icon="⏰")
        st.page_link("pages/5_Settings_and_Privacy.py", label="Settings & Privacy", icon="⚙️")
        st.page_link("pages/6_About_and_Safety.py", label="About & Safety", icon="🛡️")
        st.divider()


def render_disclaimer_banner() -> None:
    """Display the mandatory safety disclaimer banner on every screen."""
    disclaimer = MANDATORY_DISCLAIMER.replace("**Important:**", "<strong>Important:</strong>")
    st.markdown(
        f'<div class="mediscan-disclaimer">{disclaimer}</div>',
        unsafe_allow_html=True,
    )


def render_footer_disclaimer() -> None:
    """Display the persistent footer disclaimer."""
    disclaimer = MANDATORY_DISCLAIMER.replace("**Important:**", "<strong>Important:</strong>")
    st.markdown(
        f'<div class="mediscan-footer">{disclaimer}</div>',
        unsafe_allow_html=True,
    )


def render_expiry_badge(expiry: Any) -> None:
    """Render colour-coded expiry status badge from a dict or ExpiryStatusResult."""
    badge_color = expiry["badge_color"] if isinstance(expiry, dict) else expiry.badge_color
    status = expiry["status"] if isinstance(expiry, dict) else expiry.status
    message = expiry["message"] if isinstance(expiry, dict) else expiry.message

    icon_map = {
        "green": "✅",
        "amber": "⏳",
        "red": "⛔",
        "grey": "❔",
    }
    icon = icon_map.get(badge_color, "❔")
    st.markdown(
        f'<span class="mediscan-badge badge-{badge_color}">'
        f"{icon} {status}</span> — {message}",
        unsafe_allow_html=True,
    )


def require_disclaimer_acknowledgement() -> bool:
    """Ensure the user has acknowledged the disclaimer before using the app."""
    if st.session_state.get("disclaimer_accepted"):
        return True
    settings = get_settings_api()
    if settings.get("disclaimer_acknowledged_at") is not None:
        st.session_state["disclaimer_accepted"] = True
        return True

    st.warning("Please acknowledge the safety notice on the Home screen before using MediScan AI.")
    if st.button("I Understand — Continue to MediScan AI", type="primary"):
        update_settings_api(acknowledge_disclaimer=True)
        st.session_state["disclaimer_accepted"] = True
        st.rerun()
    return False


def render_agent_traces(traces: list[Any]) -> None:
    """Display an inspectable trace of every agent and tool call for demo clarity."""
    if not traces:
        return
    status_icons = {
        "completed": "✅",
        "retried": "🔁",
        "blocked": "🛑",
        "warning": "⚠️",
        "skipped": "⏭️",
    }
    with st.expander("Agent Execution Trace (Planning, Tools, Verification & Safety)", expanded=False):
        for item in traces:
            status = item["status"] if isinstance(item, dict) else item.status
            step = item["step"] if isinstance(item, dict) else item.step
            agent = item["agent"] if isinstance(item, dict) else item.agent
            detail = item["detail"] if isinstance(item, dict) else item.detail
            icon = status_icons.get(status, "•")
            st.markdown(f"**{icon} {step}** (`{agent}`): {detail}")


def format_field(value: str | None) -> str:
    """Show 'Not visible on label' when a field is None (FR-05)."""
    return value if value and str(value).strip() else "Not visible on label"
