"""Trusted drug-information lookup tool (openFDA API with curated fallback & cache)."""

from __future__ import annotations

import json
import re
from functools import lru_cache
from typing import Any, Optional

import httpx

from schemas.label import DrugLookupResult
from utils.config import DATA_DIR

OPENFDA_LABEL_URL = "https://api.fda.gov/drug/label.json"


@lru_cache(maxsize=1)
def _load_curated_drugs() -> dict[str, dict[str, Any]]:
    path = DATA_DIR / "curated_drugs.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def normalize_ingredient(name: str) -> str:
    """Normalize generic ingredient strings (strip salts/strengths like '650 mg', 'IP')."""
    text = name.lower().strip()
    text = re.sub(r"\b\d+(?:\.\d+)?\s*(?:mg|mcg|g|ml|iu|%)\b", "", text)
    text = re.sub(r"\b(?:ip|bp|usp|hydrochloride|hcl|sodium|potassium|maleate|tartrate)\b", "", text)
    text = re.sub(r"[^a-z\s/+]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _lookup_curated(query: str) -> Optional[DrugLookupResult]:
    curated = _load_curated_drugs()
    norm = normalize_ingredient(query)
    if not norm:
        return None

    # Direct match or token match
    candidates = [norm] + [part.strip() for part in re.split(r"[,/+]| and ", norm) if part.strip()]
    for candidate in candidates:
        for key, entry in curated.items():
            if key in candidate or candidate in key:
                if "alias" in entry:
                    entry = curated.get(entry["alias"], entry)
                return DrugLookupResult(
                    found=True,
                    query_name=query,
                    matched_generic=entry.get("matched_generic", query),
                    purpose_or_indications=entry.get("purpose_or_indications"),
                    warnings=entry.get("warnings", []),
                    interactions_text=entry.get("interactions_text"),
                    special_populations=entry.get("special_populations"),
                    source=entry.get("source", "Curated Safety Reference"),
                )
    return None


def _truncate(text_list: Any, limit: int = 550) -> Optional[str]:
    if not text_list:
        return None
    if isinstance(text_list, list):
        joined = " ".join(str(x).strip() for x in text_list if str(x).strip())
    else:
        joined = str(text_list).strip()
    if not joined:
        return None
    return (joined[:limit].rsplit(" ", 1)[0] + "...") if len(joined) > limit else joined


def _lookup_openfda(query: str) -> Optional[DrugLookupResult]:
    norm = normalize_ingredient(query)
    # Map common international generic names to US FDA equivalents
    fda_query = "acetaminophen" if "paracetamol" in norm else norm
    if not fda_query:
        return None

    search_term = f'openfda.generic_name:"{fda_query}" OR openfda.substance_name:"{fda_query}"'
    try:
        with httpx.Client(timeout=5.0) as client:
            resp = client.get(OPENFDA_LABEL_URL, params={"search": search_term, "limit": 1})
            if resp.status_code != 200:
                return None
            payload = resp.json()
    except Exception:
        return None

    results = payload.get("results") or []
    if not results:
        return None

    record = results[0]
    openfda = record.get("openfda") or {}
    generic_names = openfda.get("generic_name") or [query]

    warnings_raw = (
        record.get("warnings")
        or record.get("boxed_warning")
        or record.get("warnings_and_cautions")
        or []
    )
    warnings_summary = _truncate(warnings_raw, limit=450)
    warnings_list = [warnings_summary] if warnings_summary else []

    purpose = _truncate(record.get("indications_and_usage") or record.get("purpose"), limit=450)
    interactions = _truncate(record.get("drug_interactions"), limit=450)
    special_pop = _truncate(
        record.get("pregnancy")
        or record.get("nursing_mothers")
        or record.get("pediatric_use")
        or record.get("use_in_specific_populations"),
        limit=350,
    )

    return DrugLookupResult(
        found=True,
        query_name=query,
        matched_generic=", ".join(generic_names[:2]),
        purpose_or_indications=purpose,
        warnings=warnings_list,
        interactions_text=interactions,
        special_populations=special_pop,
        source="openFDA Official Drug Label API",
        source_url="https://open.fda.gov/apis/drug/label/",
    )


@lru_cache(maxsize=64)
def lookup_drug_info(generic_or_brand: Optional[str], prefer_online: bool = True) -> DrugLookupResult:
    """Look up verified drug label data via openFDA with curated local fallback."""
    if not generic_or_brand or not generic_or_brand.strip():
        return DrugLookupResult(
            found=False,
            query_name="",
            source="No verified information found (generic name missing)",
        )

    query = generic_or_brand.strip()

    if prefer_online:
        fda_result = _lookup_openfda(query)
        if fda_result and fda_result.found:
            return fda_result

    curated_result = _lookup_curated(query)
    if curated_result and curated_result.found:
        return curated_result

    return DrugLookupResult(
        found=False,
        query_name=query,
        source="No verified information found",
    )
