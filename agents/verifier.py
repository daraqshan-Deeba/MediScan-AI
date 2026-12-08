"""Verifier / Critic agent: validates extracted label fields, date plausibility, and legibility."""

from __future__ import annotations

from schemas.label import MedicineLabel, VerificationResult
from tools.expiry import parse_month_year


def verify_extraction(
    label: MedicineLabel,
    attempt: int = 1,
    max_retries: int = 2,
) -> VerificationResult:
    """Check completeness, date formats, plausibility, and legibility.

    Decides whether extraction is acceptable, needs another extraction attempt,
    or requires the user to retake a clearer photo.
    """
    issues: list[str] = []
    retry_hints: list[str] = []

    has_identity = bool(label.brand_name or label.generic_name)
    if not has_identity:
        issues.append("Neither brand name nor generic name was detected.")
        retry_hints.append("Look carefully for the main printed medicine brand and active ingredient.")

    mfg_date = parse_month_year(label.manufacturing_date) if label.manufacturing_date else None
    exp_date = parse_month_year(label.expiry_date) if label.expiry_date else None

    if label.manufacturing_date and mfg_date is None:
        issues.append(f"Unrecognized manufacturing date format: '{label.manufacturing_date}'.")
        retry_hints.append("Format manufacturing_date strictly as YYYY-MM if visible, else null.")

    if label.expiry_date and exp_date is None:
        issues.append(f"Unrecognized expiry date format: '{label.expiry_date}'.")
        retry_hints.append("Format expiry_date strictly as YYYY-MM if visible, else null.")

    if mfg_date and exp_date and exp_date < mfg_date:
        issues.append(
            f"Plausibility check failed: expiry date ({label.expiry_date}) appears earlier than "
            f"manufacturing date ({label.manufacturing_date})."
        )
        retry_hints.append(
            "Re-check MFG vs EXP labels carefully; expiry_date must not be earlier than manufacturing_date."
        )

    if label.legibility == "poor" and not has_identity:
        return VerificationResult(
            passed=False,
            needs_retry=False,
            needs_retake=True,
            issues=issues + ["Label legibility is poor."],
            retry_hint="Please take a sharper, well-lit photo focused on the medicine name and expiry.",
        )

    if issues and attempt <= max_retries:
        return VerificationResult(
            passed=False,
            needs_retry=True,
            needs_retake=False,
            issues=issues,
            retry_hint=" ".join(retry_hints),
        )

    # After max retries, proceed gracefully with partial/null fields unless completely empty
    if not has_identity:
        return VerificationResult(
            passed=False,
            needs_retry=False,
            needs_retake=True,
            issues=issues,
            retry_hint="Could not read medicine name clearly. Please retake a clearer photo.",
        )

    return VerificationResult(
        passed=True,
        needs_retry=False,
        needs_retake=False,
        issues=issues,
        retry_hint="",
    )
