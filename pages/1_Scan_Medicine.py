"""Scan Medicine page: upload/camera, backend API scan, review/save, TTS, and chat."""

from __future__ import annotations

import streamlit as st

from tools.image_quality import validate_uploaded_image
from utils.api_client import (
    BackendAPIError,
    chat_followup_api,
    save_medicine_api,
    scan_medicine_api,
    tts_api,
    update_settings_api,
)
from utils.config import SUPPORTED_LANGUAGES
from utils.ui_helpers import (
    apply_accessible_styles,
    format_field,
    render_agent_traces,
    render_disclaimer_banner,
    render_expiry_badge,
    render_footer_disclaimer,
    require_disclaimer_acknowledgement,
)

st.set_page_config(page_title="Scan Medicine — MediScan AI", page_icon="📷", layout="wide")
apply_accessible_styles()
st.title("📷 Scan Medicine Label")
render_disclaimer_banner()

if not require_disclaimer_acknowledgement():
    st.stop()

with st.expander("Tips for a Clear Medicine Photo", expanded=False):
    st.markdown(
        "- Place the strip, box, or bottle on a flat surface in good light.\n"
        "- Avoid flash glare on shiny foil strips by tilting the camera slightly.\n"
        "- Make sure the medicine name, strength, and `EXP` date are in focus."
    )

col_input, col_opts = st.columns([2, 1])
with col_opts:
    default_lang = st.session_state.get("language", "English")
    language = st.selectbox(
        "Output Language",
        SUPPORTED_LANGUAGES,
        index=SUPPORTED_LANGUAGES.index(default_lang) if default_lang in SUPPORTED_LANGUAGES else 0,
    )
    if language != st.session_state.get("language"):
        st.session_state["language"] = language
        update_settings_api(language=language)

    prefer_online = st.checkbox("Verify with openFDA API (falls back to curated data)", value=True)
    skip_quality_gate = st.checkbox("Proceed even if photo quality check flags blur/glare", value=False)

with col_input:
    input_mode = st.radio("Choose input method", ["Upload Image", "Use Camera"], horizontal=True)
    uploaded = None
    if input_mode == "Upload Image":
        uploaded = st.file_uploader(
            "Upload medicine photo (JPG, JPEG, PNG, WEBP, max 10 MB)",
            type=["jpg", "jpeg", "png", "webp"],
        )
    else:
        uploaded = st.camera_input("Take a photo of the medicine label")

if uploaded is not None:
    raw_bytes = uploaded.getvalue()
    filename = getattr(uploaded, "name", "camera_capture.jpg")
    valid, validation_msg, pil_img = validate_uploaded_image(filename, raw_bytes)

    if not valid or pil_img is None:
        st.error(validation_msg)
    else:
        st.image(pil_img, caption="Selected Medicine Image", width=420)
        if st.button("Analyze Medicine Label", type="primary"):
            with st.spinner("Reading and checking the medicine label..."):
                try:
                    result = scan_medicine_api(
                        filename=filename,
                        raw_bytes=raw_bytes,
                        language=language,
                        skip_quality_gate=skip_quality_gate,
                        prefer_online_lookup=prefer_online,
                    )
                    st.session_state["last_scan_result"] = result
                    st.session_state["scan_chat_history"] = []
                    st.session_state["saved_medicine_id"] = None
                except BackendAPIError as exc:
                    st.error(str(exc))

result = st.session_state.get("last_scan_result")
if result:
    render_agent_traces(result.get("traces", []))

    if result.get("error"):
        st.error(result["error"])
    elif result.get("needs_retake"):
        st.warning(f"📸 **Photo Retake Needed:** {result.get('retake_message')}")
        quality = result.get("quality") or {}
        issues = quality.get("issues") or []
        if issues:
            st.info("Detected issues: " + " | ".join(issues))
    else:
        label = result["label"]
        expiry = result["expiry"]
        lookup = result["lookup"]
        safety = result["safety"]

        st.subheader("1. Expiry Check")
        render_expiry_badge(expiry)

        st.subheader("2. Extracted Label Details")
        c1, c2 = st.columns(2)
        with c1:
            st.markdown(f"**Brand Name:** {format_field(label.get('brand_name'))}")
            st.markdown(f"**Generic / Active Ingredient:** {format_field(label.get('generic_name'))}")
            st.markdown(f"**Strength:** {format_field(label.get('strength'))}")
            st.markdown(f"**Dosage Form:** {format_field(label.get('dosage_form'))}")
            st.markdown(f"**Manufacturer:** {format_field(label.get('manufacturer'))}")
            st.markdown(f"**Legibility:** `{label.get('legibility', 'partial')}`")
        with c2:
            st.markdown(f"**Batch Number:** {format_field(label.get('batch_number'))}")
            st.markdown(f"**Manufacturing Date:** {format_field(label.get('manufacturing_date'))}")
            st.markdown(f"**Expiry Date:** {format_field(label.get('expiry_date'))}")
            st.markdown(f"**Storage:** {format_field(label.get('storage_instructions'))}")
            st.markdown(f"**Printed Directions:** {format_field(label.get('printed_directions'))}")
            if label.get("confidence_notes"):
                st.caption(f"Confidence notes: {label['confidence_notes']}")

        printed_warnings = label.get("printed_warnings") or []
        if printed_warnings:
            st.markdown("**Printed Warnings on Label:**")
            for w in printed_warnings:
                st.markdown(f"- {w}")

        st.subheader("3. Plain-Language Explanation")
        st.markdown(safety["final_text"])
        st.caption(f"Reference source: {lookup.get('source', 'No verified source')}")

        # Audio playback (FR-16)
        if st.button("🔊 Listen to Explanation"):
            with st.spinner("Generating audio..."):
                audio_bytes = tts_api(safety["final_text"], language=language)
            if audio_bytes:
                st.audio(audio_bytes, format="audio/mp3")
            else:
                st.info("Audio playback requires internet access for gTTS or could not be generated right now.")

        # Human-in-the-loop Review, Edit & Save (FR-11)
        st.subheader("4. Review, Edit & Save to My Cabinet")
        with st.form("save_medicine_form"):
            fc1, fc2 = st.columns(2)
            with fc1:
                e_brand = st.text_input("Brand Name", value=label.get("brand_name") or "")
                e_generic = st.text_input("Generic Name", value=label.get("generic_name") or "")
                e_strength = st.text_input("Strength", value=label.get("strength") or "")
                e_form = st.text_input("Dosage Form", value=label.get("dosage_form") or "")
                e_mfg = st.text_input("Manufacturer", value=label.get("manufacturer") or "")
            with fc2:
                e_batch = st.text_input("Batch Number", value=label.get("batch_number") or "")
                e_mfg_date = st.text_input("Manufacturing Date (YYYY-MM)", value=label.get("manufacturing_date") or "")
                e_exp_date = st.text_input("Expiry Date (YYYY-MM)", value=label.get("expiry_date") or "")
                e_storage = st.text_input("Storage Instructions", value=label.get("storage_instructions") or "")
                e_notes = st.text_input("Personal Note (optional)", value="")

            save_btn = st.form_submit_button("💾 Save to My Cabinet", type="primary")
            if save_btn:
                saved_resp = save_medicine_api(
                    {
                        "brand_name": e_brand.strip() or None,
                        "generic_name": e_generic.strip() or None,
                        "strength": e_strength.strip() or None,
                        "dosage_form": e_form.strip() or None,
                        "manufacturer": e_mfg.strip() or None,
                        "batch_number": e_batch.strip() or None,
                        "manufacturing_date": e_mfg_date.strip() or None,
                        "expiry_date": e_exp_date.strip() or None,
                        "storage_instructions": e_storage.strip() or None,
                        "printed_directions": label.get("printed_directions"),
                        "printed_warnings": printed_warnings,
                        "explanation_text": safety["final_text"],
                        "lookup_source": lookup.get("source"),
                        "notes": e_notes.strip() or None,
                    }
                )
                med = saved_resp["medicine"]
                st.session_state["saved_medicine_id"] = med["id"]
                st.success(f"Saved '{med.get('brand_name') or med.get('generic_name') or 'Medicine'}' to My Cabinet!")

                ix_warnings = saved_resp.get("interactions") or []
                if ix_warnings:
                    st.warning("Possible interactions detected with existing medicines in My Cabinet:")
                    for ix in ix_warnings:
                        st.markdown(
                            f"- **{ix['medicine_a']} + {ix['medicine_b']}** ({ix['severity'].upper()}): "
                            f"{ix['description']} *(Source: {ix['source']})*"
                        )
                else:
                    st.info("Cabinet check complete: no known interactions flagged among your saved medicines.")

        # Follow-up Chat Panel (FR-14)
        st.subheader("5. Ask Follow-Up Questions About This Medicine")
        chat_hist: list[dict[str, str]] = st.session_state.setdefault("scan_chat_history", [])
        for msg in chat_hist:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

        user_q = st.chat_input("Ask a question about this label (e.g., storage, warnings, active ingredient)...")
        if user_q:
            chat_hist.append({"role": "user", "content": user_q})
            with st.chat_message("user"):
                st.markdown(user_q)

            guard_resp = chat_followup_api(
                {
                    "question": user_q,
                    "language": language,
                    "medicine_id": st.session_state.get("saved_medicine_id"),
                    "label_data": label,
                    "lookup_data": lookup,
                    "expiry_data": expiry,
                    "chat_history": chat_hist[:-1],
                }
            )
            answer_text = guard_resp["final_text"]
            chat_hist.append({"role": "assistant", "content": answer_text})
            with st.chat_message("assistant"):
                st.markdown(answer_text)

render_footer_disclaimer()
