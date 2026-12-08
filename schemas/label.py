"""Pydantic schemas for MediScan AI structured extraction and agent state."""

from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field, field_validator


DosageForm = Literal[
    "tablet",
    "capsule",
    "syrup",
    "injection",
    "cream",
    "other",
]
Legibility = Literal["good", "partial", "poor"]
ExpiryState = Literal["Expired", "Expiring within 30 days", "Valid", "Unknown"]


class MedicineLabel(BaseModel):
    """Structured medicine label fields matching Section 11.1 of the PRD."""

    brand_name: Optional[str] = Field(
        default=None, description="Brand or commercial name printed on the label, or null."
    )
    generic_name: Optional[str] = Field(
        default=None, description="Active ingredient / generic name printed on the label, or null."
    )
    strength: Optional[str] = Field(
        default=None, description="Dosage strength (e.g. '650 mg', '500 mg/5 mL'), or null."
    )
    dosage_form: Optional[DosageForm] = Field(
        default=None,
        description="One of tablet, capsule, syrup, injection, cream, other, or null.",
    )
    manufacturer: Optional[str] = Field(
        default=None, description="Manufacturer or marketer name printed on the label, or null."
    )
    batch_number: Optional[str] = Field(
        default=None, description="Batch or lot number printed on the label, or null."
    )
    manufacturing_date: Optional[str] = Field(
        default=None, description="Manufacturing date formatted as YYYY-MM, or null."
    )
    expiry_date: Optional[str] = Field(
        default=None, description="Expiry date formatted as YYYY-MM, or null."
    )
    storage_instructions: Optional[str] = Field(
        default=None, description="Printed storage instructions, or null."
    )
    printed_directions: Optional[str] = Field(
        default=None, description="Directions printed on the label verbatim or summarized, or null."
    )
    printed_warnings: list[str] = Field(
        default_factory=list, description="List of printed warnings on the label."
    )
    legibility: Legibility = Field(
        default="partial", description="Visual legibility rating: good, partial, or poor."
    )
    confidence_notes: str = Field(
        default="", description="Notes on glare, blur, cut-off edges, or uncertainty."
    )

    @field_validator("dosage_form", mode="before")
    @classmethod
    def normalize_dosage_form(cls, value: object) -> Optional[str]:
        if value is None:
            return None
        text = str(value).strip().lower()
        if not text or text in {"null", "none", "unknown", "n/a"}:
            return None
        mapping = {
            "tablets": "tablet",
            "tab": "tablet",
            "capsules": "capsule",
            "cap": "capsule",
            "oral suspension": "syrup",
            "suspension": "syrup",
            "liquid": "syrup",
            "solution": "syrup",
            "drops": "other",
            "ointment": "cream",
            "gel": "cream",
            "lotion": "cream",
            "inhaler": "other",
            "powder": "other",
        }
        normalized = mapping.get(text, text)
        if normalized in {"tablet", "capsule", "syrup", "injection", "cream", "other"}:
            return normalized
        return "other"

    @field_validator("printed_warnings", mode="before")
    @classmethod
    def normalize_warnings(cls, value: object) -> list[str]:
        if value is None:
            return []
        if isinstance(value, str):
            stripped = value.strip()
            return [stripped] if stripped else []
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        return []

    @field_validator(
        "brand_name",
        "generic_name",
        "strength",
        "manufacturer",
        "batch_number",
        "manufacturing_date",
        "expiry_date",
        "storage_instructions",
        "printed_directions",
        mode="before",
    )
    @classmethod
    def empty_string_to_none(cls, value: object) -> Optional[str]:
        if value is None:
            return None
        text = str(value).strip()
        if not text or text.lower() in {"null", "none", "not visible", "not visible on label", "n/a"}:
            return None
        return text


class ImageQualityResult(BaseModel):
    """Result of deterministic OpenCV image quality inspection."""

    passed: bool
    blur_score: float
    brightness: float
    width: int
    height: int
    file_size_bytes: int
    issues: list[str] = Field(default_factory=list)
    guidance: str = ""


class ExpiryStatusResult(BaseModel):
    """Result of deterministic expiry date calculation."""

    status: ExpiryState
    parsed_expiry: Optional[str] = None
    days_remaining: Optional[int] = None
    message: str
    badge_color: Literal["green", "amber", "red", "grey"]


class VerificationResult(BaseModel):
    """Result from the Verifier/Critic agent."""

    passed: bool
    needs_retry: bool = False
    needs_retake: bool = False
    issues: list[str] = Field(default_factory=list)
    retry_hint: str = ""


class DrugLookupResult(BaseModel):
    """Verified drug reference summary from openFDA or curated dataset."""

    found: bool
    query_name: str
    matched_generic: Optional[str] = None
    purpose_or_indications: Optional[str] = None
    warnings: list[str] = Field(default_factory=list)
    interactions_text: Optional[str] = None
    special_populations: Optional[str] = None
    source: str = "No verified source"
    source_url: Optional[str] = None


class SafetyCheckResult(BaseModel):
    """Result from the Safety Guard layer."""

    is_safe: bool
    emergency_detected: bool = False
    violations: list[str] = Field(default_factory=list)
    final_text: str


class InteractionWarning(BaseModel):
    """Possible drug-drug interaction finding across cabinet medicines."""

    medicine_a: str
    medicine_b: str
    ingredient_a: str
    ingredient_b: str
    severity: Literal["high", "moderate", "caution"]
    description: str
    source: str


class AgentStepTrace(BaseModel):
    """Observability trace entry for the UI agent step timeline."""

    step: str
    agent: str
    status: Literal["completed", "retried", "blocked", "warning", "skipped"]
    detail: str
