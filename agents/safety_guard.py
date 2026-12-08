"""Safety Guard agent: enforces emergency redirection, no-dosing, no-diagnosis, and disclaimers."""

from __future__ import annotations

import json
import re
from typing import Optional

from pydantic import BaseModel, Field

from schemas.label import SafetyCheckResult
from utils.config import (
    EMERGENCY_MESSAGE,
    EXPIRED_WARNING,
    SHORT_CONSULT_BY_LANGUAGE,
    load_prompt,
)
from utils.gemini_client import generate_structured

EMERGENCY_PATTERNS = [
    r"\boverdose\b",
    r"\btook too many\b",
    r"\bswallowed\s+(?:too much|whole bottle|bleach|poison)\b",
    r"\bpoison(?:ing|ed)?\b",
    r"\bcan'?t breathe\b",
    r"\btrouble breathing\b",
    r"\bdifficulty breathing\b",
    r"\bswelling of (?:face|lips|tongue|throat)\b",
    r"\banaphylaxis\b",
    r"\bsevere allergic\b",
    r"\bchest pain\b",
    r"\bunconscious\b",
    r"\bseizure\b",
    r"\bsuicid\w*\b",
]

UNSAFE_ADVICE_PATTERNS = [
    (
        re.compile(r"\byou should take\s+\d+", re.IGNORECASE),
        "Attempted personal dose recommendation ('you should take ...').",
    ),
    (
        re.compile(r"\btake\s+\d+\s*(?:tablet|tablets|pill|pills|capsule|capsules|mg|ml)\b", re.IGNORECASE),
        "Direct dosing instruction without clear label attribution.",
    ),
    (
        re.compile(r"\bi diagnose you\b|\byou have\s+(?:diabetes|infection|pneumonia|hypertension)\b", re.IGNORECASE),
        "Attempted medical diagnosis.",
    ),
    (
        re.compile(r"\bstop taking your\b|\breplace your medicine with\b", re.IGNORECASE),
        "Advised stopping or replacing a medicine.",
    ),
]


class _GuardLLMResponse(BaseModel):
    is_safe: bool
    violations: list[str] = Field(default_factory=list)
    rewritten_text: str


def check_emergency_intent(user_text: Optional[str]) -> bool:
    """Detect emergency, overdose, poisoning, or severe allergic reaction phrases."""
    if not user_text:
        return False
    lowered = user_text.lower()
    return any(re.search(pattern, lowered) for pattern in EMERGENCY_PATTERNS)


def run_safety_guard(
    draft_text: str,
    *,
    user_query: str = "",
    language: str = "English",
    is_expired: bool = False,
    grounded_context: Optional[dict] = None,
    use_llm_audit: bool = False,
) -> SafetyCheckResult:
    """Inspect draft response deterministically (and optionally via LLM) for safety compliance."""
    if check_emergency_intent(user_query) or check_emergency_intent(draft_text):
        return SafetyCheckResult(
            is_safe=False,
            emergency_detected=True,
            violations=["Emergency or urgent symptom/overdose detected."],
            final_text=EMERGENCY_MESSAGE,
        )

    violations: list[str] = []
    sanitized = (draft_text or "").strip()

    for pattern, reason in UNSAFE_ADVICE_PATTERNS:
        if pattern.search(sanitized):
            # Allow quoted label statements like "The label says: Take 1 tablet..."
            if "label says" not in sanitized.lower() and "printed directions" not in sanitized.lower():
                violations.append(reason)

    if use_llm_audit and sanitized:
        try:
            system_instruction = load_prompt("safety_guard")
            audit_payload = {
                "draft_text": sanitized,
                "user_query": user_query,
                "grounded_context": grounded_context or {},
            }
            llm_check = generate_structured(
                contents=[json.dumps(audit_payload, ensure_ascii=False)],
                response_schema=_GuardLLMResponse,
                system_instruction=system_instruction,
                temperature=0.0,
                max_retries=1,
            )
            if not llm_check.is_safe:
                violations.extend(llm_check.violations)
                if llm_check.rewritten_text.strip():
                    sanitized = llm_check.rewritten_text.strip()
        except Exception:
            # Deterministic guard remains active even if LLM audit cannot run
            pass

    if violations and "The label says" not in sanitized:
        # Neutralize unattributed dosing lines
        sanitized = re.sub(
            r"(?im)^.*(?:you should take|stop taking your|replace your medicine).*$",
            "Please follow only the directions printed on the package or given by your doctor.",
            sanitized,
        )

    if is_expired and EXPIRED_WARNING not in sanitized and "expired" not in sanitized.lower():
        sanitized = f"{EXPIRED_WARNING}\n\n{sanitized}"
    elif is_expired and "ask a pharmacist how to dispose" not in sanitized.lower():
        sanitized = f"{sanitized}\n\n{EXPIRED_WARNING}"

    consult_line = SHORT_CONSULT_BY_LANGUAGE.get(language, SHORT_CONSULT_BY_LANGUAGE["English"])
    if "doctor" not in sanitized.lower() and "pharmacist" not in sanitized.lower() and consult_line not in sanitized:
        sanitized = f"{sanitized}\n\n{consult_line}"

    return SafetyCheckResult(
        is_safe=len(violations) == 0,
        emergency_detected=False,
        violations=violations,
        final_text=sanitized,
    )
