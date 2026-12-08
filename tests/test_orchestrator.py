import numpy as np
from PIL import Image

from agents.orchestrator import run_scan_pipeline
from schemas.label import MedicineLabel
from tools.drug_lookup import lookup_drug_info


def _make_sharp_image() -> Image.Image:
    arr = np.full((480, 640, 3), 210, dtype=np.uint8)
    arr[40:440:4, 40:600:4] = 30
    return Image.fromarray(arr)


def test_orchestrator_retries_on_bad_dates_and_completes():
    img = _make_sharp_image()
    calls = {"count": 0}

    def fake_extractor(_image, _hint):
        calls["count"] += 1
        if calls["count"] == 1:
            # Inverted manufacturing and expiry dates -> Verifier should trigger retry
            return MedicineLabel(
                brand_name="Dolo 650",
                generic_name="Paracetamol",
                strength="650 mg",
                dosage_form="tablet",
                manufacturing_date="2027-08",
                expiry_date="2025-08",
                legibility="good",
            )
        return MedicineLabel(
            brand_name="Dolo 650",
            generic_name="Paracetamol",
            strength="650 mg",
            dosage_form="tablet",
            manufacturing_date="2025-08",
            expiry_date="2027-08",
            printed_directions="As directed by the physician.",
            legibility="good",
        )

    result = run_scan_pipeline(
        image=img,
        language="English",
        prefer_online_lookup=False,
        extractor_fn=fake_extractor,
        lookup_fn=lookup_drug_info,
    )

    assert calls["count"] == 2
    assert result.get("needs_retake") is False
    assert result["verification"].passed is True
    assert result["lookup"].found is True
    assert "Paracetamol" in result["lookup"].matched_generic
    assert "doctor" in result["safety"].final_text.lower()
    assert len(result["traces"]) >= 6
