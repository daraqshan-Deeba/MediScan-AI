"""Interaction checker across saved cabinet medicines (FR-15)."""

from __future__ import annotations

import json
import re
from functools import lru_cache
from typing import Any, Sequence

from schemas.label import InteractionWarning
from tools.drug_lookup import lookup_drug_info, normalize_ingredient
from utils.config import DATA_DIR


@lru_cache(maxsize=1)
def _load_curated_interactions() -> list[dict[str, Any]]:
    path = DATA_DIR / "curated_interactions.json"
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def _extract_tokens(generic_name: str | None) -> set[str]:
    if not generic_name:
        return set()
    norm = normalize_ingredient(generic_name)
    tokens = {part.strip() for part in re.split(r"[,/+]| and ", norm) if part.strip()}
    # Canonicalize acetaminophen <-> paracetamol
    if "acetaminophen" in tokens:
        tokens.add("paracetamol")
    if "paracetamol" in tokens:
        tokens.add("acetaminophen")
    return tokens


def _display_name(med: Any) -> str:
    brand = getattr(med, "brand_name", None) or (med.get("brand_name") if isinstance(med, dict) else None)
    generic = getattr(med, "generic_name", None) or (med.get("generic_name") if isinstance(med, dict) else None)
    if brand and generic:
        return f"{brand} ({generic})"
    return brand or generic or "Unnamed medicine"


def _get_generic(med: Any) -> str | None:
    return getattr(med, "generic_name", None) or (med.get("generic_name") if isinstance(med, dict) else None)


def check_interactions(
    medicines: Sequence[Any],
    use_lookup_fallback: bool = False,
) -> list[InteractionWarning]:
    """Compare pairs of medicines for duplicate active ingredients and known interactions."""
    if len(medicines) < 2:
        return []

    rules = _load_curated_interactions()
    warnings: list[InteractionWarning] = []
    seen_pairs: set[tuple[str, str, str]] = set()

    for i in range(len(medicines)):
        for j in range(i + 1, len(medicines)):
            med_a = medicines[i]
            med_b = medicines[j]
            name_a = _display_name(med_a)
            name_b = _display_name(med_b)
            tokens_a = _extract_tokens(_get_generic(med_a))
            tokens_b = _extract_tokens(_get_generic(med_b))

            if not tokens_a or not tokens_b:
                continue

            # 1. Duplicate ingredient check
            overlap = tokens_a & tokens_b
            if overlap and "paracetamol" not in overlap:
                ing = sorted(overlap)[0]
                key = (min(name_a, name_b), max(name_a, name_b), f"dup:{ing}")
                if key not in seen_pairs:
                    seen_pairs.add(key)
                    warnings.append(
                        InteractionWarning(
                            medicine_a=name_a,
                            medicine_b=name_b,
                            ingredient_a=ing.title(),
                            ingredient_b=ing.title(),
                            severity="high",
                            description=(
                                f"Possible duplicate active ingredient ({ing.title()}). Taking two "
                                "medicines with the same active ingredient may cause unintended doubling. "
                                "Please ask your doctor or pharmacist."
                            ),
                            source="Ingredient Overlap Check",
                        )
                    )

            # 2. Curated pairwise rules
            for rule in rules:
                a_target, b_target = rule["pair"]
                match_forward = any(a_target in t for t in tokens_a) and any(b_target in t for t in tokens_b)
                match_reverse = any(b_target in t for t in tokens_a) and any(a_target in t for t in tokens_b)
                if match_forward or match_reverse:
                    key = (min(name_a, name_b), max(name_a, name_b), f"{a_target}-{b_target}")
                    if key not in seen_pairs:
                        seen_pairs.add(key)
                        warnings.append(
                            InteractionWarning(
                                medicine_a=name_a,
                                medicine_b=name_b,
                                ingredient_a=a_target.title(),
                                ingredient_b=b_target.title(),
                                severity=rule["severity"],
                                description=(
                                    f"Possible interaction reported in source: {rule['description']} "
                                    "Please ask your doctor or pharmacist."
                                ),
                                source=rule["source"],
                            )
                        )

            # 3. Optional drug lookup interaction text cross-check
            if use_lookup_fallback:
                gen_a = _get_generic(med_a)
                info_a = lookup_drug_info(gen_a, prefer_online=False)
                if info_a.found and info_a.interactions_text:
                    lower_text = info_a.interactions_text.lower()
                    for tok_b in tokens_b:
                        if len(tok_b) >= 4 and tok_b in lower_text:
                            key = (min(name_a, name_b), max(name_a, name_b), f"ref:{tok_b}")
                            if key not in seen_pairs:
                                seen_pairs.add(key)
                                warnings.append(
                                    InteractionWarning(
                                        medicine_a=name_a,
                                        medicine_b=name_b,
                                        ingredient_a=gen_a or name_a,
                                        ingredient_b=tok_b.title(),
                                        severity="caution",
                                        description=(
                                            f"Possible interaction mentioned in reference text for {gen_a}: "
                                            f"{info_a.interactions_text} Please ask your doctor or pharmacist."
                                        ),
                                        source=info_a.source,
                                    )
                                )

    return warnings
