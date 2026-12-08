"""About and Safety page: agent architecture, data sources, limitations, and issue reporting."""

from __future__ import annotations

import streamlit as st

from utils.api_client import submit_report_api
from utils.ui_helpers import (
    apply_accessible_styles,
    render_disclaimer_banner,
    render_footer_disclaimer,
)

st.set_page_config(page_title="About & Safety — MediScan AI", page_icon="🛡️", layout="wide")
apply_accessible_styles()
st.title("🛡️ About MediScan AI & Safety Architecture")
render_disclaimer_banner()

st.markdown(
    """
    ### How MediScan AI Works (Agentic Architecture)
    Unlike a single-turn chatbot, MediScan AI runs a FastAPI + Uvicorn backend (auto-started with Streamlit) executing a controlled multi-step agent pipeline:
    1. **Image Quality Gate (`OpenCV`):** Checks resolution, blur, and lighting before calling the model.
    2. **Vision Extractor (`Gemini Multimodal`):** Extracts visible label fields into a strict Pydantic JSON schema (`null` when not visible).
    3. **Verifier / Critic:** Checks date plausibility (e.g., expiry >= manufacturing) and retries extraction or requests a retake if poor.
    4. **Deterministic Expiry Checker (`Python datetime`):** Computes Expired / Expiring within 30 days / Valid / Unknown in code — never LLM guesswork.
    5. **Trusted Drug Lookup (`openFDA` + Curated Reference):** Fetches official indications, warnings, and interaction cautions.
    6. **Explainer & Safety Guard:** Generates plain-language text in English, Telugu, or Hindi, screens for emergency phrases, blocks dosing/diagnosis claims, and enforces disclaimers.
    7. **Human-in-the-Loop & Cabinet Memory (`SQLite`):** Users review and edit extracted fields before saving to My Cabinet.

    ### Known Limitations
    - Unclear, curved, glossy, or partially torn strips may reduce extraction accuracy.
    - External drug databases (such as openFDA) primarily index US-marketed generics; regional brands without a printed generic name may return limited reference text.
    - Loose pills without packaging cannot be safely identified and are out of scope.
    """
)

st.subheader("Report an Incorrect Scan or Safety Issue")
with st.form("report_issue_form"):
    rep_med = st.text_input("Medicine Name / Scan Reference")
    rep_desc = st.text_area("What was wrong or unclear?")
    if st.form_submit_button("Submit Feedback"):
        submit_report_api(rep_med.strip(), rep_desc.strip())
        st.success("Thank you. Your report was logged for evaluation and improvement.")

render_footer_disclaimer()
