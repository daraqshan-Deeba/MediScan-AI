"""Chat Agent: grounded follow-up Q&A with memory and Safety Guard enforcement (FR-14)."""

from __future__ import annotations

import json
from typing import Any

from agents.safety_guard import check_emergency_intent, run_safety_guard
from schemas.label import SafetyCheckResult
from utils.config import EMERGENCY_MESSAGE, load_prompt
from utils.gemini_client import generate_text


def answer_followup(
    *,
    question: str,
    label_data: dict[str, Any],
    lookup_data: dict[str, Any],
    expiry_data: dict[str, Any],
    chat_history: list[dict[str, str]],
    language: str = "English",
) -> SafetyCheckResult:
    """Answer a follow-up question strictly from scan, lookup, and chat history."""
    if check_emergency_intent(question):
        return SafetyCheckResult(
            is_safe=False,
            emergency_detected=True,
            violations=["Emergency intent detected in follow-up question."],
            final_text=EMERGENCY_MESSAGE,
        )

    system_instruction = load_prompt("chat")
    context = {
        "language": language,
        "label_data": label_data,
        "expiry_data": expiry_data,
        "verified_drug_lookup": lookup_data,
        "recent_chat_history": chat_history[-8:],
        "user_question": question,
    }
    prompt = (
        f"Answer the user's question in {language} using ONLY the verified context below:\n\n"
        f"{json.dumps(context, indent=2, ensure_ascii=False)}"
    )

    try:
        draft = generate_text(
            contents=[prompt],
            system_instruction=system_instruction,
            temperature=0.2,
        )
    except Exception:
        draft = (
            "I could not reach the AI assistant right now, or that detail is not available in the "
            "verified scan summary. Please consult a doctor or pharmacist for advice about your situation."
        )

    is_expired = expiry_data.get("status") == "Expired"
    return run_safety_guard(
        draft,
        user_query=question,
        language=language,
        is_expired=is_expired,
        grounded_context={"label_data": label_data, "verified_drug_lookup": lookup_data},
        use_llm_audit=False,
    )
