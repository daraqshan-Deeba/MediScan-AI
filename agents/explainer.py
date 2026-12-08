"""Explainer agent: turns verified label + drug lookup data into plain language."""

from __future__ import annotations

import json

from schemas.label import DrugLookupResult, ExpiryStatusResult, MedicineLabel
from utils.config import SHORT_CONSULT_BY_LANGUAGE, load_prompt
from utils.gemini_client import generate_text


def _build_fallback_explanation(
    label: MedicineLabel,
    expiry: ExpiryStatusResult,
    lookup: DrugLookupResult,
    language: str,
) -> str:
    """Deterministic fallback summary if text generation is unavailable."""
    name = label.brand_name or label.generic_name or "Not visible on label"
    generic = label.generic_name or "Not visible on label"
    strength = label.strength or "Not visible on label"
    directions = label.printed_directions or "Not visible on label"
    storage = label.storage_instructions or "Not visible on label"
    purpose = (
        lookup.purpose_or_indications
        if lookup.found and lookup.purpose_or_indications
        else "No verified information found."
    )
    warnings = lookup.warnings or label.printed_warnings or ["No specific printed warnings captured."]
    consult = SHORT_CONSULT_BY_LANGUAGE.get(language, SHORT_CONSULT_BY_LANGUAGE["English"])

    lines = [
        f"### Medicine Summary ({name})",
        f"- **Generic / Active Ingredient:** {generic}",
        f"- **Strength:** {strength}",
        f"- **Expiry Check:** {expiry.message}",
        f"- **What it is generally used for:** {purpose}",
        f"- **What the label says about use:** {directions}",
        f"- **Storage instructions:** {storage}",
        "- **Key warnings:** " + "; ".join(warnings[:3]),
        f"- **Source:** {lookup.source}",
        "",
        consult,
    ]
    return "\n".join(lines)


def generate_explanation(
    label: MedicineLabel,
    expiry: ExpiryStatusResult,
    lookup: DrugLookupResult,
    language: str = "English",
) -> str:
    """Generate a plain-language explanation grounded strictly in label + lookup facts."""
    system_instruction = load_prompt("explainer")
    payload = {
        "target_language": language,
        "label_data": label.model_dump(),
        "expiry_check": expiry.model_dump(),
        "verified_drug_lookup": lookup.model_dump(),
    }
    prompt = (
        f"Write the explanation in **{language}** using ONLY this verified JSON data:\n\n"
        f"{json.dumps(payload, indent=2, ensure_ascii=False)}"
    )
    try:
        return generate_text(
            contents=[prompt],
            system_instruction=system_instruction,
            temperature=0.2,
        )
    except Exception:
        return _build_fallback_explanation(label, expiry, lookup, language)
